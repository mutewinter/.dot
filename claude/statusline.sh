#!/usr/bin/env bash
# Claude Code status line: plan usage of every account this machine runs,
# e.g. "pile of turtles 7d 100% · old habit 5h 34% 7d 61%", in a fixed order.
# The session's own account is a pill filled with its color; the others show
# their name in that color and the numbers their own sessions last saved, with
# a window past its reset as 0%.
#
# An account is a config directory, keyed by its name without the leading dot
# ("claude", "claude-oh"). Each account's display name and colors come from the
# private folder's claude/statusline-accounts.json, e.g.
# {"claude-oh": {"name": "old habit", "pill": 26, "text": 75}}, where colors are
# ANSI 256-color indexes: "pill" fills the session's own account, "text" names
# the others. Any field an account lacks falls back to its key and gray.
input=$(cat)

config_dir=${CLAUDE_CONFIG_DIR:-$HOME/.claude}
key=$(basename "$config_dir")
key=${key#.}
cache="${XDG_CACHE_HOME:-$HOME/.cache}/claude-statusline"
private=${DOT_PRIVATE:-"$HOME/Library/Mobile Documents/com~apple~CloudDocs/Dotfiles"}
accounts="$private/claude/statusline-accounts.json"
[[ -f "$accounts" ]] || accounts=/dev/null

limits=$(jq -c '.rate_limits // empty' <<< "$input")
if [[ -n "$limits" ]]; then
  mkdir -p "$cache"
  tmp=$(mktemp "$cache/.$key.XXXXXX") && printf '%s\n' "$limits" > "$tmp" && mv "$tmp" "$cache/$key.json"
fi

shopt -s nullglob
saved=("$cache"/*.json)
jq -rn --arg key "$key" --argjson now "$(date +%s)" --slurpfile settings <(cat "$accounts" 2> /dev/null || echo '{}') '
  def usage($w; $label):
    if $w == null then empty
    elif ($w.resets_at // 0) < $now and $w.resets_at != null then "\($label) 0%"
    else "\($label) \($w.used_percentage | round)%" end;
  def setting($k): $settings[0][$k] // {};
  def name($k): setting($k).name // $k;
  def numbers($limits): [usage($limits.five_hour; "5h"), usage($limits.seven_day; "7d")] | join(" ");
  def color($k): {pill: 240, text: 250} + setting($k);
  def tag($k):
    if $k == $key then "\u001b[1;97;48;5;\(color($k).pill)m \(name($k)) \u001b[0m"
    else "\u001b[38;5;\(color($k).text)m\(name($k))\u001b[39m" end;
  [inputs | {key: (input_filename | split("/") | last | rtrimstr(".json")), limits: .}]
  | if any(.key == $key) then . else . + [{key: $key, limits: {}}] end
  | sort_by(.key)
  | map(tag(.key) + (numbers(.limits) | if . == "" then "" else " " + . end))
  | join(" · ")
' "${saved[@]}"
