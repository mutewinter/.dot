#!/usr/bin/env python3
"""PreToolUse hook on Bash: refuses rg with -r in a short-flag cluster.

rg's -r is --replace, so `rg -rn foo` prints every match rewritten to "n"
while looking like a search. A real replace spells --replace. Anything this
cannot parse runs.
"""
import json
import re
import shlex
import sys

CONTROL = {";", "&&", "||", "|", "&", "(", ")", "\n", "|&"}


def refused(command: str) -> bool:
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|()")
    lexer.whitespace_split = True
    lexer.commenters = ""
    words = list(lexer)
    at_start = True
    in_rg = False
    for word in words:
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
            elif re.fullmatch(r"-[A-Za-z]*r[A-Za-z]*", word):
                return True
    return False


def main() -> None:
    try:
        command = json.load(sys.stdin)["tool_input"]["command"]
        if not refused(command):
            return
    except Exception:
        return
    json.dump(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": "rg -r means --replace, so -rn prints every match rewritten to \"n\". rg is already recursive: drop the r (rg -n). For a real replace, spell out --replace.",
            }
        },
        sys.stdout,
    )


if __name__ == "__main__":
    main()
