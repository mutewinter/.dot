#!/usr/bin/env python3
"""Names every tab as short as is worth it, and colors every sidebar row by the
agent's state.

  go look at the chat     🩷us
  it is running           🟢us
  neither                 usag
  an empty terminal       ⬜do, for its folder
  any other terminal      its folder

Herdr takes no color for a tab, so emoji stand in for the sidebar's colors, and a tab and
its row always get theirs from the same reading. The sidebar takes only one color per
value, so each state has a value of its own and the title sits in one of them.
../../config.toml gives each its color.

  $waiting  🩷  go look: can't go on without an answer, asks something, until the user
                replies, or stopped with a reply they haven't read
  $working  🟢  running: the chat or its helper agents
  $idle         read and asking nothing, or not started

Commands a stopped chat left running don't color its title. When its
reply says nothing needs the user, it is $idle without being read.
A space's name has the color of the first of these any of its chats is in.

A decision is one the `decisions` script flagged ($flags on the pane, a symbol for what it
takes and the count).

Read means open for READING seconds and then left. Herdr counts a chat as seen the moment
it is opened, and flicking through the chats to find one opens them all.

A title is led by marks for what else there is to know, in front because a title often
overflows the sidebar.

  ✋⏸️⭐    what its decisions take, counted above one, or 🏁 when nothing is left
  📐2📄   what it made that hasn't been opened: 📐 wireframes, 📄 pages, 📝 write-ups,
          🖼️ images, 🎬 video, counted above one

The line under it is made of these, each in a color of its own. Herdr puts " · " between
them, so each costs three columns more than it says.

  $why       "asks 2" or "new", for what makes a chat one to look at
  $helpers   the running helper agents (↳2) of a chat that works
  $commands  the commands a stopped one left running (❯2). Both counts change while a chat
             works, so in front of the title they would move it.
  $detail    in words, the decision a flagged chat waits on, how one with a new reply
             ended, or for any other what is left to do. Ahead of that, as in "⇡3 Visitors
             by post", come its commits that aren't on main. Never empty, since Herdr drops
             an empty line and every row below would move.
  $spent     how long ago the user wrote to a chat that works, from half an hour on


$account ends that line with the Claude account a chat runs on, "short" in the private
folder's claude/statusline-accounts.json. It is a value of its own because Herdr
keeps a short one whole when it cuts a long line.

$heading is the space's name, on the first of its agents only, so that it heads them all.
Herdr has no headings of its own: this one is a line of that agent's row. It indents a
row's first line by one column and the rest by three, so a title with no heading above it
is led by blanks to line up with one that has.

Panes get their full title, which Herdr's goto list shows.

Herdr runs this when an agent appears, changes state or is opened, for that pane alone,
so that one chat's news doesn't redraw every row that has changed since. `decisions
--refresh` runs it for all of them every time it sets the flags, which also catches a
new title or folder. A name given by hand stays until it is cleared.
"""

import fcntl
import json
import os
import re
import subprocess
import sys
import time
import unicodedata

sys.dont_write_bytecode = True
import artifacts
import timing
import transcript
from terminals import ask, empty

STATE = os.path.expanduser("~/.local/state/agent-tabs")
HERDR = os.environ.get("HERDR_BIN_PATH", "herdr")
DOTS = {"waiting": "🩷", "working": "🟢"}
EMPTY = "⬜"
# Seconds a reply has to be open to count as read.
READING = 5
# Herdr draws no tab narrower than a name this wide.
TAB_COLUMNS = 4
ACCOUNTS = os.path.join(
    os.environ.get("DOT_PRIVATE")
    or os.path.expanduser("~/Library/Mobile Documents/com~apple~CloudDocs/Dotfiles"),
    "claude/statusline-accounts.json",
)
# Herdr trims spaces from a value but not this blank, U+2800.
TITLE_INDENT = "\u2800" * 2
WORDLESS = {"working": "Working", "blocked": "Needs an answer", "done": "Done"}
STATES = ("waiting", "working", "idle")


def herdr(*args):
    return subprocess.run([HERDR, *args], capture_output=True, text=True, timeout=10)


