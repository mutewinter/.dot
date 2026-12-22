#!/usr/bin/env python3
"""Names every tab, giving width only to the ones worth reading, and every
sidebar row by the agent's state.

  the current tab of its space   run card
  waiting on a decision          🚩cloudk
  any other agent                🟡use, or usage when idle
  any other shell                its folder

A decision is one the `decisions` script flagged ($flags on the pane). The dots are
emoji because Herdr takes no color for a tab: 🟡 working, 🔴 blocked, 🟢 done.
The sidebar does take colors, but only one per value, so each state has a value of
its own ($waiting, $working, $blocked, $done, $idle) and the title sits in one of
them. ../../config.toml gives each its color.

Panes get their full title, which Herdr's goto list shows.

Herdr runs this when an agent's state or the current tab changes, and
`decisions --refresh` every time it sets the flags, which also catches a new
title or folder. A name given by hand stays until it is cleared.
"""

import fcntl
import json
import os
import subprocess
import unicodedata

STATE = os.path.expanduser("~/.local/state/agent-tabs")
HERDR = os.environ.get("HERDR_BIN_PATH", "herdr")
DOTS = {"working": "🟡", "blocked": "🔴", "done": "🟢"}
STATES = ("waiting", "working", "blocked", "done", "idle")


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


def tab_name(pane, current):
    name = title(pane)
    if current:
        return cut(name, 18)
    if not pane.get("agent"):
        return cut(name, 8)
    if flags(pane):
        return "🚩" + cut(name.split()[0], 6)
    dot = DOTS.get(pane["agent_status"], "")
    return dot + cut(name, 3 if dot else 5)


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
    current = {w["active_tab_id"] for w in snapshot["workspaces"]}
    focused = {layout["tab_id"]: layout["focused_pane_id"] for layout in snapshot["layouts"]}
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
        rename("pane", pane["pane_id"], pane.get("label") or "", title(pane))
        if focused.get(pane["tab_id"]) == pane["pane_id"]:
            tab = next(t for t in snapshot["tabs"] if t["tab_id"] == pane["tab_id"])
            rename("tab", tab["tab_id"], tab["label"], tab_name(pane, tab["tab_id"] in current))
        if pane.get("agent"):
            # The title as the chat has it: an emoji someone put there is theirs.
            name = pane.get("terminal_title_stripped") or pane["agent"]
            if flags(pane):
                set_title("pane", pane["pane_id"], pane, "waiting", f"{flags(pane)} {name}")
            else:
                set_title("pane", pane["pane_id"], pane, state(pane), name)
    for space in snapshot["workspaces"]:
        set_title("workspace", space["workspace_id"], space, state(space), space["label"])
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
