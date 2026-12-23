#!/usr/bin/env bash
# UserPromptSubmit / PostToolUse hook: tells the agent when this Mac is close to
# running out of memory, so many sessions at once stop starting heavy work into
# a machine that is about to swap itself down.
#
# One line of additionalContext when memory turns critical, and one when it has
# been fine for five minutes; silent otherwise. Ordinary pressure comes and goes
# within a minute, so it is not worth a note. Reads only sysctl, so it costs a
# few ms per call.
#
#   PRESSURE_NOTE_FAKE="<level> <free%> <swap GB>"  overrides the readings (testing)
#   PRESSURE_NOTE_NOW=<epoch seconds>               overrides the time (testing)
set -uo pipefail

input=$(cat)
# A subagent shares its parent's session id, so it is told apart by its agent id.
session=$(jq -r '[.session_id // "unknown", .agent_id // empty] | join(".")' <<< "$input" 2> /dev/null)
event=$(jq -r '.hook_event_name // "PostToolUse"' <<< "$input" 2> /dev/null)

if [[ -n "${PRESSURE_NOTE_FAKE:-}" ]]; then
  read -r level free swap_gb <<< "$PRESSURE_NOTE_FAKE"
else
  level=$(sysctl -n kern.memorystatus_vm_pressure_level)
  free=$(sysctl -n kern.memorystatus_level)
  swap_mb=$(sysctl -n vm.swapusage | sed -E 's/.*used = ([0-9.]+)M.*/\1/')
  swap_gb=$(awk -v m="$swap_mb" 'BEGIN { printf "%.1f", m / 1024 }')
fi

# Thresholds from a near-crash on a 36 GB Mac: 18% free, swap at 40% of RAM.
# Swap is measured against RAM because macOS grows the swap total as it fills.
ram_gb=$(($(sysctl -n hw.memsize) / 1073741824))
swap_over() { awk -v s="$swap_gb" -v r="$ram_gb" -v p="$1" 'BEGIN { exit !(s >= r * p) }'; }
band=normal
if ((level >= 4 || free < 15)) || swap_over 0.40; then
  band=critical
fi

state_dir="${TMPDIR:-/tmp}/claude-memory-pressure"
mkdir -p "$state_dir"
state="$state_dir/$session"
# The band last noted, and when memory was last critical.
last=normal since=0
[[ -f "$state" ]] && read -r last since < "$state"
now=${PRESSURE_NOTE_NOW:-$(date +%s)}
if [[ "$band" == critical ]]; then
  echo "critical $now" > "$state"
  [[ "$last" == critical ]] && exit 0
else
  [[ "$last" == normal ]] && exit 0
  ((now - ${since:-0} < 300)) && exit 0
  echo normal > "$state"
fi

readings="${free}% free, swap ${swap_gb} GB"
if [[ "$band" == normal ]]; then
  note="Machine memory back to normal (${readings}). Heavy checks are fine again, one at a time."
else
  # The heavy runs now going, by the checkout they run in.
  heavy=$(ps -Ao args= | awk '
    /awk/ { next }
    {
      tool = ""
      if (/vitest\.mjs/) tool = "vitest"
      else if (/tsgolint/) tool = "type-aware lint"
      else if (/typescript-darwin|\/tsc( |$)/) tool = "tsc"
      else if (/electron-vite/) tool = "app build"
      else if (/swift-build/) tool = "swift-build"
      else if (/QEMULauncher/) { count["a UTM VM"]++; next }
      if (tool == "") next
      where = "a checkout"
      if (match($0, /worktrees\/[^\/]+\/[^\/]+/)) {
        where = substr($0, RSTART, RLENGTH); sub(/.*\//, "", where)
      } else if (match($0, /\/code\/[^\/]+\/[^\/ ]+/)) {
        where = substr($0, RSTART, RLENGTH); sub(/.*\//, "", where)
      }
      count[tool " in " where]++
    }
    END { for (k in count) { printf "%s%s%s", sep, k, (count[k] > 1 ? " x" count[k] : ""); sep = ", " } }')
  note="Machine memory critical (${readings}); the Mac is close to failing. Start no tests, type checks, builds, app instances or subagents until a note says memory is back to normal; finish with edits and reading."
  [[ -n "$heavy" ]] && note="$note Heavy runs now: ${heavy}."
fi

jq -n --arg event "$event" --arg note "$note" \
  '{hookSpecificOutput: {hookEventName: $event, additionalContext: $note}}'
