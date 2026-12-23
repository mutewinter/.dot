#!/usr/bin/env python3
"""Names every tab as short as is worth it, and colors every sidebar row by the
agent's state.

  waiting on a decision   ⭐wi
  any other agent         🟡us, or usag when idle
  a shell                 its folder

A decision is one the `decisions` script flagged ($flags on the pane, a symbol for
what it takes and the count). The dots are emoji because Herdr takes no color for a
tab: 🟡 working, 🔵 waiting on helper agents, 🔴 blocked, 🟢 done, and 🏁 for a chat
whose last reply said nothing is left. The sidebar does take colors, but only one
per value, so each state has a value of its own ($waiting, $working, $helpers,
$blocked, $done, $idle) and the title sits in one of them. ../../config.toml gives
each its color.

$detail is the line under the title, e.g. "internal 316k 2 subs · Draw site icons",
one value so that a narrow sidebar cuts only its end: what DETAIL lists, leaving out
what a chat doesn't have.

A Claude pane also gets its account's mark in $account, for each account given a
"mark" in the private folder's claude/statusline-accounts.json. It is a value of its
own because Herdr keeps a short one whole when it cuts a long title.

Panes get their full title, which Herdr's goto list shows.

Herdr runs this when an agent appears or changes state, and
`decisions --refresh` every time it sets the flags, which also catches a new
title or folder. A name given by hand stays until it is cleared.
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
import transcript

STATE = os.path.expanduser("~/.local/state/agent-tabs")
HERDR = os.environ.get("HERDR_BIN_PATH", "herdr")
DOTS = {"working": "🟡", "helpers": "🔵", "blocked": "🔴", "done": "🟢"}
# Herdr draws no tab narrower than a name this wide.
TAB_COLUMNS = 4
ACCOUNTS = os.path.join(
    os.environ.get("DOT_PRIVATE")
    or os.path.expanduser("~/Library/Mobile Documents/com~apple~CloudDocs/Dotfiles"),
    "claude/statusline-accounts.json",
)
LARGE_CONTEXT = 250_000
# In order, ahead of the current step. Take one out to stop showing it.
DETAIL = (
    "folder",  # its space, unless that is the one most chats are in
    "since",  # how long a flagged chat has waited, once that is an hour
    "agent",  # unless it is Claude
    "size",  # the context it holds, once that is large
    "helping",  # how many helper agents a working chat has running
    "leftover",  # what it left running in the background when it stopped
)
USUAL_SPACE = "instrument"
STATES = ("waiting", "working", "helpers", "blocked", "done", "idle")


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
    words = "".join(
        c for c in pane.get("terminal_title_stripped") or ""
        if unicodedata.category(c) not in ("So", "Sk", "Cf", "Mn")
    ).split()
    return " ".join(words) or pane["agent"]


def state(holder):
    status = holder["agent_status"]
    return status if status in STATES else "idle"


def flags(pane):
    if pane["agent_status"] == "working":
        return ""
    return (pane.get("tokens") or {}).get("flags", "")


def since(pane):
    if not flags(pane):
        return ""
    hours = int((time.time() - float(pane["tokens"].get("flagged_at") or time.time())) / 3600)
    if hours < 1:
        return ""
    return f"{hours}h" if hours < 48 else f"{hours // 24}d"


def read_chat(pane):
    session = pane.get("agent_session") or {}
    if session.get("agent") != "claude" or session.get("kind") != "id":
        return {}
    return transcript.read(session["value"], pane["agent_status"] == "working")


def background(pane, chat):
    """What Claude Code's own status lines count as running behind the chat, which
    its files can't say: they don't record a helper or command that was cut off."""
    if pane.get("agent") != "claude":
        return {}
    screen = herdr("pane", "read", pane["pane_id"], "--source", "detection").stdout
    if pane["agent_status"] == "working":
        # One from an earlier wait can still be in view once the chat works again.
        waits = chat.get("helpers") and re.findall(r"^\W{1,3}Waiting for (\d+) background agents? to finish", screen, re.M)
        count = int(waits[-1]) if waits else len(re.findall(r"^\s*◯ ", screen, re.M))
        return {"helping": f"{count} sub{'s' * (count > 1)}" if count else ""}
    left = re.findall(r"^\s*⏵⏵ .*?· (\d+) (shell|background task)s?\b", screen, re.M)
    if not left:
        return {}
    count, kind = int(left[-1][0]), "cmd" if left[-1][1] == "shell" else "task"
    return {"leftover": f"{count} {kind}{'s' * (count > 1)}"}


def detail(pane, chat, space):
    tokens = chat.get("tokens", 0)
    known = {
        "folder": space.removeprefix(f"{USUAL_SPACE}-") if space != USUAL_SPACE else "",
        "since": since(pane),
        "agent": pane["agent"] if pane["agent"] != "claude" else "",
        "size": f"{tokens // 1000}k" if tokens >= LARGE_CONTEXT else "",
        **background(pane, chat),
    }
    facts = " ".join(known[part] for part in DETAIL if known.get(part))
    # "Thinking" only holds the line open when there is nothing else to say.
    step = " ".join(chat.get("doing", "").split()) or ("Thinking" if chat.get("working") and not facts else "")
    return cut(" · ".join(filter(None, (facts, step))), 78)


def tab_name(pane, chat):
    lead = ""
    if pane.get("agent"):
        if flags(pane):
            lead = flags(pane).rstrip("0123456789")
        elif chat.get("finished"):
            lead = "🏁"
        else:
            lead = DOTS.get("helpers" if chat.get("helpers") else pane["agent_status"], "")
    return lead + cut(title(pane), TAB_COLUMNS - (2 if lead else 0))


def account_marks():
    """The mark of the account each pane's Claude runs on, by pane."""
    try:
        with open(ACCOUNTS) as stored:
            accounts = json.load(stored)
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
    marks = {}
    for line in subprocess.run(ps, capture_output=True, text=True, errors="replace").stdout.splitlines():
        # The environment follows the arguments, so the last match is the real one.
        pane = re.findall(r" HERDR_PANE_ID=(\S+)", line)
        folder = re.findall(r" CLAUDE_CONFIG_DIR=(\S+)", line)
        if pane:
            key = os.path.basename(folder[-1].rstrip("/")) if folder else ".claude"
            marks[pane[-1]] = accounts.get(key.lstrip("."), {}).get("mark", "")
    return marks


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


