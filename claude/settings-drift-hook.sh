#!/usr/bin/env bash
# SessionStart hook for this repo: warns when ~/.claude/settings.json differs
# from what merge-settings.sh would build, so a change made in /config is
# noticed before the next merge overwrites it or it stays on one machine.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
report=$("$here/merge-settings.sh" --check 2>&1) || true
[[ "$report" == *"settings: up to date"* ]] && exit 0

jq -n --arg diff "$report" '{
  systemMessage: "Claude settings drift: ~/.claude/settings.json differs from the dotfiles layers. Run claude/merge-settings.sh --check to see it.",
  hookSpecificOutput: {
    hookEventName: "SessionStart",
    additionalContext: ("~/.claude/settings.json differs from what claude/merge-settings.sh would build (lines marked < are live, > are the merge result). Tell the user, and ask whether each difference should go into a layer or be overwritten by a merge:\n" + $diff)
  }
}'
