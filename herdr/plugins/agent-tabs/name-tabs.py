#!/usr/bin/env python3
"""Names every tab as short as is worth it, and colors every sidebar row by the
agent's state.

  waiting on a decision   ⭐wi
  any other agent         🟡us, or usag when idle
  a shell                 its folder

A decision is one the `decisions` script flagged ($flags on the pane, a symbol for
what it takes and the count). The dots are emoji because Herdr takes no color for a
tab, and stand for the states below, with 🏁 for a chat whose last reply said nothing is
left. The sidebar does take colors, but only one per value, so each state has a value of
its own and the title sits in one of them. ../../config.toml gives each its color.

  $working     🟡  taking a step
  $helpers     🔵  waiting on helper agents, and carries on by itself
  $background  🔵  stopped, with commands it started still running
  $waiting     🟣  needs the user: asks something, until they reply, or stopped with a
                   reply they haven't read
  $blocked     🔴  can't go on without an answer
  $done        🟢  finished, with nothing left, and not read yet
  $idle            read and asking nothing, or not started

Read means open for READING seconds and then left. Herdr counts a chat as seen the moment
it is opened, and flicking through the chats to find one opens them all.

A title is led by marks for what else there is to know, in front because a title often
overflows the sidebar.

  ✋⏸️⭐    what its decisions take, counted above one, or 🏁 when nothing is left
  📐2📄   what it made that hasn't been opened: 📐 wireframes, 📄 pages, 📝 write-ups,
          🖼️ images, 🎬 video, counted above one

$detail is the line under it, in words: a working chat's current step (its helper
agents' while it waits on them), the decision a flagged one waits on, or how a stopped
one ended. Ahead of that, as in "1h ⇡3 · Visitors by post", come how long ago it stopped,
its running helper agents (↳2) or the commands it left running in the background (❯2), and
what it holds or waits on: a shared test machine, then a landing or CI and how far that is
or a long job, or else its commits that aren't on main (⇡3). The two counts change while a
chat works, so in front of the title they would move it. The line has no emoji, which are
for the marks above it. It is never empty, since Herdr drops an empty line and every row
below would move.

$heading is the space's name, on the first of its agents only, so that it heads them all.
Herdr has no headings of its own: this one is a line of that agent's row. It indents a
row's first line by one column and the rest by three, so a title with no heading above it
is led by blanks to line up with one that has.

A Claude pane also gets its account's mark in $account, for each account given a
"mark" in the private folder's claude/statusline-accounts.json. It is a value of its
own because Herdr keeps a short one whole when it cuts a long title.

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
import socket
import subprocess
import sys
import time
import unicodedata

sys.dont_write_bytecode = True
import artifacts
import jobs
import timing
import transcript

STATE = os.path.expanduser("~/.local/state/agent-tabs")
HERDR = os.environ.get("HERDR_BIN_PATH", "herdr")
SOCKET = os.environ.get("HERDR_SOCKET_PATH", os.path.expanduser("~/.config/herdr/herdr.sock"))
DOTS = {"working": "🟡", "helpers": "🔵", "background": "🔵", "waiting": "🟣", "blocked": "🔴", "done": "🟢"}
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
WORDLESS = {"working": "Thinking", "blocked": "Needs an answer", "done": "Done"}
STATES = ("waiting", "working", "helpers", "background", "blocked", "done", "idle")


def herdr(*args):
    return subprocess.run([HERDR, *args], capture_output=True, text=True, timeout=10)


def ask(method, **params):
    """A request on Herdr's socket, without starting its command for each chat."""
    with socket.socket(socket.AF_UNIX) as link:
        link.settimeout(10)
        link.connect(SOCKET)
        link.sendall((json.dumps({"id": "agent-tabs", "method": method, "params": params}) + "\n").encode())
        reply = b""
        while not reply.endswith(b"\n"):
            part = link.recv(1 << 16)
            if not part:
                break
            reply += part
    # A pane can close between the snapshot and a request about it.
    return json.loads(reply).get("result") or {}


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


def state(holder):
    status = holder["agent_status"]
    return status if status in STATES else "idle"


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
    """Whether a chat needs the user, which Herdr knows only by whether it was opened."""
    status = state(pane)
    if status == "working":
        return "helpers" if chat.get("helpers") else "working"
    if status == "blocked":
        return "blocked"
    if flags(pane):
        return "waiting"
    if chat.get("unread", status == "done"):
        return "done" if chat.get("finished") else "waiting"
    return "background" if chat.get("behind") else "idle"


def stopped(when):
    """How long ago, once that is an hour."""
    hours = int((time.time() - when) / 3600) if when else 0
    if hours < 1:
        return ""
    return f"{hours}h" if hours < 48 else f"{hours // 24}d"


def read_chat(pane, clicks):
    session = pane.get("agent_session") or {}
    if session.get("agent") != "claude" or session.get("kind") != "id":
        return {}
    return transcript.read(session["value"], pane["agent_status"] == "working", clicks)


def behind(pane, chat):
    """The count of helper agents or commands running behind a chat, by Claude Code's
    own status lines: its files don't record one that was cut off."""
    screen = (ask("pane.read", pane_id=pane["pane_id"], source="detection").get("read") or {}).get("text", "")
    if pane["agent_status"] == "working":
        # One from an earlier wait can still be in view once the chat works again.
        waits = chat.get("helpers") and re.findall(r"^\W{1,3}Waiting for (\d+) background agents? to finish", screen, re.M)
        symbol, count = "↳", int(waits[-1]) if waits else len(re.findall(r"^\s*◯ ", screen, re.M))
    else:
        left = re.findall(r"^\s*⏵⏵ .*?· (\d+) (?:shell|background task)s?\b", screen, re.M)
        symbol, count = "❯", int(left[-1]) if left else 0
    return f"{symbol}{count}" if count else ""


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
    opened = re.sub(r"^(?:The|An?) (\w)", lambda found: found[1].upper(), first)
    return re.sub(r"\b(?:the|an?) ", "", opened)


