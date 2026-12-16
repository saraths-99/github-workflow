# Project context


## What this app does

A SwiftUI iOS companion app for Kwikset and Weiser BLE/Wi-Fi smart locks and Havasu-line garage-door
openers (GDO), shipped as two white-labeled apps from one source tree (`Kwikset/`). A homeowner can
create an account, add and activate locks and GDOs (QR scan, BLE pairing, Wi-Fi provisioning), control
and configure them, manage homes, users and access codes, update firmware, and connect Matter, Alexa,
Google Home and SmartThings. Siri Shortcuts, CarPlay and rich push notifications are delivered by
separate extension targets or scenes.

Most domain logic — accounts, homes, locks, BLE, cloud APIs, caching, firmware — lives in the
`ConsumerSdk` pod (`repository_sdk_ios`). The app is the presentation, navigation, configuration and
integration layer over that SDK.

## Target platform and toolchain

| Item | Value | Source |
|---|---|---|
| Minimum iOS | 16.0 (pods forced to 16.0 in `post_install`) | `Podfile` |
| Language | Swift; pods built with `SWIFT_VERSION = 5.0`, `SWIFT_STRICT_CONCURRENCY = minimal` (a Swift 6 block is commented out) | `Podfile` |
| UI | SwiftUI `App` lifecycle with `@UIApplicationDelegateAdaptor` | `Kwikset/SupportFiles/KwiksetApp.swift` |
| Reactive model | Combine (`ObservableObject`, `@Published`, `AnyPublisher`) with selective `@MainActor`/`async` | throughout |
| Dependency managers | CocoaPods 1.16.2 **and** Swift Package Manager, side by side | `Podfile.lock`, `Kwikset.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved` |
| Workspace to open | `Kwikset.xcworkspace` (CocoaPods) | repo root |
| Lint | SwiftLint (`.swiftlint.yml`; the `SwiftLint` pod 0.63.2 is a transitive dependency of `ConsumerSdk`) | `.swiftlint.yml`, `Podfile.lock` |
| Tests | XCTest targets `KwiksetTests`, `KwiksetUITests`; Quick 7.6.2 + Nimble 14.0.0 in `KwiksetTests`; test plans `All.xctestplan`, `Annoucement.xctestplan`, `HomeUserBanner.xctestplan` | `Podfile`, repo root |

## Repositories

Bitbucket workspace `team_giga_zuul`. The app consumes the others as CocoaPods from `develop` branches
(`USE_LOCAL = false`); setting `USE_LOCAL = true` in `Podfile` switches them to sibling-directory paths
(`../repository_sdk_ios`, `../ios_core`, …).

| Repository | Pods consumed | Role |
|---|---|---|
| `repository_halo_ios` | — | This app |
| `repository_sdk_ios` | `ConsumerSdk/Geofencing` (→ `ConsumerSdk/Core`), `AuthSDK` | Consumer lock SDK (`SpectrumSdk`), GDO façade (`HavasuSpectrumSdk`), auth (`AuthKit`) |
| `ios_gdo_sdk` | `GDOSDK` | GDO BLE/provider SDK, wrapped by `HavasuSpectrumSdk` |
| `ios_core` | `HhiCore`, `HhiCoreExtensions/Geofence` | Logging, `InjectedValues` DI, keychain/secure storage, BLE base |
| `ios_common_ui` | `HhiCommonUi` | Shared SwiftUI design system |
| `ios_multifamily_otau_sdk` | `CommonOTAUSDK` | Common OTA contracts over DarwinTech and Nordic mcumgr |
| `ios_distributable_sdk` | `FoundationExtras` (pinned to commit `0ea9891`) | Foundation utilities |
| `repository_swiftybluetooth`, `repository_darwintechsdk_swiftpackage`, `ios-nrf-connect-device-manager` (`develop`, `havasu-develop`), `repository_ios_connectivity`, `repository_-aws_appsync`, `sqlcipher` | `SwiftyBluetooth`, `DarwinTechSdk`, `iOSMcuManagerLibrary`, `iOSMcuManagerLibraryHavasu`, `ConnectivityNetwork`, `AWSAppSync`, `SQLite.swift/SQLCipher` | Forks of BLE, OTA, reachability, AppSync and SQLCipher libraries |

`repository_ios_connectivity` is also present at the repo root as a git submodule entry.

## Workflow notes

