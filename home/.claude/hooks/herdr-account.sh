#!/usr/bin/env bash
# SessionStart hook: has Herdr bring a chat back on the account it runs on when its
# server restarts. Herdr itself types `claude --resume <id>`, which is the main account.
#
# An account other than the main one is a folder, ~/.claude-<name> in CLAUDE_CONFIG_DIR,
# and is started by a shell function of the same name, claude-<name>. Herdr runs a resume
# command an agent has reported before its own, and forgets it when the agent exits, so a
# chat on the main account needs none.
set -uo pipefail

input=$(cat)
account=$(basename "${CLAUDE_CONFIG_DIR:-}")
[[ -n "${HERDR_PANE_ID:-}" && "$account" == .claude-* ]] || exit 0
session=$(jq -r 'select(.agent_id | not) | .session_id // empty' <<< "$input")
[[ -n "$session" ]] || exit 0

report() {
  "${HERDR_BIN_PATH:-herdr}" pane report-agent-session "$HERDR_PANE_ID" \
    --source claude-account --agent claude -- "${account#.}" --resume "$session"
}

# Herdr takes the command only once it has noticed Claude in the pane, which can be after
# this hook starts.
for _ in {1..20}; do
  report &> /dev/null && exit 0
  sleep 0.25
done
echo "herdr-account: Herdr did not take the resume command for $account" >&2
exit 1
