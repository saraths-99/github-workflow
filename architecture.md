# Architecture


## 1. Layers

```mermaid
flowchart TD
  subgraph App["Kwikset app target (SwiftUI)"]
    V["Views / …CoordinatorView"] --> C["Coordinators"]
    V --> VM["ViewModels"]
    C --> VM
    C --> CTX["Flow Contexts<br/>LockActivationContext · LockSettingContext · …"]
    VM --> SVC["App services<br/>UserAuth · PersistedSettings · BLEManager · FlyoutManager<br/>PushNotificationManager · AppEventBus · LongRunningTaskItemManager"]
    VM --> NET["App networking<br/>AuthenticatedAPIWorker · AmplifyGraphQLClient"]
  end
  CTX --> SDK
  VM --> SDK
  SVC --> SDK
  subgraph SDK["Pods"]
    SS["SpectrumSdk.shared<br/>(ConsumerSdk)"]
    HS["HavasuSpectrumSdk.shared<br/>(ConsumerSdk/Havasu → GDOSDK)"]
    AK["AuthKitFactory.shared<br/>(AuthSDK)"]
  end
  SS --> BLE["Locks over BLE<br/>SwiftyBluetooth · DarwinTechSdk · CommonOTAUSDK"]
  SS --> CLOUD["Kwikset cloud REST · AppSync"]
  HS --> GDO["GDOs over BLE (iOSMcuManagerLibraryHavasu) + cloud"]
  NET --> CLOUD
  NET -. "injected as GraphQLClientProtocol" .-> SS
```

The app has **no domain/repository layer of its own**: view models and contexts call SDK services
directly. The one exception is `Features/Announcements` (Repository → DataSource → Mapper → Entity,
with `APIAnnouncementDatasource`, `UserDefaultsAnnouncementDatasource`, `WithCacheAnnouncementRepository`).
Inside the SDK the layering is Services → Modules (`Sources/ConsumerSdk/Modules/{Auth,BleLock,
BleLockActivation,Caching,Cloud,Connectivity,FirmwareUpdate,…}`), plus use-case types
(`FreshCloudHomeDevicesKeepingUseCase`, `SequenceDoorLockCalibartionUseCase`).

## 2. Application lifecycle and initialization

Global, lazily-initialized state is declared at file scope in `KwiksetApp.swift`: `currentEnvironment`,
`havasuCurrentEnvironment` (both from Info.plist `"App Environment"`, defaulting to `.production` with
`logUnexpected`), `sdkEnvironment` / `havasuSDKEnvironment` (`buildSdkEnvironment(useDebugFirmware: false)`,
`nonisolated(unsafe)`), `isWeiserApp`, and the simulator-only `mockingMode`.

```mermaid
sequenceDiagram
  autonumber
  participant KA as KwiksetApp.init
  participant AD as AppDelegate.didFinishLaunching
  participant SDK as SpectrumSdk / HavasuSpectrumSdk
  participant UA as UserAuth
  KA->>KA: guard sdkEnvironment / havasuSDKEnvironment else fatalError
  KA->>KA: LoadConfigEnvironment.configEnvironment(awsJsonUrl)<br/>AWSManager.awsGeneralSetup(...) — only #if !DEBUG
  KA->>KA: AuthKitFactory.shared.configure(AuthKitConfiguration(baseURL, SpectrumHttpHeaders…))
  KA->>KA: MigrationManager.shared.prepareMigration()
  KA->>SDK: SpectrumSdk.configure(environment:, authenticator: AmplifyAuthenticator(AmplifyConfigure(.idToken)))
  SDK->>SDK: CBCentralManager via SwiftyBluetooth Central(restoreIdentifier "ConsumerSdk")<br/>InitialCommandsBuilder → HhiLockCore.start, InActiveLockDataSynchronization.start<br/>lockService.preferredModality = env.preferredModality; geofencingLockService.start()
  KA->>SDK: HavasuSpectrumSdk.configure(environment:) — clears GDO key store on first install
  KA->>SDK: SpectrumSdk.set(mockingMode:)
  KA->>KA: InternetManager.setUp(); PersistedSettings.shared
  KA->>UA: UserAuth(persistedSettings, authKit, accountContext, LogoutOrchestrator(authKit, authCleaner, …))
  KA->>KA: requestLocationPermission() — #if USE_GEOFENCE
  AD->>AD: NFX start (DEBUG && netfox) · FirebaseApp.configure() unless running tests
  AD->>AD: first launch → KeychainWrapper.shared.removeAllExcludeKeys([...])
  AD->>SDK: InjectedValues[\.graphQLClient] = AmplifyGraphQLClient()
  AD->>AD: touch PushNotificationManager.shared (UNUserNotificationCenter delegate), KeyboardStateManager.shared
```

