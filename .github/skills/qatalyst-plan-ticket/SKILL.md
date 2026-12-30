---
name: qatalyst-plan-ticket
description: >
  Turns ticket inputs (the Jira ticket, Confluence/Figma links, and for a
  bug, log-analysis.md) into one approved tasks.md — the shared mechanics
  behind both bug-planner and feature-planner.
---

# qatalyst-plan-ticket
Crashlytics override: `qatalyst-crashlytics-policy` replaces conflicting Android-only/no-tests/go-anyway/once-only-review rules for that scope only; non-FIX_APP or stale reports block progress.



Used by `qatalyst-bug-planner` and `qatalyst-feature-planner`. Each of those agents states only
what's specific to a bug or a feature; this skill is the shared mechanics of building and gating
`tasks.md`.

## Steps

1. Gather inputs: use `qatalyst-jira-ticket-intake` for the ticket itself, plus any linked Confluence
   pages (Figma links are noted but not fetched: no Figma server is configured), `project-context.md`, and
   `architecture.md`. For a bug, fold in `log-analysis.md`'s root cause and suggested fix rather
   than re-investigating. If `log-analysis.md` lists two candidate root causes instead of one,
   don't pick for the developer — list both under Open Questions with their trade-offs; the
   approval question (see Gate) asks which to implement, and you write the checklist for the
   answer. If `log-analysis.md` is instead the
   no-log stub (no attachment, developer confirmed UI-only, log analysis skipped), there is no root
   cause to fold in — step 2 is where you find one instead of re-investigating logs that don't
   exist.
   Take the ticket's **platform scope** from `qatalyst-jira-ticket-intake` (Android only · also on iOS
   · not stated); see "Android-only tickets" below.
2. Use `qatalyst-code-lookup` to ground every claim in the real code — callers, existing signatures,
   and why a pattern is the way it is before changing anything near it. For a no-log bug ticket,
   this step *is* the root-cause investigation: use the ticket's description, comments, and any
   screenshot to identify the affected screen/component, then use `qatalyst-code-lookup` and the
   relevant `.github/instructions/` file (`xml-ui.instructions.md` for most UI issues) to pinpoint
   the exact file and cause before writing Approach — a vague "investigate the UI" approach isn't
   acceptable here any more than it would be for a log-backed bug.
3. **Fix check**, before writing anything (see the section below). Only when it finds nothing wrong,
   or the developer says to go ahead, carry on to step 4.
