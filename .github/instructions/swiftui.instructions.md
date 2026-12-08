---
applyTo: "**/Views/**/*.swift,**/Features/**/*.swift,**/ShortcutsUI/**/*.swift,**/ios_common_ui/Sources/**/*.swift"
---

# UI conventions

- Screens are SwiftUI. UIKit appears only at system seams (`AppDelegate`, CarPlay, representable
  wrappers) — don't add a UIKit screen, storyboard or XIB.
- Two styles live side by side: `Features/*` uses coordinator, context and coordinator view;
  `Views/*` uses flat view and view model pairs. A change stays in the style of the screen it
  touches. A new screen goes under `Features/` with a coordinator.
- State is Combine's `ObservableObject` with `@Published`, `@ObservedObject`, `@StateObject` and
  `@EnvironmentObject`. Don't introduce `@Observable`.
- Navigation follows the app's existing `NavigationView`, `NavigationLink(isActive:)`, `.sheet` and
  `.fullScreenCover` flags, owned by the coordinator. Don't introduce `NavigationStack` for one screen.
- Use `HhiCommonUi` components before writing a new control.
- User-facing text goes in `Localizable.strings`, not a literal in the view.
- Kwikset and Weiser share this code: check a UI change under both brands (`isWeiserApp`).
- The deployment target is iOS 16: guard any newer API with `if #available`.