`KwiksetApp.init` runs before `AppDelegate.application(_:didFinishLaunchingWithOptions:)`, so the
`graphQLClient` injection happens **after** `SpectrumSdk.configure` has started its initial commands.
**TBD:** whether any initial command needs GraphQL before the injection.

**Foreground:** on `didBecomeActiveNotification` the app calls `userAuth.getGDOHyperLink()`, and when the
main route is shown, `persistedSettings.languageCheck()` (which PATCHes the preferred language once per
mismatch, guarded by `isLanguageCheckInProgress`).

**APNs:** `AppDelegate` stores the hex token in `UserDefaults.notiDeivceToken` and registers it through
`PushNotificationManager.shared.tooglePushNotification(with:for: .register)`.

## 3. Root routing and session

`UserAuth` (`@MainActor final class`, `ObservableObject`) publishes `coordinator: AppCoordinator`;
`KwiksetApp.content` switches on it. `.splashLoading` renders `SplashView` outside any `NavigationView`; every
other route sits in one `NavigationView` rebuilt per route with `.id(userAuth.coordinator)` and
`.navigationViewStyle(.stack)`.

```mermaid
flowchart LR
  S[".splashLoading<br/>SplashView"] --> A{"accountContext.accountStatePublisher<br/>+ persistedSettings.$isShowAuthenticationSuccessful"}
  A -->|authenticated| M[".main<br/>MainCoordinatorView + .environmentObject(persistedSettings)"]
  A -->|unauthenticated| AU[".authentication<br/>AuthenticationCoordinatorView"]
  A -->|verify phone| VP[".verifyPhoneNumber<br/>VerifyPhoneNumberCoordinatorView"]
  A -->|disabled| F["forced-logout flyout"]
```

While `isShowAuthenticationSuccessful` is true, routing is held so the post-OTP success screen can
show. `UserAuth` also bridges the two auth stacks:

| Subscription | Effect |
|---|---|
| `bindSystemLogoutToOrchestrator` | `AuthKitFactory.shared.makeTokenRefresher().systemLogoutPublisher` → `LogoutOrchestrator.forceLogout(reason:)` |
| `subcribeUserLogout` | `accountContext.logoutPublisher` → `SpectrumSdk.shared.accountService.clearUserProfile()` |
| `syncAuthKitProfileToConsumer` | AuthKit `.loaded` profile → `UserProfile` → `accountService.saveUserProfile(_, source: .authKit)` |
| `sinkNetworkStatus` | `persistedSettings.$networkStatus` + `Reachability` → posts `.showInternetError` |
| `observedUpdateApp` | Optional / mandatory app-update flyouts |

Global overlays are composed in `KwiksetApp.popup`: `FlyoutManager.shared`, `HvsFlyoutManager.shared` and
`UserAuth` each own flyout view models rendered in a `ZStack` over the root, and `AIAgentManager.shared`
drives a `.fullScreenCover` with the chatbot `WebView` and a `QuickLookPreview` sheet.

## 4. MVVM-Coordinator

| Role | Responsibility | Example |
|---|---|---|
| **View** | SwiftUI `View`; binds with `@ObservedObject` / `@EnvironmentObject`; no SDK calls | `SplashView`, screens under `Features/*/Screens` |
| **CoordinatorView** | Renders the coordinator's destinations with `NavigationLink.screen(destination:isActive:)` / `(destination:tag:selection:)` (`Utils/Extensions/NavigationLink+Screen.swift`), `.sheet`, `.fullScreenCover` | `MainCoordinatorView`, `AuthenticationCoordinatorView` |
| **Coordinator** | `ObservableObject` (often `@MainActor`); owns child coordinators and view models; exposes `@Published var …Active: Bool` flags; decides the next step | `MainCoordinator`, `LockActivationCoordinator` |
| **Context** | Shared state for one multi-screen flow; wraps an SDK session publisher | `LockActivationContext`, `LockSettingContext` |
| **ViewModel** | `ObservableObject` with `@Published` state; calls SDK services; holds `AnyCancellable`s | `MainHomeViewModel`, `LockCardViewModel` |

