#!/bin/sh
# Herdr tab bar entry (ui.tab_bar_right in ./config.toml): CPU, memory and the
# space left on the internal disk, in that order and unlabeled, since the tabs
# need the width. CPU and memory are each one upright bar and a percentage.
#
# CPU sums each process's ps share over the core count, a decayed average that
# costs a few milliseconds where top needs a one-second sample. Memory is
# Activity Monitor's "Memory Used": app memory (anonymous minus purgeable) plus
# wired plus compressed, over installed RAM. Disk is in 1024-based GB, the same
# reading ../low-disk/check.sh alerts on.

cpu=$(ps -A -o %cpu= | awk -v n="$(sysctl -n hw.ncpu)" '{s+=$1} END {v=s/n; if (v>100) v=100; printf "%d", v}')
mem=$(vm_stat | awk -v t="$(sysctl -n hw.memsize)" '
  /page size/ {p=$8} /^Anonymous/ {a=$3} /^Pages purgeable/ {g=$3}
  /^Pages wired/ {w=$4} /occupied by compressor/ {z=$5}
  END {printf "%d", (a-g+w+z)*p*100/t}')

disk=$(df -k /System/Volumes/Data | awk 'NR==2 {printf "%d", $4/1048576}')

awk -v c="$cpu" -v m="$mem" -v d="$disk" '
  function bar(v, i) {i=int(v*8/100)+1; if (i>8) i=8; return eighths[i]}
  BEGIN {split("▁ ▂ ▃ ▄ ▅ ▆ ▇ █", eighths, " "); printf "%s%d %s%d %dG\n", bar(c), c, bar(m), m, d}'
