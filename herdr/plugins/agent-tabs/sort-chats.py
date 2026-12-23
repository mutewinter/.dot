#!/usr/bin/env python3
"""The Sort chats row at the top of the sidebar's agents: a list of every chat to drag
into order with the mouse, since Herdr can't drag its own agent rows and shows only as
many tabs as fit across the top.

  sort-chats.py          draw the list, which Herdr runs in the row's tab
  sort-chats.py --open   put that row and its tab in place

Dropping a chat moves its tab, which is what orders the sidebar. A chat stays in its
space. Clicking one opens it.
"""

import json
import os
import re
import select
import shutil
import signal
import socket
import subprocess
import sys
import termios
import time
import tty

HERDR = os.environ.get("HERDR_BIN_PATH", "herdr")
SOCKET = os.environ.get("HERDR_SOCKET_PATH", os.path.expanduser("~/.config/herdr/herdr.sock"))
AGENT = "sort-chats"
TAB = "↕"
REFRESH_SECONDS = 2
# How often the list scrolls by a row while a chat is held at its edge.
EDGE_SECONDS = 0.08
# As in ../../config.toml's agent rows.
COLORS = {
    "waiting": "1;38;2;255;255;255", "working": "1;38;2;250;208;122", "helpers": "1;38;2;26;178;168",
    "blocked": "1;38;2;226;115;115", "done": "1;38;2;148;185;121", "idle": "38;2;196;196;196",
}
DIM, HELD, RESET = "\033[38;2;134;134;134m", "\033[48;2;38;52;63m", "\033[0m"
MOUSE = re.compile(rb"\033\[<(\d+);(\d+);(\d+)([Mm])")


def call(method, **params):
    with socket.socket(socket.AF_UNIX) as link:
        link.settimeout(5)
        link.connect(SOCKET)
        link.sendall((json.dumps({"id": AGENT, "method": method, "params": params}) + "\n").encode())
        reply = b""
        while not reply.endswith(b"\n"):
            part = link.recv(1 << 16)
            if not part:
                break
            reply += part
    return json.loads(reply).get("result") or {}


def snapshot():
    return call("session.snapshot")["snapshot"]


def open_row():
    """Puts the row in the first space, as its first tab, once for the whole session."""
    now = snapshot()
    if any(pane.get("agent") == AGENT for pane in now["panes"]):
        return
    # Herdr restores the tab after a restart, but as a shell.
    working = {pane["tab_id"] for pane in now["panes"] if pane.get("agent")}
    for tab in now["tabs"]:
        if tab["label"] == TAB and tab["tab_id"] not in working:
            call("tab.close", tab_id=tab["tab_id"])
    space = now["workspaces"][0]["workspace_id"]
    # Herdr names a space after its first tab's folder, which has to stay what it was.
    folder = next(pane["cwd"] for pane in now["panes"] if pane["workspace_id"] == space)
    opened = subprocess.run(
        [HERDR, "plugin", "pane", "open", "--plugin", "agent-tabs", "--entrypoint", "sort",
         "--placement", "tab", "--workspace", space, "--cwd", folder, "--no-focus"],
        capture_output=True, text=True, timeout=10,
    )
    pane = json.loads(opened.stdout)["result"]["plugin_pane"]["pane"]
    for command in (
        ("report-agent", pane["pane_id"], "--source", AGENT, "--agent", AGENT, "--state", "idle"),
        ("report-metadata", pane["pane_id"], "--source", AGENT, "--token", "idle=↕ Sort chats", "--token", "detail=drag to reorder"),
    ):
        subprocess.run([HERDR, "pane", *command], capture_output=True, timeout=10)
    call("tab.rename", tab_id=pane["tab_id"], label=TAB)
    call("tab.move", tab_id=pane["tab_id"], insert_index=0)


def chats(now):
    """[(space's name, [every tab id in it], [a chat for each tab that holds one])]"""
    found = []
    for space in now["workspaces"]:
        tabs = [tab["tab_id"] for tab in now["tabs"] if tab["workspace_id"] == space["workspace_id"]]
        held = {}
        for pane in now["panes"]:
            if pane.get("agent") and pane["agent"] != AGENT:
                held.setdefault(pane["tab_id"], pane)
        rows = []
        for tab in tabs:
            if tab in held:
                values = held[tab].get("tokens") or {}
                state = next((state for state in COLORS if state in values), "idle")
                title = values.get(state) or held[tab].get("terminal_title_stripped") or held[tab]["agent"]
                rows.append({"tab": tab, "pane": held[tab]["pane_id"], "state": state, "title": title, "detail": values.get("detail", "")})
        if rows:
            found.append((space["label"], tabs, rows))
    return found


def gap(tabs, rows, moved, place):
    """Where among a space's tabs the moved chat goes for it to be at `place` among the
    chats, counting the gaps before it is taken out, as tab.move does."""
    others = [row["tab"] for row in rows if row["tab"] != moved]
    return tabs.index(others[place]) if place < len(others) else tabs.index(others[-1]) + 1


