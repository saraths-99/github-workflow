---
applyTo: "**/Podfile,**/*.podspec,**/Package.swift,**/*.xcconfig,**/*.pbxproj,**/*.xctestplan"
---

# Build conventions

## Building and testing

**Use the `mobilebuildmcp` server first.** `qatalyst-ticket-start` checks at the start of every ticket
that it is running, and tells you the result. When it is ready, build and run the tests with its
simulator tools rather than `xcodebuild`: they return the errors and the test results already read out,
and they keep the scheme and simulator in the session. List what it offers with
`npx -y mobilebuildmcp@2.7.1 tools`. `build_run_sim` also installs and launches the app, so use it only when a task
needs the app running; for a plain build or a test run, use its simulator build and test tools. Call
`list_schemes` if you don't know the scheme. Never edit signing settings through it either.

When the server isn't ready (the developer chose to continue without it, or a call to it fails), run
this in the VS Code terminal, from `repository_halo_ios`:

```bash
xcodebuild -workspace Kwikset.xcworkspace -scheme Kwikset -destination 'platform=iOS Simulator,name=<an installed simulator>' build
```

Use `test` in place of `build` to run the tests, with `-only-testing:KwiksetTests/<class>` for just the
ones the change touches. An SDK repo has its own workspace or package and scheme.

If neither the server nor `xcodebuild` can run, say the build and tests were not run. Never
report a build or test you didn't run, and name the tool you used ("via mobilebuildmcp" or the
`xcodebuild` command).

## Files and targets

- New files under `Kwikset/` and `KwiksetTests/` are picked up by their targets automatically (the
  folders are synced in the Xcode project): don't edit `project.pbxproj` to add them.
- If the active `.xctestplan` uses `selectedTests`, add a new test class to that list, or it won't run.

## Dependencies

- `USE_LOCAL = true` in the `Podfile` is for local work only: it points pods at the sibling checkouts.
  It must be `false` in anything committed. Leave the developer's `Podfile` and `Podfile.lock` as they
  are and keep them out of the ticket's commit unless a task names a dependency change.
- The app takes most SDKs from their `develop` branch, so an SDK change reaches a non-local build only
  after it is merged there. A change in two repos is two commits, and the SDK's goes first.
- Don't run `pod update`. Run `pod install` only when a task changes dependencies.
- Never edit signing settings, certificates, provisioning profiles, entitlements or export `.plist`
  files, and never read their contents.
