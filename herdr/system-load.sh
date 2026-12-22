#!/bin/sh
# Herdr tab bar entry (ui.tab_bar_right in ./config.toml): CPU, memory and the
# space left on the internal disk, in that order and unlabeled, since the tabs
# need the width. CPU is a dot chart of recent samples, two to a character, and
# memory one upright bar, each followed by its percentage.
#
# CPU sums each process's ps share over the core count, a decayed average that
# costs a few milliseconds where top needs a one-second sample. Memory is
# Activity Monitor's "Memory Used": app memory (anonymous minus purgeable) plus
# wired plus compressed, over installed RAM. Disk is in 1024-based GB, the same
# reading ../low-disk/check.sh alerts on.

history="${TMPDIR:-/tmp}/herdr-system-load-cpu"
samples=10

cpu=$(ps -A -o %cpu= | awk -v n="$(sysctl -n hw.ncpu)" '{s+=$1} END {v=s/n; if (v>100) v=100; printf "%d", v}')
mem=$(vm_stat | awk -v t="$(sysctl -n hw.memsize)" '
  /page size/ {p=$8} /^Anonymous/ {a=$3} /^Pages purgeable/ {g=$3}
  /^Pages wired/ {w=$4} /occupied by compressor/ {z=$5}
  END {printf "%d", (a-g+w+z)*p*100/t}')

disk=$(df -k /System/Volumes/Data | awk 'NR==2 {printf "%d", $4/1048576}')

recent=$( { cat "$history" 2>/dev/null; echo "$cpu"; } | tail -n "$samples")
printf '%s\n' "$recent" > "$history"

# Braille dots 7 3 2 1 climb the left column of a character and 8 6 5 4 the right,
# so each half is one sample drawn one to four dots high.
printf '%s\n' "$recent" | python3 -c '
import sys
cpu = [int(line) for line in sys.stdin]
mem, disk = int(sys.argv[1]), sys.argv[2]
left, right = (0x40, 0x44, 0x46, 0x47), (0x80, 0xA0, 0xB0, 0xB8)
height = lambda percent: min(3, percent * 4 // 100)
even = [0] * (len(cpu) % 2) + cpu
chart = "".join(chr(0x2800 + left[height(a)] + right[height(b)]) for a, b in zip(even[::2], even[1::2]))
print(f"{chart} {cpu[-1]} {chr(0x2581 + min(7, mem * 8 // 100))}{mem} {disk}G")
' "$mem" "$disk"
