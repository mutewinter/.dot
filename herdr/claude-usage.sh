#!/bin/sh
# How much of its plan each Claude account has used, e.g. "🐢42% 🔵26%", for the status
# under a space in Herdr's sidebar (./plugins/agent-tabs/space-status.py), from the numbers
# ../claude/usage-poll.sh and ../claude/statusline.sh save. Of an account's
# windows (five hours, seven days) it shows the one closest to its limit, and a
# window past its reset counts as 0%. Prints nothing until an account has numbers.
#
# An account's symbol is "mark" in the private folder's
# claude/statusline-accounts.json, or "usage_mark" for one whose chats carry no
# mark in the sidebar. The symbols are emoji because Herdr takes no color here.
PATH="/opt/homebrew/bin:$PATH"
private=${DOT_PRIVATE:-"$HOME/Library/Mobile Documents/com~apple~CloudDocs/Dotfiles"}
cache="${XDG_CACHE_HOME:-$HOME/.cache}/claude-statusline"

for key in $(ls "$cache" 2> /dev/null | sed -n 's/\.json$//p' | sort); do
  account=$(jq -c --arg key "$key" '.[$key] // {}' "$private/claude/statusline-accounts.json" 2> /dev/null)
  jq -r --arg key "$key" --argjson account "${account:-{\}}" --argjson now "$(date +%s)" '
    [.five_hour, .seven_day | values | if (.resets_at // $now) < $now then 0 else .used_percentage end]
    | select(length > 0)
    | ($account | .mark // .usage_mark // "\(.name // $key) ") + "\(max | round)%"' "$cache/$key.json"
done | paste -sd ' ' -
