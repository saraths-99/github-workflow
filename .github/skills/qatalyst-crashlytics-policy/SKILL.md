---
name: qatalyst-crashlytics-policy
description: >
  Mandatory fail-closed policy for Crashlytics evidence, disposition, minimal
  fixes, regression tests, resume validation, and final-diff approval.
---

# qatalyst-crashlytics-policy

## Scope and precedence

Applies when the ticket, comments, attachment metadata or safely parsed
content identify Firebase Crashlytics, an exported crash/ANR/native event,
or when `log-analysis.md` has `analysis_kind: crashlytics`. Scope persists
on resume and direct calls to log-analyser, planner, developer, or ship.
Do not evade it by renaming/removing metadata or choosing another entry point.
If scope cannot be resolved, classify safely before any production edits.

For this scope ONLY this policy replaces the existing rules that:
- force an app fix for Android-only reports;
- prescribe a small speculative fix at low confidence or allow "go anyway";
- recommend no tests for small fixes or allow an unqualified test opt-out;
- reuse analysis because a file exists;
- forbid re-review after review fixes;
- permit "Commit anyway" with unsuccessful validation.
All unrelated tickets and all stricter safety/authorization rules are unchanged.

## Precondition: stack trace .txt attachment (stop immediately)

Every Crashlytics ticket must have at least one attached `.txt` stack trace
file (case-insensitive extension) in the Jira attachment list, referenced by
or accompanying the description. Check this from the intake attachment
metadata BEFORE any download, parsing, source mapping, planning, branch or
other work. A pasted trace in the description or a comment, a Crashlytics
console link, a screenshot, `.zip`/`.log`/`.json` files, or a renamed
non-text file do NOT satisfy it.

If no `.txt` attachment exists:
- Stop at once. Do not write `log-analysis.md`, `tasks.md`, create a branch,
  edit code, ask for a timestamp, or run the analyser/parser.
- Tell the user plainly: "Crashlytics ticket <ID> has no .txt stack trace
  attached, so analysis and fix can't proceed."
- Show a ready-to-paste Jira comment:
  "Unable to start Crashlytics analysis: no stack trace .txt file is attached
  to this ticket. Please attach the full exported stack trace (.txt) for the
  target crash event, plus the app version/build if not already stated, then
  re-submit."
- Never post it, transition the ticket, or offer a "continue anyway" option.
  Re-run only after the user says a file was attached, re-reading the
  current attachment list.

A `.txt` file that is empty, unreadable, or contains no stack trace is
NEEDS_EVIDENCE through the normal gate below.

## Disposition gate

| Decision | Required evidence | Permitted next step |
|---|---|---|
| FIX_APP | Identified causal mechanism, affected-source correspondence sufficient to establish it, checked relevant callers, and a bounded app/first-party fix or supported mitigation | Approved plan, then implementation |
| NEEDS_EVIDENCE | Cause, ownership, relevance, version mapping, material parser coverage, or remedy remains uncertain | Explain gaps; collect specific evidence and re-analyse; no production edits |
| NO_APP_CODE_CHANGE | Identified mechanism, evidence of external/expected origin, checked app integration and reasonable supported mitigations, no justified app-code change | Explain why, impact/unknowns and external next steps; stop fix flow |
| ALREADY_FIXED | Same demonstrated mechanism addressed in current source, exact path/commit verified; any remaining release scope identified | Explain existing fix vs affected build; stop production-fix flow |

Only FIX_APP with `triage_status: complete` and
`root_cause_status: identified` enters planning/implementation. Missing,
malformed, incomplete or stale metadata fails closed to NEEDS_EVIDENCE.
An identified cause outside app repos does NOT automatically imply no fix:
check app misuse and safe mitigation. A vendor/top frame or Android-only
occurrence is never sufficient. No fix is a recommendation, not auto-closure.

For non-FIX_APP results, show the developer the report's note and path and
end without creating a branch/plan, editing production code, committing or
transitioning Jira. If tasks/branch/changes already exist, preserve them,
mark the old plan superseded where appropriate through the planner, and
stop further work; do not delete, reset, stash or commit them automatically.
No "Go with a fix anyway" override. Fresh evidence can change disposition.
A separate approved investigation/diagnostic change is not a crash fix and
must not be represented as FIX_APP or as this incident being resolved.

## Freshness and resume

Before planning, implementation, and ship, compare the report with current
relevant ticket/comments, attachment IDs AND SHA-256 values, parser/policy
versions, target event and affected/proposed repo revisions. A renamed file
or equal filename is not a checksum match. If content cannot be verified,
don't mark it fresh. Legacy reports without this contract need re-triage.

A planned implementation naturally changes the working tree. Compare against
the recorded baseline plus approved ticket diff: expected changes do not
invalidate their own analysis. New attachments, material ticket corrections,
base/dependency changes, unexplained edits or broader findings do. Re-triage
against the new evidence; if the mechanism/plan changes, have the planner
revise and obtain approval before continuing. Never silently retarget a SHA.

