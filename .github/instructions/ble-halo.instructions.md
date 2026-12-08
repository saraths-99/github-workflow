---
applyTo: "**/ConsumerSdk/LockSdk/**,**/ConsumerSdk/Interfaces/Ble/**,**/repository_swiftybluetooth/Sources/**"
---

# Halo BLE conventions

- The lock stack is in `repository_sdk_ios` (`ConsumerSdk`'s `LockSdk` and `Interfaces/Ble`) over
  `SwiftyBluetooth`. It is separate from the GDO stack — see `ble-gdo.instructions.md`. Never share
  connection state, queues or secure-channel code between the two.
- A command is a `LockCommand` type sent through the lock's existing interface and secure channel, not
  a direct `CoreBluetooth` write — see the `qatalyst-new-ble-command` skill.
- Every command has a timeout, and every failure reaches the caller as an error on the publisher.
- No key material, token or raw BLE payload in a log statement, a shell command or PR text.
- New commands get a test against the mocks (`MockBlePeripheral`, `MockBleScanner`) — a real lock is
  never required to exercise the command's logic.
- There are several models (`LockModelType`: Aura, Aura 2, Halo keypad, touchscreen, fingerprint,
  Halo 3 and 3 Plus, puck, Spark, multifamily). Capability is modeled with protocols
  (`AccessCodeAccessible`, `FingerprintAccessible`, `ScreenSecurable`, `WifiProvisionable`), not a
  single model flag. A new command checks the protocol rather than assuming every lock supports it.
- `repository_swiftybluetooth` is shared by every BLE caller: a change there needs its callers checked.
