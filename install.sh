#!/usr/bin/env bash
set -e

DOT="$(cd "$(dirname "$0")" && pwd)"
# Config that must not be public (names, personal prompts) lives in iCloud
# Drive, laid out like this repo, and app scripts read it when present.
export DOT_PRIVATE="$HOME/Library/Mobile Documents/com~apple~CloudDocs/Dotfiles"
# Keyboard profile (desktop or laptop) for app scripts that set hotkeys.
export DOT_PROFILE="$("$DOT/macos/profile.sh")"
NL=$'\n'

# Managed paths this run could not claim, reported together once everything else
# has been linked. Collecting them beats failing on the first one: the rest of
# the install still has value, and a single list at the end survives the scroll.
unclaimed=()

# An app that writes its own config before the first install owns that path
# forever, because ln refuses to clobber it. Nothing here replaces a file this
# repo did not write, since that config is the only copy of whatever state the
# app keeps in it. The path is named instead, loudly enough to act on.
symlink() {
  local src="$1" dst="$2"
  mkdir -p "$(dirname "$dst")"
  if [ ! -e "$src" ]; then
    unclaimed+=("$src is missing from this repo${NL}    wanted by: $dst")
    echo "NO SOURCE: $src"
  elif [ "$dst" -ef "$src" ]; then
    echo "ok: $dst"
  elif [ -L "$dst" ]; then
    unclaimed+=("$dst -> $(readlink "$dst")${NL}    want: $src")
    echo "WRONG TARGET: $dst -> $(readlink "$dst")"
  elif [ -e "$dst" ]; then
    unclaimed+=("$dst is a real $([ -d "$dst" ] && echo directory || echo file)${NL}    want: $src")
    echo "NOT A SYMLINK: $dst"
  else
    ln -s "$src" "$dst"
    echo "linked: $dst"
  fi
}