def rename_all():
    try:
        with open(f"{STATE}/names.json") as stored:
            before = json.load(stored)
    except (FileNotFoundError, ValueError):
        before = {}
    snapshot = json.loads(herdr("api", "snapshot").stdout)["result"]["snapshot"]
    focused = {layout["tab_id"]: layout["focused_pane_id"] for layout in snapshot["layouts"]}
    marks = account_marks()
    chats = {pane["pane_id"]: read_chat(pane) for pane in snapshot["panes"] if pane.get("agent")}
    spaces = {space["workspace_id"]: space["label"] for space in snapshot["workspaces"]}
    after = {}

    def rename(kind, key, shown, name):
        by_hand = key in before and shown != before[key] and shown and not shown.isdigit()
        if by_hand:
            after[key] = before[key]
            return
        after[key] = name
        if shown != name:
            herdr(kind, "rename", key, name)

    for pane in snapshot["panes"]:
        chat = chats.get(pane["pane_id"], {})
        rename("pane", pane["pane_id"], pane.get("label") or "", title(pane))
        if focused.get(pane["tab_id"]) == pane["pane_id"]:
            tab = next(t for t in snapshot["tabs"] if t["tab_id"] == pane["tab_id"])
            rename("tab", tab["tab_id"], tab["label"], tab_name(pane, chat))
        if pane.get("agent"):
            set_values(
                pane,
                account=marks.get(pane["pane_id"], ""),
                detail=detail(pane, chat, spaces[pane["workspace_id"]]),
            )
            # The title as the chat has it: an emoji someone put there is theirs.
            name = pane.get("terminal_title_stripped") or pane["agent"]
            if flags(pane):
                set_title("pane", pane["pane_id"], pane, "waiting", f"{flags(pane)} {name}")
            elif chat.get("helpers"):
                set_title("pane", pane["pane_id"], pane, "helpers", name)
            elif chat.get("finished"):
                set_title("pane", pane["pane_id"], pane, state(pane), f"🏁 {name}")
            else:
                set_title("pane", pane["pane_id"], pane, state(pane), name)
    for space in snapshot["workspaces"]:
        working = [
            pane for pane in snapshot["panes"]
            if pane["workspace_id"] == space["workspace_id"] and pane["agent_status"] == "working"
        ]
        waits = working and all(chats.get(pane["pane_id"], {}).get("helpers") for pane in working)
        shown = "helpers" if waits and space["agent_status"] == "working" else state(space)
        set_title("workspace", space["workspace_id"], space, shown, space["label"])
    with open(f"{STATE}/names.json.new", "w") as stored:
        json.dump(after, stored)
    os.replace(stored.name, f"{STATE}/names.json")


def main():
    os.makedirs(STATE, exist_ok=True)
    with open(f"{STATE}/lock", "w") as lock:
        # Events come in bursts; each run waits its turn and reads a fresh snapshot.
        fcntl.flock(lock, fcntl.LOCK_EX)
        rename_all()


main()
