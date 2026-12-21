#!/usr/bin/env python3
"""Deletes large files from the scratch folders of idle Claude Code sessions.

Claude Code gives each session /private/tmp/claude-<uid>/<project>/<session id>/
and never clears it. Once a session has been idle for IDLE_DAYS, every file over
LARGE_BYTES in its folder goes; smaller ones (notes, scripts, results) stay.

A session counts as idle when its process is gone, its transcript has not been
written to and no file in its folder was added or changed in that time. Links
are never followed, and a folder not named by a session id is left alone. A git
repository holding commits no remote has keeps its .git folder whole.

  clean.py --dry-run   list what would go, delete nothing
  clean.py             delete it
"""

import glob
import json
import os
import re
import subprocess
import sys
import time

IDLE_DAYS = 3
LARGE_BYTES = 1024 * 1024
ROOT = f"/private/tmp/claude-{os.getuid()}"
ACCOUNTS = [os.path.expanduser("~/.claude"), os.path.expanduser("~/.claude-oh")]
SESSION_ID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def log(message):
    print(time.strftime("%F %T"), message, flush=True)


def running_sessions():
    """Session ids whose Claude process is alive, open but quiet ones included."""
    ids = set()
    for account in ACCOUNTS:
        for path in glob.glob(f"{account}/sessions/*.json"):
            try:
                with open(path) as file:
                    record = json.load(file)
                os.kill(record["pid"], 0)
            except (ProcessLookupError, FileNotFoundError):
                continue
            ids.add(record["sessionId"])
    return ids


def files_in(folder):
    for parent, _, names in os.walk(folder):
        for name in names:
            path = os.path.join(parent, name)
            try:
                yield path, os.lstat(path)
            except FileNotFoundError:
                continue


def has_unpushed_commits(git_dir):
    """Also true when git can't tell, so the repository is kept."""
    result = subprocess.run(
        ["git", "--git-dir", git_dir, "log", "-1", "--format=%h", "HEAD", "--all", "--not", "--remotes", "--tags"],
        capture_output=True, text=True,
    )
    return result.returncode != 0 or bool(result.stdout.strip())


def last_active(session, files):
    times = [stat.st_ctime for _, stat in files]
    for account in ACCOUNTS:
        times += [os.path.getmtime(p) for p in glob.glob(f"{account}/projects/*/{session}.jsonl")]
    return max(times, default=time.time())


def main():
    dry_run = sys.argv[1:] == ["--dry-run"]
    if sys.argv[1:] and not dry_run:
        sys.exit(__doc__)
    # A record this can't read raises here, before anything is deleted.
    running = running_sessions()
    total = 0
    for folder in sorted(glob.glob(f"{ROOT}/*/*")):
        session = os.path.basename(folder)
        if not SESSION_ID.fullmatch(session) or session in running or os.path.islink(folder):
            continue
        files = list(files_in(folder))
        if time.time() - last_active(session, files) < IDLE_DAYS * 86400:
            continue
        large = [(p, s) for p, s in files if s.st_size > LARGE_BYTES and not os.path.islink(p)]
        repositories = {m[0] for p, _ in large if (m := re.match(r".*?/\.git(?=/)", p))}
        kept = tuple(f"{git_dir}/" for git_dir in repositories if has_unpushed_commits(git_dir))
        large = [(p, s) for p, s in large if not p.startswith(kept)] if kept else large
        if not large:
            continue
        size = 0
        for path, stat in large:
            if not dry_run:
                try:
                    os.remove(path)
                except OSError as error:
                    log(f"kept {path}: {error}")
                    continue
            size += stat.st_blocks * 512
        total += size
        verb = "would delete" if dry_run else "deleted"
        log(f"{verb} {len(large)} files, {size / 2**20:.0f} MB, from {folder}")
    log(f"{'would free' if dry_run else 'freed'} {total / 2**30:.1f} GB")


main()
