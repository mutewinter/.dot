#!/usr/bin/env python3
"""PreToolUse hook on Bash: refuses pkill with an option after its pattern.

macOS pkill reads everything after the first pattern as more patterns, so
`pkill -f foo -u $USER` signals every process with the username anywhere in its
command line, which is nearly all of them. Linux's takes options in any order,
so this checks nothing there. Only a pkill the command runs directly is seen,
not one inside a quoted string or a heredoc. Anything this cannot parse runs.
"""
from __future__ import annotations

import json
import re
import shlex
import sys

PREFIXES = {"!", "command", "do", "elif", "else", "env", "exec", "if", "nohup", "sudo", "then", "time", "until", "while", "{"}
HEREDOC = re.compile(r"(<<-?\s*(['\"]?)(\w+)\2[^\n]*\n).*?^\t*\3[ \t]*$", re.S | re.M)
SIGNAL = re.compile(r"-(\d+|[A-Z][A-Z0-9]+)")
# The short options whose value is the rest of the word, or the next word.
TAKES_VALUE = "FGPUdgtu"


def commands_of(command: str) -> list[list[str]]:
    """The words of each simple command, split at the shell's separators."""
    command = HEREDOC.sub(r"\1", command).replace("\\\n", " ")
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|()\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    commands: list[list[str]] = [[]]
    for word in lexer:
        if word and set(word) <= set(";&|()\n"):
            commands.append([])
        else:
            commands[-1].append(word)
    return commands


def pkill_args(words: list[str]) -> list[str] | None:
    for i, word in enumerate(words):
        if word in PREFIXES or re.match(r"[A-Za-z_]\w*=", word):
            continue
        return words[i + 1 :] if word in ("pkill", "/usr/bin/pkill") else None
    return None


def late_option(args: list[str]) -> str | None:
    """The first option after the pattern, read the way macOS getopt does."""
    i = 1 if args and SIGNAL.fullmatch(args[0]) else 0
    while i < len(args) and args[i].startswith("-") and args[i] != "-":
        if args[i] == "--":
            return None
        value = next((n for n, letter in enumerate(args[i]) if n and letter in TAKES_VALUE), None)
        i += 2 if value == len(args[i]) - 1 else 1
    return next((arg for arg in args[i + 1 :] if re.match(r"-\w", arg)), None)


def main() -> None:
    if sys.platform != "darwin":
        return
    try:
        commands = commands_of(json.load(sys.stdin)["tool_input"]["command"])
        late = next(filter(None, (late_option(args) for args in map(pkill_args, commands) if args)), None)
    except Exception:
        return
    if not late:
        return
    json.dump(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": f"macOS pkill reads {late} here as another pattern, and so every word after it, so this can signal nearly every process on the computer. Put the options before the pattern: pkill -n -u \"$USER\" -f 'pattern'. For a process you started, kill its own PID instead.",
            }
        },
        sys.stdout,
    )


if __name__ == "__main__":
    main()
