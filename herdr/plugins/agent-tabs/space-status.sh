#!/bin/sh
# Puts this machine's status on the space in focus: CPU beside its name ($cpu), then
# memory, Claude plan usage and free disk under it ($status), as ../../config.toml
# lays out:
#
#   instrument · 27 ⣠⣄⣠⣄⣠
#     🟢53% 🐢42% 🔵27% 39G
#
# It follows the focus because Herdr scrolls the list to show that space. Herdr runs
# it when the focus moves, and a timer in ui.tab_bar_right runs it with --behind,
# which returns at once since Herdr stops such a command after two seconds.
if [ "$1" = --behind ]; then
  "$0" > /dev/null 2>&1 &
  exit
fi
PATH="/opt/homebrew/bin:$PATH"
herdr=${HERDR_BIN_PATH:-herdr}
here=$(dirname "$0")
usage=$("$here/../../claude-usage.sh")
read -r memory disk cpu <<EOF
$("$here/../../system-load.sh")
EOF

"$herdr" workspace list \
  | jq -r '.result.workspaces[] | select(.focused or .tokens.status or .tokens.cpu) | "\(.workspace_id) \(.focused)"' \
  | while read -r space focused; do
    if [ "$focused" = true ]; then
      "$herdr" workspace report-metadata "$space" --source space-status --token "cpu=$cpu" --token "status=$memory ${usage:+$usage }$disk" --ttl-ms 60000
    else
      "$herdr" workspace report-metadata "$space" --source space-status --clear-token cpu --clear-token status
    fi > /dev/null
  done
