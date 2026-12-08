---
name: qatalyst-new-feature
description: >
  Implements a feature task end to end: SwiftUI view, view model, coordinator and
  SDK service work. Calls the narrower skills (qatalyst-new-screen,
  qatalyst-new-api-call, qatalyst-new-ble-command, qatalyst-storage-migration)
  rather than duplicating their steps.
---

# qatalyst-new-feature

Used by `qatalyst-developer` for a `tasks.md` task that spans the full stack — not just one layer.
This skill is an orchestrator: it decides which narrower skills a task needs and calls them in the
right order, rather than writing a view-to-storage stack by hand.

## Steps

1. Re-read the task's entry in `tasks.md` (its Approach section and the task block itself) for which
   types, repos and layers it touches.
2. Work from the SDK up: do the SDK repo's part before the app code that calls it.
3. If it needs a new network or AppSync call, call `qatalyst-new-api-call`.
4. If it needs a new BLE command, call `qatalyst-new-ble-command`.
5. If it changes stored data, call `qatalyst-storage-migration`.
6. If it needs a screen, call `qatalyst-new-screen`.
7. Wire the pieces together using the `qatalyst-dependency-wiring` skill.
8. Hand off to `qatalyst-test-writer` for anything the narrower skills didn't already cover.

## Rules

- Never skip straight to hand-writing a layer this skill would otherwise delegate — if a narrower
  skill exists for a piece of the task, use it, so that piece gets that skill's own test and
  conventions automatically.
- Follow the repo boundaries in `copilot-instructions.md`'s module map — don't add a dependency
  between pods without flagging it to the developer first (whichever planner wrote this ticket's
  `tasks.md` updates it and gets it re-approved).
