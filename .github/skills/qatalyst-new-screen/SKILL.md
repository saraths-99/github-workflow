---
name: qatalyst-new-screen
description: >
  Adds or changes a SwiftUI screen with its view model, wired into a coordinator
  or the existing navigation, with a view model test.
---

# qatalyst-new-screen

Used by `qatalyst-developer` (directly, or via `qatalyst-new-feature`) for a task that adds or changes
one screen.

## Steps

1. Read `swiftui.instructions.md`, then the nearest existing screen with `qatalyst-code-lookup`.
2. **New screen:** add the view and view model under `Features/<area>/`, driven by that area's
   coordinator. **Existing screen:** change it in its own style (`Features/*` or `Views/*`).
3. Wire the view model using the `qatalyst-dependency-wiring` skill.
4. Add navigation the way its neighbours do it: a `@Published` flag on the coordinator feeding
   `NavigationLink.screen(...)`, `.sheet` or `.fullScreenCover`.
5. Add user-facing text to `Localizable.strings` in `en`, `es` and `fr-CA`, following
   `localization.instructions.md`.
6. Hand off to `qatalyst-test-writer` for the view model test.

## Done means

The screen is reachable in the app under both brands, and its view model test ran and passed — not
just that it compiles.
