#!/usr/bin/env python3
"""PreToolUse hook on Bash: fixes or refuses rg with -r in a short-flag cluster.

rg's -r is --replace, so `rg -rn foo` prints every match rewritten to "n"
while looking like a search. A cluster with other flags (`-rn`, `-rni`) is
rewritten without the r, since rg is already recursive, and the command runs
through the normal permission flow. A lone `-r` followed by a capture (`$1`) is
a real replace and runs. Any other lone `-r` is refused, since it swallows the
search pattern: a real replace spells --replace. Anything this cannot parse runs.
"""
from __future__ import annotations

import json
import re
import shlex
import sys

CONTROL = {";", "&&", "||", "|", "&", "(", ")", "\n", "|&"}
CLUSTER = re.compile(r"-[A-Za-z]*r[A-Za-z]*")
CAPTURE = re.compile(r"\$(\w|\{)")


def words_of(command: str) -> list[str]:
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|()")
    lexer.whitespace_split = True
    lexer.commenters = ""
    return list(lexer)


def replaces_with_capture(words: list[str], i: int) -> bool:
    return words[i].endswith("r") and i + 1 < len(words) and bool(CAPTURE.search(words[i + 1]))


def rg_flags(words: list[str]) -> list[int]:
    """Indexes of the words that are an rg short-flag cluster holding r."""
    found = []
    at_start = True
    in_rg = False
    for i, word in enumerate(words):
        if word in CONTROL or set(word) <= set(";&|()"):
            at_start, in_rg = True, False
            continue
        if at_start:
            if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", word) or word in ("xargs", "sudo", "time", "command", "exec"):
                continue
            in_rg = word == "rg" or word.endswith("/rg")
            at_start = False
            continue
        if in_rg:
            if word == "--":
                in_rg = False
            elif CLUSTER.fullmatch(word) and not replaces_with_capture(words, i):
                found.append(i)
    return found


def without_r(flag: str) -> str:
    return flag[0] + flag[1:].replace("r", "")


def rewritten(command: str, words: list[str], flagged: list[int]) -> str | None:
    """The command with r dropped from each flagged cluster, or None when the
    raw text can't be changed so that only those words change."""
    expected = list(words)
    new = command
    for i in flagged:
        expected[i] = without_r(words[i])
        bounded = re.compile(r"(?<![^\s;&|(])" + re.escape(words[i]) + r"(?![^\s;&|)])")
        new = bounded.sub(expected[i], new, count=1)
    try:
        return new if words_of(new) == expected else None
    except ValueError:
        return None


def main() -> None:
    try:
        tool_input = json.load(sys.stdin)["tool_input"]
        command = tool_input["command"]
        words = words_of(command)
        flagged = rg_flags(words)
    except Exception:
        return
    if not flagged:
        return
    fixed = None if any(words[i] == "-r" for i in flagged) else rewritten(command, words, flagged)
    if fixed is not None:
        output = {
            "hookEventName": "PreToolUse",
            "updatedInput": {**tool_input, "command": fixed},
            "additionalContext": "Dropped the r from rg's flags: -r is --replace, and rg is already recursive. For a real replace, spell out --replace.",
        }
    else:
        output = {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": 'rg -r means --replace, so -rn prints every match rewritten to "n". rg is already recursive: drop the r (rg -n). For a real replace, spell out --replace.',
        }
    json.dump({"hookSpecificOutput": output}, sys.stdout)


if __name__ == "__main__":
    main()
