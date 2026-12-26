#!/usr/bin/env python3
"""Names every tab as short as is worth it, and says in every sidebar row what the agent
is up to.

A tab is named for its chat's title, or for its folder when it holds a terminal, with a $
in front when that is empty. It says nothing of a chat's state: Herdr takes no color for a
tab, and a mark would cost a name this short half its letters.

The sidebar takes only one color per value, so whatever has a color of its own has a value
of its own. ../../config.toml gives each its color.

A row's title says whether there is something to read:

  $unread  the chat stopped with a reply the user hasn't read
  $read    any other

The first word under it says what the chat is up to, and is missing when that is nothing:

  $asking   "asks 2": can't go on without an answer, or asks something, until the user
            replies
  $stuck    "stuck 5m": the model has the turn, in the chat or a helper agent, and has
            been silent longer than it ever is
  $working  "working": the model has the turn, or had it less than a minute ago
  $running  "running 5m": still in the middle of its work, with only commands running
  $left     "left on 5m": stopped, with commands it started still running

"↳2" after any of these but the first and last is how many helper agents haven't ended their turn.
A space's name goes in the first of these any of its chats is in, or in $read.

A decision is one the `decisions` script flagged ($flags on the pane, a symbol for what it
takes and the count).

Read means open for READING seconds and then left. Herdr counts a chat as seen the moment
it is opened, and flicking through the chats to find one opens them all. A stopped chat
that left commands running and says nothing needs the user counts as read.

A title is led by marks for what else there is to know, in front because a title often
overflows the sidebar.

  ✋⏸️⭐    what its decisions take, counted above one, or 🏁 when nothing is left
  📐2📄   what it made that hasn't been opened: 📐 wireframes, 📄 pages, 📝 write-ups,
          🖼️ images, 🎬 video, counted above one

After the first word come these. Herdr puts " · " between them, so each costs three
columns more than it says.

  $detail    in words, the decision a flagged chat waits on, how one with a new reply
             ended, or for any other what is left to do. Ahead of that, as in "⇡3 Visitors
             by post", come its commits that aren't on main. Without a first word it is
             never empty, since Herdr drops an empty line and every row below would move.
  $spent     how long ago the user wrote to a chat that works, from half an hour on

$heading is the space's name, on the first of its agents only, so that it heads them all.
Herdr has no headings of its own: this one is a line of that agent's row. It indents a
row's first line by one column and the rest by three, so a title with no heading above it
is led by blanks to line up with one that has. The line under a title is led by blanks
too, to start further in than any title: that is what tells one chat from the next.

Heeler, the iPhone app, shows two lines a chat and draws no colors, so it gets values of
its own. They leave out what it draws itself: a ring that turns while Herdr has the chat
as working and is green once it stops until it is opened, and the space's name.

  $phone       the title and its marks, led by 🩷 when it asks something
  $phone_line  what the line under the title says, without "asks", which 🩷 and the marks
               cover, or "working". The time comes before the words, which a phone cuts
               off.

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
ASKING = "🩷"
EMPTY = "$"
# Seconds a reply has to be open to count as read.
READING = 5
# How long only commands have to have been running before a row says so: most take less.
RUNNING = 60
# How long the model takes to answer at most. Of 84,000 answers, none took over 288.
STUCK = 300
# The minutes a time is given in, few so that it rarely redraws a row.
STEPS = (1, 2, 5, 10, 15, 20, 30, 45)
# Herdr draws no tab narrower than a name this wide.
TAB_COLUMNS = 4
# Herdr trims spaces from a value but not this blank, U+2800.
TITLE_INDENT = "\u2800" * 2
LINE_INDENT = "\u2800" * 2
WORDLESS = {"blocked": "Needs an answer", "done": "Done"}
# In the order a space takes them from its chats.
STATES = ("asking", "stuck", "working", "running", "left")
TITLES = ("unread", "read")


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


def to_read(pane, chat):
    """Whether a chat stopped with something the user hasn't read."""
    if pane["agent_status"] == "working" or (chat.get("commands") and chat.get("needless")):
        return False
    return chat.get("unread", pane["agent_status"] == "done")


def chat_state(pane, chat):
    """What a chat is up to, one of STATES or "", and since when if that is told."""
    if pane["agent_status"] == "blocked" or flags(pane):
        return "asking", None
    if pane["agent_status"] != "working":
        return ("left", chat.get("stopped")) if chat.get("commands") else ("", None)
    if "turn" not in chat:
        return "working", None
    turns = [chat["turn"], *chat["helpers"]]
    now, latest = time.time(), max(since for _, since, *_ in turns)
    thinking = [since for has, since, *_ in turns if has == "model"]
    if thinking and now - min(thinking) > STUCK:
        return "stuck", min(thinking)
    if thinking or now - latest < RUNNING:
        return "working", None
    return "running", latest


def lasted(since):
    minutes = int((time.time() - since) / 60)
    if minutes < 60:
        return f"{max([1, *(step for step in STEPS if step <= minutes)])}m"
    return f"{minutes // 60}h" if minutes < 48 * 60 else f"{minutes // 1440}d"


def first_word(pane, chat, state, since):
    """What a row says of its chat's state."""
    if not state:
        return ""
    if state == "asking":
        return f"asks {flags(pane).strip('✋⏸️🚩⭐')}".strip()
    helpers = sum(1 for has, *_ in chat.get("helpers", ()) if has)
    said = "left on" if state == "left" else state
    return " ".join(filter(None, (said, since and lasted(since), helpers and f"↳{helpers}")))


