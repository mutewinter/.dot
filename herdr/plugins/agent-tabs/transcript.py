"""What a Claude chat is up to, from the end of its transcript.

Herdr says only that a chat is working. Its transcript, and one that each of its helper
agents keeps, also say whether the model has the turn or a command does. Nothing says
that the model is producing anything: a turn is all there is to see until it ends.
"""

import glob
import json
import os
import re
import time
from datetime import datetime

import artifacts

PROJECTS = os.path.expanduser("~/.claude/projects")
# A file for each running Claude Code, which says what session it has and since when. Each
# account has a folder of its own.
RUNNING = os.path.expanduser("~/.claude*/sessions")
# How much of the end to read: more each time until it holds enough messages, since
# Claude Code also stores its requests there, megabytes at a time.
TAIL_BYTES = (400_000, 3_000_000, 24_000_000)
ENOUGH_MESSAGES = 20
# A helper that hasn't written for this long isn't looked at.
HELPER_SECONDS = 24 * 3600


def entries(path):
    """The messages at the end of a transcript, oldest first."""
    for size in TAIL_BYTES:
        try:
            with open(path, "rb") as stored:
                start = max(0, os.path.getsize(path) - size)
                stored.seek(start)
                found = messages_in(stored.read().split(b"\n"))
        except OSError:
            return []
        if start == 0 or len(found) >= ENOUGH_MESSAGES:
            break
    return found


def messages_in(lines):
    found = []
    for line in lines:
        if b'"message":{' not in line:
            continue
        # The first line is usually cut, and the last may still be being written.
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if entry.get("type") in ("user", "assistant") and isinstance(entry.get("message"), dict):
            found.append(entry)
    return found


def parts(entry, kind):
    content = entry["message"].get("content")
    return [part for part in content if part.get("type") == kind] if isinstance(content, list) else []


def ending(reply):
    """The verdict its closing block ends on, or its first line without one."""
    verdicts = re.findall(r"^(?:✅|🏁|🚧)\s*\*\*(.+?)\*\*", reply, re.M)
    if verdicts:
        return verdicts[-1].rstrip(":")
    first = next((line for line in reply.splitlines() if line.strip()), "")
    first = re.sub(r"^⏳\s*(?:\*\*Running:\*\*\s*)?", "", first)
    return re.sub(r"\[([^\]]*)\]\([^)]*\)|[*`#>]+", r"\1", first).strip()


def text_of(entry):
    return "".join(part["text"] for part in parts(entry, "text"))


def when(entry):
    return datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00")).timestamp()


def turn(messages):
    """Who has the turn, "model", "command" or, once it has ended, None, and since when."""
    last = messages[-1]
    reply = next((entry for entry in reversed(messages) if entry["type"] == "assistant"), None)
    if not reply:
        return "model", when(last)
    # A message is stored as an entry for each of its parts, and every call in it is
    # answered before the next one.
    calls = {
        part["id"]: part["name"]
        for entry in messages if entry["type"] == "assistant" and entry["message"].get("id") == reply["message"].get("id")
        for part in parts(entry, "tool_use")
    }
    answered = {part["tool_use_id"] for entry in messages if entry["type"] == "user" for part in parts(entry, "tool_result")}
    if calls.keys() - answered:
        return "command", when(last)
    if last is reply:
        ended = reply["message"].get("stop_reason") not in (None, "tool_use", "pause_turn")
    else:
        # A workflow's agent ends on the call that hands in its result.
        ended = "StructuredOutput" in calls.values() or "[Request interrupted" in json.dumps(last["message"].get("content"))
    return None if ended else "model", when(last)


def started(session):
    """When the Claude Code that has a session open was started, or 0."""
    times = [0]
    for path in glob.glob(f"{RUNNING}/*.json"):
        try:
            with open(path) as stored:
                running = json.load(stored)
        except (OSError, ValueError):
            continue
        if running.get("sessionId") == session:
            times.append(running.get("startedAt", 0) / 1000)
    return max(times)