If re-triage cannot establish FIX_APP, stop even when tasks are all ticked.
Resume tables, `no-fix.md`, stale workflow reports and old approval messages
cannot bypass this gate. Reusing an old independent verdict on a new diff
is forbidden.

## Planning: smallest sufficient fix, not smallest diff at any cost

Record in `tasks.md`:
- `**Crash policy:** v1` and `**Tests:** write`;
- evidence report identity, target event, affected build and baseline SHAs;
- demonstrated mechanism and exact behavior changed/preserved;
- named callers/contracts, blast radius, out-of-scope work;
- regression test and adjacent success/boundary tests;
- exact build/test targets after inspecting actual Gradle configuration;
- any justified test limitation and explicit alternative validation.

Use existing patterns. No unrelated cleanup, new dependency, arbitrary
retry/delay, blanket catch/exception swallowing, crash-report suppression,
destructive reset, or unbounded fallback. Do not equate fewer lines with
correctness. If the sufficient fix requires broader scope, stop and re-plan.
Keep cancellation, ordering, error propagation, public contracts, storage,
security and BLE behavior unchanged except what the approved fix needs.

Ask Approve / Request changes / Stop for the plan. Do NOT offer the generic
No tests option or let a user choose among unproven causes as if proven.
Manual/instrumented substitutes require a specific technical reason and
explicit approval in the plan; convenience or a small diff is not a reason.
A request to skip necessary validation stops the successful-fix workflow.

## Regression and validation contract

Reuse or update accurate coverage rather than duplicate tests. The test writer
must exercise the real faulty behavior, not a copied implementation or only
mocked behavior. When feasible, prove regression fails without the production
fix and passes with it. Use a disposable worktree/test harness or controlled
patch in an isolated copy; never reset/revert the developer's worktree or
silently discard edits. Record commands, exact input revisions, test totals
and assertions. If a red/green demonstration is not possible, explain why,
provide the strongest appropriate alternative, and obtain plan approval.

Cover the reported failure, normal success and relevant boundaries/callers.
For lifecycle/race/coroutine bugs use controlled scheduling, not sleeps;
check cancellation, repeated calls, stale callbacks and ownership as relevant.
For framework/hardware-only behavior use appropriate instrumentation/device
validation, plus unit-testable owned logic where feasible. A manual plan is
not a test result. Unexecuted mandatory validation means Not successful.

Build changed repos/modules and relevant dependents/variants according to the
actual module/repo graph, with local settings not committed. Inspect test
reports for failures, errors, skipped/unexecuted expected tests and actual
test counts even when Gradle exits zero. A zero-test task is not proof of
regression coverage. Do not invent Gradle target names or claim a build ran
when tools/dependencies/device access were unavailable. Do not weaken tests,
disable checks or suppress failures to obtain green.

## Final-diff approval and local commit

Use `qatalyst-ticket-ship`'s existing reviewers, including security/error
handling where applicable and the independent approver. Start with a snapshot
of each repo's base SHA and complete proposed ticket file set (including new
untracked tests). Give reviewers the analysis, plan, test evidence and final
diff, never the developer's private reasoning.

Initial review -> at most one consolidated developer fix pass -> if ANY
reviewed file changes, rerun the reviewers relevant to those changes AND the
code reviewer and independent approver on the complete updated ticket diff.
This is at most two review rounds per ship invocation. New/unresolved findings
or no independent verdict after round two stop completion. If a finding needs
no code change, the reviewer/approver must explicitly resolve it; the
implementer's claim that it is fixed does not close it.

Require a fresh `Verdict: APPROVED` on the FINAL snapshot from the independent
model required by the existing model policy. If model identity/independence
cannot be established, stop; no silent substitute or self-approval. A manual
review may inform investigation but does not silently satisfy this gate.

Reuse build/test evidence only if it corresponds to that exact final
production/test/dependency/config snapshot. Otherwise rerun. Record the
snapshot/base/file identities and commands/results in the workflow report.
The commit-message file and a report-only outcome update do not invalidate
code/test results, but new or changed code/tests/config do. Check the actual
staged diff against the approved snapshot before committing; no unrelated
staged files or omitted new tests. Changing the local isLocalBuild switch
as prescribed is the only ignored local-build normalization.

Successful requires: fresh FIX_APP; approved current plan; all mandatory
validation executed and passing on final snapshot; no unresolved findings;
independent APPROVED on final snapshot; and no unexplained scope drift.
Otherwise report **Workflow outcome: Not successful**, with blockers, and
stop before commit-message/commit steps. No "Commit anyway" for this path.
Keep existing explicit local-commit confirmation, staging safeguards and
no-push/no-PR/no-Jira-transition behavior. Never guarantee zero regressions;
state precisely what was verified and what remains uncertain.
