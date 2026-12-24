#!/usr/bin/env python3
"""Requests to Herdr, and which terminals sit empty.

Run by itself, closes every tab that holds only empty terminals, except one in each
space, since Herdr closes a space with its last tab. The one kept is the tab last
open there, or else the first.
"""

import json
import os
import socket
import subprocess

SOCKET = os.environ.get("HERDR_SOCKET_PATH", os.path.expanduser("~/.config/herdr/herdr.sock"))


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


def empty(pane):
    """Whether a pane is a terminal at its prompt, with nothing running behind it."""
    if pane.get("agent"):
        return False
    held = ask("pane.process_info", pane_id=pane["pane_id"]).get("process_info") or {}
    shell = held.get("shell_pid")
    if not shell or shell != held.get("foreground_process_group_id"):
        return False
    return subprocess.run(["pgrep", "-P", str(shell)], capture_output=True).returncode == 1


def close_empties():
    snapshot = ask("session.snapshot")["snapshot"]
    for space in snapshot["workspaces"]:
        tabs = [
            tab for tab in snapshot["tabs"]
            if tab["workspace_id"] == space["workspace_id"]
            and all(empty(pane) for pane in snapshot["panes"] if pane["tab_id"] == tab["tab_id"])
        ]
        tabs.sort(key=lambda tab: tab["tab_id"] != space["active_tab_id"])
        for tab in tabs[1:]:
            ask("tab.close", tab_id=tab["tab_id"])


if __name__ == "__main__":
    close_empties()
