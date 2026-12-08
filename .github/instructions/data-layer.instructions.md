---
applyTo: "**/Services/**,**/Repositories/**,**/Datasources/**,**/Interfaces/**,**/Caching/**,**/Persistence/**,**/Data/**"
---

# Data layer conventions

- Domain logic (accounts, locks, homes, firmware, BLE) lives in the SDK repos, behind service
  protocols such as `LockService`. The app calls them from view models and coordinators and has no
  use-case layer — see `architecture.md`.
- A call that can fail surfaces the failure to its caller: a publisher that completes with the error,
  not an empty value. Don't add `replaceError` or `catch` that hides a failure the user should see.
- Network and storage types are mapped to domain models — don't leak a REST DTO, a generated GraphQL
  type, a Core Data object or a Realm object past the service or repository that owns it.
- Tokens and keys go only in the Keychain (`HhiCore`'s `@SecureStorage`, `KwisetSecureStore`), never
  in `UserDefaults`, a plain file or a log.
- Storage: the app uses `UserDefaults` (`PersistedSettings`) and the Keychain; `ConsumerSdk` caches in
  Core Data; `GDOSDK` caches in Realm. A schema change follows the `qatalyst-storage-migration` skill.
- A new API call or storage change gets a mocked or migration test — see the `qatalyst-new-api-call`
  and `qatalyst-storage-migration` skills and `testing.instructions.md`.