class List:
    def __init__(self):
        self.spaces, self.top, self.press, self.held, self.pointer = [], 0, None, None, 0
        self.load()

    def load(self):
        self.spaces = chats(snapshot())

    def lines(self):
        """[(space index, chat index)], with None for a chat on a space's name and for
        both on a blank line."""
        out = []
        for index, (_, _, rows) in enumerate(self.spaces):
            out += [(index, None)] + [(index, place) for place in range(len(rows))] + [(None, None)]
        return out[:-1]

    def body(self):
        """The rows of the screen the list has, under its heading."""
        return max(1, shutil.get_terminal_size().lines - 3)

    def scroll(self, by):
        before = self.top
        self.top = max(0, min(self.top + by, len(self.lines()) - self.body()))
        return self.top != before

    def under(self, y):
        """The line at a row of the screen, counted from 1."""
        index = y - 4 + self.top
        lines = self.lines()
        return lines[index] if y > 3 and 0 <= index < len(lines) else (None, None)

    def draw(self):
        self.scroll(0)
        size = shutil.get_terminal_size()
        middle = max(20, size.columns * 45 // 100)
        lines, out = self.lines(), []
        out.append(f"\033[1;1H\033[K\033[2;1H\033[K  \033[1mSort chats{RESET}   {DIM}drag to reorder, click to open{RESET}\033[3;1H\033[K")
        for row in range(self.body()):
            out.append(f"\033[{row + 4};1H{RESET}\033[K")
            index = row + self.top
            if index >= len(lines) or lines[index][0] is None:
                continue
            space, place = lines[index]
            name, _, rows = self.spaces[space]
            if place is None:
                out.append(f"  {DIM}{name}{RESET}")
                continue
            chat = rows[place]
            ground = HELD if chat["tab"] == self.held else ""
            grip = "┃" if ground else "⠿"
            # Placed by column, since terminals differ on how wide some emoji are.
            out.append(f"{ground}\033[K  {DIM}{grip}{RESET}{ground} \033[{COLORS[chat['state']]}m{chat['title']}")
            out.append(f"\033[{row + 4};{middle}H{RESET}{ground}\033[K{DIM} {chat['detail'][:max(0, size.columns - middle - 2)]}{RESET}")
        sys.stdout.write("\033[?2026h\033[?7l" + "".join(out) + "\033[?2026l")
        sys.stdout.flush()

    def drag(self, y):
        """Moves the held chat to the row under the pointer, within its space."""
        self.pointer = y
        for index, (_, _, rows) in enumerate(self.spaces):
            place = next((place for place, row in enumerate(rows) if row["tab"] == self.press[0]), None)
            if place is None:
                continue
            first = self.lines().index((index, 0))
            wanted = max(0, min(y - 4 + self.top - first, len(rows) - 1))
            if wanted != place:
                self.held = self.press[0]
                rows.insert(wanted, rows.pop(place))

    def edge(self):
        """Scrolls while a chat is held at the top or bottom of the list."""
        by = -1 if self.pointer <= 4 else 1 if self.pointer >= self.body() + 3 else 0
        if self.held and by and self.scroll(by):
            self.drag(self.pointer)
            self.draw()

    def drop(self):
        tab, start = self.press
        held, self.press, self.held = self.held, None, None
        for _, tabs, rows in self.spaces:
            place = next((place for place, row in enumerate(rows) if row["tab"] == tab), None)
            if place is None:
                continue
            if not held:
                call("tab.focus", tab_id=tab)
            elif place != start:
                call("tab.move", tab_id=tab, insert_index=gap(tabs, rows, tab, place))
        self.load()

    def mouse(self, button, y, down):
        if button in (64, 65):
            self.scroll(-3 if button == 64 else 3)
        elif button == 0 and down:
            space, place = self.under(y)
            if place is not None:
                self.press, self.pointer = (self.spaces[space][2][place]["tab"], place), y
        elif button == 32 and self.press:
            self.drag(y)
        elif button == 0 and self.press:
            self.drop()


def run():
    keyboard = sys.stdin.fileno()
    before = termios.tcgetattr(keyboard)
    tty.setraw(keyboard)
    # Clicks, drags and the wheel, in the form that reaches past column 223.
    sys.stdout.write("\033]0;Sort chats\007\033[?1049h\033[?25l\033[?1002h\033[?1006h")
    resized = [False]
    signal.signal(signal.SIGWINCH, lambda *_: resized.__setitem__(0, True))
    try:
        shown = List()
        shown.draw()
        waiting, loaded = b"", time.time()
        while True:
            try:
                ready = select.select([keyboard], [], [], EDGE_SECONDS if shown.held else REFRESH_SECONDS)[0]
            except InterruptedError:
                ready = []
            if ready:
                part = os.read(keyboard, 4096)
                if not part:
                    return
                waiting += part
                end = 0
                for found in MOUSE.finditer(waiting):
                    shown.mouse(int(found[1]), int(found[3]), found[4] == b"M")
                    end = found.end()
                # Whatever follows the last event may be the start of the next.
                waiting = waiting[end:][-32:]
                shown.draw()
            elif shown.held:
                shown.edge()
            if resized[0]:
                resized[0] = False
                shown.draw()
            if not shown.press and time.time() - loaded >= REFRESH_SECONDS:
                loaded = time.time()
                before_load = shown.spaces
                shown.load()
                if shown.spaces != before_load:
                    shown.draw()
    finally:
        sys.stdout.write("\033[?1006l\033[?1002l\033[?25h\033[?1049l")
        sys.stdout.flush()
        termios.tcsetattr(keyboard, termios.TCSADRAIN, before)


if __name__ == "__main__":
    open_row() if sys.argv[1:] == ["--open"] else run()
