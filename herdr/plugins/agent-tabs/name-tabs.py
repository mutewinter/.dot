#!/usr/bin/env python3
"""Names every tab, giving width only to the ones worth reading.

  the current tab of its space   run card
  waiting on a decision          🚩cloudk
  any other agent                ◐use
  any other shell                its folder

A decision is one the `decisions` script flagged ($flags on the pane). The glyphs
are the agent's state: ◉ idle, ◐ working, ● blocked, ✓ done.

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
GLYPHS = {"idle": "◉", "working": "◐", "blocked": "●", "done": "✓"}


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


def tab_name(pane, current):
    name = title(pane)
    if current:
        return cut(name, 18)
    if not pane.get("agent"):
        return cut(name, 8)
    if (pane.get("tokens") or {}).get("flags") and pane["agent_status"] != "working":
        return "🚩" + cut(name.split()[0], 6)
    return GLYPHS.get(pane["agent_status"], "◉") + cut(name, 3)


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
