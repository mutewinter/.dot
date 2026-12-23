#!/usr/bin/env bash
# Claude Code status line: CI the session is waiting on and, outside Herdr, plan
# usage of every account this machine runs, e.g.
# "pile of turtles 7d 100% · old habit 5h 34% 7d 61%", in a fixed order. Herdr
# shows usage once in its sidebar (../herdr/claude-usage.sh), and Claude Code
# drops the line when this prints nothing, which leaves it to the chat.
# The session's own account is a pill filled with its color; the others show
# their name in that color and the numbers their own sessions last saved, with
# a window past its reset as 0%.
#
# An account is a config directory, keyed by its name without the leading dot
# ("claude", "claude-oh"). Each account's display name and colors come from the
# private folder's claude/statusline-accounts.json, e.g.
# {"claude-oh": {"name": "old habit", "pill": 26, "text": 75}}, where colors are
# ANSI 256-color indexes: "pill" fills the session's own account, "text" names
# the others. Any field an account lacks falls back to its key and gray. "mark" is
# for ../herdr/plugins/agent-tabs, which shows it after the title of a chat on
# that account, and "usage_mark" for the usage in its sidebar.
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
  # Temp files left by a run cut off before its mv.
  find "$cache" -maxdepth 1 -type f -name '.*' -mmin +1 -delete 2> /dev/null
  # An idle session keeps handing over the numbers of its last request, so a
  # window is saved only when it is a later one or has more used than the saved
  # one. Reset times of one window can differ by a second.
  saved_limits=$(jq -c . "$cache/$key.json" 2> /dev/null)
  newest=$(jq -c --argjson saved "${saved_limits:-{\}}" '
    def newer($a; $b):
      if $a == null or $b == null then $a // $b
      elif (($a.resets_at // 0) - ($b.resets_at // 0) | fabs) > 60 then [$a, $b] | max_by(.resets_at // 0)
      else [$b, $a] | max_by(.used_percentage) end;
    . as $new
    | reduce (($new + $saved) | keys_unsorted[]) as $w ({}; .[$w] = newer($new[$w]; $saved[$w]))' <<< "$limits")
  if [[ -n "$newest" && "$newest" != "$saved_limits" ]]; then
    tmp=$(mktemp "$cache/.$key.XXXXXX") && printf '%s\n' "$newest" > "$tmp" && mv "$tmp" "$cache/$key.json"
  fi
fi

# CI a background task of this session is waiting on (a repo's
# `scripts/ci-state.ts --after <sha>`), so the session isn't closed before it
# reports: "⏳ CI 8ef6deb9b 6m · ".
waiting=$(ps -axo pid=,ppid=,etime=,args= | awk -v self=$$ '
  function minutes(t,   p, n) {
    n = split(t, p, /[-:]/)
    return n == 4 ? p[1] * 1440 + p[2] * 60 + p[3] : n == 3 ? p[1] * 60 + p[2] : p[1] + 0
  }
  {
    parent[$1] = $2
    split($4, word, "/")
    name[$1] = word[length(word)]
    if (name[$1] == "node" && $0 ~ /ci-state\.ts .*--after /) {
      watch[$1] = $NF
      waited[$1] = minutes($3)
    }
  }
  END {
    session = self
    while (session > 1 && name[session] != "claude") session = parent[session]
    if (name[session] != "claude") exit
    for (pid in watch) {
      for (p = pid; p > 1 && p != session; p = parent[p]) {}
      if (p == session) printf "⏳ CI %s %dm · ", substr(watch[pid], 1, 9), waited[pid]
    }
  }')
if [[ -n "$HERDR_PANE_ID" ]]; then
  printf '%s' "${waiting% · }"
  exit
fi
printf '%s' "$waiting"

shopt -s nullglob
saved=("$cache"/*.json)
# Seconds since each saved file was written, by key, for the age shown after
# another account's numbers once they are 15 minutes old: "old habit 7d 61% ·3h".
ages=$(for f in "${saved[@]}"; do k=${f##*/}; printf '%s %s\n' "${k%.json}" "$(stat -f %m "$f")"; done \
  | jq -Rn --argjson now "$(date +%s)" '[inputs | split(" ") | {key: .[0], value: ($now - (.[1] | tonumber))}] | from_entries')
jq -rn --arg key "$key" --argjson now "$(date +%s)" --argjson ages "${ages:-{\}}" --slurpfile settings <(cat "$accounts" 2> /dev/null || echo '{}') '
  def usage($w; $label):
    if $w == null then empty
    elif ($w.resets_at // 0) < $now and $w.resets_at != null then "\($label) 0%"
    else "\($label) \($w.used_percentage | round)%" end;
  def setting($k): $settings[0][$k] // {};
  def name($k): setting($k).name // $k;
  def numbers($limits): [usage($limits.five_hour; "5h"), usage($limits.seven_day; "7d")] | join(" ");
  def age($k):
    ($ages[$k] // 0) as $s
    | if $k == $key or $s < 900 then ""
      elif $s < 3600 then "\($s / 60 | floor)m"
      elif $s < 172800 then "\($s / 3600 | floor)h"
      else "\($s / 86400 | floor)d" end
    | if . == "" then "" else " \u001b[2m·\(.)\u001b[22m" end;
  def color($k): {pill: 240, text: 250} + setting($k);
  def tag($k):
    if $k == $key then "\u001b[1;97;48;5;\(color($k).pill)m \(name($k)) \u001b[0m"
    else "\u001b[38;5;\(color($k).text)m\(name($k))\u001b[39m" end;
  [inputs | {key: (input_filename | split("/") | last | rtrimstr(".json")), limits: .}]
  | if any(.key == $key) then . else . + [{key: $key, limits: {}}] end
  | sort_by(.key)
  | map(tag(.key) + (numbers(.limits) | if . == "" then "" else " " + . end) + age(.key))
  | join(" · ")
' "${saved[@]}"