def spent(chat):
    """How long a chat has worked since the user wrote."""
    asked = chat.get("working") and chat["lasting"]["asked"]
    return lasted(asked) if asked and time.time() - asked >= 30 * 60 else ""


def read_chat(pane, clicks, known):
    session = pane.get("agent_session") or {}
    if session.get("agent") != "claude" or session.get("kind") != "id":
        return {}
    return transcript.read(session["value"], pane["agent_status"] == "working", clicks, known.get(session["value"], {}))


def check_screen(pane, chat):
    """Corrects a chat by Claude Code's own status lines: its files don't record a helper
    agent or a command that was cut off, or that it is summing up a long chat, and get a
    new message only after Herdr has the chat as working."""
    screen = (ask("pane.read", pane_id=pane["pane_id"], source="detection").get("read") or {}).get("text", "")
    if pane["agent_status"] != "working":
        left = re.findall(r"^\s*⏵⏵ .*?· (\d+) (?:shell|background task)s?\b", screen, re.M)
        chat["commands"] = int(left[-1]) if left else 0
        return
    if "turn" not in chat:
        return
    began = chat["turn"][0] is None and (not chat["helpers"] or re.search(r"^\W{1,3}\w[^\n(]*… \(\d", screen, re.M))
    if began or re.search(r"^\W{1,3}Compacting conversation", screen, re.M):
        chat["turn"] = ("model", time.time())
    # A workflow is one line there, with a bar, whatever number of agents it runs.
    listed = re.findall(r"^\s*◯ .*", screen, re.M)
    bars = sum("▰" in line or "▱" in line for line in listed)
    chat["helpers"].sort(key=lambda helper: -helper[1])
    kept = []
    for workflow, count in ((False, len(listed) - bars), (True, bars)):
        helpers = [helper for helper in chat["helpers"] if helper[2] == workflow]
        if not count:
            helpers = [helper for helper in helpers if time.time() - helper[1] < STUCK]
        kept += helpers if workflow else helpers[:count or None]
    chat["helpers"] = kept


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


def detail(pane, chat, state, new):
    left = (chat.get("lasting") or {}).get("left")
    if flags(pane):
        words = (pane.get("tokens") or {}).get("asks", "")
    elif new or state == "asking":
        words = chat.get("ending", "")
    else:
        words = left or chat.get("ending", "")
    agent = pane["agent"] if pane["agent"] != "claude" else ""
    line = " ".join(filter(None, (agent, chat.get("unlanded"), brief(plain(words)))))
    return cut(line, 78) or WORDLESS.get(pane["agent_status"], "" if state else "Idle" if chat else "New chat")


def tab_name(pane):
    return cut((EMPTY if empty(pane) else "") + title(pane), TAB_COLUMNS)


def phone(state, title, word, line):
    """The two lines Heeler shows for a chat."""
    dot = ASKING if state == "asking" else ""
    said = "" if state == "asking" else word.removeprefix("working").strip()
    return {
        "phone": cut(f"{dot} {title}", 78),
        "phone_line": cut(" · ".join(filter(None, (said, line["spent"], line["detail"]))), 78) or "Working",
    }


def set_values(kind, key, holder, **values):
    """Sets the values given, or clears an empty one. All in one request, since Herdr
    redraws after each."""
    held = holder.get("tokens") or {}
    change = {token: value or None for token, value in values.items() if held.get(token, "") != value}
    if change:
        ask(f"{kind}.report_metadata", **{f"{kind}_id": key}, source="agent-tabs", tokens=change)


def one_of(names, name, text):
    """The value `name` with the text, and the others empty."""
    return {other: cut(text, 78) if other == name else "" for other in names}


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
                check_screen(pane, chat)
            chat["unread"] = unread(chat, read.get(pane["pane_id"]))
    # A chat not read this time still has the state it was given.
    states = {
        pane["pane_id"]: chat_state(pane, chats[pane["pane_id"]]) if pane["pane_id"] in chats
        else (next((state for state in STATES if state in (pane.get("tokens") or {})), ""), None)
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
            give("tab", tab["tab_id"], tab["label"], tab_name(pane))
        if pane.get("agent"):
            first = firsts[pane["workspace_id"]] == pane["pane_id"]
            # The title as the chat has it: an emoji someone put there is theirs.
            name = lead(pane, chat) + (pane.get("terminal_title_stripped") or pane["agent"])
            state, since = states[pane["pane_id"]]
            word, new = first_word(pane, chat, state, since), to_read(pane, chat)
            line = {
                "detail": detail(pane, chat, state, new),
                "spent": spent(chat) if state == "working" else "",
            }
            set_values(
                "pane", pane["pane_id"], pane,
                heading=spaces[pane["workspace_id"]] if first else "",
                **one_of(TITLES, "unread" if new else "read", ("" if first else TITLE_INDENT) + name),
                **one_of(STATES, state, LINE_INDENT + word),
                **phone(state, name, word, line),
                **line | {"detail": line["detail"] if state else LINE_INDENT + line["detail"]},
            )
    for space in snapshot["workspaces"]:
        held = {states[pane["pane_id"]][0] for pane in snapshot["panes"] if pane["workspace_id"] == space["workspace_id"] and pane.get("agent")}
        shown = next((state for state in STATES if state in held), "read")
        set_values("workspace", space["workspace_id"], space, **one_of((*STATES, "read"), shown, space["label"]))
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
