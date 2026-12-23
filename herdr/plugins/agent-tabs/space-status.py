#!/usr/bin/env python3
"""Puts this machine's status on the title line of the sidebar's agents, the one line
there that never scrolls, over the word "agents":

  mem 91 cpu 60 73G 🐢42% 🚬33%

The last are Claude plan usage. The line has one color, so a number that turns bad gets a
🟡 or 🔴 in front.

  mem    the share in use. Bad is macOS's own pressure level, since a healthy Mac
         keeps most of its memory in use.
  cpu    warns once it has averaged BUSY_PERCENT for BUSY_SECONDS: agents fill every
         core for a few seconds all day.
  disk   free on the internal disk, in 1024-based GB, bad at the sizes
         ../../../low-disk/check.sh alerts on.

The line is where Herdr shows the name of an agent view, a filter or an order for the
agents; this one has neither. A window shows it for the machine whose chat is in focus.

Herdr runs it on a timer in ui.tab_bar_right, where it has to print nothing and leave
nothing running, since Herdr kills what a timer's command started once that returns.
"""

import json
import os
import re
import socket
import subprocess
import sys
import time

sys.dont_write_bytecode = True
import timing

SOCKET = os.environ.get("HERDR_SOCKET_PATH", os.path.expanduser("~/.config/herdr/herdr.sock"))
STATE = os.path.expanduser("~/.local/state/agent-tabs/machine.json")
USAGE = os.path.join(os.path.dirname(os.path.realpath(__file__)), "../../claude-usage.sh")
BUSY_PERCENT, BUSY_SECONDS = 95, 5 * 60
DISK_WARN, DISK_BAD = 40, 20
# How long a number stays marked after it recovers, so one on the edge doesn't blink.
HOLD_SECONDS = 30
LIGHTS = ("", "🟡", "🔴")
# The most Herdr takes for a view's name.
LINE_CHARACTERS = 32
# Blanks that Herdr doesn't trim, U+2800, or counts as two columns, U+3000.
BLANK, WIDE_BLANK = "\u2800", "\u3000"


def run(*command):
    return subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=4).stdout


def sysctl(name):
    return int(run("sysctl", "-n", name) or 0)


def measure():
    """The readings: percent of memory in use, macOS's pressure level as 0 to 2, percent
    of CPU, and GB free."""
    busy = sum(float(cpu) for cpu in run("ps", "-axo", "%cpu=").split())
    disk = os.statvfs("/System/Volumes/Data")
    return {
        "mem": 100 - sysctl("kern.memorystatus_level"),
        "pressure": {2: 1, 4: 2}.get(sysctl("kern.memorystatus_vm_pressure_level"), 0),
        "cpu": min(100, round(busy / os.cpu_count())),
        "disk": disk.f_bavail * disk.f_frsize // 2**30,
    }


def judge(read, held, now):
    """How bad each number is, 0 to 2, from the readings and what `held` keeps between
    runs: recent CPU readings and when each number was last bad."""
    recent = [(when, cpu) for when, cpu in held.get("cpu", []) if now - when <= BUSY_SECONDS] + [(now, read["cpu"])]
    held["cpu"] = recent
    # The timer's readings are seconds apart, so a full window starts near its edge.
    full = now - recent[0][0] > BUSY_SECONDS * 0.9
    busy = full and sum(cpu for _, cpu in recent) / len(recent) >= BUSY_PERCENT
    free = read["disk"]
    levels = {"mem": read["pressure"], "cpu": int(busy), "disk": 2 if free < DISK_BAD else 1 if free < DISK_WARN else 0}
    last = held.setdefault("last", {})
    for name, level in levels.items():
        before, when = last.get(name, (0, 0))
        if level >= before or now - when > HOLD_SECONDS:
            last[name] = (level, now)
        else:
            levels[name] = before
    return levels


def line(read, levels, plans):
    """The status in one line. Herdr draws a character per column, so an emoji covers the
    character after it, and starts the line further right the shorter it is. The blanks
    make it as long as it can be, to start at the edge and cover what is there."""
    numbers = [("mem", f"mem {read['mem']}"), ("cpu", f"cpu {read['cpu']}"), ("disk", f"{read['disk']}G")]
    parts = [LIGHTS[levels[name]] + (text.replace(" ", "") if levels[name] else text) for name, text in numbers]
    parts += plans.split()
    for shorter in (parts, [part.rstrip("%") for part in parts], parts[:-1]):
        text = BLANK + re.sub(r"([\U0001f000-\U0001ffff])", r"\1 ", " ".join(shorter))
        if len(text) <= LINE_CHARACTERS:
            break
    text = text[:LINE_CHARACTERS]
    return text if len(text) == LINE_CHARACTERS else text.ljust(LINE_CHARACTERS - 1, WIDE_BLANK) + BLANK


def ask(method, **params):
    with socket.socket(socket.AF_UNIX) as link:
        link.settimeout(4)
        link.connect(SOCKET)
        link.sendall((json.dumps({"id": "space-status", "method": method, "params": params}) + "\n").encode())
        reply = json.loads(link.makefile().readline())
    if "error" in reply:
        raise RuntimeError(reply["error"])


def main(run_time):
    try:
        with open(STATE) as stored:
            held = json.load(stored)
    except (OSError, ValueError):
        held = {}
    with run_time.part("measure"):
        read = measure()
    levels = judge(read, held, time.time())
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(f"{STATE}.new", "w") as stored:
        json.dump(held, stored)
    os.replace(stored.name, STATE)
    with run_time.part("plans"):
        plans = run(USAGE).strip()
    with run_time.part("show"):
        ask("agent.view.set", source="plugin:agent-tabs", label=line(read, levels, plans))


if __name__ == "__main__":
    with timing.Run("space-status") as run_time:
        main(run_time)
