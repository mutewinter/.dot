#!/bin/sh
# Memory, the space left on the internal disk, and CPU, for the status under a space in
# Herdr's sidebar (./plugins/agent-tabs/space-status.sh), unlabeled since it is narrow:
# "🟢53% 39G 27 ⣠⣄⣠⣄⣠". CPU is its percentage and a dot chart of recent samples, two to
# a character.
#
# CPU sums each process's ps share over the core count, a decayed average that
# costs a few milliseconds where top needs a one-second sample. Disk is in
# 1024-based GB, the same reading ../low-disk/check.sh alerts on.
#
# Memory is the share macOS counts as available, as `memory_pressure -Q` prints
# it, behind a dot for macOS's own pressure level: green normal, yellow warning,
# red critical. Activity Monitor's "Memory Used" reads high on a healthy Mac. The
# dot is an emoji because Herdr takes no color here.

history="${TMPDIR:-/tmp}/herdr-system-load-cpu"
samples=10

cpu=$(ps -A -o %cpu= | awk -v n="$(sysctl -n hw.ncpu)" '{s+=$1} END {v=s/n; if (v>100) v=100; printf "%d", v}')
mem=$(sysctl -n kern.memorystatus_level)
case "$(sysctl -n kern.memorystatus_vm_pressure_level)" in
  4) dot=🔴 ;;
  2) dot=🟡 ;;
  *) dot=🟢 ;;
esac

disk=$(df -k /System/Volumes/Data | awk 'NR==2 {printf "%d", $4/1048576}')

recent=$( { cat "$history" 2>/dev/null; echo "$cpu"; } | tail -n "$samples")
printf '%s\n' "$recent" > "$history"

# Braille dots 7 3 2 1 climb the left column of a character and 8 6 5 4 the right,
# so each half is one sample drawn one to four dots high.
printf '%s%s%% %sG ' "$dot" "$mem" "$disk"
printf '%s\n' "$recent" | python3 -c '
import sys
cpu = [int(line) for line in sys.stdin]
left, right = (0x40, 0x44, 0x46, 0x47), (0x80, 0xA0, 0xB0, 0xB8)
height = lambda percent: min(3, percent * 4 // 100)
even = [0] * (len(cpu) % 2) + cpu
chart = "".join(chr(0x2800 + left[height(a)] + right[height(b)]) for a, b in zip(even[::2], even[1::2]))
print(cpu[-1], chart)
'