`MainCoordinator` (`Features/HomeManagement`) is the authenticated shell: about 30 `…Active` flags and child
coordinators (`LockSettingCoordinator`, `LockActivationCoordinator`, `LockPendingActivationCoordinator`,
`FilterHomeCoordinator`, `HomeSettingCoordinator`, `UserAccessCoordinator`, `HomeIntegrationCoordinator`,
`MatterCoordinator`, `MenuCustomerSupportCoordinator`, `GDOSettingCoordinator`, `AddDeviceFullStepCoordinator`,
`GDOFirmwareUpdateCoordinator`, `GDORebootCoordinator`), plus `MainHomeViewModel` and a per-session
`HomeUserBannerManager`. It receives `AuthKit` and `LogoutOrchestrating` in its initializer and guards
against stale coordinators across logout/login with `currentSessionID` (`CarPlayViewModel.shared.sessionID`).

**Push deep link** (`MainCoordinator+HandlePushNotification.swift`): read
`PushNotificationManager.shared.pendingDeepLinkLockId` → wait on `homeViewModel.$homeAndLocks` with a 30 s
Combine `timeout` → select the home → scroll `lockCarouselViewModel` to the lock.

**Cross-feature events:** `AppEventBus.shared` is a `PassthroughSubject<AppEvent, Never>`; `AppEvent` currently
has one case, `.lockActivated`, dispatched on the main queue when an activation session finishes. Tests are
expected to pass a fresh `AppEventBus()`. `NotificationCenter` carries `.showInternetError` and `.refreshRegionList`.

**Long-running operations:** `LongRunningTaskItemManager<R, E>` (`Common/LongRunningTask`) tracks
`CombineLongRunningTaskItem`s through `initial → running | delayed | failure`, exposes `items`,
`delayedItems`, `failureItems` and an `eventPublisher` (a `CurrentValueSubject`, so the last event replays),
and supports `retryItem` and `cancelAndClearAccessCodeTasks(forLockId:)`. It is used for access-code add/modify.

### UIKit seams

SwiftUI is the UI layer; UIKit appears only where a system API needs it:

- `UIViewController` subclass: `WebviewController` (`Common/UI/WebView/WebView.swift`).
- `UIViewControllerRepresentable`: `WebView`, `PhotoPicker`, `QuickLookPreview`, `ShareAccessCodeView`, `ImagePickerUIViewController`.
- `UIViewRepresentable`: `MKMapRepresent`, `PDFKitRepresentedView`, `SwiftUILabel`, `CustomFormTextField`, `CustomUITextField`, `UISliderRepresentable`.
- CarPlay uses `CarPlaySceneDelegate` (`Features/CarPlay`), reusing `MainHomeViewModel` / `HomeLockCarouselViewModel` through `+CarPlay` extensions.
- Storyboards: only the two launch screens. No XIBs found.

## 5. Module organization and dependencies

```mermaid
flowchart TD
  APP["Kwikset / Weiser app targets"] --> CS["ConsumerSdk/Geofencing → ConsumerSdk/Core"]
  APP --> AUTH["AuthSDK"]
  APP --> HUI["HhiCommonUi"]
  APP --> HC["HhiCore"]
  APP --> OTA["CommonOTAUSDK"]
  APP --> SPM["SPM: Amplify · Firebase · Kingfisher · KeychainAccess · SQLite.swift"]
  CS --> AUTH
  CS --> GDOSDK["GDOSDK"]
  CS --> OTA
  CS --> APPSYNC["AWSAppSync 3.7.1 · AWSCognitoIdentityProvider"]
  CS --> CN["ConnectivityNetwork"]
  CS --> AF["Alamofire 5.11 · PhoneNumberKit 4.2.7 · CrcSwift"]
  CS --> GH["GoogleHomeSDK / GoogleHomeTypes xcframeworks"]
  AUTH --> HC
  AUTH --> AF
  GDOSDK --> HC
  GDOSDK --> MCUH["iOSMcuManagerLibraryHavasu"]
  GDOSDK --> REALM["RealmSwift 20.0.4"]
  OTA --> DT["DarwinTechSdk"]
  OTA --> MCU["iOSMcuManagerLibrary"]
  OTA --> ZIP["ZIPFoundation"]
  HC --> SB["SwiftyBluetooth"]
  HC --> KA["KeychainAccess 4.2.2"]
  HC --> RS["ReachabilitySwift"]
  HC --> FE["FoundationExtras"]
  HUI --> HC
  EXT["NotificationService-* · Shortcuts-*"] -. "target membership" .-> SHS["Kwikset/ShortcutSupport"]
```

(Edges from `Podfile.lock` `PODS:` and `ConsumerSdk.podspec`.)

