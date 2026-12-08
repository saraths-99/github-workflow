# Architecture

> The app repo's own `repository_halo_ios/.github/copilot/architecture.md` describes the app in depth.
> This file adds what the workflow needs across repos. Facts were read on 2026-12-08.

## Repositories

Checked out side by side in one folder.

| Repository | Provides (pods / modules) | Base branch seen |
|---|---|---|
| `repository_halo_ios` | The app (`Kwikset.xcworkspace`): Kwikset and Weiser | `develop` |
| `repository_sdk_ios` | `ConsumerSdk` (facade `SpectrumSdk`), `AuthSDK`; also multifamily, property and user management SDKs | `develop` |
| `ios_core` | `HhiCore`, `HhiCoreExtensions`: Keychain wrapper, injection keys, logging, geofence | `develop` |
| `ios_common_ui` | `HhiCommonUi`: shared SwiftUI components | `develop` |
| `ios_gdo_sdk` | `GDOSDK` (facade `HavasuSpectrumSdk`): garage door openers | `develop` |
| `ios_multifamily_otau_sdk` | `CommonOTAUSDK`: firmware update | `develop` |
| `repository_swiftybluetooth` | `SwiftyBluetooth`: the CoreBluetooth layer | `develop` |
| `repository_ios_connectivity` | `ConnectivityNetwork`: reachability. **TBD:** not cloned in the copy read | — |
| `ios_distributable_sdk` | `FoundationExtras`, pinned to a commit. A dependency only: don't change it for a ticket | `main` |

`ios_multifamily` is outside this workflow (last commit 2022). **TBD:** confirm with the team.
**TBD:** which repository the spec folder is committed in when a ticket touches more than one.

## Layers

SwiftUI views → view models → coordinators and contexts → SDK service protocols. Domain logic, BLE,
networking and caching live in the SDKs; the app has no use-case layer. `Features/Announcements` is the
one app-owned repository and data-source stack. `Kwikset/Features/*` is coordinator-based;
`Kwikset/Views/*` is older flat view and view model pairs.

## Dependency injection

Initializer parameters defaulting to SDK singletons, plus `HhiCore`'s `@Injected` keys in places.

## BLE

- Locks: `ConsumerSdk/LockSdk` and `ConsumerSdk/Interfaces/Ble`; commands conform to `LockCommand`.
- Garage door openers: `GDOSDK`, with its own commander, queue and secure channel.
- Both sit on `SwiftyBluetooth` or CoreBluetooth and are kept separate.

## Storage

- App: `UserDefaults` (`PersistedSettings`) and Keychain. Its Core Data model is an unused template.
- `ConsumerSdk`: Core Data cache (`Modules/Caching/CoreData/DataModel.xcdatamodeld`).
- `GDOSDK`: Realm (`Caching/RealmPersistenceProvider.swift`, `schemaVersion` with `migrationBlock`).
- The `Podfile` also takes SQLCipher builds of `SQLite.swift` and `FMDB`. **TBD:** which data they hold.

## Error handling

Combine publishers with `Error` or a module error enum.

## Logging

`HhiCore`'s `log` functions print in debug builds and write to a file in release builds
(`Utilities/Log.swift`). `ios_distributable_sdk` has a second logger with its own format. **TBD:** which
file QA attaches to a bug ticket.

## Testing conventions

XCTest, with Quick and Nimble in places. App tests: `KwiksetTests`, `KwiksetUITests`; plans
`All.xctestplan`, `Annoucement.xctestplan`, `HomeUserBanner.xctestplan` (the last uses
`selectedTests`). SDK repos keep their own `Tests/` with `Mocks/` and `Spies/`.