report_unclaimed() {
  if [ ${#unclaimed[@]} -eq 0 ]; then
    return 0
  fi
  echo
  echo "${#unclaimed[@]} path(s) are not linked to this repo, so edits here do not reach them:"
  local entry
  for entry in "${unclaimed[@]}"; do
    echo "  $entry"
  done
  echo
  echo "Back up each one, delete it, and re-run this script to claim the path."
}

unstow_identical_files() {
  local package="$1" target="$2" src rel dst
  while IFS= read -r -d '' src; do
    rel="${src#$package/}"
    dst="$target/$rel"
    if [ -f "$dst" ] && [ ! -L "$dst" ] && [ ! "$dst" -ef "$src" ] && cmp -s "$src" "$dst"; then
      rm "$dst"
    fi
  done < <(find "$package" -type f -print0)
}

# Stow home package (dotfiles + fish + claude settings)
unstow_identical_files "$DOT/home" "$HOME"
# stow links a whole directory when the target is missing, which on a fresh
# machine would send everything Claude Code and other apps write into this repo.
mkdir -p "$HOME/.claude" "$HOME/.config"
stow --dir="$DOT" --target="$HOME" home

# fish-eza plugin: its alias option vars live in fish_variables, which is
# gitignored (machine-local universal var store), so a fresh machine needs
# the plugin's install event re-fired or every ll/la/etc. alias silently
# falls back to bare eza with no flags.
if command -v fish &>/dev/null && ! fish -c 'set -q EZA_STANDARD_OPTIONS' &>/dev/null; then
  fish -c 'emit fish-eza_install' &>/dev/null
  echo "fish-eza: initialized alias options"
fi

# pnpm-shell-completion plugin: the committed completions/pnpm.fish calls a
# binary the plugin's install event downloads to ~/.local/bin, so a fresh
# machine errors on every pnpm completion until it is fetched. Only the binary
# is fetched, since the event would also rewrite the committed completion file.
if [ ! -x "$HOME/.local/bin/pnpm-shell-completion" ]; then
  psc_zip="$(mktemp)"
  curl -fsSL "https://github.com/g-plane/pnpm-shell-completion/releases/latest/download/pnpm-shell-completion_$([ "$(uname -m)" = arm64 ] && echo aarch64 || echo x86_64)-apple-darwin.zip" -o "$psc_zip"
  unzip -oq "$psc_zip" pnpm-shell-completion -d "$HOME/.local/bin"
  rm "$psc_zip"
  echo "pnpm-shell-completion: installed binary"
fi

# agent-browser: the instrument-page and wireframe skills check pages with it
# from any folder. Pinned to the version Instrument's app ships.
if command -v pnpm &>/dev/null && ! command -v agent-browser &>/dev/null; then
  pnpm add -g agent-browser@0.45.0 >/dev/null
  echo "agent-browser: installed"
fi

# Lazygit
symlink "$DOT/lazygit/config.yml" "$HOME/Library/Application Support/lazygit/config.yml"

# Hunk
symlink "$DOT/hunk/config.toml" "$HOME/.config/hunk/config.toml"

# Codex
symlink "$DOT/codex/keybindings.json" "$HOME/.codex/keybindings.json"
symlink "$DOT/codex/rules" "$HOME/.codex/rules"
# Codex rewrites config.toml with machine state, so it is seeded, not linked.
if [ ! -e "$HOME/.codex/config.toml" ]; then
  cp "$DOT/codex/config.seed.toml" "$HOME/.codex/config.toml"
  echo "seeded: $HOME/.codex/config.toml"
fi

# Codex reads a generated copy of the shared rules. The job brings it up to date
# every five minutes.
if [ -d "$HOME/.codex" ]; then
  "$DOT/codex/build-agents.sh" || unclaimed+=("$HOME/.codex/AGENTS.override.md is not managed by this repo")
  agent="$HOME/Library/LaunchAgents/dot.codex-agents.plist"
  mkdir -p "$HOME/Library/LaunchAgents"
  sed -e "s|__DOT__|$DOT|g" -e "s|__HOME__|$HOME|g" "$DOT/codex/codex-agents.plist" > "$agent"
  launchctl bootout "gui/$(id -u)/dot.codex-agents" 2>/dev/null || true
  launchctl bootstrap "gui/$(id -u)" "$agent"
fi

# VS Code
for f in keybindings.json settings.json snippets; do
  symlink "$DOT/vscode/$f" "$HOME/Library/Application Support/Code/User/$f"
done

# Cursor (shares VS Code config)
if [ -d "$HOME/Library/Application Support/Cursor/User" ]; then
  for f in keybindings.json settings.json snippets; do
    symlink "$DOT/vscode/$f" "$HOME/Library/Application Support/Cursor/User/$f"
  done
fi

# Karabiner saves by replacing karabiner.json, which turns a file symlink back
# into a real file, so the whole directory is linked as its docs recommend.
# Laptops use the built-in keys as they are, so only the desktop runs it.
[ "$DOT_PROFILE" = desktop ] && symlink "$DOT/karabiner" "$HOME/.config/karabiner"

# LinearMouse, linked by directory for the same reason as Karabiner
symlink "$DOT/linearmouse" "$HOME/.config/linearmouse"

# Ghostty
symlink "$DOT/ghostty/config" "$HOME/.config/ghostty/config"

# Herdr
symlink "$DOT/herdr/config.toml" "$HOME/.config/herdr/config.toml"
# Herdr resolves relative sound paths from the real ~/.config/herdr, not through
# the config symlink, so the sounds directory needs its own link.
symlink "$DOT/herdr/sounds" "$HOME/.config/herdr/sounds"
# Sheprd's own settings. Its other file there, config-gpui.toml, is defaults it
# rewrites on each launch. Saves from the app write through the link.
symlink "$DOT/herdr/config-gpui.local.toml" "$HOME/.config/herdr/config-gpui.local.toml"

# The SessionStart hooks that report agent sessions to Herdr run scripts Herdr
# generates and owns, so they aren't in this repo. Reinstalling writes them back.
# Herdr also registers its Claude hook a second time by absolute path; the
# settings merge below puts back the committed $HOME one alone.
if command -v herdr &>/dev/null; then
  [ -d "$HOME/.claude" ] && herdr integration install claude
  [ -d "$HOME/.codex" ] && herdr integration install codex
  [ -d "$HOME/.gemini" ] && herdr integration install antigravity-cli
  # Ctrl+click on an Instrument link opens it in the app with no browser tab.
  herdr plugin link "$DOT/herdr/plugins/instrument-links" >/dev/null
  # Names tabs short enough that most fit. The auto-title plugin would rename them back.
  herdr plugin link "$DOT/herdr/plugins/agent-tabs" >/dev/null
  if herdr plugin list 2>/dev/null | grep -q 'herdr\.auto-title.* enabled'; then
    herdr plugin disable herdr.auto-title >/dev/null
    pkill -x herdr-auto-title || true
  fi
  # prefix+u and prefix+shift+u in config.toml restart agents through this one.
  if herdr plugin list 2>/dev/null | grep -q '^- restart-agents .*\[github:'; then
    herdr plugin uninstall restart-agents >/dev/null
  fi
  herdr plugin link "$DOT/herdr/plugins/restart-agents" >/dev/null
  herdr plugin list 2>/dev/null | grep -q '^- heeler ' ||
    herdr plugin install ZingerLittleBee/Heeler --ref plugin --yes >/dev/null
fi

# Claude settings: this repo's claude/settings.json, then the private folder's
# shared and per-machine layers, merged into a real file (merge-settings.sh says
# why and how). Hooks a private layer names live in the private folder too.
if [ -d "$HOME/.claude" ]; then
  "$DOT/claude/merge-settings.sh"
  for hook in "$DOT_PRIVATE"/claude/hooks/*; do
    [ -e "$hook" ] && symlink "$hook" "$HOME/.claude/hooks/$(basename "$hook")"
  done
  symlink "$DOT/claude/statusline.sh" "$HOME/.claude/statusline.sh"
fi

# SSH hosts shared by every machine live in the private folder; each machine's
# ~/.ssh/config keeps only its own settings and includes them.
if [ -f "$DOT_PRIVATE/ssh/config" ]; then
  ssh_include="Include \"${DOT_PRIVATE/#$HOME/~}/ssh/config\""
  if ! grep -qxF "$ssh_include" "$HOME/.ssh/config" 2>/dev/null; then
    mkdir -p "$HOME/.ssh"
    tmp="$(mktemp)"
    { echo "$ssh_include"; echo; cat "$HOME/.ssh/config" 2>/dev/null || true; } > "$tmp"
    mv "$tmp" "$HOME/.ssh/config"
    chmod 600 "$HOME/.ssh/config"
    echo "ssh: included shared hosts"
  fi
fi

# Shottr
[ -d /Applications/Shottr.app ] && "$DOT/shottr/settings.sh"

# Handy
[ -d /Applications/Handy.app ] && "$DOT/handy/settings.sh"

# Display arrangement for the desktop's two Studio Displays. The script names
# the screens by serial, so it lives in the private folder.
if [ "$DOT_PROFILE" = desktop ] && command -v displayplacer &>/dev/null && [ -x "$DOT_PRIVATE/displays/studio-displays.sh" ]; then
  "$DOT_PRIVATE/displays/studio-displays.sh"
fi

# Raycast script commands
symlink "$DOT/raycast/focus-electron.applescript" "$HOME/Documents/Raycast/focus-electron.applescript"

# AGENTS.md chain
symlink "$DOT/_AGENTS.md" "$HOME/.agents/AGENTS.md"
[ -d "$HOME/.claude" ]        && symlink "$HOME/.agents/AGENTS.md" "$HOME/.claude/CLAUDE.md"
# Rules for the main session only: an output style never reaches a subagent
[ -d "$HOME/.claude" ]        && symlink "$DOT/claude/output-styles" "$HOME/.claude/output-styles"
[ -d "$HOME/.cursor/rules" ]  && symlink "$HOME/.agents/AGENTS.md" "$HOME/.cursor/rules/personal.mdc"
[ -d "$HOME/.codex" ]         && symlink "$HOME/.agents/AGENTS.md" "$HOME/.codex/AGENTS.md"
[ -d "$HOME/.gemini" ]        && symlink "$HOME/.agents/AGENTS.md" "$HOME/.gemini/AGENTS.md"
# Antigravity subagents read global AGENTS.md too, so a SessionStart hook skips them via rootConversationId
[ -d "$HOME/.gemini" ]        && symlink "$DOT/antigravity/plugins/closing-block" "$HOME/.gemini/config/plugins/closing-block"

# Skills
symlink "$DOT/skills" "$HOME/.agents/skills"

# Skills sourced from another checkout on this machine. Linking them into
# skills/ puts them under ~/.agents/skills and the Claude mirror below like any
# other skill; the links are gitignored since their targets are local paths.
[ -d "$HOME/code/instrument/skills/skills/instrument-page" ] && symlink "$HOME/code/instrument/skills/skills/instrument-page" "$DOT/skills/instrument-page"

# Claude reads skills from ~/.claude/skills, not ~/.agents/skills, so mirror
# each one in individually rather than symlinking the directory itself --
# ~/.claude/skills also holds plugin-installed skills that don't live here.
if [ -d "$HOME/.claude/skills" ]; then
  for skill_dir in "$DOT"/skills/*/; do
    skill="$(basename "$skill_dir")"
    symlink "$HOME/.agents/skills/$skill" "$HOME/.claude/skills/$skill"
  done
fi

# Nightly copy of unpushed commits to iCloud, and a check that git's own cleanup runs.
agent="$HOME/Library/LaunchAgents/dot.git-nightly.plist"
mkdir -p "$HOME/Library/LaunchAgents"
sed -e "s|__DOT__|$DOT|g" -e "s|__HOME__|$HOME|g" "$DOT/git-nightly/git-nightly.plist" > "$agent"
launchctl bootout "gui/$(id -u)/dot.git-nightly" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$agent"

# Hourly free-space check that notifies when the internal disk runs low.
agent="$HOME/Library/LaunchAgents/dot.low-disk.plist"
mkdir -p "$HOME/Library/LaunchAgents"
sed -e "s|__DOT__|$DOT|g" -e "s|__HOME__|$HOME|g" "$DOT/low-disk/low-disk.plist" > "$agent"
launchctl bootout "gui/$(id -u)/dot.low-disk" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$agent"

# Plan usage of every Claude account, fetched every 5 minutes for the status line.
agent="$HOME/Library/LaunchAgents/dot.claude-usage-poll.plist"
mkdir -p "$HOME/Library/LaunchAgents"
sed -e "s|__DOT__|$DOT|g" -e "s|__HOME__|$HOME|g" "$DOT/claude/usage-poll.plist" > "$agent"
launchctl bootout "gui/$(id -u)/dot.claude-usage-poll" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$agent"

# Daily removal of large files from idle Claude Code sessions' scratch folders.
agent="$HOME/Library/LaunchAgents/dot.scratch-cleanup.plist"
mkdir -p "$HOME/Library/LaunchAgents"
sed -e "s|__DOT__|$DOT|g" -e "s|__HOME__|$HOME|g" "$DOT/scratch-cleanup/scratch-cleanup.plist" > "$agent"
launchctl bootout "gui/$(id -u)/dot.scratch-cleanup" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$agent"

# Mutes every sound output from 8 PM to 8 AM, on desktops only.
if [ "$DOT_PROFILE" = desktop ]; then
  agent="$HOME/Library/LaunchAgents/dot.night-mute.plist"
  mkdir -p "$HOME/Library/LaunchAgents"
  sed -e "s|__DOT__|$DOT|g" -e "s|__HOME__|$HOME|g" "$DOT/night-mute/night-mute.plist" > "$agent"
  launchctl bootout "gui/$(id -u)/dot.night-mute" 2>/dev/null || true
  launchctl bootstrap "gui/$(id -u)" "$agent"
fi

# Visual answers and wireframes live in iCloud Drive; agents write to ~/<name>.
pages="$HOME/Library/Mobile Documents/com~apple~CloudDocs/HTML Pages"
if [ -d "$pages" ]; then
  symlink "$pages/Visual Answers" "$HOME/visual-answers"
  symlink "$pages/Wireframes" "$HOME/wireframes"
fi

# File associations (macOS)
if command -v duti &>/dev/null; then
  duti "$DOT/duti.conf"
fi

# Fast key repeat with no accent popup on hold. Takes effect after logging out.
defaults write -g KeyRepeat -int 2
defaults write -g InitialKeyRepeat -int 25
defaults write -g ApplePressAndHoldEnabled -bool false

# System shortcuts (Keyboard > Keyboard Shortcuts), imported whole so the
# disabled defaults and remaps match across machines. activateSettings applies
# them without logging out.
defaults import com.apple.symbolichotkeys "$DOT/macos/symbolichotkeys.plist"
/System/Library/PrivateFrameworks/SystemAdministration.framework/Resources/activateSettings -u
# App shortcuts: ⌘P saves as PDF in every app's print dialog.
defaults write -g NSUserKeyEquivalents -dict-add "Save as PDF…" "@p"

# Typing, Dock, Finder, and trackpad settings
"$DOT/macos/defaults.sh"

# Touch ID for sudo. sudo_local is the include macOS keeps across updates.
# pam_reattach lets Touch ID reach the GUI session from inside a multiplexer
# (tmux, herdr); its line is left out until brew bundle installs it, since a
# missing module would break sudo.
sudo_local="auth       sufficient     pam_tid.so"
reattach="$(brew --prefix 2>/dev/null)/lib/pam/pam_reattach.so"
[ -f "$reattach" ] && sudo_local="auth       optional       $reattach ignore_ssh$NL$sudo_local"
if [ "$(cat /etc/pam.d/sudo_local 2>/dev/null)" != "$sudo_local" ]; then
  echo "sudo: enabling Touch ID (asks for your password once)"
  printf '%s\n' "$sudo_local" | sudo tee /etc/pam.d/sudo_local >/dev/null
fi

# Stay awake on power so agents keep running behind a locked screen: the
# screen saver locks it at 29 minutes, the display sleeps a minute later as a
# warning, and the system never sleeps. Laptops keep their own screen saver
# and sleep settings.
[ "$DOT_PROFILE" = desktop ] && defaults -currentHost write com.apple.screensaver idleTime -int 1740
if [ "$DOT_PROFILE" = desktop ] && [ "$(pmset -g custom | awk '$1 == "sleep" { print $2; exit }')" != 0 ]; then
  echo "power: run 'sudo pmset -c sleep 0 displaysleep 30 disksleep 0' so the system never sleeps on power"
fi
if ! sysadminctl -screenLock status 2>&1 | grep -q immediate; then
  echo "lock: run 'sysadminctl -screenLock immediate -password -' to require the password right after the screen saver"
fi

# Desktop brightness stays manual: automatic brightness on external displays
# has frozen the whole system. CoreBrightness only takes the change from
# System Settings, so this can only point at it.
if [ "$DOT_PROFILE" = desktop ] && system_profiler SPDisplaysDataType 2>/dev/null | grep -q 'Automatically Adjust Brightness: Yes'; then
  echo "brightness: turn off 'Automatically adjust brightness' for each display in System Settings > Displays"
fi

# Keyboard layout for the Model 100. Copied rather than linked because macOS
# does not reliably load layouts through a symlink. Enable it afterwards in
# System Settings > Keyboard > Input Sources.
layout="US without Meta Unicode.bundle"
if [ ! -d "$HOME/Library/Keyboard Layouts/$layout" ]; then
  mkdir -p "$HOME/Library/Keyboard Layouts"
  cp -R "$DOT/$layout" "$HOME/Library/Keyboard Layouts/"
  echo "copied: $layout (log out, then add it in Input Sources)"
fi

report_unclaimed
