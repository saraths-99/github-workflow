# Field sources

Reference for filling in [`project-context.md`](../project-context.md) and
[`architecture.md`](../architecture.md) by hand: what counts as solid evidence for each field, and
where to look. A field not listed here follows the general rule in those files' own templates —
cite it if you can, mark it inferred if you're not sure, write `TBD` if you have nothing.

## `project-context.md` fields

| Field | Solid evidence | Inferred-only evidence |
|---|---|---|
| App purpose / domain | An App Store listing, a top-level README, or a Confluence page linked from the ticket workflow docs | The bundle name and main feature folders' names |
| Target platforms | The deployment target in the `Podfile` and `.xcconfig` files; extension targets in the project | — |
| Core features | Coordinator destinations; `Features/` folder names | View class names alone |
| Users / personas | An explicit note from a developer | Never infer this from code — always `TBD` if not given |
| Integrations (3rd-party SDKs) | A pod or Swift package with a recognizable vendor name | A transitive dependency pulled in by another library |
| Business constraints (e.g. encrypted storage required) | A direct code pattern enforcing it (Keychain wrapper, a lint rule, a CI check) | A comment mentioning the constraint without enforcement |

## `architecture.md` fields

| Field | Solid evidence | Inferred-only evidence |
|---|---|---|
| Layering | Views, view models, coordinators and services present across multiple features | Only one or two features follow the pattern |
| UI approach | SwiftUI or UIKit imports across the screens; storyboards and XIBs present or absent | A developer note not borne out by the files — record both |
| Navigation | The navigation API the coordinators actually use | One screen using a newer API — note as a deviation |
| DI | Initializer defaults or injection keys across most features | A feature with its own singletons |
| Module graph | The `Podfile`, podspecs and `Package.swift`, read directly — a fact, not an inference | — |
| Error handling | The failure type of most service publishers | A mix of typed and untyped errors — note both |
| Storage | A Core Data model, Realm configuration or Keychain wrapper in the module | A dependency declared with no visible use — say "present, use not confirmed" |
| BLE stacks | Separate folders, each with its own command and queue types | Only one BLE folder found |
| Known risks / tech debt | An explicit TODO/FIXME convention, a linked Jira epic, or a developer note | Do not infer tech debt from code smell alone — ask, don't guess |
