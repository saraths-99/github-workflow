---
applyTo: "**/*ViewModel.swift,**/*Coordinator.swift,**/*Context.swift,**/DependencyInjection/**,**/Dependencies/**"
---

# Dependency injection conventions

- The usual way: an initializer parameter with a default, e.g.
  `lockService: LockService = SpectrumSdk.shared.lockService`. A test passes a mock instead.
- Where the code already uses `@Injected(\.name)` (`HhiCore`'s `InjectionKey` and `InjectedValues`),
  add a key the same way; don't mix both styles for one dependency.
- Depend on the service protocol, not the concrete SDK type.
- Don't add a DI library, a new container or a new singleton.
- SDK repos wire their own dependencies; follow that module's existing setup.
