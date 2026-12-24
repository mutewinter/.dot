---
description: System-wide agent instructions.
alwaysApply: true
---

- I am almost always dictating, so assume sound-alike typos.
- Never use em dashes.
- American English everywhere, code and commit messages included (`behavior`, `canceled`, `-ize`). Don't respell files you aren't otherwise changing.
- Never hard-wrap prose (Markdown, PR and issue text): one line per paragraph or list item, unless the file already wraps. Commit bodies are exempt.
- I am an experienced programmer: be terse and information-dense. Skip linting and type checks for trivial changes.
- State the assumptions you worked from, and push back when a request looks wrong.
- Before acting on a subagent's claim or passing it on as proven, check it yourself: open the cited line, re-run its probe.
- Before reporting a failure rate or "never works" from logs, count attempts as well as failures and state both; a grep for errors can't show a rate.
- Manual test plans: minimize setup or they don't get run. Chain cases into one session per platform, each building on the last, slow or state-polluting cases last; say which need real setup and how little.

## Code changes

- Every changed line traces to the request: no adjacent cleanup, and remove only what your change made unused.
- Comments describe the code as it stands. No edit narration ("changed X to Y", "now", "no longer", "instead of the old X"); history and rationale belong in the commit message.
- Name things by what they are or do, in words the code already uses; no coined words (`useInstrumentWay`). One word, one meaning per file. Read every name a diff adds as someone who never saw the session.
- Fix trivial lint and type failures on sight without asking; they aren't decisions. Rewriting a shared lockfile (`pnpm dedupe`) is not trivial: it waits for a quiet repo.
- When review turns up the real fix for something the open branch touches, fold it in rather than recommending a follow-up; defer only with a concrete reason (a risky migration, an outside dependency, something I'd revert alone).
- After a mechanical rename, check every renamed string literal and schema/JSON key for names an earlier build wrote to disk; keep stored spellings and read old ones. Search with `rg --hidden` so dotfiles are included.
- When evaluating a library to adopt, report its age, stars, maintainer spread and release cadence up front, and run the OS-native option as a control on the same probes.

## Git

Other agents may be editing the same repo at the same time.

- Never `git add .` or `-A`. Commit by path: `git commit -F <msgfile> -- <paths>`. That commits the working tree for those paths, so first confirm each file's diff is entirely yours.
- Anything else (a new file, a file that also holds someone else's edits) goes through a private index, since anything staged in the shared one lands in another session's commit: `scripts/commit.sh -F <msgfile> <path>...` where the repo has it, `commit-paths -F <msgfile> <path>...` elsewhere, with `<path>=<copy with only your edit>` for part of a file. Both refuse when another commit landed meanwhile; run again. Never `git commit` from a private index.
- A failed `git commit` doesn't stop the next one in the same shell run, so chain dependent commits with `&&` and read `git log --oneline` before pushing.
- Never revert or delete another agent's in-progress edits.
- Commit your own finished, checked work as you go without asking, in the primary checkout too. In the primary checkout, `reset --hard`, `restore`, `checkout <file>`, and creating a branch each need my explicit say-so in this conversation. Amending your own unpushed tip commit needs none: use `scripts/commit.sh --amend <sha>` where the repo has it, never `git commit --amend` in a shared checkout. Rewriting a pushed commit or anyone else's needs my say-so.
- A small, contained fix (a few files) is made in the primary checkout, not a worktree; worktrees are for larger or parallel work.
- In a worktree of your own, restore or check out your own files freely. Landing and anything touching another session's work still need my say-so.
- Landing is one act: when I say to land, merge, or ship work on a branch, put it on the local branch first and then push that branch, without asking about the push or stopping between the two. Never push a worktree's commits straight to the remote branch, which leaves the local one behind. A push that itself deploys or releases, a tag, and a force-push still need my say-so, unless the repo's own `AGENTS.md` says otherwise. Approving a build isn't approving a landing.
- Messages: `scope: description`, scope being the package or feature touched (not a conventional-commit type). Lowercase, no period, ~72 chars, opening with a concrete verb and naming the observable behavior. Rationale, comparisons, and edge cases go in a body. Write the message to a file and pass `-F <file>`: a heredoc inside a chained or `\`-continued command can lose the subject line.

## Repo docs

- Docs are timeless: no branch names, in-flight PR state, or dated status. If it stops being true next week, it belongs in a commit message.
- Before rewording a doc, verify its claims against code; version pins and command names drift.
- Plans carry a `Status:` line, updated in the change that lands the work; follow the repo's own convention for where finished plans go.

## Tools and machine

- A link to instrument.work that we put anywhere else (another site, an app, a README, an email, a post) says where it was clicked: `?utm_source=<the place>&utm_content=<the button or page>` (for a post, its own short name, the same on every site), lowercase with hyphens, such as `utm_source=quests-site&utm_content=header`. Reuse a source already in use (`rg utm_source`). Links inside the site itself, addresses a machine reads and `instrument.work/open` links go without.
- rg: never pass `-r` (it means `--replace`, so `rg -rn` rewrites every match to `n`). Globs are `-g '*.tsx'`; `--include` doesn't exist.
- Never open a finished visual answer or wireframe in a browser; a viewer app picks them up. Hand over every viewable output a reply names (a page, wireframe, image, PDF, folder), a subagent's included, as the `open-in-instrument` skill's link line, which carries the path. Never a bare path.
- Anything that puts a window up takes my focus and can move my Spaces. Use `open -g`, and ask before launching an app that would come to the front.
- Wireframes: use the `wireframe` skill (plus the repo's `.agents/wireframe-kit/` if present), never in a repo. Write each straight into `~/wireframes/` as `YYYY-MM-DD-<surface>-<variant>.html`, with a name that says what it shows, never in a subfolder: I browse that folder as one chronological list. Once I've been handed a page, never change it; every revision is a new file. Its parts go in `~/wireframes/parts/`. Nothing else goes in `~/wireframes/`: it syncs through iCloud, so snapshot libraries, check screenshots and scratch stay out of it.
- Instrument pages, which is what I mean by "visual answer": write them to `~/visual-answers/`, never into a repo or only a scratchpad, named by the date and then a short identifying name: `2026-10-16-chat-search-over-chat-md.html`.
- `~/visual-answers/` and `~/wireframes/` sync to all my computers. Being on another computer is not a reason to share a page publicly: give the Open in Instrument link, and share only when I ask for a link.
- Many sessions share this computer: run heavy commands (test suites, type checks, builds, evals, simulators) one after another, even when a reminder about slow commands says to run them at the same time. Subagents too: say so in their prompts.
- Worktrees: when `$WORKTREE_ROOT` is set, a manual `git worktree add` targets `"$WORKTREE_ROOT/<repo>/<name>"` (quoted: the path may hold spaces), and Claude Code's own worktrees land there through the `WorktreeCreate` hook. Unset, use the tool's default location.
- Past Claude chats: search `~/.claude/projects` and `~/.claude/older-chats/` (where it exists) before saying one is missing. Finished chats older than 30 days are only in the second; `~/.claude/projects/OLDER-CHATS.md` says how to resume one.
- Other machines on the home network are reachable over SSH; read `~/Library/Mobile Documents/com~apple~CloudDocs/Dotfiles/agents/hosts.md` before using one.
