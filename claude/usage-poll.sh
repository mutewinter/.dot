#!/usr/bin/env bash
# Fetches plan usage for every Claude account on this machine and saves it
# where statusline.sh reads it, so an idle account's numbers stay current.
# Run every 5 minutes by launchd (dot.claude-usage-poll).
#
# An account is a config directory (~/.claude, ~/.claude-oh), keyed like the
# status line by its name without the leading dot. Its login lives in the
# Keychain: "Claude Code-credentials" for ~/.claude when CLAUDE_CONFIG_DIR is
# unset, else that name plus "-" and the first 8 hex digits of the sha256 of
# the directory's path. Only the access token is used. Claude Code refreshes it
# while that account runs; refreshing here would rotate the refresh token out
# from under the real session, so an account whose token has expired is
# skipped and its saved numbers age until the account runs again.
#
# /api/oauth/usage is what Claude Code's own /usage reads. It is not a public
# API, so any failure leaves the saved file alone.
set -u
# launchd's PATH lacks Homebrew, where jq lives.
PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
cache="${XDG_CACHE_HOME:-$HOME/.cache}/claude-statusline"
mkdir -p "$cache"
now_ms=$(($(date +%s) * 1000))

# Prints the account's access token while it has more than a minute left.
token() {
  local dir=$1 services service
  services=("Claude Code-credentials-$(printf %s "$dir" | shasum -a 256 | cut -c1-8)")
  [[ "$dir" == "$HOME/.claude" ]] && services=("Claude Code-credentials" "${services[@]}")
  for service in "${services[@]}"; do
    security find-generic-password -s "$service" -w 2> /dev/null \
      | jq -r --argjson now "$now_ms" '.claudeAiOauth | select(.expiresAt > $now + 60000) | .accessToken' \
      | grep . && return
  done
  return 1
}

for dir in "$HOME/.claude" "$HOME"/.claude-*; do
  [[ -d "$dir" ]] || continue
  key=${dir##*/}
  key=${key#.}
  tok=$(token "$dir") || continue
  body=$(curl -sf -m 20 https://api.anthropic.com/api/oauth/usage \
    -H "Authorization: Bearer $tok" -H "anthropic-beta: oauth-2025-04-20") || { echo "$(date '+%F %T') $key: request failed"; continue; }
  # The shape Claude Code hands the status line as rate_limits.
  limits=$(jq -ce '
    def window: if . == null then null else {used_percentage: .utilization, resets_at: (.resets_at | sub("\\.[0-9]+"; "") | sub("\\+00:00$"; "Z") | fromdateiso8601)} end;
    {five_hour: (.five_hour | window), seven_day: (.seven_day | window)} | with_entries(select(.value != null))
    | select(length > 0)' <<< "$body") || { echo "$(date '+%F %T') $key: unexpected body"; continue; }
  tmp=$(mktemp "$cache/.$key.XXXXXX") && printf '%s\n' "$limits" > "$tmp" && mv "$tmp" "$cache/$key.json"
done
