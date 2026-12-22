---
mode: agent
model: ['Claude Sonnet 5.5 (copilot)']
description: Finish a ticket with a local commit, quickly — one review pass, one fix pass, the workflow outcome, then one question and the commit. Never pushes or opens a PR. Usage: /qatalyst-ticket-ship
---

Run the `qatalyst-ticket-ship` skill:

1. Confirm every `tasks.md` task is ticked.
2. Run `qatalyst-code-reviewer`, the security and error-handling reviewers the changed files call
   for, and the independent fix approver, each once.
3. Hand every comment and finding to `qatalyst-developer` in one fix pass. Nothing is reviewed again.
4. Build and run the unit tests only if the developer hasn't already done so on the final diff.
5. Say **Workflow outcome: Successful** or **Not successful**, with the reasons.
6. Write the commit message and ask once: commit, change the message, or cancel.
7. On "Commit", commit the ticket's files in each repo with that message. Nothing is pushed, no PR
   is opened and the ticket isn't moved.
8. When the outcome was Successful and every commit went through, delete the ticket's working files in
   `.logs/<ticket ID>/` and keep `workflow-report.md`.

Keep the progress checklist up to date from "Reviewed" to "Committed" (the
`qatalyst-progress-checklist` skill), rebuilding it from what's on disk first.