def cut(text, columns):
    out, used = "", 0
    for char in text:
        used += 2 if unicodedata.east_asian_width(char) in "WF" else 1
        if used > columns:
            break
        out += char
    return out.strip()


def title(pane):
    """What the pane holds, without the emoji and symbols its title may lead with."""
    if not pane.get("agent"):
        return os.path.basename(pane.get("foreground_cwd") or pane["cwd"]) or "/"
    return plain(pane.get("terminal_title_stripped") or "") or pane["agent"]


def flags(pane):
    if pane["agent_status"] == "working":
        return ""
    return (pane.get("tokens") or {}).get("flags", "")


def looks(snapshot):
    """When each chat was last open long enough to read, and the chat just left."""
    known, now = load("looks.json"), time.time()
    here, was = snapshot.get("focused_pane_id"), known.get("on")
    read = known.get("read", {})
    if here == was:
        return read, None
    if was and now - known["since"] >= READING:
        read[was] = [known["since"], now]
    panes = {pane["pane_id"] for pane in snapshot["panes"]}
    read = {pane: when for pane, when in read.items() if pane in panes}
    save("looks.json", {"on": here, "since": now, "read": read})
    return read, was


def unread(chat, read):
    """Whether the last reply came after the chat was last read."""
    opened, left = read or (0, 0)
    return bool(chat.get("stopped")) and left - max(opened, chat["stopped"]) < READING


def chat_state(pane, chat):
    """Whether to go look at a chat, which Herdr knows only by whether it was opened."""
    status = pane["agent_status"]
    if status == "working":
        return "working"
    if status == "blocked" or flags(pane):
        return "waiting"
    if chat.get("behind") and chat.get("needless"):
        return "idle"
    return "waiting" if chat.get("unread", status == "done") else "idle"


def why(pane, chat, state):
    """What makes a chat one to look at."""
    if state != "waiting":
        return ""
    if flags(pane):
        return f"asks {flags(pane).strip('✋⏸️🚩⭐')}".strip()
    return "asks" if pane["agent_status"] == "blocked" else "new"


def spent(chat):
    """How long a chat has worked since the user wrote, in steps that rarely redraw it."""
    asked = chat.get("working") and chat["lasting"]["asked"]
    minutes = int((time.time() - asked) / 60) if asked else 0
    if minutes < 30:
        return ""
    return "30m" if minutes < 60 else f"{minutes // 60}h" if minutes < 48 * 60 else f"{minutes // 1440}d"


def read_chat(pane, clicks, known):
    session = pane.get("agent_session") or {}
    if session.get("agent") != "claude" or session.get("kind") != "id":
        return {}
    return transcript.read(session["value"], pane["agent_status"] == "working", clicks, known.get(session["value"], {}))


def running_behind(pane, chat):
    """The count of helper agents or commands running behind a chat, under the name of
    the value it goes in, by Claude Code's own status lines: its files don't record one that was cut off."""
    screen = (ask("pane.read", pane_id=pane["pane_id"], source="detection").get("read") or {}).get("text", "")
    if pane["agent_status"] == "working":
        # One from an earlier wait can still be in view once the chat works again.
        waits = chat.get("helpers") and re.findall(r"^\W{1,3}Waiting for (\d+) background agents? to finish", screen, re.M)
        name, symbol, count = "helpers", "↳", int(waits[-1]) if waits else len(re.findall(r"^\s*◯ ", screen, re.M))
    else:
        left = re.findall(r"^\s*⏵⏵ .*?· (\d+) (?:shell|background task)s?\b", screen, re.M)
        name, symbol, count = "commands", "❯", int(left[-1]) if left else 0
    return {name: f"{symbol}{count}"} if count else {}


def lead(pane, chat):
    """The marks in front of a title."""
    if not chat:
        return ""
    marks = flags(pane) or ("🏁" if chat.get("finished") else "")
    marks += chat.get("unopened", "")
    # A count would read as part of the mark after it.
    marks = re.sub(r"(\d)(?=\D)", r"\1 ", marks)
    return f"{marks} " if marks else ""