- **App code is not split into frameworks.** Separation is by folder; every brand/environment target compiles `Kwikset/`.
- **`HavasuSpectrumSdk` is defined in `ConsumerSdk`** (`Sources/ConsumerSdk/Havasu/Factory/HavasuSpectrumSdk.swift`) and
  wraps `GDOSDK`; app code imports only `ConsumerSdk`, never `GDOSDK`.
- Several libraries the app imports are only **transitive** pods: `Alamofire` (via `AuthSDK`/`ConsumerSdk`),
  `PhoneNumberKit`, `Reachability` (`ReachabilitySwift` via `HhiCore`/`AWSAppSync`), `RealmSwift` (via `GDOSDK`).
- **Extensions:** NotificationService targets import only `UserNotifications`. Shortcuts targets compile
  `Kwikset/ShortcutSupport` and use `KeychainAccess` with a shared access group; they do **not** use `ConsumerSdk`.

## 6. Networking and API

Four independent HTTP paths exist:

| Path | Client | Auth | Used for |
|---|---|---|---|
| SDK services | `SpectrumSdk.shared.*Service` (internal cloud modules, `Alamofire`) | `AmplifyAuthenticator` / AuthKit | Accounts, homes, locks, firmware, Matter, geofencing |
| GDO services | `Network<GDOResource>` / `Network<LockResource>` inside `HavasuSpectrumSdk`, on queue `com.gdo.network.queue` | `AuthKitFactory.makeTokenHeaderProvider()` + `makeTokenRefresher()` | All `gdo*Service` cloud calls |
| App REST | `AuthenticatedAPIWorker` (Alamofire) | AuthKit token refresher | Announcements only (`APIAnnouncementDatasource`) |
| Shortcuts | `ShortcutSupport/Network/NetworkHandler` (`URLSession`) | OAuth refresh token from a shared keychain | Lock/unlock/status from Siri |

`PersistedSettings` also fetches static JSON (`sku-products-v1.json`) with `URLSession` from `currentEnvironment.skuAssetsBaseUrl`.

### `AuthenticatedAPIWorker`

```mermaid
flowchart LR
  R["request / requestVoid"] --> N{"SpectrumSdk.shared.networkChecking.isConnected"}
  N -- no --> E1["APIError.networkUnavailable"]
  N -- yes --> T["AuthKitFactory.makeTokenRefresher().ensureValidToken"]
  T --> H["headersForREST + SpectrumHttpHeaders.defaultHeaders + platform/appName"]
  H --> AF["Alamofire Session (30 s request/resource timeout)"]
  AF -- 2xx --> OK["decode T"]
  AF -- 401/403 --> RT["refresh, retry while triesLeft > 0 (maxRetries = 1)"]
  AF -- other --> E2["mapStatusCodeToError → APIError"]
```

`APIError`: `unknown`, `unauthorized`, `notFound`, `badRequest`, `serverError(statusCode:)`,
`networkUnavailable`, `timeout`, `networkError`, `decodingError`, `invalidURL`, `noData`; mapped from both
`AFError` and `URLError`.

### GraphQL / AppSync

- `AmplifyGraphQLClient: GraphQLClientProtocol` implements `query`, `mutate`, `subscribe` over `Amplify.API`,
  bridging callbacks out of `Task`s and mapping connection states to `GraphQLClientEvent`. It is injected into
  the SDK with `InjectedValues[\.graphQLClient]`.
- `AmplifyAuthenticator.configureAmplify` (`Utils/AmplifyAuthenticator`) is guarded by a static `NSLock`, registers
  `AWSAPIPlugin(apiAuthProviderFactory: AppSyncTokenAuthProviderFactory())`, sets log level `.warn`, installs
  `AmplifyLoggingDeadlockMitigation`, and calls `fatalError` on failure outside tests.
- `AppSyncTokenAuthProviderFactory` returns `PrimaryTokenProvider` (`primaryToken`) and `SecondaryTokenProvider`
  (`secondaryToken`), both from `AuthKitFactory.shared.makeTokenProvider()`.
- GDO realtime events use `GDORealtimeEventChangeSubscribableImpl`; lock events use `CloudLockEventModule`
  through `RemoteAndLocalToCacheLockEventPublisher` (both in the SDK).

**TBD:** the AppSync auth mode. Header comments disagree (`AppSyncTokenAuthProviderFactory`: OIDC + Lambda;
`AmplifyGraphQLClient`: Cognito User Pools + OIDC); `amplifyconfiguration.*.json` was not read.