def helper_turns(path, known):
    """The turn of each helper agent that isn't done, as (turn, since, whether a workflow
    runs it), with the turn None for one that waits on its own background commands. And
    {log: when written} for those that are done, which `known` holds from an earlier read."""
    turns, done = [], {}
    # Quitting Claude Code ends its helpers with nothing in their logs to say so.
    oldest = max(started(os.path.basename(path)[:-len(".jsonl")]), time.time() - HELPER_SECONDS)
    for log in glob.glob(f"{glob.escape(path[:-len('.jsonl')])}/subagents/**/agent-*.jsonl", recursive=True):
        try:
            written = os.path.getmtime(log)
            if written < oldest:
                continue
            name = os.path.basename(log)
            messages = [] if known.get(name) == written else entries(log)
            if messages:
                has, since = turn(messages)
                workflow = "/workflows/" in log
                if has or not (workflow or finished(log)):
                    turns.append((has, since, workflow))
                    continue
            done[name] = written
        except OSError:
            continue
    return turns, done


def finished(log):
    try:
        with open(log[:-len("jsonl")] + "meta.json") as stored:
            return bool(json.load(stored).get("finished"))
    except (OSError, ValueError):
        return False


def lasting(path, messages, known):
    """{"left": what the last closing block says is left, "asked": when the user last wrote},
    starting from what an earlier read found, since a long turn pushes both out of the end
    of the file. The first read goes through all of it."""
    if not known:
        with open(path, "rb") as stored:
            messages = [entry for entry in messages_in(stored) if not entry.get("isSidechain")]
    found = {"left": "", "asked": 0} | known
    for entry in messages:
        if entry["type"] == "user":
            if (entry.get("origin") or {}).get("kind") == "human":
                found["asked"] = when(entry)
            continue
        # On its own line, or at the end of the verdict's.
        closing = re.findall(r"^(?:(?:✅|🏁|🚧)\s*\*\*.*|\*\*Left(?: after this)?:.*)", text_of(entry), re.M)
        if closing:
            left = re.sub(r"\[([^\]]*)\]\([^)]*\)|[*`]+", r"\1", closing[-1])
            left = re.split(r"\bLeft(?: after this)?:", left, maxsplit=1)[1:]
            left = re.sub(r",? if you approve (?:it|them)\b", "", left[0]).strip() if left else ""
            found["left"] = "" if re.match(r"nothing\b", left, re.I) else left
    return found


def unlanded(messages):
    """Code the last closing block's table has short of main: "⇡9" for nine commits, or
    "⇡" when a row gives no count."""
    for entry in reversed(messages):
        text = text_of(entry)
        if entry["type"] != "assistant" or "| Code | State |" not in text:
            continue
        states = re.findall(r"^\|[^|]*\|\s*\*\*(?:committed|uncommitted|blocked)\*\*(.*)\|\s*$", text, re.M)
        commits = sum(int(count) for state in states for count in re.findall(r"(\d+) (?:\w+ )?commits?\b", state)[:1])
        return f"⇡{commits}" if commits else "⇡" if states else ""
    return ""


def read(session, working, clicks, known):
    """{"working", "turn" and "helpers" of a working chat, as `turn` and `helper_turns` say,
    "finished": the last reply said nothing is left, "needless": it said nothing needs
    the user, "ending": how that reply sums
    itself up, "stopped": when it came, "unlanded": code not on main,
    "unopened": what it made that has not been opened, going by when each place last was,
    "lasting": what `lasting` finds, given what it found before}."""
    paths = glob.glob(f"{PROJECTS}/*/{glob.escape(session)}.jsonl")
    if not paths:
        return {}
    path = max(paths, key=os.path.getmtime)
    messages = [entry for entry in entries(path) if not entry.get("isSidechain")]
    if not messages:
        return {}
    always = {"unopened": artifacts.unopened(messages, clicks), "lasting": lasting(path, messages, known)}
    if working:
        helpers, done = helper_turns(path, known.get("done", {}))
        always["lasting"]["done"] = done
        return {"turn": turn(messages), "helpers": helpers, "working": True} | always
    for entry in reversed(messages):
        text = text_of(entry)
        if entry["type"] == "assistant" and text:
            return {
                "finished": bool(re.search(r"^🏁", text, re.M)),
                "needless": bool(re.search(r"\bNothing needs you\.", text)),
                "ending": ending(text),
                "stopped": when(entry),
                "unlanded": unlanded(messages),
            } | always
    return always
