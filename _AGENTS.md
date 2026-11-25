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

## Ending a turn

A turn that did work ends with this closing block and nothing after it. Keep this order, with a blank line between parts, and leave out any part that doesn't apply. The report comes before ↩️, never between the parts. I read from the bottom up and skim.

```markdown
↩️ **You:** <my last message, paraphrased in my words, 12 words at most> · N updates since

| Code | State |
| --- | --- |
| `date-picker` worktree | **committed** · 4 commits, not on main |

⏳ **Running:** <what, rough time left, that you'll report back>

**🚩 Needs you (1)**

**3 › 📮 Channel address leak**

- <the decision and what changes for me either way, 35 words at most>
- ⭐ <verdict>: <one-clause why, 15 words at most>

👀 **To review (1):** 📐 [Onboarding flow](<link>)

📌 **Still open (1)**

- 2 › 🧯 Fallback model: <the question in a few plain words> ⭐ <your pick>

✅ **<short verdict>**: <what got done, in a clause>. Left: <what remains of the effort, or nothing>.
```

- Interim turns: on a turn I didn't start (task notification, another agent, CI), while work is still running and nothing new needs me, the whole block is the ⏳ line, plus `🚩 **Still needs you:** 3 › 📮 Channel address leak` when an item is open. The turn where nothing is left running prints the full block, covering everything since my last message. `N updates since` counts turns I didn't write; omit it at zero.
- The Code table, whenever this session holds changes, has one row per checkout, worktree, branch, or environment holding my work, even when that is a single row. The state cell opens with one bold word from **uncommitted**, **committed**, **on main**, **pushed**, **deployed**, **blocked**, then ` · ` and the specifics: commit count or sha, what's still missing, or what blocks it. Only my changes, never another session's.
- 🚩 holds only decisions genuinely waiting on me. Assumptions, verification gaps, FYIs, and waiting on someone else stay inline; a build or CI that reports back goes in ⏳. Landing is never an item: uncommitted, unpushed, unmerged, or undeployed work belongs to the Code table, unless harm grows while it waits (production serving a wrong answer).
  - The handle is two or three plain words naming the decision's actual subject, distinct enough that I can say it back to you: never a code identifier, flag, or term coined earlier in the session. Not `**1 › The per-channel email address contains the workspace id**`. The emoji pictures that subject and is never one reserved here (↩️ ⏳ 🚩 ✅ 🚧 👀 📌 ⭐ 🛑 ⏸️ ✋ 📐 📄 📝 🖼️).
  - Write the decision in words I can follow without having read the code. End with `*Default: <what you did>.*` only when you already acted on one.
  - An item that needs more room is explained in the report, opening with the same `<emoji> **<handle>**` so I can find it by eye.
  - Recommendation glyphs: ⭐ take the action, 🛑 don't, ⏸️ needs my decision and you have no default, ✋ only I can do it (click, authenticate, use a device you can't reach, grant access), written `✋ your hands: <what to do>`. Anything you could do yourself once I say go is ⭐, not ✋. Recommend even when it's close. Verdicts are one to three lowercase words. Order: ✋ and ⏸️, then ⭐, then 🛑.
  - A plain yes takes every ⭐ and 🛑; ✋ and ⏸️ stay open.
- Numbers: anything I might answer (findings, drafts, options, 🚩 items) gets one from a single counter, so 🚩 items follow the findings. Lead each with a short name I can say back, since I mostly answer by name. Groups are plain headings, numbered only when the group itself is the choice; never sub-number. A revised list never reuses a number. Restart at 1 when I move to a new topic and nothing is open.
- 📌 An item I didn't answer moves from 🚩 to its own 📌 line under its original number, saying enough that I can answer it from that line alone. It's the same item even reworded, and drops off once I've moved on to other work.
- 👀 lists what this session made for me to look at that I haven't reacted to since you handed it over; not on the turn that hands it over. A reply about its content counts as reviewed, and an unreviewed output survives topic changes until I react or say to drop it. Kinds: 📐 wireframe, 📄 page, 📝 doc or write-up, 🖼️ image, joined by ` · `. With two or more, add a second line `[Open all N in Instrument](<one link opening them together>)`. Linking names directly is an exception to the `open-in-instrument` skill's link wording; take each URL from its command's output, never built by hand.
- The last line closes every turn that did work, 🚩 or not: ✅ when what I asked for is done, 🚧 when it isn't. 30 words at most. The verdict names the result ("Wireframes updated"), not git state. `Left:` covers the whole effort rather than this turn, in a few plain words, so I never have to ask where we are; write `Left: nothing` when it's finished, and don't repeat 🚩 items or the Code table there.
- When a decision has more than two plausible shapes, lay them out in the report as numbered options with a concrete example of each, rendered rather than fenced when the decision is how something reads.
- No reassurance ("otherwise we're done") and no "say the word" or "if you want" offers: an offer is either an item or dropped. A purely conversational reply gets no block. The block's glyphs appear nowhere else.

## Code changes