- Tickets branch from `develop` (**TBD:** confirm).
- `ios_distributable_sdk` is a dependency only, pinned to a commit (base branch `main`): don't change it for a ticket.
- `ios_multifamily` is outside this workflow (last commit 2022). **TBD:** confirm with the team.
- **TBD:** which repository the spec folder is committed in when a ticket touches more than one.
- The workflow runs in VS Code with GitHub Copilot, on macOS, and builds and tests with the `mobilebuildmcp` server (`xcodebuild` when it isn't running):
  see `.github/instructions/build.instructions.md`.

## Repository layout

```
repository_halo_ios/
├── Kwikset/                    # All app source, shared by every brand × environment target
│   ├── SupportFiles/           # @main app, AppDelegate, UserAuth, AppEnvironment, Amplify client, per-target Info.plists + amplifyconfiguration.*.json
│   ├── Features/               # Coordinator-based feature modules (newer code)
│   ├── Views/                  # Older screen folders (Home, HomeSettings, Lock, LockSetting, LockCard, UserAccess, Matter, Splash, Login, Main, Pdf …)
│   ├── Common/                 # AppEventBus, DependencyInjection, AuthenticatedAPIWorker, APIError, LongRunningTask, Locks, UI/{WebView,MapView,Label,FormFields,PendingStateError}
│   ├── Utils/                  # AmplifyAuthenticator, BLEManager, AIAgentManager, BiometricChecker, Components, CustomViews, Extensions, Logger, KwisetSecureStore, InternetManager
│   ├── Persistence/            # PersistedSettings, PersistenceController (Core Data), MigrationManager (1.x DB import)
│   ├── ShortcutSupport/        # Code compiled into the Shortcuts extensions (intent handlers, URLSession client, keychain)
│   ├── Models/, Data/ImageCache/, Resources/ (assets, Lottie, en / es / fr-CA)
├── NotificationService-{Prod,Beta,Int2,QA2,Stability,Stability2}/   # UNNotificationServiceExtension (Kwikset)
├── Weiser-NotificationService-*/                                    # Same, Weiser
├── Shortcuts{,-Beta,-Integration2,-QA2}/ and *UI/                    # Intents + Intents UI extensions
├── Config/                     # xcconfig chain, WithPods/*_{Debug,Release}.xcconfig, Crashlytics/{KwiksetDev,KwiksetRelease,Weiser}
├── KwiksetTests/, KwiksetUITests/, *.xctestplan
├── Podfile, Podfile.lock, .spm.pods/, .swiftlint.yml, pre-build.sh
├── *.entitlements, *Export.plist   # per brand × environment
├── openspec/, Docs/, .github/copilot/, .agents/, .claude/, .cursor/
└── Agents.md, README.md, ReleaseNotes.md
```

There are no internal Swift packages or frameworks: "modules" are folders plus target membership.

## Build targets and environments

- **Brands:** `Kwikset`, `Weiser`. **Environments:** Prod, Beta, Integration2, QA2, Stability, Stability2.
  Each brand × environment is its own app target and scheme (`Kwikset`, `Kwikset-QA2`, `Weiser-Beta`, …),
  with matching NotificationService and Shortcuts extensions.
- **Runtime environment** comes from the Info.plist key `"App Environment"` (`APP_ENVIRONMENT` in xcconfig) and
  is parsed into `AppEnvironment` / `HavasuAppEnvironment`; missing or unknown values fall back to `.production`.
- **Runtime brand** is `isWeiserApp`, true when `CFBundleName` contains `"Weiser"` (`KwiksetApp.swift`).
- **Compile-time flags** (identical for both brands, `Config/Base_Kwikset.xcconfig`, `Config/Base_Weiser.xcconfig`):
  `USE_GEOFENCE`, `USE_DOORSTATUS`, `LAM`, `MATTER_BLE`, `USE_GEOFENCE_FOR_AUTO_LOCK`, `USE_RATE_AND_REVIEW`,
  `USE_SHARE_FEEDBACK`, `GOOGLE_HOME_AUTOMATION`, `USE_QR_SCAN_LOCK`. `Podfile` separately sets
  `USE_DOORSTATUS USE_GEOFENCE USE_RATE_AND_REVIEW USE_SHARE_FEEDBACK` on the `ConsumerSdk` pod target.
- **Versions are not one number:** `Base.xcconfig` sets `MARKETING_VERSION = 3.179.2`, `CURRENT_PROJECT_VERSION = 5`,
  but environment xcconfigs override them (e.g. `Kwikset_Prod.xcconfig`: `2.13.0` / `1`). Read the target's own file.
- **netfox** is linked only into non-production targets and started only under `DEBUG`.

## Build and test

**TBD — no command below has been run.** The supported path in `Agents.md` is the Xcode MCP bridge; it also
requires XCTests for any behavior change and registering new test classes in an `.xctestplan`'s
`selectedTests` where that list is used. Candidate CLI equivalents:

```bash
pod install
xcodebuild -workspace Kwikset.xcworkspace -scheme Kwikset-QA2 -destination 'platform=iOS Simulator,name=iPhone 15' build
xcodebuild -workspace Kwikset.xcworkspace -scheme KwiksetTests -testPlan All -destination 'platform=iOS Simulator,name=iPhone 15' test
```

On the simulator `SpectrumSdk` runs in `MockingMode.lockActivationModules` (`KwiksetApp.swift`), so
activation flows are mocked there and need a device for real BLE.

## Core features

| Feature | Path | Entry type |
|---|---|---|
| Authentication, create account, reset password | `Features/Authentication` | `AuthenticationCoordinator` |
| Phone verification | `Features/VerifyPhoneNumber` | `VerifyPhoneNumberCoordinator` |
| Home dashboard / authenticated shell | `Features/HomeManagement` | `MainCoordinator`, `MainHomeViewModel` |
| Lock activation (QR, pairable locks, progression, access code, fingerprint, firmware, latch calibration, Wi-Fi, name) | `Features/LockActivation` | `LockActivationCoordinator`, `LockActivationContext` |
| Resume a pending activation | `Features/LockActivation/Resumption` | `LockPendingActivationCoordinator` |
| Lock settings | `Features/LockManagement` | `LockSettingCoordinator` |
| Pairing recovery | `Features/LockParingRecovery` (spelled as in source) | `LockParingRecoveryCoordinator` |
| Installation guides | `Features/LockInstallationGuide`, `Features/NewLockInstallationGuideV4` | `LockInstallationGuideCoordinator`, `V4LockInstallationGuideContext` |
| Havasu GDO: add, activate, control, settings, history, Wi-Fi, firmware, Matter | `Features/Havasu` | `AddDeviceFullStepCoordinator`, `GDOSettingCoordinator`, `GDOFirmwareUpdateCoordinator`, `GDOMatterCoordinator` |
| Matter (locks) | `Features/Matter` | `MatterCoordinator` |
| Home integrations (Alexa, Google, SmartThings) | `Features/HomeIntegration` | `HomeIntegrationCoordinator` |
| Announcements | `Features/Announcements` | `APIAnnouncementDatasource`, `WithCacheAnnouncementRepository` |
| Home user banner | `Features/HomeUserBanner` | `HomeUserBannerManager` |
| Wi-Fi settings, customer support, share feedback, release notes | `Features/*` | `WSWifiSettingsCoordinator`, `MenuCustomerSupportCoordinator`, `ShareFeedbackCoordinator` |
| AI support chatbot | `Utils/AIAgentManager` | `AIAgentManager.shared` (full-screen `WebView`) |
| CarPlay | `Features/CarPlay` | `CarPlaySceneDelegate`, `CarPlayViewModel` |
| Siri Shortcuts | `Kwikset/ShortcutSupport`, `Shortcuts*/` | `LockIntentHandler`, `UnlockIntentHandler`, `StatusCheckIntentHandler`, `SetupIntentHandler`, `UpdateLocksIntentHandler` |
| Rich push | `NotificationService-*/NotificationService.swift` | `NotificationService: UNNotificationServiceExtension` |
| Geofencing auto-lock/unlock | SDK `geofencingLockService` (`#if USE_GEOFENCE`) | `KwiksetApp.requestLocationPermission()` |

## Architectural patterns and conventions

- **MVVM-Coordinator on SwiftUI.** Coordinators are `ObservableObject`s that own child coordinators and
  view models and navigate with `@Published` flags; each has a `…CoordinatorView`. Multi-screen flow state
  sits in **Context** objects (`LockActivationContext`, `LockSettingContext`, `AuthenticationContext`, …).
- **SDK façades are injected as initializer defaults** (`lockActivationService: LockActivationService =
  SpectrumSdk.shared.lockActivationService`) — the main test seam.
- **App-level singletons:** `FlyoutManager`, `HvsFlyoutManager`, `PushNotificationManager`, `BLEManager`,
  `AIAgentManager`, `AppEventBus`, `PersistedSettings`, `InternetManager`, `KeyboardStateManager`.
- **No use-case/repository layer in the app**, except `Features/Announcements` (Repository → DataSource → Mapper).
- **Lint limits** (`.swiftlint.yml`): `line_length` 150/200, `function_body_length` warn 300, `type_body_length`
  warn 900; `identifier_name`, `trailing_whitespace`, `file_length` disabled.
- **Specs:** change proposals live under `openspec/`.
- Directory and type names keep their source spelling (`LockParingRecovery`, `KwisetSecureStore`,
  `tooglePushNotification`, `notiDeivceToken`); do not "fix" them in references.

## Implementation entry points

| Concern | File |
|---|---|
| App start, SDK configuration, root view switch | `Kwikset/SupportFiles/KwiksetApp.swift` |
| UIKit lifecycle, Firebase, APNs token, keychain purge | `Kwikset/SupportFiles/AppDelegate.swift` |
| Auth state → root route | `Kwikset/SupportFiles/UserAuth.swift` |
| Logout | `Kwikset/SupportFiles/LogoutOrchestrator.swift` |
| Environment and brand config | `Kwikset/SupportFiles/AppEnvironment.swift`, `Features/Havasu/HavasuAppEnvironment.swift` |
| Authenticated shell, push deep links | `Features/HomeManagement/MainCoordinator*.swift` |
| App REST client | `Kwikset/Common/AuthenticatedAPIWorker.swift`, `Common/APIError.swift` |
| GraphQL bridge to the SDK | `Kwikset/SupportFiles/AmplifyGraphQLClient.swift`, `Utils/AmplifyAuthenticator/` |
| BLE radio state | `Kwikset/Utils/BLEManager/BLEManager.swift` |
| App DI container | `Kwikset/Common/DependencyInjection/` |
| Logging | `Kwikset/Utils/Logger.swift` |
| SDK façades | `repository_sdk_ios/Sources/ConsumerSdk/SpectrumSdk.swift`, `…/Havasu/Factory/HavasuSpectrumSdk.swift` |

## Key integrations

| Integration | How it reaches the app |
|---|---|
| Kwikset cloud REST | Through `SpectrumSdk` services; directly only via `AuthenticatedAPIWorker` (Alamofire) for announcements |
| AWS AppSync / Cognito | Amplify Swift 2.49.1 (SPM) `AWSAPIPlugin`, bridged into the SDK by `AmplifyGraphQLClient`; `AWSAppSync` 3.7.1 and `AWSCognitoIdentityProvider` pods inside `ConsumerSdk` |
| Firebase 11.9.0 (SPM) | Analytics, Crashlytics; `GoogleService-Info.plist` under `Config/Crashlytics/*` |
| Kingfisher 8.3.0 (SPM) | Remote images and prefetch |
| Google Home | `GoogleHomeSDK.xcframework` / `GoogleHomeTypes.xcframework` vendored by `ConsumerSdk`; `GOOGLE_HOME_AUTOMATION` flag |
| Matter | SDK `matterService`; `MATTER_BLE` flag |
| CarPlay, Intents, MapKit/CoreLocation, LocalAuthentication | System frameworks (`Features/CarPlay`, `ShortcutSupport`, `Common/UI/MapView`, `Utils/BiometricChecker`) |

## Glossary

- **Halo** — the Kwikset/Weiser connected lock line; repository prefix `repository_halo_*`.
- **Havasu / GDO** — garage-door-opener product line; `HavasuSpectrumSdk`, `GDOSDK`, `Features/Havasu`.
- **HHI** — Hardware & Home Improvement group; prefix of `HhiCore`, `HhiCommonUi`, `HhiLockCore`.
- **V2 / V3 / Puck lock** — lock families that select different activators (`V2LockActivator`, `V3LockActivator`,
  `PuckLockActivator`) and firmware paths; Aura2 has its own resume path.
- **Modality** — how a command reaches a lock (cloud or BLE); `lockService.preferredModality` is set from the environment.
- **Flyout** — the app's modal alert component (`VTitleDescriptionButtonsFlyout`, `BeforeActionFlyout`).
- **OTAU / LCU / RCB** — firmware updates; LCU and RCB are GDO sub-components updated separately.
