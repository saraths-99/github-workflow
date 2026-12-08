---
mode: agent
model: ['Claude Sonnet 5.5 (copilot)', 'Claude Sonnet 5 (copilot)']
description: Add a lock or GDO BLE command through that stack's queue and secure channel.
---

Run the `qatalyst-new-ble-command` skill for the command described in the argument: confirm the stack
(lock or GDO) from `tasks.md`, add it through that stack's existing path with a timeout and error
handling, confirm no key material is logged, then hand off to `qatalyst-test-writer` for a mocked test.
