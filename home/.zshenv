# .zshenv
#
# Read by every zsh, `zsh -c` included, which is how coding agents run
# commands. Nobody uses zsh interactively here; the login shell is fish.
#
# vim: set filetype=sh :

# Agents write commands for bash. zsh drops the whole command on an unmatched
# wildcard (`rg x --include=*.ts`) or a word starting with = (`echo === a`);
# pass both through as written.
setopt no_nomatch no_equals

# turbo
# One filesystem cache shared by every checkout and worktree on this machine.
# Absolute is required: a relative path resolves inside each repo, which is the
# per-repo .turbo this replaces. Set here rather than in .zshrc so it reaches
# non-interactive `zsh -c` runs, which is how agents invoke the checks.
export TURBO_CACHE_DIR="$HOME/.cache/turbo"
# turbo end

# Settings for this machine only, such as paths on its external drives.
[ -f "$HOME/.zshenv.local" ] && . "$HOME/.zshenv.local"