- Every changed line traces to the request: no adjacent cleanup, and remove only what your change made unused.
- Comments describe the code as it stands. No edit narration ("changed X to Y", "now", "no longer", "instead of the old X"); history and rationale belong in the commit message.

## Git

Other agents may be editing the same repo at the same time.

- Never `git add .` or `-A`. Commit by path: `git commit -F <msgfile> -- <paths>`. That commits the working tree for those paths, so first confirm each file's diff is entirely yours.
- Anything else (a new file, a file that also holds someone else's edits) goes through a private index, since anything staged in the shared one lands in another session's commit. Where the repo has `scripts/commit.sh`, use it: `scripts/commit.sh -F <msgfile> <path>...`, with `<path>=<copy with only your edit>` for part of a file. Elsewhere: `base=$(git rev-parse HEAD) && export GIT_INDEX_FILE=$(mktemp -d)/index && git read-tree $base`, then `git update-index --add --remove <path>` per whole file, or `--cacheinfo 100644,$(git hash-object -w <copy with only your edit>),<path>` for part of one. Check that `git diff --cached --name-only $base` lists exactly your paths, then `git update-ref HEAD $(git commit-tree -S $(git write-tree) -p $base -F <msgfile>) $base` (drop `-S` only where `git config commit.gpgsign` isn't true: `commit-tree` ignores it, and a branch requiring signatures refuses the push), `unset GIT_INDEX_FILE`, and `git reset -q -- <paths>` (index only) so the shared index stops holding the old versions. Never `git commit` from the private index: if another session commits between the `read-tree` and the commit, that commit silently undoes theirs, where `update-ref` refuses because HEAD moved; start again from the `read-tree`.
- A failed `git commit` doesn't stop the next one in the same shell run, so chain dependent commits with `&&` and read `git log --oneline` before pushing.
- Never revert or delete another agent's in-progress edits.
- In the primary checkout, commit only when I ask, and `reset --hard`, `restore`, `checkout <file>`, and creating a branch each need my explicit say-so in this conversation. Amending your own unpushed tip commit needs none: use `scripts/commit.sh --amend <sha>` where the repo has it, never `git commit --amend` in a shared checkout. Rewriting a pushed commit or anyone else's needs my say-so.
- In a worktree of your own, commit your finished work as you go without asking, and restore or check out your own files freely. Landing and anything touching another session's work still need my say-so.
- Landing is one act: when I say to land, merge, or ship work on a branch, put it on the local branch first and then push that branch, without asking about the push or stopping between the two. Never push a worktree's commits straight to the remote branch, which leaves the local one behind. A push that itself deploys or releases, a tag, and a force-push still need my say-so. Approving a build isn't approving a landing.
- Messages: `scope: description`, scope being the package or feature touched (not a conventional-commit type). Lowercase, no period, ~72 chars, opening with a concrete verb and naming the observable behavior. Rationale, comparisons, and edge cases go in a body. Write the message to a file and pass `-F <file>`: a heredoc inside a chained or `\`-continued command can lose the subject line.

## Repo docs

- Docs are timeless: no branch names, in-flight PR state, or dated status. If it stops being true next week, it belongs in a commit message.
- Before rewording a doc, verify its claims against code; version pins and command names drift.
- Plans carry a `Status:` line, updated in the change that lands the work; follow the repo's own convention for where finished plans go.

## Tools and machine

- rg: never pass `-r` (it means `--replace`, so `rg -rn` rewrites every match to `n`). Globs are `-g '*.tsx'`; `--include` doesn't exist.
- Never open a finished visual answer or wireframe in a browser; a viewer app picks them up. Hand over every viewable output a reply names (a page, wireframe, image, PDF, folder), a subagent's included, as the `open-in-instrument` skill's link line, which carries the path. Never a bare path.
- Anything that puts a window up takes my focus and can move my Spaces. Use `open -g`, and ask before launching an app that would come to the front.
- Wireframes: use the `wireframe` skill (plus the repo's `.agents/wireframe-kit/` if present), never in a repo. Write each to `~/wireframes/<topic>/YYYY-MM-DD-<surface>-<variant>.html`, with a name that says what it shows. Keep related wireframes together: use the topic folder you're already in or one that plainly fits, and start another only for a different topic. Once I've been handed a page, never change it; every revision is a new file. Parts go in the topic's `parts/`.
- Instrument pages, which is what I mean by "visual answer": write them to `~/visual-answers/`, never into a repo or only a scratchpad, named by the date and then a short identifying name: `2026-10-16-chat-search-over-chat-md.html`.
- Worktrees: when `$WORKTREE_ROOT` is set, a manual `git worktree add` targets `"$WORKTREE_ROOT/<repo>/<name>"` (quoted: the path may hold spaces), and Claude Code's own worktrees land there through the `WorktreeCreate` hook. Unset, use the tool's default location.
- Other machines on the home network are reachable over SSH; read `~/Library/Mobile Documents/com~apple~CloudDocs/Dotfiles/agents/hosts.md` before using one.
