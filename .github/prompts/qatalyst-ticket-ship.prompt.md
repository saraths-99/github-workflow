---
mode: agent
model: ['Claude Sonnet 5.5 (copilot)']
description: Validate and locally commit a ticket; Crashlytics requires final-diff approval.
---

Run `qatalyst-ticket-ship`. It owns review, validation, outcome and the
explicit local-commit confirmation. For Crashlytics scope read
`qatalyst-crashlytics-policy` and use the ship skill's Crashlytics path,
including bounded re-review and stopping on unsuccessful gates. Never push,
open a PR or transition Jira. Do not duplicate the generic one-review rule here.
