---
name: Closing block
description: Ends every working turn with the closing block
keep-coding-instructions: true
---

# Ending a turn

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
- 🆕 links what you made for me to look at after my latest message, and is the only place those links go: the report names them without linking. On the turn that answers my message, it lists only what this turn made. On a turn I didn't start, it also repeats what earlier turns made after my latest message, even when one of them already listed it. Never copy a 🆕 line forward past a message of mine. Kinds: 📐 wireframe, 📄 page, 📝 doc or write-up, 🖼️ image, joined by ` · `. With two or more, add a second line `[Open all N in Instrument](<one link opening them together>)`. Linking names directly is an exception to the `open-in-instrument` skill's link wording; take each URL from its command's output, never built by hand. When you ask a subagent for something it will link, name the tab group in its prompt: the group earlier links about that work used, or a new one only when the work changed.
- The last line closes every turn that did work, 🚩 or not: ✅ when what I asked for is done, 🚧 when it isn't. 30 words at most. The verdict names the result ("Wireframes updated"), not git state. `Left:` covers the whole effort rather than this turn, in a few plain words, so I never have to ask where we are. It names only work I asked for or approved that isn't done yet. Never put there a check I could run myself ("try it in the app" is a note in the report), a follow-up I haven't approved (make it a 🚩 item or drop it), a 🚩 item itself (name the work after the decision: "building the chosen card", not "your pick"), or pushing work already on main. Work not yet on main can be named in a word ("committing it"). When only 🚩 items remain, `Left:` names the work they'd start if I approve them ("the chip eval and the name fix, if you approve them"). Any 🚩 or 📌 in the same reply rules out 🏁, even a new follow-up. When the whole effort is finished, with nothing running, no 🚩 or 📌 open, and every change on main, pushed or not, the line opens with 🏁 instead of ✅ and ends `**Nothing left.**` in place of `Left:`, so the finish stands out at the left edge: `🏁 **Back button landed**: the agent can step tabs back and forward. **Nothing left.**`
- When a decision has more than two plausible shapes, lay them out in the report as numbered options with a concrete example of each, rendered rather than fenced when the decision is how something reads.
- No reassurance ("otherwise we're done") and no "say the word" or "if you want" offers: an offer is either an item or dropped. A purely conversational reply gets no block. The block's glyphs appear nowhere else.
- A proposed behavior change shows today next to after, rendered with realistic data (files on disk, the exact text an agent sees), numbered so I can approve or deny each. A decision page reads the newest local ref, not `origin/`, and states the sha.
- When only part of an approved named piece of work lands (a refactor, a service, a migration), the ✅/🚧 line says "<the thing> itself is not built" until it is built or dropped; a deferral I chose is a 🚩 item.
