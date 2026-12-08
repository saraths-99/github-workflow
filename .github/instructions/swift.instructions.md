---
applyTo: "**/*.swift"
---

# Swift conventions

- Optionals: use `?` only where a value can really be missing (API, storage, BLE), never in place of
  handling a failure. No new force unwrap, `try!` or `as!` on a value that comes from outside.
- Errors: a call that can fail returns a Combine publisher with an `Error` failure type, or the
  module's own error enum where one exists (`LockActivationError`, `BleError`, `GDOConnectError`) —
  see `data-layer.instructions.md`.
- Async: the codebase is Combine-first. Follow the file you're in; don't convert Combine code to
  `async`/`await`, or add structured concurrency, unless the ticket asks for it. Receive on the main
  queue before changing `@Published` state, and keep each subscription in a `Set<AnyCancellable>`.
- Memory: capture `self` weakly in a stored closure or `sink` that outlives the call.
- Concurrency annotations (`@MainActor`, `Sendable`, `nonisolated(unsafe)`) follow the surrounding
  code; don't add them just to silence a warning.
- No new architectural layers: the app is views, view models and coordinators over SDK services. Don't
  add a use-case or interactor layer even if it looks like a natural refactor.
- Visibility: keep types `internal` or `private` unless another module needs them; `public` in an SDK
  repo is an API change, so check its callers first.
- Lint: the app's `.swiftlint.yml` applies to `Kwikset/`.
