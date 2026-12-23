#!/usr/bin/env python3
"""Keeps how long the sidebar scripts take, and prints a summary of it when run.

One line a run in LOG: when, the script, its total and parts in milliseconds, "other"
being the time no part covers, and the load average, since a busy machine slows every
part. A run that fails says how. Herdr
kills one that passes its time limit before it can write, so that shows as a gap.
"""

import os
import sys
import time
from contextlib import contextmanager

LOG = os.path.expanduser("~/.local/state/agent-tabs/timing.log")
# About two days. The lines before that stay in LOG.old until it fills again.
FULL_BYTES = 4_000_000
# Fewer failures in a row than this can be one busy moment.
FAILING_RUNS = 3


class Run:
    def __init__(self, script):
        self.script, self.began, self.parts = script, time.time(), {}

    @contextmanager
    def part(self, name):
        began = time.time()
        try:
            yield
        finally:
            self.parts[name] = self.parts.get(name, 0) + time.time() - began

    def __enter__(self):
        return self

    def __exit__(self, kind, _, __):
        total = time.time() - self.began
        parts = [("total", total), *self.parts.items(), ("other", total - sum(self.parts.values()))]
        words = [time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(self.began)), self.script]
        words += [f"{name}={seconds * 1000:.0f}" for name, seconds in parts] + [f"load={os.getloadavg()[0]:.0f}"]
        words += [f"failed={kind.__name__}"] if kind else []
        os.makedirs(os.path.dirname(LOG), exist_ok=True)
        if os.path.exists(LOG) and os.path.getsize(LOG) > FULL_BYTES:
            os.replace(LOG, f"{LOG}.old")
        with open(LOG, "a") as log:
            log.write(" ".join(words) + "\n")


def failing():
    """The error that ended each of the latest runs of name-tabs.py, or nothing."""
    with open(LOG, "rb") as log:
        log.seek(max(0, os.path.getsize(LOG) - 10_000))
        lines = log.read().decode().splitlines()[1:]
    runs = [line for line in lines if line.split(" ", 2)[1] in ("all-chats", "one-chat")][-FAILING_RUNS:]
    if len(runs) < FAILING_RUNS or not all("failed=" in line for line in runs):
        return ""
    return runs[-1].rpartition("failed=")[2]


def summary():
    runs = {}
    for path in (f"{LOG}.old", LOG):
        if not os.path.exists(path):
            continue
        with open(path) as log:
            for line in log:
                when, script, *pairs = line.split()
                runs.setdefault(script, []).append((when, dict(pair.split("=") for pair in pairs)))
    for script, found in runs.items():
        times = [time.mktime(time.strptime(when, "%Y-%m-%dT%H:%M:%S")) for when, _ in found]
        gap, after = max(((b - a, when) for a, b, (when, _) in zip(times, times[1:], found)), default=(0, ""))
        failed = [(when, values["failed"]) for when, values in found if "failed" in values]
        print(f"{script}: {len(found)} runs since {found[0][0]}, {len(failed)} failed, longest gap {gap:.0f}s after {after}")
        names = dict.fromkeys(name for _, values in found for name in values if name != "failed")
        print(f"  {'ms':10}{'middle':>8}{'1 in 20':>9}{'slowest':>9}")
        for name in names:
            took = sorted((int(values[name]), when) for when, values in found if name in values)
            middle, slow, worst = took[len(took) // 2][0], took[len(took) * 95 // 100][0], took[-1]
            print(f"  {name:10}{middle:8}{slow:9}{worst[0]:9}  {worst[1]}")
        for when, how in failed[-5:]:
            print(f"  failed {when} {how}")


if __name__ == "__main__":
    sys.exit(summary())
