"""What a Claude chat has running that is worth naming, from the processes under it:
a landing or a CI wait and how far it is, a long test run, a shared test machine.

The scripts are the Instrument repos' own (scripts/land.sh, scripts/ci-state.ts).
"""

import glob
import json
import os
import re
import subprocess
import time

# Shorter runs come and go between two looks at the sidebar.
LONG_SECONDS = 30
# A script run by node or a shell, whose path may hold spaces. A shell given its
# commands as text (-c) is not one, since the text can name any script.
SCRIPT = r"^(?:\S*/)?(?:node|bash|sh) (?!-c )[^\n'\";]*?\b"
LANDING = re.compile(SCRIPT + r"agent-hooks/land\.sh")
AFTER_PUSH = re.compile(SCRIPT + r"scripts/land-checks\.sh after-push|" + SCRIPT + r"scripts/ci-state\.ts \S+ --after")
CI_WATCH = re.compile(r"^(?:\S*/)?gh run watch\b")
LONG = (
    ("eval", re.compile(SCRIPT + r"(?:pnpm|run) .*\beval\b")),
    ("tests", re.compile(SCRIPT + r"vitest\.mjs\b")),
    ("app", re.compile(SCRIPT + r"electron-vite\.js dev\b")),
    ("build", re.compile(r"^(?:\S*/)?(?:xcodebuild|swift-build)\b|" + SCRIPT + r"electron-(?:vite\.js build|builder)\b")),
    ("types", re.compile(SCRIPT + r"scripts/tsc\.ts\b")),
)
# Turns on shared machines, kept by host-turn, which ends one after this long with no
# connection open.
TURNS = os.path.expanduser("~/.local/state/host-turns")
TURN_IDLE_SECONDS = 20 * 60


def seconds(elapsed):
    """ps's [[days-]hours:]minutes:seconds."""
    days, _, clock = elapsed.rpartition("-")
    total = 0
    for part in clock.split(":"):
        total = total * 60 + int(part)
    return total + int(days or 0) * 86400


def processes():
    """Every process as {parent: [(pid, seconds running, command)]}."""
    ps = ["ps", "-axww", "-o", "pid=,ppid=,etime=,command="]
    children = {}
    for line in subprocess.run(ps, capture_output=True, text=True, errors="replace").stdout.splitlines():
        fields = line.split(None, 3)
        if len(fields) == 4:
            pid, parent, elapsed, command = fields
            children.setdefault(parent, []).append((pid, seconds(elapsed), command))
    return children


def progress(pid):
    """The last line a landing or CI wait printed, from the file it prints to."""
    out = subprocess.run(["lsof", "-a", "-p", pid, "-d", "1", "-Fn"], capture_output=True, text=True).stdout
    path = next((line[1:] for line in out.splitlines() if line.startswith("n/")), "")
    if not os.path.isfile(path):
        return ""
    with open(path, "rb") as stored:
        stored.seek(max(0, os.path.getsize(path) - 20_000))
        lines = stored.read().decode(errors="replace").splitlines()
    return next((line for line in reversed(lines) if line.startswith("land: ")), "")


def stage(line, landing):
    """(how far along, in words) for a landing, or for CI on what one pushed."""
    ci = "CI" if landing else "main CI"
    jobs = re.search(r"(\d+) of (\d+) jobs done", line)
    if jobs:
        return int(jobs[1]) / int(jobs[2]), f"{ci} {jobs[1]}/{jobs[2]}"
    if "waiting for CI to start" in line or "running CI on this change" in line:
        return 0, f"{ci} queued"
    if not landing:
        return 0, ci
    if "waiting for the landing ahead" in line or "in its batch" in line:
        return 2, "in line to land"
    if "waiting for another session" in line:
        return 2, "landing held up"
    return 3 if "jobs done" not in line and "CI is green" in line else 1, "landing"


def running(pid, children):
    """The jobs under a chat's process, in a few words: "CI 9/14 +1, tests"."""
    landings, long, seen = [], set(), [pid]
    while seen:
        for child, elapsed, command in children.get(seen.pop(), []):
            if LANDING.search(command) or AFTER_PUSH.search(command):
                # What a landing runs is the landing.
                landings.append(stage(progress(child), bool(LANDING.search(command))))
                continue
            if CI_WATCH.search(command):
                landings.append((0, f"CI {elapsed // 60}m"))
                continue
            seen.append(child)
            if elapsed >= LONG_SECONDS:
                long.update(name for name, pattern in LONG if pattern.search(command))
    words = []
    if landings:
        furthest = max(landings)[1]
        words.append(f"{furthest} +{len(landings) - 1}" if len(landings) > 1 else furthest)
    words += [name for name, _ in LONG if name in long]
    return ", ".join(words)


def machines(children):
    """The shared machines each session has the turn on: {session: "cubetop"}."""
    ssh = {
        pid for group in children.values() for pid, _, command in group
        if os.path.basename(command.split(" ", 1)[0]) == "ssh"
    }
    held = {}
    for path in sorted(glob.glob(f"{TURNS}/*.json")):
        try:
            with open(path) as stored:
                turn = json.load(stored)
        except (OSError, ValueError):
            continue
        connected = any(str(pid) in ssh for pid in turn.get("connections", []))
        if connected or time.time() - turn.get("touched", 0) < TURN_IDLE_SECONDS:
            name = os.path.basename(path)[: -len(".json")].removesuffix("-vm")
            held[turn["session"]] = f"{held[turn['session']]}, {name}" if turn["session"] in held else name
    return held