## 7. BLE and smart-lock SDK integration

```mermaid
flowchart LR
  subgraph App
    BM["BLEManager.shared<br/>own CBCentralManager (state only)"]
    LAC["LockActivationContext"]
    VMs["LockCardViewModel · LMLockSettingViewModel · GDOCardViewModel · *RescanBeforeStartViewModel"]
  end
  subgraph ConsumerSdk
    SSDK["SpectrumSdk.shared<br/>CbCentralManagerProvider"]
    ACT["LockActivatorFactory.getLockActivator(from:)"]
    PS["lockParingService = BleLockParingService(BleLockSettingModule)"]
    LSS["lockSettingService = CachableLockSettingService(BleLockSettingModule)"]
    DC["doorCalibrationUseCase → BleLockCalibrater + CoreDataLockCacher"]
  end
  CENTRAL["SwiftyBluetooth Central<br/>restoreIdentifier 'ConsumerSdk'"]
  BM -. "seeds state from" .-> CENTRAL
  SSDK --> CENTRAL
  LAC --> ACT
  ACT --> V2["V2LockActivator"]
  ACT --> V3["V3LockActivator"]
  ACT --> PK["PuckLockActivator (model.isWifiOTAUSupported)"]
  VMs --> SSDK
```

- **The SDK owns all lock BLE traffic.** `SpectrumSdk.configure` creates the shared `CBCentralManager` via
  `Central.setSharedInstanceWith(restoreIdentifier: "ConsumerSdk")` (state restoration).
- **`BLEManager`** (`Utils/BLEManager`, `NSObject`, `ObservableObject`, `@unchecked Sendable`) creates a
  **second** `CBCentralManager` with the power alert disabled, and only publishes radio `state` (seeded
  from `Central.sharedInstance.state`). The app uses it to gate flows and show Bluetooth flyouts.
- **Activator selection** (`SpectrumSdk: LockActivatorFactory`): `isWifiOTAUSupported` → `PuckLockActivator`;
  `isV3LockType` → `V3LockActivator`; otherwise `V2LockActivator`.

### Activation data flow

```mermaid
sequenceDiagram
  participant Coord as LockActivationCoordinator
  participant Ctx as LockActivationContext
  participant SDK as SpectrumSdk.shared
  Coord->>Ctx: identifyLock(PairableLock)
  Ctx->>SDK: getLockActivator(from:).initiateActivation(homeId: targetHome.id)
  SDK-->>Ctx: AnyPublisher<LockActivationStep, LockActivationError>
  Ctx->>Ctx: @Published lockActivationStep / lockActivationError (main queue)
  Ctx->>Ctx: .failureStep / .setAccessPointFailed → Analytics.logEvent("lockActivation_issues")
  Coord->>Coord: requestNextStep() on step: validateLock · readyToAddAccessCode ·<br/>readyForRequiredFirmwareUpdate · readyToAddFirstFingerprint · readyToScanForAccessPoints
  SDK-->>Ctx: finished
  Ctx->>Ctx: isCompleted = true; AppEventBus.shared.dispatch(.lockActivated)
```

**Resume** (`resumeActivation()`): for V3 locks the context first subscribes to
`lockActivationService.subscribeNordicUpdateFirmwareStep(for:)`; a `CommonOTAUSDK.FirmwareUpdateError.notInOTAUMode`
failure is treated as "not in OTA mode" and mapped to `.initiatingActivation`, after which
`activator.resumeActivation()` runs. Other models resume directly. Aura2 uses `resumeAura2LockActivation(...)`.
Also exposed: `cancelFingerprintEnrollment()`, `abandonLockActivation()` and `reset()`.

### GDO (Havasu)

