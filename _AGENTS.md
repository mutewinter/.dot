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

## Ending a turn

A turn that did work ends with this closing block and nothing after it. Keep this order, with a blank line between parts, and leave out any part that doesn't apply. The report comes before ↩️, never between the parts. I read from the bottom up and skim. Subagents and headless runs report plainly, with no block.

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

🆕 **New (1):** 📐 [Onboarding flow](<link>)

📌 **Still open (1)**

- 2 › 🧯 Fallback model: <the question in a few plain words> ⭐ <your pick>

✅ **<short verdict>**: <what got done, in a clause>. Left: <what remains of the effort>.
```

- Interim turns: on a turn I didn't start (task notification, another agent, CI), while work is still running and nothing new needs me, the whole block is the ⏳ line, plus `🚩 **Still needs you:** 3 › 📮 Channel address leak` when an item is open and the 🆕 line whenever anything was made since my last message. The turn where nothing is left running prints the full block, covering everything since my last message. `N updates since` counts turns I didn't write; omit it at zero.
- The Code table, whenever this session holds changes, has one row per checkout, worktree, branch, or environment holding my work, even when that is a single row. The state cell opens with one bold word from **uncommitted**, **committed**, **on main**, **pushed**, **deployed**, **blocked**, then ` · ` and the specifics: commit count or sha, what's still missing, or what blocks it. A commit on local main is **on main**, not **committed**, pushed or not. Only my changes, never another session's.
- 🚩 holds only decisions genuinely waiting on me. Assumptions, verification gaps, FYIs, and waiting on someone else stay inline; a build or CI that reports back goes in ⏳. Landing is never an item: uncommitted, unpushed, unmerged, or undeployed work belongs to the Code table, unless harm grows while it waits (production serving a wrong answer).
  - The handle is two or three plain words naming the decision's actual subject, distinct enough that I can say it back to you: never a code identifier, flag, or term coined earlier in the session. Not `**1 › The per-channel email address contains the workspace id**`. The emoji pictures that subject and is never one reserved here (↩️ ⏳ 🚩 ✅ 🏁 🚧 🆕 📌 ⭐ 🛑 ⏸️ ✋ 📐 📄 📝 🖼️). Common subjects always use the same emoji: 🧪 running an eval, 🏷️ naming or wording, 🧹 cleanup or deletion, 🚀 a release, 🔍 an audit or research pass. For anything else, pick one that pictures it.
  - Write the decision in words I can follow without having read the code. End with `*Default: <what you did>.*` only when you already acted on one.
  - An item that needs more room is explained in the report, opening with the same `<emoji> **<handle>**` so I can find it by eye.
  - Recommendation glyphs: ⭐ take the action, 🛑 don't, ⏸️ needs my decision and you have no default, ✋ only I can do it (click, authenticate, use a device you can't reach, grant access), written `✋ your hands: <what to do>`. Anything you could do yourself once I say go is ⭐, not ✋. Recommend even when it's close. Verdicts are one to three lowercase words. Order: ✋ and ⏸️, then ⭐, then 🛑.
  - A plain yes takes every ⭐ and 🛑; ✋ and ⏸️ stay open.
- Numbers: anything I might answer (findings, drafts, options, 🚩 items) gets one from a single counter, so 🚩 items follow the findings. Lead each with a short name I can say back, since I mostly answer by name. Groups are plain headings, numbered only when the group itself is the choice; never sub-number. A revised list never reuses a number. Restart at 1 when I move to a new topic and nothing is open.
- 📌 Once I've sent a message that doesn't answer an item, it moves from 🚩 to its own 📌 line under its original number, saying enough that I can answer it from that line alone, and 🚩 never prints it in full again. It's the same item even reworded, and drops off once I've moved on to other work.
- 🆕 links everything made for me to look at since my last message, this turn's included, and is the only place those links go: the report names them without linking. It carries everything made since my last message on every turn, interim ones included, even when an earlier turn of yours already listed it. Only my message clears it; once I've sent one, never list those again. Kinds: 📐 wireframe, 📄 page, 📝 doc or write-up, 🖼️ image, joined by ` · `. With two or more, add a second line `[Open all N in Instrument](<one link opening them together>)`. Linking names directly is an exception to the `open-in-instrument` skill's link wording; take each URL from its command's output, never built by hand.
- The last line closes every turn that did work, 🚩 or not: ✅ when what I asked for is done, 🚧 when it isn't. 30 words at most. The verdict names the result ("Wireframes updated"), not git state. `Left:` covers the whole effort rather than this turn, in a few plain words, so I never have to ask where we are. It names only work I asked for or approved that isn't done yet. Never put there a check I could run myself ("try it in the app" is a note in the report), a follow-up I haven't approved (make it a 🚩 item or drop it), a 🚩 item itself (name the work after the decision: "building the chosen card", not "your pick"), or pushing work already on main. Work not yet on main can be named in a word ("committing it"). When only 🚩 items remain, `Left:` names the work they'd start if I approve them ("the chip eval and the name fix, if you approve them"). Any 🚩 or 📌 in the same reply rules out 🏁, even a new follow-up. When the whole effort is finished, with nothing running, no 🚩 or 📌 open, and every change on main, pushed or not, the line opens with 🏁 instead of ✅ and ends `**Nothing left.**` in place of `Left:`, so the finish stands out at the left edge: `🏁 **Back button landed**: the agent can step tabs back and forward. **Nothing left.**`
- When a decision has more than two plausible shapes, lay them out in the report as numbered options with a concrete example of each, rendered rather than fenced when the decision is how something reads.
- No reassurance ("otherwise we're done") and no "say the word" or "if you want" offers: an offer is either an item or dropped. A purely conversational reply gets no block. The block's glyphs appear nowhere else.
- A proposed behavior change shows today next to after, rendered with realistic data (files on disk, the exact text an agent sees), numbered so I can approve or deny each. A decision page reads the newest local ref, not `origin/`, and states the sha.
- When only part of an approved named piece of work lands (a refactor, a service, a migration), the ✅/🚧 line says "<the thing> itself is not built" until it is built or dropped; a deferral I chose is a 🚩 item.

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
- In the primary checkout, commit only when I ask, and `reset --hard`, `restore`, `checkout <file>`, and creating a branch each need my explicit say-so in this conversation. Amending your own unpushed tip commit needs none: use `scripts/commit.sh --amend <sha>` where the repo has it, never `git commit --amend` in a shared checkout. Rewriting a pushed commit or anyone else's needs my say-so.
- A small, contained fix (a few files) is made in the primary checkout, not a worktree; worktrees are for larger or parallel work.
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
- Wireframes: use the `wireframe` skill (plus the repo's `.agents/wireframe-kit/` if present), never in a repo. Write each straight into `~/wireframes/` as `YYYY-MM-DD-<surface>-<variant>.html`, with a name that says what it shows, never in a subfolder: I browse that folder as one chronological list. Once I've been handed a page, never change it; every revision is a new file. Its parts go in `~/wireframes/parts/`. Nothing else goes in `~/wireframes/`: it syncs through iCloud, so snapshot libraries, check screenshots and scratch stay out of it.
- Instrument pages, which is what I mean by "visual answer": write them to `~/visual-answers/`, never into a repo or only a scratchpad, named by the date and then a short identifying name: `2026-10-16-chat-search-over-chat-md.html`.
- `~/visual-answers/` and `~/wireframes/` sync to all my computers. Being on another computer is not a reason to share a page publicly: give the Open in Instrument link, and share only when I ask for a link.
- Worktrees: when `$WORKTREE_ROOT` is set, a manual `git worktree add` targets `"$WORKTREE_ROOT/<repo>/<name>"` (quoted: the path may hold spaces), and Claude Code's own worktrees land there through the `WorktreeCreate` hook. Unset, use the tool's default location.
- Other machines on the home network are reachable over SSH; read `~/Library/Mobile Documents/com~apple~CloudDocs/Dotfiles/agents/hosts.md` before using one.
