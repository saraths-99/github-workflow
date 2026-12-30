---
name: qatalyst-progress-checklist
description: >
  The ticket's progress checklist: nine steps from "Ticket started" to
  "Committed", kept up to date as the flow moves. Shown live in VS Code's chat
  with the built-in todo tool, printed as a markdown list elsewhere, and saved
  to .logs/<ticket ID>/progress.md. Kept by qatalyst-ticket-start and
  qatalyst-ticket-ship only.
---

# qatalyst-progress-checklist
## Crashlytics notes

The crash analyser also completes steps 2/3. Record its disposition, evidence
coverage and pass count. A non-FIX_APP result ends the fix flow at step 3
with its reason/report, not an implemented Successful outcome. Preserve
pre-existing work on resume. Step 6 is done only after final-diff reviews;
step 7 requires actually executed mandatory validation. Do not mark an
unexecuted hardware plan or absent independent approval complete.



The developer sees at a glance where the ticket is. Only the orchestrator keeps the checklist:
`qatalyst-ticket-start`, and `qatalyst-ticket-ship` (which continues it, or starts one when it runs on
its own). Sub-agents never touch it. Updating it never asks a question, never waits, and never stops
the ticket: if the todo tool or the file write fails, carry on without a word.

## The steps

Always these nine, in this order, with these labels, so every ticket's checklist reads the same:

| # | Label | Done when | Note to add |
|---|---|---|---|
| 1 | Ticket started | The Jira issue type is read (`qatalyst-ticket-start` step 0.1) | "bug" or "feature", and the summary |
| 2 | Log fetched | `qatalyst-log-analyser` hands back with the log in place | the attachment's name; or skipped: "feature ticket", "UI-only, no log", "analysed in an earlier run" |
| 3 | Log analysed | `qatalyst-log-analyser` hands back, from `log-analysis.md`'s "Analysis passes" | "cause found in N pass(es) (up to 5 allowed)", "two close candidates", "inconclusive"; or skipped, as step 2 |
| 4 | Fix planned and approved | The developer approves `tasks.md` | "N task(s)", and "tests: none" when the plan has none |
| 5 | Code changes done | `qatalyst-developer` reports every task ticked | "N of N tasks", the files changed |
| 6 | Reviewed | `qatalyst-ticket-ship`'s review and fix pass is over (its steps 2 and 3) | "N comments, M fixed", and the approver's verdict |
| 7 | Build and tests | `qatalyst-ticket-ship` step 4 | "build passed, tests passed", "build passed, no tests (plan)", or what failed |
| 8 | Outcome | `qatalyst-ticket-ship` step 5 | "Successful", or "Not successful:" and the first reason (the rest are in the workflow report) |
| 9 | Committed | `qatalyst-ticket-ship` step 8, or the developer cancels | each repo's short hash; or "not committed: cancelled" |

A step is in one of these states: **to do**, **in progress** (the step being worked now; only one at
a time), **done**, **skipped** (with why), or **failed** (with why). When the flow ends early, mark the
step it ended at with why ("stopped: no fix, see .logs/<ticket ID>/no-fix.md", "stopped by the
developer") and leave the rest as to do.

Mark a step in progress when you start it (hand off to the agent that does it), and done, skipped or
failed as soon as it ends, before you say anything else about it.

## Showing it

- **VS Code** (you have the `todo` tool): when the ticket starts, write the whole list of nine as
  todos, with step 1 in progress. On each change, write the list again with every item's current
  state; the chat shows it as a checklist above the input. Put the note after the label
  ("3. Log analysed: cause found in 1 pass (up to 5 allowed)"). The todo tool has no "skipped" or
  "failed" state: mark a skipped step completed with "skipped:" in its note, and leave a failed step
  not completed with "failed:" in its note.
- **Anywhere else** (Android Studio, the Copilot CLI, or no `todo` tool): each time a step ends, print
  the checklist in chat as a markdown list, and nothing else around it:

  ```
  **ABC-123 progress**
  - [x] 1. Ticket started: bug, "Lock won't connect after update"
  - [x] 2. Log fetched: logcat.zip
  - [x] 3. Log analysed: cause found in 1 pass (up to 5 allowed)
  - [x] 4. Fix planned and approved: 1 task, tests: none
  - [ ] 5. Code changes done: in progress
  - [ ] 6. Reviewed
  - [ ] 7. Build and tests
  - [ ] 8. Outcome
  - [ ] 9. Committed
  ```

  A done or skipped step is `[x]` (skipped ones say "skipped:"); a failed, in-progress or to-do step
  is `[ ]`, with "failed:" or "in progress" where it applies.

## Saving it

After every change, write the same markdown list to `.logs/<ticket ID>/progress.md` (git-ignored),
whole, under a line `Updated <UTC time>`. It is what a resumed chat shows first, and the developer can
open it at any time.

## Resuming

When `qatalyst-ticket-start` resumes a ticket, or `qatalyst-ticket-ship` runs on its own, rebuild the
checklist before anything else: read `progress.md` if it exists, then correct it from what is on disk
(the "Resuming" table in `qatalyst-ticket-start` wins over the file: `log-analysis.md`, `tasks.md`, the
ticked tasks, the ticket branch, the commits). Steps whose evidence is on disk are done; the step you
resume at is in progress. Show it once, then carry on.
