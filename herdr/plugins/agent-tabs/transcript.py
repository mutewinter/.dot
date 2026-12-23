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
# Enough for the last messages even when one holds a long tool result.
TAIL_BYTES = 400_000


def entries(path):
    """The messages at the end of a transcript, oldest first."""
    try:
        with open(path, "rb") as stored:
            stored.seek(max(0, os.path.getsize(path) - TAIL_BYTES))
            lines = stored.read().split(b"\n")
    except OSError:
        return []
    found = []
    for line in lines:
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


def step(call):
    """A tool call in a few words, Claude's own when it gave some. A shell command
    without any gives none, since the command itself reads as noise."""
    given = call.get("input") or {}
    name = call["name"].split("__")[-1].replace("_", " ")
    for key in ("description", "summary"):
        if isinstance(given.get(key), str) and given[key]:
            return given[key]
    if given.get("skill"):
        return f"{given['skill']} skill"
    if given.get("file_path"):
        return f"{name} {os.path.basename(given['file_path'])}"
    return "" if given.get("command") else name


def last_step(messages):
    """The latest step of the turn that has words, or "" when none does."""
    for entry in reversed(messages):
        for call in reversed(parts(entry, "tool_use")):
            if step(call):
                return step(call)
        # A message someone typed starts a turn, and what came before it is over.
        if entry["type"] == "user" and not parts(entry, "tool_result"):
            break
    return ""


def helper_step(path):
    """The last step of whichever helper agent wrote most recently, or its task."""
    newest, when = None, 0
    for helper in glob.iglob(f"{glob.escape(path[:-len('.jsonl')])}/subagents/**/*.jsonl", recursive=True):
        try:
            changed = os.path.getmtime(helper)
        except OSError:
            continue
        if changed > when:
            newest, when = helper, changed
    if not newest:
        return ""
    said = last_step(entries(newest))
    if said:
        return said
    try:
        with open(f"{newest[:-len('.jsonl')]}.meta.json") as stored:
            return json.load(stored).get("description") or ""
    except (OSError, ValueError):
        return ""


def ending(reply):
    """The verdict its closing block ends on, or its first line without one."""
    verdicts = re.findall(r"^(?:✅|🏁|🚧)\s*\*\*(.+?)\*\*", reply, re.M)
    if verdicts:
        return verdicts[-1].rstrip(":")
    first = next((line for line in reply.splitlines() if line.strip()), "")
    first = re.sub(r"^⏳\s*\*\*Running:\*\*\s*", "", first)
    return re.sub(r"\[([^\]]*)\]\([^)]*\)|[*`#>]+", r"\1", first).strip()


def unlanded(messages):
    """Code the last closing block's table has short of main: "⇡9" for nine commits, or
    "⇡" when a row gives no count."""
    for entry in reversed(messages):
        text = "".join(part["text"] for part in parts(entry, "text"))
        if entry["type"] != "assistant" or "| Code | State |" not in text:
            continue
        states = re.findall(r"^\|[^|]*\|\s*\*\*(?:committed|uncommitted|blocked)\*\*(.*)\|\s*$", text, re.M)
        commits = sum(int(count) for state in states for count in re.findall(r"(\d+) (?:\w+ )?commits?\b", state)[:1])
        return f"⇡{commits}" if commits else "⇡" if states else ""
    return ""


def sent(path, counted):
    """How many messages the person has sent in a chat, their size of it: files grow
    with screenshots and logs. `counted` keeps {path: [bytes read, messages]} so that
    a run reads only what is new."""
    done, count = counted.get(path, (0, 0))
    if done > os.path.getsize(path):
        done, count = 0, 0
    with open(path, "rb") as stored:
        stored.seek(done)
        for line in stored:
            if not line.endswith(b"\n"):
                break
            done += len(line)
            # One sent while Claude works is stored as an attachment.
            if b'"kind":"human"' not in line:
                continue
            try:
                count += json.loads(line).get("type") in ("user", "attachment")
            except ValueError:
                continue
    counted[path] = [done, count]
    return count


def read(session, working, counted, clicks):
    """{"working", "helpers": waiting on helper agents, "doing": the current step,
    "finished": the last reply said nothing is left, "ending": how that reply sums
    itself up, "stopped": when it came, "sent": messages the person has sent,
    "unlanded": code not on main, "unopened": what it made that has not been opened, going
    by when each place last was}."""
    paths = glob.glob(f"{PROJECTS}/*/{glob.escape(session)}.jsonl")
    if not paths:
        return {}
    path = max(paths, key=os.path.getmtime)
    messages = [entry for entry in entries(path) if not entry.get("isSidechain")]
    if not messages:
        return {}
    size, unopened = sent(path, counted), artifacts.unopened(messages, clicks)
    if working:
        last = messages[-1]
        helpers = last["type"] == "assistant" and last["message"].get("stop_reason") == "end_turn"
        doing = helper_step(path) if helpers else last_step(messages)
        return {"helpers": helpers, "working": True, "doing": doing, "sent": size, "unopened": unopened}
    for entry in reversed(messages):
        text = "".join(part["text"] for part in parts(entry, "text"))
        if entry["type"] == "assistant" and text:
            when = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00")).timestamp()
            return {
                "finished": bool(re.search(r"^🏁", text, re.M)),
                "ending": ending(text),
                "stopped": when,
                "sent": size,
                "unlanded": unlanded(messages),
                "unopened": unopened,
            }
    return {"sent": size, "unopened": unopened}