def detail(pane, chat):
    held = pane.get("tokens") or {}
    if flags(pane):
        ago, words = stopped(float(held.get("flagged_at") or 0)), held.get("asks", "")
    elif chat.get("working"):
        ago, words = "", chat["doing"] or "Thinking"
    else:
        ago, words = stopped(chat.get("stopped")), chat.get("ending", "")
    agent = pane["agent"] if pane["agent"] != "claude" else ""
    # Commits on their way to main are what the landing says already.
    waits = chat.get("jobs") or chat.get("unlanded")
    facts = " ".join(filter(None, (agent, ago, chat.get("behind"), chat.get("machine"), waits)))
    line = cut(" · ".join(filter(None, (facts, brief(plain(words))))), 78)
    return line or WORDLESS.get(pane["agent_status"], "Idle" if chat else "New chat")


def tab_name(pane, chat):
    mark = ""
    if pane.get("agent"):
        if flags(pane):
            mark = flags(pane).rstrip("0123456789")
        elif chat.get("finished"):
            mark = "🏁"
        else:
            mark = DOTS.get(chat_state(pane, chat), "")
    return mark + cut(title(pane), TAB_COLUMNS - (2 if mark else 0))


def claudes():
    """Each pane's Claude: {pane: (process, the mark of the account it runs on)}."""
    try:
        with open(ACCOUNTS) as stored:
            accounts = json.load(stored)
    except (OSError, ValueError):
        accounts = {}
    ps = ["ps", "-axo", "pid=,stat=,comm="]
    pids = [
        fields[0]
        for fields in (line.split(None, 2) for line in subprocess.run(ps, capture_output=True, text=True).stdout.splitlines())
        if len(fields) == 3 and "+" in fields[1] and os.path.basename(fields[2]) == "claude"
    ]
    if not pids:
        return {}
    ps = ["ps", "eww", "-o", "pid=,command=", "-p", ",".join(pids)]
    found = {}
    for line in subprocess.run(ps, capture_output=True, text=True, errors="replace").stdout.splitlines():
        # The environment follows the arguments, so the last match is the real one.
        pane = re.findall(r" HERDR_PANE_ID=(\S+)", line)
        folder = re.findall(r" CLAUDE_CONFIG_DIR=(\S+)", line)
        if pane:
            key = os.path.basename(folder[-1].rstrip("/")) if folder else ".claude"
            found[pane[-1]] = line.split(None, 1)[0], accounts.get(key.lstrip("."), {}).get("mark", "")
    return found


def set_values(pane, **values):
    """Sets each value on a pane, or clears it when empty."""
    held, change = pane.get("tokens") or {}, []
    for name, value in values.items():
        if held.get(name, "") != value:
            change += ["--token", f"{name}={value}"] if value else ["--clear-token", name]
    if change:
        herdr("pane", "report-metadata", pane["pane_id"], "--source", "agent-tabs", *change)


def set_title(kind, key, holder, state, name):
    """Puts the name in the value for its state and empties the other states'."""
    held = holder.get("tokens") or {}
    name = cut(name, 78)
    stale = [other for other in STATES if other != state and other in held]
    if held.get(state) == name and not stale:
        return
    clear = [arg for other in stale for arg in ("--clear-token", other)]
    herdr(kind, "report-metadata", key, "--source", "agent-tabs", "--token", f"{state}={name}", *clear)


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
        running, children = claudes(), jobs.processes()
        held = jobs.machines(children)
    clicks = artifacts.opened()
    read, left = looks(snapshot)
    panes = [pane for pane in snapshot["panes"] if not only or pane["pane_id"] in (only, left)]
    with run.part("read"):
        chats = {pane["pane_id"]: read_chat(pane, clicks) for pane in panes if pane.get("agent")}
    for pane in panes:
        chat = chats.get(pane["pane_id"])
        if chat:
            with run.part("read"):
                chat["behind"] = behind(pane, chat)
            chat["unread"] = unread(chat, read.get(pane["pane_id"]))
        if chat and pane["pane_id"] in running:
            with run.part("jobs"):
                chat["jobs"] = jobs.running(running[pane["pane_id"]][0], children)
            chat["machine"] = held.get(pane["agent_session"]["value"], "")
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
            give("tab", tab["tab_id"], tab["label"], tab_name(pane, chat))
        if pane.get("agent"):
            first = firsts[pane["workspace_id"]] == pane["pane_id"]
            set_values(
                pane,
                heading=spaces[pane["workspace_id"]] if first else "",
                account=running.get(pane["pane_id"], ("", ""))[1],
                detail=detail(pane, chat),
            )
            # The title as the chat has it: an emoji someone put there is theirs.
            name = pane.get("terminal_title_stripped") or pane["agent"]
            shown = chat_state(pane, chat)
            set_title("pane", pane["pane_id"], pane, shown, ("" if first else TITLE_INDENT) + lead(pane, chat) + name)
    for space in snapshot["workspaces"]:
        working = [
            pane for pane in snapshot["panes"]
            if pane["workspace_id"] == space["workspace_id"] and pane["agent_status"] == "working"
        ]
        # A chat not read this time still has the color it was given.
        waits = working and all(
            chats[pane["pane_id"]].get("helpers") if pane["pane_id"] in chats else "helpers" in (pane.get("tokens") or {})
            for pane in working
        )
        shown = "helpers" if waits and space["agent_status"] == "working" else state(space)
        set_title("workspace", space["workspace_id"], space, shown, space["label"])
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
