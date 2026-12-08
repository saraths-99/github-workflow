---
name: qatalyst-new-ble-command
description: >
  Adds a lock or GDO BLE command through that stack's existing interface, queue
  and secure channel, with a timeout, error handling and a mocked test. Never
  logs or hardcodes key material.
---

# qatalyst-new-ble-command

Used by `qatalyst-developer` (directly, or via `qatalyst-new-feature`) for a task that adds or changes
a BLE command. The lock and GDO stacks are never mixed — pick the one the task's `tasks.md` entry names.

## Steps

1. Confirm from `tasks.md` which stack the command belongs to, and read that stack's instruction file —
   `ble-halo.instructions.md` or `ble-gdo.instructions.md` — before writing anything.
2. Add the command type beside the existing ones and send it through the stack's existing path — never
   a direct characteristic write.
3. Give it a timeout, and complete the publisher with an error on every failure path.
4. Confirm no key material, token or raw payload reaches a log statement.
5. Hand off to `qatalyst-test-writer` for a mocked test covering success, the timeout and at least one
   error — never require a real lock or GDO unit.

## Done means

The command works against the mocks, uses the existing queue and secure channel, and nothing secret is
logged.
