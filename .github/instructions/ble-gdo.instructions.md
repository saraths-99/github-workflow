---
applyTo: "**/ios_gdo_sdk/Sources/**,**/ConsumerSdk/Havasu/**"
---

# GDO BLE conventions

- The garage door opener stack (`GDOSDK`, in `ios_gdo_sdk`) is separate from the lock stack — see
  `ble-halo.instructions.md`. Never share connection state, queues or secure-channel code between them.
- Commands (`SDK/Business/GDOCommand`) go through `GDOCommander` and the modality's own queue
  (`V1BLEGDOModality`) — don't bypass them, even for a "simple" command. The queue drops a duplicate of
  a command already waiting.
- The secure channel handshake is never weakened or skipped for testing — use mocks instead.
- No key material, token or raw BLE payload in a log statement.
- New commands get a mocked test — see the `qatalyst-new-ble-command` skill.
