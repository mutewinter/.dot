#!/usr/bin/env bash
# WorktreeCreate hook: put Claude Code worktrees under $WORKTREE_ROOT, which the
# shell sets only where the external drive is mounted. Falls back to the repo's
# own .claude/worktrees/ when it is unset or not writable. Reads the hook's JSON on stdin and prints the worktree's path,
# which is the only thing allowed on stdout.
set -euo pipefail

input=$(cat)
read_field() { python3 -c 'import json,sys; print(json.loads(sys.argv[1]).get(sys.argv[2]) or "")' "$input" "$1"; }
cwd=$(read_field cwd)
name=$(read_field name)
[[ -n "$name" ]] || { echo "worktree-on-t7: no name in hook input" >&2; exit 1; }

common=$(git -C "${cwd:-.}" rev-parse --path-format=absolute --git-common-dir)
repo=$(dirname "$common")

root=${WORKTREE_ROOT:-}
if [[ -n "$root" ]] && mkdir -p "$root" 2>/dev/null && [[ -w "$root" ]]; then
  dir="$root/$(basename "$repo")/$name"
else
  dir="$repo/.claude/worktrees/$name"
fi

if git -C "$repo" worktree list --porcelain | grep -qxF "worktree $dir"; then
  printf '%s\n' "$dir"
  exit 0
fi

mkdir -p "$(dirname "$dir")"
branch="worktree-$name"
if git -C "$repo" show-ref --verify --quiet "refs/heads/$branch"; then
  git -C "$repo" worktree add "$dir" "$branch" >&2
else
  git -C "$repo" worktree add -b "$branch" "$dir" HEAD >&2
fi
printf '%s\n' "$dir"
