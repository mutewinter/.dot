#!/bin/bash
# Posts a notification when free space on the internal disk falls under 40 GB,
# and again under 20 GB, then at most once a day while it stays low. A threshold
# re-arms once free space is 5 GB past it. Only notifies: it deletes nothing.
#
# Reading free space is one df call. Once a day it also sizes a few folders
# known to grow (about a minute), so the message can name what grew most in the
# past week.
#
# To test without waiting for a full disk, fake the reading. A faked run sizes
# no folders and keeps its own alert state, so it can't use up a real alert:
#   LOW_DISK_FREE_GB=35 low-disk/check.sh
# LOW_DISK_NOW (epoch seconds) fakes the time, LOW_DISK_STATE moves the state
# folder, and LOW_DISK_PRINT=1 prints the notification in place of posting it.
set -u
MARGIN=5
DAY=86400
now="${LOW_DISK_NOW:-$(date +%s)}"
state="${LOW_DISK_STATE:-$HOME/.local/state/low-disk}"
sizes="$state/sizes.tsv"
alert="$state/alert${LOW_DISK_FREE_GB:+-faked}"
mkdir -p "$state"

log() { echo "$(date '+%F %T') $*"; }

# Sizes in GB here are 1024-based, as in df -h.
free="${LOW_DISK_FREE_GB:-$(df -k /System/Volumes/Data | awk 'NR == 2 { print int($4 / 1048576) }')}"
case "$free" in '' | *[!0-9]*) log "could not read free space: '$free'"; exit 1 ;; esac

# Appends "time, KB, name" for the given paths together. The alarm ends a du
# that hangs, which leaves the folder out of that day's sizes.
record_size() {
  local name="$1" kb
  shift
  [ -e "$1" ] || return 0
  kb="$(perl -e 'alarm 300; exec @ARGV' du -skxc "$@" 2>/dev/null | awk '$2 == "total" { print $1 }')"
  [ -n "$kb" ] && printf '%s\t%s\t%s\n' "$now" "$kb" "$name" >> "$sizes"
}

last_sized="$(tail -n 1 "$sizes" 2>/dev/null | cut -f1)"
if [ -z "${LOW_DISK_FREE_GB:-}" ] && [ $((now - ${last_sized:-0})) -ge $DAY ]; then
  if [ -f "$sizes" ]; then
    awk -F '\t' -v since=$((now - 7 * DAY)) '$1 >= since' "$sizes" > "$sizes.tmp" && mv "$sizes.tmp" "$sizes"
  fi
  record_size "/private/tmp/claude-$(id -u)" "/private/tmp/claude-$(id -u)"
  record_size "CoreSimulator" "$HOME/Library/Developer/CoreSimulator"
  record_size "~/Library/Caches" "$HOME/Library/Caches"
  record_size "Instrument eval results" "$HOME/code/instrument/instrument/packages/workspace/eval-results.local"
  record_size "Instrument app data" "$HOME/Library/Application Support/Instrument"*
  record_size "~/.claude" "$HOME/.claude"
  log "sized folders"
fi

# "<GB> <time of the first size> <name>" for the folder that grew most between
# its first and latest recorded sizes, or nothing under 1 GB. A folder missing from
# the latest sizing is left out.
growth() {
  [ -f "$sizes" ] || return 0
  awk -F '\t' '
    !($3 in first) { first[$3] = $2; at[$3] = $1 }
    { latest[$3] = $2; sized[$3] = $1; last = $1 }
    END {
      for (name in first) {
        grew = latest[name] - first[name]
        if (sized[name] == last && grew > most) { most = grew; top = name }
      }
      if (most >= 1048576) print int(most / 1048576), at[top], top
    }' "$sizes"
}

notify() {
  local title="$1" body="$2"
  if [ -n "${LOW_DISK_PRINT:-}" ]; then
    echo "NOTIFY: $title | $body"
  else
    osascript -e 'on run argv' -e 'display notification (item 2 of argv) with title (item 1 of argv)' -e 'end run' "$title" "$body"
  fi
}

# The threshold last alerted on (0 when none) and when.
level=0 notified=0
[ -f "$alert" ] && read -r level notified < "$alert"

if [ "$free" -lt 20 ] || { [ "$level" -eq 20 ] && [ "$free" -lt $((20 + MARGIN)) ]; }; then
  current=20
elif [ "$free" -lt 40 ] || { [ "$level" -ne 0 ] && [ "$free" -lt $((40 + MARGIN)) ]; }; then
  current=40
else
  current=0
fi

due=
if [ "$current" -ne 0 ]; then
  if [ "$level" -eq 0 ] || [ "$current" -lt "$level" ]; then
    due=1
  elif [ "$free" -lt 40 ] && [ $((now - notified)) -ge $DAY ]; then
    due=1
  fi
fi

if [ -n "$due" ]; then
  title="Disk space is low"
  [ "$free" -lt 20 ] && title="Disk space is very low"
  body="$free GB free."
  read -r grew since name <<< "$(growth)"
  [ -n "$name" ] && body="$body Grew most since $(date -r "$since" '+%b %-d'): $name, up $grew GB."
  # A notification that fails to post is not recorded, so the next run retries.
  notify "$title" "$body" || { log "$free GB free, notification failed"; exit 1; }
  notified="$now"
  log "$free GB free, notified: $title | $body"
else
  log "$free GB free"
fi
echo "$current $notified" > "$alert"
