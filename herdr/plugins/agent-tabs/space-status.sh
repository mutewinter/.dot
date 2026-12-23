#!/bin/sh
# Puts this machine's memory, Claude plan usage, free disk and CPU under the space in
# focus, as $status on its sidebar row (../../config.toml):
#
#   🟢53% 🐢42% 🔵27% 39G 27 ⣠⣄⣠⣄⣠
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
load=$("$here/../../system-load.sh")
usage=$("$here/../../claude-usage.sh")
# Memory and usage first: a narrow sidebar cuts the end.
status="${load%% *} ${usage:+$usage }${load#* }"

"$herdr" workspace list \
  | jq -r '.result.workspaces[] | select(.focused or .tokens.status) | "\(.workspace_id) \(.focused)"' \
  | while read -r space focused; do
    if [ "$focused" = true ]; then
      "$herdr" workspace report-metadata "$space" --source space-status --token "status=$status" --ttl-ms 60000
    else
      "$herdr" workspace report-metadata "$space" --source space-status --clear-token status
    fi > /dev/null
  done
