---
name: qatalyst-dependency-wiring
description: >
  Wires a new view model, service or repository into its callers, with default
  initializer arguments, the existing @Injected keys or the app's container —
  the shared step behind qatalyst-new-screen and qatalyst-new-feature.
---

# qatalyst-dependency-wiring

Used by `qatalyst-new-screen` and `qatalyst-new-feature` once a new view model, service or repository
exists and needs its dependencies.

## Steps

1. Read `dependency-injection.instructions.md` and the nearest similar class.
2. Give the initializer one parameter per dependency, typed as a protocol, defaulting to the existing
   shared service. Use `@Injected`, or the app container's `@Injectable` / `@LazyInjectable`, only where
   the surrounding code does.
3. Create the view model where its coordinator or parent view creates its siblings.
4. Check a test can pass a mock for every dependency.

## Done means

The new class gets everything through its initializer, an existing injection key or an existing
container registration, and no new singleton or container was added.
