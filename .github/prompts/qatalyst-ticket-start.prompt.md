---
mode: agent
model: ['Claude Sonnet 5.5 (copilot)']
description: Start a ticket using evidence-specific triage, planning, validation and a confirmed local commit.
---

Run the `qatalyst-ticket-start` skill for the ticket ID given as an argument:

0. Only in VS Code, run `python3 .github/token-tracker/scripts/token_tracker.py mark <ticket ID>` so
   this chat's token usage is linked to the ticket (skip silently anywhere else, or if it can't run).
   Then check Repowise is ready (installed, and every repo indexed and current); if not, ask the
   developer to set it up, continue without it, or stop — see the skill's "Repowise check".
1. Read the ticket's Jira issue type and project key, match the project key against this repo's
   configured `jira_projects`, and compare the issue type against that project's own
   `bug_issue_types`. If it's a bug and `log-analysis.md` doesn't exist yet, hand off to
   `qatalyst-log-analyser` first and wait for it to finish — don't require a separate manual step for
   this.
2. Hand off to `qatalyst-bug-planner` (for a bug) or `qatalyst-feature-planner` (otherwise) — it
   reads the ticket, its Confluence/Figma links and the matching workflow doc, writes to the
   deterministic `specs/<bug|feature>/<ticket ID>/tasks.md` path (same path `qatalyst-log-analyser`
   already used, for a bug). Ask for approval: approve, request changes, or stop.
3. Create no branch yet: the work is done on the branches the repos are already on.
4. Ask whether to move the ticket to In Progress.
5. Hand off to `qatalyst-developer` to work every task; if the plan stops fitting, get it updated
   and re-approved.
6. Once every task is ticked, run the `qatalyst-ticket-ship` skill straight away, without asking
   first: one review pass, the workflow outcome (successful or not), then one question before the
   commit, which also asks about the branch of each repo that has changes. If the developer agent reports it is stuck, tell the developer and ask what to do instead
   of waiting.

If the ticket was started before, resume instead of starting over: an existing draft goes straight
to the approval question, a started or ticked task goes straight to implementation from the
first unticked task, and all tasks ticked goes straight to the ship step (see the skill's
"Resuming" section).

Keep the ticket's progress checklist from start to commit (the `qatalyst-progress-checklist` skill):
live in VS Code's chat with the `todo` tool, as a markdown list elsewhere, saved to
`.logs/<ticket ID>/progress.md`.

Every question offers options to pick, per the `qatalyst-ask-developer` skill — never an open-ended
one. If no ticket ID is given, ask for one first, offering the developer's own open Jira tickets.

For crash exports read `qatalyst-crashlytics-policy`: non-FIX_APP stops before planning, crash tests
are not a small-fix opt-out, and ship requires final-diff approval. Do not bypass these gates by
resuming an existing task file.
