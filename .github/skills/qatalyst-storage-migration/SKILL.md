---
name: qatalyst-storage-migration
description: >
  Changes stored data safely: a Core Data model version, a Realm schema version
  with its migration block, or a UserDefaults or Keychain key change, with a
  test that upgrades old data.
---

# qatalyst-storage-migration

Used by `qatalyst-developer` (directly, or via `qatalyst-new-feature`) for a task that changes what is
stored on the device.

## Steps

1. Find which store the task changes, and read how it migrates today.
2. **Core Data** (`ConsumerSdk`, `Modules/Caching/CoreData`): add a new model version, never edit a
   shipped one, and check the change fits lightweight migration. If it doesn't, stop and report a plan
   mismatch.
3. **Realm** (`GDOSDK`, `Caching/RealmPersistenceProvider.swift`): raise `schemaVersion` by one and
   handle the old version in `migrationBlock`.
4. **UserDefaults or Keychain** (`PersistedSettings`, `@SecureStorage`): read the old key or shape and
   carry its value over; a renamed key must not log the user out or reset their settings.
5. Hand off to `qatalyst-test-writer` for a test that stores data in the old shape and reads it back
   after the change.

## Done means

Data written by the previous version is still readable, shown by a test that ran, and nothing secret
moved out of the Keychain.
