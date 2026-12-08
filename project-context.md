# Project context

> Component behavior lives in `architecture.md`. The app repo's
> `repository_halo_ios/.github/copilot/projectcontext.md` lists dependencies and targets in detail.
> Facts were read on 2026-12-08.

## What this app does

A smart-lock and garage-door-opener app for iOS, shipped as Kwikset and Weiser from one codebase:
pairing and control over Bluetooth, homes and access, push notifications, firmware updates and Matter.
Backends: AWS Cognito, AWS AppSync and REST APIs.

## Target platforms

iOS 16.0 and later. Swift 5 language mode in the app. Extensions: notification service, Siri
Shortcuts; CarPlay in the app.

## Workspace

Bitbucket workspace `team_giga_zuul`; repositories are in `architecture.md`. Tickets branch from
`develop` (**TBD:** confirm). Dependencies come from CocoaPods and Swift Package Manager.
`USE_LOCAL = true` in the `Podfile` builds against the sibling checkouts; committed, it stays `false`.

## Build variants

Two brands (Kwikset, Weiser) times environments (production, Beta, Integration2, QA2, Stability,
Stability2), each an app target with its own `.xcconfig` under `Config/`.

## Build and test commands

See `.github/instructions/build.instructions.md`: `xcodebuild` from the VS Code terminal. **TBD — not yet run through this workflow.**

## Tools

The workflow runs in VS Code with GitHub Copilot. Building and testing need a Mac.
