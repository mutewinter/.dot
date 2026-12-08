#!/bin/sh
# Herdr tab bar entry (ui.tab_bar_right in ./config.toml): CPU as a sparkline of
# recent samples, then memory as one upright bar, each followed by its percentage.
#
# CPU sums each process's ps share over the core count, a decayed average that
# costs a few milliseconds where top needs a one-second sample. Memory is
# Activity Monitor's "Memory Used": app memory (anonymous minus purgeable) plus
# wired plus compressed, over installed RAM.

history="${TMPDIR:-/tmp}/herdr-system-load-cpu"
samples=10

cpu=$(ps -A -o %cpu= | awk -v n="$(sysctl -n hw.ncpu)" '{s+=$1} END {v=s/n; if (v>100) v=100; printf "%d", v}')
mem=$(vm_stat | awk -v t="$(sysctl -n hw.memsize)" '
  /page size/ {p=$8} /^Anonymous/ {a=$3} /^Pages purgeable/ {g=$3}
  /^Pages wired/ {w=$4} /occupied by compressor/ {z=$5}
  END {printf "%d", (a-g+w+z)*p*100/t}')

recent=$( { cat "$history" 2>/dev/null; echo "$cpu"; } | tail -n "$samples")
printf '%s\n' "$recent" > "$history"

sparkline=$(printf '%s\n' "$recent" | awk '
  BEGIN {split("▁ ▂ ▃ ▄ ▅ ▆ ▇ █", bar, " ")}
  {i=int($1*8/100)+1; if (i>8) i=8; printf "%s", bar[i]}')

# One upright bar, the same eighths the sparkline uses.
bar=$(awk -v m="$mem" 'BEGIN {
  split("▁ ▂ ▃ ▄ ▅ ▆ ▇ █", bar, " "); i=int(m*8/100)+1; if (i>8) i=8; printf "%s", bar[i]}')

printf 'cpu %s %d%%  mem %s %d%%\n' "$sparkline" "$cpu" "$bar" "$mem"