4. Write `tasks.md` to `specs/<bug|feature>/<ticket ID>/tasks.md` (see `qatalyst-spec-folder-resolution` —
   deterministic from the ticket's type and ID, nothing to ask about), using the
   `tasks-template.md` shape: What & why,
   Acceptance criteria (Given/When/Then, one per testable behavior; for a bug, the first one is the
   reported scenario itself, so the fix gets a test that reproduces it, unless it's a small fix: see
   "Keep it simple"), Edge cases (what else could
   go wrong around the change, each tied to the task whose test covers it — drawn from the callers
   and dependents step 2 found, `log-analysis.md`'s unexplained items, and `testing.instructions.md`'s
   checklist), Approach (only the sections that apply, citing the module map in
   `copilot-instructions.md`), Out of scope, Open questions,
   then the ordered task checklist. Each task names the project skill `qatalyst-developer` should
   use and what `qatalyst-test-writer` should cover — the acceptance criteria and edge cases its
   test exercises (write `**Tests:** write` under the title, or `none` for a small fix: see "Keep it
   simple" and the Gate). Approach is the easiest fix, per "Keep it simple". The last task is always the review —
   `qatalyst-code-reviewer` (and `qatalyst-security-reviewer` when the diff touches a sensitive
   area) against this ticket's `tasks.md`.
5. Size the file to the ticket — a one-line fix gets a short file and a single task, with no
   section filled in just because the template has it; a cross-repo
   feature gets the full set of stories, criteria, and approach detail.
6. Show the full draft in chat, including the `specs/<bug|feature>/<ticket ID>/` path it lives in.

## Keep it simple

These three rules shape every draft, bug or feature. Where another rule here asks for more (a test,
an edge case, an approach section), these decide how much.

**The easiest fix is the primary fix.** The fix you plan is the easiest change that fixes the cause:
the fewest files and lines, using the code and patterns already there, with no new class, layer,
abstraction, dependency or refactor. Easiest still means it fixes the cause, not one that hides the
symptom or swallows the error. If a bigger fix exists (a refactor, the same fix in several places, a
new mechanism), list it under Open questions as an alternative, with what it would add and why it
isn't the primary; plan it only if the developer asks for it at the Gate. When `log-analysis.md` has
two candidate causes, give each its easiest fix, and put the one with the easier fix first.

**A small fix gets no tests by default.** A fix is small when all of these hold: one task; at most
2 files in one repo and about 20 changed lines; no new file or class; and it changes none of a
signature other modules call, a Room entity or migration, a BLE command or secure channel, Koin
wiring, or security-sensitive code (tokens, keys, crypto, permissions). Draft a small fix with
`**Tests:** none`: no Test lines, no edge-case ties, and for a bug the manual check that shows it
fixed under Open questions in place of the reproducing test. At the Gate, **No tests for this
ticket** is then the recommended option. On "Write tests", set `**Tests:** write` and add what
"Write tests" needs (the Test lines, the edge-case ties and, for a bug, the reproducing test); that is
the developer's answer applied, so it needs no second approval. Any fix that isn't small keeps
`**Tests:** write`, with **Write tests** recommended. Say in What & why which it is, in one line
("Small fix: one file, ~6 lines; no tests unless you ask").

**Low confidence keeps the fix small.** When the cause isn't settled (`log-analysis.md` ended
inconclusive or with two close candidates, it gives low confidence in the top cause, the no-log stub
left you a cause you couldn't confirm in the code, or the fix check found Ambiguous and the developer
went ahead), plan the smallest targeted change at the most likely point, such as a guard, a bound
or a corrected condition. Nothing speculative: no refactor, no fixing several places "to be safe",
no new mechanism, no defensive changes the evidence doesn't point to. Say the confidence plainly in
What & why, name the manual check that would confirm the fix, and list the bigger fixes as
alternatives under Open questions. The small-fix rule above then applies as usual.

## Android-only tickets

When the platform scope is **Android only** (QA says the issue is not seen on iOS), the fix is a
change in the Android app repos and nothing else. iOS runs against the same lock firmware and cloud
and works, so those are not where the difference is. Don't plan a firmware or cloud/backend change
as the fix, don't make "ask the firmware or backend team to change it" a task, and don't choose a
firmware or cloud route even when one is possible. Look for what Android does differently: the BLE
stack and its timing, permissions, lifecycle and background limits, threading, OEM behaviour, and the
app's own handling of a response the other platform copes with. A workaround for an Android
platform quirk is an Android fix and is fine. Say in What & why that the ticket is Android only and
why the plan stays in the app. Firmware, cloud and backend areas still go in the report's related
areas, marked "not a fix target: not observed on iOS". For "also on iOS" or "not stated", plan as
usual and let the fix check weigh firmware and cloud.

## Fix check

Before drafting, decide whether a fix is actually there to plan. Look for exactly three findings, and
only when you can point at evidence; a hunch is not a finding, and most tickets have none.

- **Already fixed.** The code the ticket is about already does what the fix would do, so the
  reported scenario can't happen as the code reads now. Cite the file and lines. If only some
  callers or paths are covered, that is not this finding: plan the rest and say in What & why what
  is already done.
- **Blocked.** The fix would need something the app can't do: an OS or platform restriction, a
  store policy (Google Play and the like), a permission the app can't be granted, a limit in
  firmware, a third-party SDK or a backend outside these repos. On an Android-only ticket a
  firmware or backend limit is not a blocker for the fix check: the app change is still the fix, so
  look for an Android-side one first. Cite where you read it: the code, a
  ticket comment, or a linked page. Never assert a policy or platform rule from memory; if you
  can't cite it, or aren't sure it applies, that is **Ambiguous**, not Blocked.
- **Ambiguous.** After steps 1 and 2 you still can't name the file and the change with evidence:
  `log-analysis.md` is inconclusive (or the no-log stub) and step 2 found no cause in the code
  either, or the ticket allows two readings of what "fixed" means and the code doesn't settle it.
  (Two candidate causes in `log-analysis.md` is not this: that has its own question at the Gate.)

On a finding, don't write `tasks.md`. Ask (see `qatalyst-ask-developer`), stating which finding it
is and the evidence: **Do not produce a fix** · **Go with a fix anyway**. If you're running as a
sub-agent and can't ask, return the finding, its evidence and those options to
`qatalyst-ticket-start`, which asks and runs you again with the answer.

- **Do not produce a fix.** Write `.logs/<ticket ID>/no-fix.md` (git-ignored): the finding, the
  evidence, and what would have to change for a fix to be possible (a clearer repro, a decision, a
  permission, a fix elsewhere), followed by the team note below when there is one. Write no `tasks.md`; the flow ends there with no branch, no
  Jira transition and no developer run. Say the file's full path.
- **Go with a fix anyway.** Write `tasks.md` as usual, with the finding as the first item under
  Open questions: `**Fix check (<finding>):**` its evidence, and "the developer chose to go ahead".
  Then plan the best fix that finding allows, never one that pretends it isn't there:
  already fixed → only what the code still lacks (an uncovered caller, a missing test), saying what
  the code already does; blocked → the best workaround inside the limitation, never one that breaks
  the cited policy or permission, with the risk and the manual check named; ambiguous → the most
  likely fix, kept small per "Keep it simple", with the readings you didn't pick listed as alternatives. On an Android-only ticket
  every one of these stays an app change; never a firmware or backend change. If nothing is left to
  change, say so and stop instead of inventing a task.
  Delete `no-fix.md` if it exists. The team note below is written either way.

## Note for the team outside the app

When the cause, or a candidate cause, sits outside the app (the lock's firmware, the cloud or
backend, or a third-party SDK) and the ticket's platform scope is not Android only, write
`.logs/<ticket ID>/outside-app-note.md` (git-ignored): a note the developer can paste to that team.
Write it whichever way the fix check goes, and when `log-analysis.md` ranks such a cause even if the
fix check found nothing. Skip it when nothing points outside the app, and on an Android-only
ticket, where firmware and the cloud aren't suspects. Use these headings, and write "not stated" for
anything the ticket, the log or the code doesn't give you:

```
# Note for the <firmware | backend | SDK vendor> team — <ticket ID>
Ticket: <ID and title> · Lock model: · Firmware version: · App version: · Phone and Android version:

## What was seen
The behaviour, when (the issue time and window), and the evidence in a few short redacted log lines.

## What the app did
The sequence of commands or requests the app sent, in order, from the code, with file names.

## Expected and actual
What should have happened, and what did.

## What we need from you
One or two specific questions or checks for that team, such as the behaviour on a given firmware
version or the response the backend returns for a given request.

## What the app does meanwhile
The workaround in `tasks.md` and its risk, or "none planned".

## Still unknown
What nobody has confirmed.
```

Rules: use only facts from the ticket, `log-analysis.md` and the code, never what you assume firmware
or the backend does. No token, key, JWT, email, serial number, device address or raw BLE payload in
it. It is a note for the developer to send; never post it anywhere yourself. Say its full path.

## Gate

Nothing starts until the developer approves the draft. Ask for approval with options, per
`qatalyst-ask-developer`: approve, request changes (the one answer that takes text), or stop —
plus which root cause to fix, if there are two, plus, the first time the draft is shown, whether to
write tests: **Write tests** or **No tests for this ticket**, with the one "Keep it simple" picks marked
recommended (no tests for a small fix, tests otherwise). Ask it in the same call, not
afterwards. Don't ask it again when the draft is shown a second time; its `Tests:` line stands. If
you're running as a sub-agent and can't ask,
return the draft's path and that question to `qatalyst-ticket-start`, which asks it. On "request
changes", revise the draft and ask again. On "No tests", set `**Tests:** none`, delete every task's
Test line and the edge-case "→ Task N's test" ties, and for a bug replace its reproduce-it test with
the manual check named under Open questions (say so there, even if only "no reproduction beyond the
report"). That edit is the developer's own answer applied, not a change to the plan, so it needs no
second approval; say in one line what you removed. On "Write tests" for a draft that says
`**Tests:** none` (a small fix), add the test parts back the same way, per "Keep it simple", and say
in one line what you added.

## If the plan changes mid-ticket

If `qatalyst-developer` or `qatalyst-test-writer` hits something that invalidates the plan, update
`tasks.md` and get it re-approved (approve the updated plan, or stop) before implementation
continues — don't let the code and the spec
drift apart silently.
