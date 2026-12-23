#!/bin/sh
# Puts the focus back when Heeler moves it. Opening a finished chat on an iPhone or iPad
# marks it read by having Herdr focus it (agent.focus), which takes every Herdr window to
# that chat and the next keys typed there with it. The chat stays read once this returns.
#
# Herdr runs this on every focus change and doesn't say what caused one, but its log does:
# Heeler's requests have an uppercase UUID for an id, and Herdr's own CLI "cli:…". The tab
# to return to is the last one focused before the request. Anything focused since the
# request was chosen by a person and stays.
#
# In sh and awk since keys go to the wrong chat until this is done.
log=$(dirname "$HERDR_SOCKET_PATH")/herdr-server.log
now=$(date -u +%Y-%m-%dT%H:%M:%S)
tab=$(tail -c 60000 "$log" | awk -v now="$now" '
  function seconds(stamp) { return substr(stamp, 12, 2) * 3600 + substr(stamp, 15, 2) * 60 + substr(stamp, 18, 2) }
  / event="api.request.start" / && / method="agent.focus" / {
    asked = $0 ~ /request_id="[0-9A-F]+-[0-9A-F]+-[0-9A-F]+-[0-9A-F]+-[0-9A-F]+"/
    when = $1; back = last; since = 0
  }
  / event="tab.focus" / {
    match($0, / tab_id="[^"]+"/); last = substr($0, RSTART + 9, RLENGTH - 10); since++
  }
  END { if (asked && since == 1 && back != "" && back != last && seconds(now) - seconds(when) <= 3) print back }
')
[ -n "$tab" ] || exit 0
printf '{"id":"undo-heeler-focus","method":"tab.focus","params":{"tab_id":"%s"}}\n' "$tab" | nc -U -w 2 "$HERDR_SOCKET_PATH"
