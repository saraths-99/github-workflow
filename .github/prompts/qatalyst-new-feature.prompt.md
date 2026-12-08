---
mode: agent
model: ['Claude Sonnet 5.5 (copilot)', 'Claude Sonnet 5 (copilot)']
description: Implement a feature task end to end, calling the narrower skills as needed.
---

Run the `qatalyst-new-feature` skill for the task described in the argument (or the current `tasks.md`
task in progress, if no argument is given): read its `tasks.md` entry, call
`qatalyst-new-api-call`/`qatalyst-new-ble-command`/`qatalyst-storage-migration`/`qatalyst-new-screen` as
needed, wire the result together, and hand off to `qatalyst-test-writer` for anything not covered.