def plain(text):
    """Text on one line, without emoji."""
    return " ".join("".join(c for c in text if unicodedata.category(c) not in ("So", "Sk", "Cf", "Mn")).split())


def brief(text):
    """The first sentence, without articles."""
    first = re.split(r"(?<=\w\w[.!?])(?<!\bvs[.]) (?=[A-Z])", text)[0].rstrip(".")
    opened = re.sub(r"^(?:[Tt]he|[Aa]n?) (\w)", lambda found: found[1], first)
    # "iOS" keeps its first letter.
    opened = re.sub(r"^[a-z](?![A-Z])", lambda found: found[0].upper(), opened)
    return re.sub(r"\b(?:the|an?) ", "", opened)


def detail(pane, chat, state):
    left = (chat.get("lasting") or {}).get("left")
    if flags(pane):
        words = (pane.get("tokens") or {}).get("asks", "")
    elif state == "waiting":
        words = chat.get("ending", "")
    else:
        words = left or ("Working" if chat.get("working") else chat.get("ending", ""))
    agent = pane["agent"] if pane["agent"] != "claude" else ""
    line = " ".join(filter(None, (agent, chat.get("unlanded"), brief(plain(words)))))
    return cut(line, 78) or WORDLESS.get(pane["agent_status"], "Idle" if chat else "New chat")


def tab_name(pane, state):
    if pane.get("agent"):
        mark = DOTS.get(state, "")
    else:
        mark = EMPTY if empty(pane) else ""
    return mark + cut(title(pane), TAB_COLUMNS - (2 if mark else 0))


def accounts():
    """The account each pane's Claude runs on, in short: {pane: "oh"}."""
    try:
        with open(ACCOUNTS) as stored:
            known = json.load(stored)
    except (OSError, ValueError):
        return {}
    ps = ["ps", "-axo", "pid=,stat=,comm="]
    pids = [
        fields[0]
        for fields in (line.split(None, 2) for line in subprocess.run(ps, capture_output=True, text=True).stdout.splitlines())
        if len(fields) == 3 and "+" in fields[1] and os.path.basename(fields[2]) == "claude"
    ]
    if not pids:
        return {}
    ps = ["ps", "eww", "-o", "command=", "-p", ",".join(pids)]
    found = {}
    for line in subprocess.run(ps, capture_output=True, text=True, errors="replace").stdout.splitlines():
        # The environment follows the arguments, so the last match is the real one.
        pane = re.findall(r" HERDR_PANE_ID=(\S+)", line)
        folder = re.findall(r" CLAUDE_CONFIG_DIR=(\S+)", line)
        if pane:
            key = os.path.basename(folder[-1].rstrip("/")) if folder else ".claude"
            found[pane[-1]] = known.get(key.lstrip("."), {}).get("short", "")
    return found


def set_values(kind, key, holder, state, name, **values):
    """Puts the name in the value for its state, emptying the other states', and sets the
    values given, or clears an empty one. All in one request, since Herdr redraws after
    each."""
    held = holder.get("tokens") or {}
    values |= {other: cut(name, 78) if other == state else "" for other in STATES}
    change = {token: value or None for token, value in values.items() if held.get(token, "") != value}
    if change:
        ask(f"{kind}.report_metadata", **{f"{kind}_id": key}, source="agent-tabs", tokens=change)


def load(name):
    try:
        with open(f"{STATE}/{name}") as stored:
            return json.load(stored)
    except (FileNotFoundError, ValueError):
        return {}


def save(name, value):
    with open(f"{STATE}/{name}.new", "w") as stored:
        json.dump(value, stored)
    os.replace(stored.name, f"{STATE}/{name}")


def event_pane():
    """The pane whose event Herdr ran this for, or None."""
    try:
        event = json.loads(os.environ.get("HERDR_PLUGIN_EVENT_JSON", ""))
    except ValueError:
        return None
    return (event.get("data") or {}).get("pane_id")