`HavasuSpectrumSdk.init` composes the GDO stack by hand: cloud requesters → `*CloudModuleImpl` →
`GDOProviderFactory.createGDOProvider(...)` (BLE provider from `GDOSDK`) → `GDOSDK*ModuleImpl` → public services
(`gdoActivationService`, `gdoControlService`, `gdoFirmwareService`, `gdoWifiConfigService`, `gdoInfoService`,
`gdoStatusReaderService`, `gdoEventHistoryService`, `gdoRecoveryPairingService`, `gdoConfigService`,
`gdoRemoteConfigService`, `gdoDeletionService`, `gdoHyperLinkService`). Wi-Fi control uses
`V1GDOWifiModality`. It shares the consumer session through AuthKit token providers and
`SpectrumSdk.shared.accountService` (for the user's name), rather than authenticating separately.

## 8. Firmware and OTA

| Device / path | App entry | SDK path |
|---|---|---|
| Lock, during activation | `LAFirmwareUpdateScreenCoordinator`, step `.readyForRequiredFirmwareUpdate` | activator; V3 resume via `subscribeNordicUpdateFirmwareStep(for:)` |
| Lock, from settings | `LMFMUpdateScreenCoordinator`, `LMFMUpdateScreenCoordinatorV3` | `lockUpdateFirmwareService` (`getLatestAura`, `isSavedLockFirmwareAvailableToUpdate`, `updateOverWifi`) |
| Lock, from home | `HMFWUpdateScreenCoordinator`, `Views/Lock/FirmwareUpdate/FirmwareUpdateCoordinator` | same service |
| GDO | `Features/Havasu/FirmwareUpdate/{BeforeStart,Full,LCU,RCB,Complete,FirmwareUpdateFail}`, `GDOFirmwareUpdateCoordinator`, `GDOFullFirmwareUpdateCoordinator` | `gdoFirmwareService` (`getFirmwareStatus`, `transferFirmwareBundle`, `updateLCU`, `reconnect`, `reconnectLCU`) |

Inside `ConsumerSdk` (`Modules/FirmwareUpdate/FirmwareUpdateModuleImpl.swift`):

1. Connect and read `BleLockSystemInfo` (10 s timeout), then disconnect.
2. Derive the hardware variant (`V3BleLockSystemInfo.productVariant` or `V2BleLockSystemInfo.vulcanHwRevision`).
3. Ask `FirmwareUpdateCloudModule.getAvailableFirmwareBundle(...)`; `lockAlreadyHasLatestFirmware` maps to "no update" (`nil`).
4. Flash via `BleLockInterface.updateFirmware(firmwareBundle:)`; V3 OTAU-mode recovery uses
   `V3BleLockInterface.updateFirmwareOverNordic`. DarwinTech helpers live in `DarwinTechSdkExtensions/`.
   Wi-Fi OTA (Puck) is a separate `WifiOTA/WifiOTAUpdateModule`.

`forceDebugFirmware` comes from the environment; `AppEnvironment.useDebugFirmware` is a compile-time `#if false`
switch, and the app always passes `useDebugFirmware: false`. GDO flashing is `GDOSDK` + `iOSMcuManagerLibraryHavasu`;
lock flashing is `CommonOTAUSDK` + `DarwinTechSdk` / `iOSMcuManagerLibrary`. Neither mcumgr fork is imported by app code.
`CommonOTAUSDK` also holds TI update code; `ConsumerSdk`, `GDOSDK` and the app don't use it (`MultifamilySdk` does).

## 9. Data persistence and secure storage

| Store | Owner | Contents / notes |
|---|---|---|
| `@AppStorage` / `UserDefaults` | `PersistedSettings.shared` | `shouldShowWelcomeScreen`, `homePictures`, `profileImageData`, `build`; per-lock `KeypadBrightnessIntensity_<lockId>`; `UserDefaults` extensions (`notiDeivceToken`, `isLaunchTimeGreaterOneAfterInstallation`, `currentLanguage`, `RequestLocationFirstTime`) |
| In-memory published caches | `PersistedSettings` | Installation instructions V1/V3/V4 (`lockActivationService.getLockInstallationInstructions*`), `SkuProductsCatalog`, regions; `InstallationGuildMemoryCache` for V4 slide models |
| Core Data `Kwikset.xcdatamodeld` | `PersistenceController.shared` | Loaded at launch (`fatalError` on failure). Only the template `Item` entity is referenced in the file read; **TBD:** any other use |
| SDK Core Data | `ConsumerSdk` (`CoreDataManagerImpl`, `CoreDataLockCacher`, `CoreDataLockEventCacher`) | Locks, lock events, cached settings |
| Realm `GDOSDK`, `ConsumerGDO` | `HavasuSpectrumSdk` (`RealmPersistenceProvider`) | GDO details and GDO list |
| GDO key store | `KeyChainFallbackUserDefaultsKeyStoreService` (keychain, falling back to `UserDefaults`) | Cleared once per install (`GDO_FIRST_TIME_INSTALL`) |
| Legacy 1.x database | `MigrationManager` (FMDB + SQLCipher) | Reads `Home`, `DeviceNew`, `Access_Codes` from `Documents/<env>.<email>1c.sqlite`; registered as closures on `SpectrumSdk.shared.migrationService` |
| Keychain (app) | `KwisetSecureStore.shared` (`@SecureStorage`, `HhiCore`), `KeychainWrapper.shared` (`ShortcutSupport/SecureStorage`) | `Kwikset.currentEmail`; first-launch purge of all keys except an exclusion list (`currentEmail`, `sessionToken`, `biometricCredentials`, …) |
| Keychain (Shortcuts) | `SecureStorageHandler`, `KeychainAccess` shared access group | OAuth access/refresh tokens, auth code |
| Image cache | Kingfisher (`ImagePrefetcher`), `Data/ImageCache/DefaultCacheImageRepository` | Remote images |

## 10. Dependency injection

Four mechanisms coexist; know which one a type uses before changing it.

1. **Initializer defaults pointing at SDK façades** — the dominant pattern and main test seam
   (`LockActivationContext(lockActivationService: = SpectrumSdk.shared.lockActivationService, …)`).
2. **`HhiCore` `InjectedValues` / `@Injected`** — used by the SDK for every `SpectrumSdk` service and by the app
   to inject `\.graphQLClient` and expose `\.kwisetSecureStore`.
3. **App container** (`Common/DependencyInjection/DependencyInjection.swift`): `@Injectable` / `@LazyInjectable`,
   `protocol Injections`, `InjectableContainer` (overrides via `register(factory:)` keyed by
   `ObjectIdentifier(Service.self)`, guarded by `NSRecursiveLock`), scopes `application`, `cached`, `shared`
   (weak). Globals `sharedContainer` and `sharedApplicationScope` are `nonisolated(unsafe)`. Registrations in
   `DependencyRegistration.swift`: `accessCodeAddingItemManager`, `accessCodeModifyingItemManager`.
4. **Singletons** (`.shared`) for app services.

## 11. Third-party SDKs and libraries

| Library (version) | Source | Used for |
|---|---|---|
| Amplify Swift 2.49.1 (`Amplify`, `AWSAPIPlugin`, `AWSPluginsCore`) | SPM | AppSync GraphQL transport |
| Firebase 11.9.0 (Analytics, Crashlytics) | SPM | Analytics events (e.g. `lockActivation_issues`), crash reporting |
| Kingfisher 8.3.0 | SPM | Image loading and prefetch |
| KeychainAccess (SPM `master`; pod 4.2.2 via `HhiCore`) | SPM + pod | Shortcuts keychain, HhiCore storage |
| SQLite.swift (SPM 0.15.3; pod 0.15.5 `SQLCipher` subspec) | SPM + pod | SDK storage / AppSync cache |
| Alamofire 5.11.2 | pod (transitive) | `AuthenticatedAPIWorker`, SDK networking |
| AWSAppSync 3.7.1, AppSyncRealTimeClient 3.2.0, Starscream 4.0.8, AWSCognitoIdentityProvider 2.41.0 | pods | SDK realtime and Cognito |
| SwiftyBluetooth 3.1.0 (fork) | pod | BLE central |
| DarwinTechSdk, iOSMcuManagerLibrary 1.3.1, iOSMcuManagerLibraryHavasu 1.6.1, SwiftCBOR, ZIPFoundation | pods | Firmware transfer |
| RealmSwift 20.0.4 | pod (via `GDOSDK`) | GDO storage |
| FMDB/SQLCipher 2.7.12, SQLCipher 4.10.0 | pods | Legacy DB migration |
| PhoneNumberKit 4.2.7, ReachabilitySwift 5.2.4, CrcSwift, Introspect 0.12.0 | pods (transitive) | Phone input, reachability, CRC, SwiftUI introspection |
| lottie-ios 4.6.0 | pod | Animations |
| netfox 1.21.0 | pod, non-prod targets | In-app network inspector (`DEBUG` only) |
| Quick 7.6.2, Nimble 14.0.0 | pods, `KwiksetTests` | BDD tests |
| GoogleHomeSDK / GoogleHomeTypes | xcframeworks vendored by `ConsumerSdk` | Google Home automation |

## 12. Error handling, logging and concurrency

**Errors.** Typed SDK errors (`LockActivationError`, `FirmwareUpdateError`, `HttpErrorData`, `ServiceError`) arrive as
Combine failures or `.failureStep` values and are stored in `@Published` state. App REST uses `APIError`.
User-facing errors are flyouts (`VTitleDescriptionButtonsFlyoutViewModel` via `FlyoutManager` / `HvsFlyoutManager`)
and `PendingStateErrorManagerViewModel`. Configuration failures are fatal by design: missing SDK environment,
Amplify configuration, Core Data store, or (in Shortcuts) an invalid URL all call `fatalError`.

**Logging.** `Utils/Logger.swift` defines global `log`, `logTodo`, `logError`, `logErrorMsg`, `logUnexpected`, forwarding
to `HhiCore`; production disables the file logger (`configureFileLogger(enabled: false)`). The SDK adds `logToUI`
/ `LogSubject` and the GDO layer `hvsLog`. Analytics events go to Firebase directly from contexts and view models.
`ios_distributable_sdk` has a second logger with its own format. **TBD:** which log file QA attaches to a bug ticket.

**Concurrency.** Combine is primary: publishers are delivered with `.receive(on: DispatchQueue.main)` and kept in
`AnyCancellable` collections. `@MainActor` is used on coordinators and `UserAuth`; `async/await` appears in a few
places (`PersistedSettings.ensureSkuProductsLoaded()`, Shortcuts `NetworkHandler`). Global mutable state is marked
`nonisolated(unsafe)` and shared classes `@unchecked Sendable`. Pods build with minimal strict-concurrency checking.

## 13. Build configuration and dependency management

```mermaid
flowchart LR
  B["Base.xcconfig<br/>MARKETING_VERSION, CURRENT_PROJECT_VERSION"] --> BB["Base_Kwikset / Base_Weiser<br/>APP_NAME, OTHER_SWIFT_FLAGS"]
  BB --> NP["Kwikset_NonProd / Weiser_NonProd<br/>non-prod BUNDLE_ID"]
  BB --> P["Kwikset_Prod / Weiser_Prod"]
  NP --> E["Kwikset_QA2, _Beta, _Integration2, _Stability, _Stability2<br/>APP_ENVIRONMENT, BUNDLE_ID, GID_CLIENT_ID, GH_AGENT_ID"]
  P --> W["WithPods/<Brand>_<Env>_{Debug,Release}.xcconfig<br/>+ Pods-<Target>.{debug,release}.xcconfig"]
  E --> W
  W --> R["Release only: STRIP_SWIFT_SYMBOLS, DEAD_CODE_STRIPPING"]
```

- Per-target `Info.plist` maps `APP_ENVIRONMENT` to `"App Environment"`, which selects `AppEnvironment` (cloud base URL,
  `amplifyconfiguration.*.json`, SKU asset base URL, API version name, preferred modality).
- **CocoaPods:** `use_frameworks!`, `inhibit_all_warnings!`, one `shared_pods` set for all 12 app targets; `post_install`
  forces iOS 16.0, `BUILD_LIBRARY_FOR_DISTRIBUTION = YES`, Swift 5 minimal concurrency, and disables signing for bundle targets.
- **SPM** packages are pinned in `Kwikset.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved`
  (a `.spm.pods/packages/.umbrella` folder also exists; **TBD:** what generates it).
- Release signing/export uses the root `*Export.plist` files per brand × environment.

## 14. Known risks and deviations

- **Two `CBCentralManager`s.** `BLEManager` creates its own central in addition to the SDK's restored
  `"ConsumerSdk"` central. Keep `BLEManager` state-only; do not issue connections from it.
- **Shared DI instance.** `accessCodeAddingItemManager` and `accessCodeModifyingItemManager` are both
  `application(LongRunningTaskItemManager<Void, Error>())`. The scope caches by type, so both resolve to the same
  instance. **TBD:** whether that is intended.
- **Secrets in source.** `MigrationManager` holds a literal SQLCipher key, and environment xcconfigs hold Google client
  IDs and agent IDs. Do not copy or log these values.
- **Shortcuts networking is a separate, older stack.** It uses `URLSession` with force-unwraps, `fatalError()` on bad URLs,
  silent failures on non-200 responses, and its own token refresh. Its behavior does not match `AuthKit`.
- **Lock files out of sync.** `Podfile.lock` lists `SwiftyGif (~> 5.4.5)` under `DEPENDENCIES`, but `Podfile` does not
  declare it. SQLite.swift is resolved twice (SPM 0.15.3, pod 0.15.5).
- **`AWSManager.awsGeneralSetup`** runs only in non-`DEBUG` builds.
- **`pre-build.sh`** appends to `Kwikset/Config/Kwikset_$ENV.xcconfig`, which does not exist (configs are in `Config/`).
- **README is stale.** It describes SPM-only setup and opening `Kwikset.xcodeproj`.
- **Mixed navigation flags.** `MainCoordinator` carries about 30 boolean `…Active` flags. Add new destinations through
  the existing child-coordinator pattern rather than more flags where possible.

---
