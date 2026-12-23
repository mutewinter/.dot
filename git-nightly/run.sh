#!/bin/bash
# Nightly care for the git repositories under ~/code:
#
# 1. Copies commits that are on no remote to private iCloud, one small bundle
#    per repository: branches, stashes and detached worktrees. It pushes nothing
#    and leaves uncommitted files out. To restore into a clone that has the
#    remote's commits:  git fetch <file>.bundle 'refs/*:refs/restored/*'
# 2. Watches git's own cleanup. Git skips it without a word while
#    maintenance.lock exists, and a crash leaves that file behind for good. A
#    lock over a day old that no process holds is removed, and a repository
#    whose loose objects pile up anyway is reported.
#
# Posts a notification for a removed lock, a pile-up or a failed copy.
#
#   GIT_NIGHTLY_CODE, GIT_NIGHTLY_OUT   move the folders (testing)
#   GIT_NIGHTLY_PRINT=1                 print notifications in place of posting
set -u
export PATH="/opt/homebrew/bin:$PATH"
CODE="${GIT_NIGHTLY_CODE:-$HOME/code}"
OUT="${GIT_NIGHTLY_OUT:-$HOME/Library/Mobile Documents/com~apple~CloudDocs/Backup/git-unpushed}"
# Git packs loose objects at about 6,700 by itself.
LOOSE_LIMIT=50000

log() { echo "$(date '+%F %T') $*"; }

notify() {
  log "notified: $1 | $2"
  if [ -n "${GIT_NIGHTLY_PRINT:-}" ]; then
    echo "NOTIFY: $1 | $2"
  else
    osascript -e 'on run argv' -e 'display notification (item 2 of argv) with title (item 1 of argv)' -e 'end run' "$1" "$2"
  fi
}

# Bundles from a throwaway repository that borrows this one's objects, so the
# names given to stashes and detached worktrees never appear in the real one.
copy_unpushed() {
  local repo="$1" git_dir="$2" file="$3" tmp refs sha i=0
  tmp="$(mktemp -d)" || return 1
  git init -q --bare "$tmp/r.git" || return 1
  echo "$git_dir/objects" > "$tmp/r.git/objects/info/alternates"
  # Where a shallow clone's history stops.
  [ -f "$git_dir/shallow" ] && cp "$git_dir/shallow" "$tmp/r.git/shallow"
  {
    git -C "$repo" for-each-ref --format='create %(refname) %(objectname)' refs/heads refs/remotes | grep -v '/HEAD '
    while read -r sha; do
      echo "create refs/stashes/$i $sha"
      i=$((i + 1))
    done < <(git -C "$repo" stash list --format=%H)
    git -C "$repo" worktree list --porcelain | awk '
      /^HEAD / { head = $2 }
      /^detached$/ && !(head in seen) { seen[head] = 1; print "create refs/detached/" head " " head }'
  } | git -C "$tmp/r.git" update-ref --stdin || { rm -rf "$tmp"; return 1; }

  local unpushed
  unpushed="$(git -C "$tmp/r.git" rev-list --count --all --not --remotes)" || { rm -rf "$tmp"; return 1; }
  if [ "$unpushed" -eq 0 ]; then
    rm -rf "$tmp"
    return 0
  fi
  # Unchanged refs mean an unchanged bundle, which iCloud then has no reason to
  # upload again.
  refs="$(git -C "$tmp/r.git" for-each-ref | shasum | cut -d' ' -f1)"
  if [ -f "$file" ] && [ "$(cat "$file.refs" 2>/dev/null)" = "$refs" ]; then
    rm -rf "$tmp"
    return 0
  fi
  git -C "$tmp/r.git" bundle create -q "$tmp/new.bundle" \
    --glob=refs/heads --glob=refs/stashes --glob=refs/detached --not --remotes 2>"$tmp/error" &&
    git -C "$tmp/r.git" bundle verify -q "$tmp/new.bundle" 2>>"$tmp/error" &&
    mv -f "$tmp/new.bundle" "$file" && echo "$refs" > "$file.refs"
  local status=$?
  [ "$status" -eq 0 ] || cat "$tmp/error"
  rm -rf "$tmp"
  return "$status"
}

mkdir -p "$OUT" || { notify "Git backup failed" "Could not write to iCloud's Backup folder."; exit 1; }
failed="" repos=0
while read -r git_dir; do
  repo="${git_dir%/.git}"
  name="${repo#"$CODE"/}"
  repos=$((repos + 1))

  lock="$git_dir/objects/maintenance.lock"
  if [ -n "$(find "$lock" -mmin +1440 2>/dev/null)" ] && ! lsof "$lock" >/dev/null 2>&1; then
    since="$(date -r "$lock" '+%b %-d')"
    rm -f "$lock" && notify "Git cleanup was stuck" "$name had a leftover lock from $since. It is removed, and cleanup resumes by itself."
  fi
  loose="$(git -C "$repo" count-objects | cut -d' ' -f1)"
  [ "${loose:-0}" -gt "$LOOSE_LIMIT" ] &&
    notify "Git is slowing down" "$name has $loose loose objects. Run git gc there."

  copy_unpushed "$repo" "$git_dir" "$OUT/${name//\//--}.bundle" || failed="$failed $name"
done < <(find "$CODE" -maxdepth 4 -name node_modules -prune -o -name .git -type d -print 2>/dev/null)

[ -n "$failed" ] && notify "Git backup failed" "Not copied:$failed. See ~/Library/Logs/git-nightly.log."
log "done, $repos repositories, $(du -sh "$OUT" | cut -f1)"
