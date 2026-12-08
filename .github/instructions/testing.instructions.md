---
applyTo: "**/Tests/**,**/KwiksetTests/**,**/KwiksetUITests/**"
---

# Testing conventions

- **Check for existing coverage before writing anything.** Use Repowise (or a direct search, if
  unavailable or unreachable) to find whether a test already exercises the exact behavior being
  changed.
  - Already covered and still accurate → write nothing new; report that coverage already exists,
    naming the test, rather than adding a duplicate.
  - Already covered but now stale (the change altered the behavior it asserts) → update that test
    in place. A stale assertion that still happens to pass is worse than no test at all.
  - Not covered → write a new test.
- Tests are XCTest; some use Quick and Nimble. Follow the style of the neighbouring tests, and use the
  existing mocks and spies (`Mocks/`, `Spies/`) — don't add a mocking library.
- Wait on a publisher with an expectation and a timeout, never with a sleep.
- A view model, coordinator, service, repository or storage change is not done until its matching test
  exists. `qatalyst-test-writer` doesn't write tests itself — it routes each task to the matching
  specialized sub-agent (`qatalyst-unit-test-writer`, `qatalyst-ble-protocol-test-writer`,
  `qatalyst-uitest-writer`, `qatalyst-compatibility-test-writer`, `qatalyst-security-test-writer`, and
  the plan-only `qatalyst-interop-test-writer`, `qatalyst-ota-test-writer`,
  `qatalyst-performance-test-writer`, `qatalyst-chaos-test-writer`) and waits for all of them. A
  standalone test-only task outside any ticket reaches the same routing via `/qatalyst-write-tests`.
- Per-area detail: screen tests — see `qatalyst-new-screen`; BLE command tests (mocked, never a real
  lock or GDO unit) — see `qatalyst-new-ble-command`; API call tests (mocked network, never a real
  endpoint) — see `qatalyst-new-api-call`; migration tests — see `qatalyst-storage-migration`.
- App tests live in `KwiksetTests` (UI tests in `KwiksetUITests`), SDK tests in that repo's `Tests/` —
  don't create a new test target. How to run them: `build.instructions.md`.
- **Edge cases.** For every function the change adds or alters, ask: empty or null input; a limit or
  boundary value; the same call twice (is it safe to repeat?); cancelled or interrupted partway; the
  process restarted mid-way; another caller of the same code. Cover the ones that can happen, and
  every item in the ticket's `tasks.md` Edge cases section; say which you left out and why.
- **A bug gets a regression test.** The first acceptance criterion's test reproduces the reported
  scenario. When the production change is small, confirm the test fails without it: temporarily
  revert only the production files (`git stash push -- <those paths>`), run the test, restore them
  (`git stash pop`) and check `git status` that they're back. Say whether you saw it fail; never claim
  it did without running it.
- **A green build is not a passing test run**: read the test results, and confirm the new test is
  listed there — a class left out of a test plan's `selectedTests` silently doesn't run.
- `qatalyst-code-reviewer` checks every acceptance criterion and every edge case in the ticket's
  `tasks.md` against the tests added, not just against the production code.
