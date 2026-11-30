#!/usr/bin/env bash
# Builds ~/.claude/settings.json by deep-merging, each layer over the one before:
#
#   1. the file as it is, so what Claude Code writes there itself and no layer
#      sets (effort levels, a plugin toggled in /plugin) stays as it was
#   2. claude/settings.json beside this script: every machine, public
#   3. $DOT_PRIVATE/claude/settings.private.json: every machine, private
#   4. $DOT_PRIVATE/claude/settings.<LocalHostName>.json: this machine only
#
# The file is a real file, not a link into this repo, since Claude Code
# replaces it whole when it writes. A layer's array (one hook event's list)
# replaces the one below it. A key a layer stops setting stays in the file
# until it is removed by hand.
#
#   merge-settings.sh          write the merged file
#   merge-settings.sh --check  show what a merge would change, writing nothing
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
private=${DOT_PRIVATE:-"$HOME/Library/Mobile Documents/com~apple~CloudDocs/Dotfiles"}
machine=$(scutil --get LocalHostName 2> /dev/null || hostname -s)
live="$HOME/.claude/settings.json"

layers=("$here/settings.json")
for layer in "$private/claude/settings.private.json" "$private/claude/settings.$machine.json"; do
  [[ -f "$layer" ]] && layers+=("$layer")
done

current='{}'
[[ -f "$live" ]] && current=$(cat "$live")
merged=$(jq --indent 2 -s 'reduce .[] as $layer ({}; . * $layer)' <(printf '%s' "$current") "${layers[@]}")

if [[ "${1:-}" == --check ]]; then
  diff <(jq -S . <<< "$current") <(jq -S . <<< "$merged") && echo "settings: up to date (${#layers[@]} layers)"
  exit 0
fi

mkdir -p "$(dirname "$live")"
# An earlier install linked the file into this repo; writing through that link
# would put every layer, private ones included, into the repo's copy.
[[ -L "$live" ]] && rm "$live"
printf '%s\n' "$merged" > "$live.tmp" && mv "$live.tmp" "$live"
echo "settings: merged ${#layers[@]} layers into $live"
