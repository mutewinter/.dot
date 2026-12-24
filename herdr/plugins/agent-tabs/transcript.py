"""What a Claude chat is up to, from the end of its transcript.

Herdr says only that a chat is working. Its transcript also says whether the chat
itself is, or has ended its turn and is waiting on helper agents it started.
"""

import glob
import json
import os
import re
from datetime import datetime

import artifacts

PROJECTS = os.path.expanduser("~/.claude/projects")
# How much of the end to read: more each time until it holds enough messages, since
# Claude Code also stores its requests there, megabytes at a time.
TAIL_BYTES = (400_000, 3_000_000, 24_000_000)
ENOUGH_MESSAGES = 20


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
    """{"working", "helpers": waiting on helper agents,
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
        last = messages[-1]
        helpers = last["type"] == "assistant" and last["message"].get("stop_reason") == "end_turn"
        return {"helpers": helpers, "working": True} | always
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