def rename(run, only=None):
    """Names and colors every pane, or the one given, and the spaces."""
    before = load("names.json")
    with run.part("snapshot"):
        snapshot = ask("session.snapshot")["snapshot"]
    focused = {layout["tab_id"]: layout["focused_pane_id"] for layout in snapshot["layouts"]}
    with run.part("processes"):
        marks = accounts()
    clicks = artifacts.opened()
    read, left = looks(snapshot)
    panes = [pane for pane in snapshot["panes"] if not only or pane["pane_id"] in (only, left)]
    with run.part("read"):
        known = load("chats.json")
        chats = {pane["pane_id"]: read_chat(pane, clicks, known) for pane in panes if pane.get("agent")}
        sessions = {pane["pane_id"]: (pane.get("agent_session") or {}).get("value") for pane in snapshot["panes"]}
        lasting = {sessions[pane]: chat["lasting"] for pane, chat in chats.items() if "lasting" in chat}
        save("chats.json", {key: value for key, value in (known | lasting).items() if key in sessions.values()})
    for pane in panes:
        chat = chats.get(pane["pane_id"])
        if chat:
            with run.part("read"):
                chat["behind"] = running_behind(pane, chat)
            chat["unread"] = unread(chat, read.get(pane["pane_id"]))
    # A chat not read this time still has the color it was given.
    states = {
        pane["pane_id"]: chat_state(pane, chats[pane["pane_id"]]) if pane["pane_id"] in chats
        else next((state for state in STATES if state in (pane.get("tokens") or {})), "idle")
        for pane in snapshot["panes"] if pane.get("agent")
    }
    spaces = {space["workspace_id"]: space["label"] for space in snapshot["workspaces"]}
    firsts = {}
    for pane in snapshot["panes"]:
        if pane.get("agent"):
            firsts.setdefault(pane["workspace_id"], pane["pane_id"])
    after = dict(before) if only else {}

    def give(kind, key, shown, name):
        by_hand = key in before and shown != before[key] and shown and not shown.isdigit()
        if by_hand:
            after[key] = before[key]
            return
        after[key] = name
        if shown != name:
            herdr(kind, "rename", key, name)

    for pane in panes:
        chat = chats.get(pane["pane_id"], {})
        give("pane", pane["pane_id"], pane.get("label") or "", title(pane))
        if focused.get(pane["tab_id"]) == pane["pane_id"]:
            tab = next(t for t in snapshot["tabs"] if t["tab_id"] == pane["tab_id"])
            give("tab", tab["tab_id"], tab["label"], tab_name(pane, states.get(pane["pane_id"])))
        if pane.get("agent"):
            first = firsts[pane["workspace_id"]] == pane["pane_id"]
            behind = chat.get("behind") or {}
            # The title as the chat has it: an emoji someone put there is theirs.
            name = pane.get("terminal_title_stripped") or pane["agent"]
            set_values(
                "pane", pane["pane_id"], pane, states[pane["pane_id"]],
                ("" if first else TITLE_INDENT) + lead(pane, chat) + name,
                heading=spaces[pane["workspace_id"]] if first else "",
                why=why(pane, chat, states[pane["pane_id"]]),
                detail=detail(pane, chat, states[pane["pane_id"]]),
                spent=spent(chat),
                helpers=behind.get("helpers", ""),
                commands=behind.get("commands", ""),
                account=marks.get(pane["pane_id"], ""),
            )
    for space in snapshot["workspaces"]:
        held = {states[pane["pane_id"]] for pane in snapshot["panes"] if pane["workspace_id"] == space["workspace_id"] and pane.get("agent")}
        shown = next((state for state in STATES if state in held), "idle")
        set_values("workspace", space["workspace_id"], space, shown, space["label"])
    save("names.json", after)


def main():
    os.makedirs(STATE, exist_ok=True)
    with open(f"{STATE}/lock", "w") as lock:
        # Events come in bursts; each run waits its turn and reads a fresh snapshot.
        only = event_pane()
        with timing.Run("one-chat" if only else "all-chats") as run:
            with run.part("wait"):
                fcntl.flock(lock, fcntl.LOCK_EX)
            rename(run, only)


main()
