---
mode: agent
model: ['Claude Sonnet 5.5 (copilot)', 'Claude Sonnet 5 (copilot)']
description: Change stored data (Core Data, Realm, UserDefaults, Keychain) with a migration.
---

Run the `qatalyst-storage-migration` skill for the change described in the argument: find the store,
make the change with its migration, then hand off to `qatalyst-test-writer` for a test that upgrades
data written by the previous version.
