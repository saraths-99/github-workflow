<!--
Keep this file small. Everything here is a pointer, not a copy: detail lives in architecture.md,
project-context.md, or a path instruction file under .github/instructions/.
-->
# Copilot instructions for this repo

## Model

Each agent's `model:` frontmatter sets its tier, from the one provider chosen at install (Claude
or GPT; `.github/workflow-sync.md` records which). An agent without one runs on the model of
whatever started it.

| Tier | Claude | GPT | Used for |
|---|---|---|---|
| Deep | Sonnet 5.5 | GPT-5.6 Sol, else GPT-6.1 Sol | the ticket chat itself (`/qatalyst-ticket-start`, `/log-analyser`, `/qatalyst-ticket-ship` and the `qatalyst-ticket` agent switch the chat to it), and with it log analysis, planning and implementation (`qatalyst-developer`). The approval gates and ticket-type detection run here and assume strong instruction-following; a weaker model is more likely to skip a gate or misclassify a ticket. |
| Standard | Sonnet 5.5, else Sonnet 5 | GPT-6.1 Sol | error-handling and security review |
| Fast | Haiku 5.5, else Haiku 4.5 | GPT-6 Luna, else GPT-5.6 Luna | log-ticket intake, the code reviewer (it reads many files; the fix approver judges the same diff on another model), and every test writer, the router included |
| Judge | GPT-5.3-Codex | GPT-5.3-Codex | the independent fix approver (`qatalyst-fix-approver`), run once before a ticket is committed; if VS Code refuses it as costlier than the chat's model, `qatalyst-fix-approver-fallback` (Judge fallback, GPT-6.1 Terra, cheaper than Sonnet 5.5 both ways) runs the same check instead. It is on a different vendor from the Claude set on purpose, so it isn't the model family that wrote the fix; with a GPT install it is still a different model from the developer's. |

A sub-agent can't run on a model that costs more than the chat that started it, so don't switch the
chat to a cheaper model partway through a ticket. Where an agent ignores `model:`, pick the deep-tier
model in the chat's model picker yourself.

```yaml
jira_projects:
  - key: <FILL IN: your Jira project key>
    bug_issue_types: [<FILL IN: e.g. Bug>]
  # one entry per Jira project this repo's tickets can come from
base_branch: <FILL IN: e.g. develop>
```

## Context docs

- [project-context.md](../project-context.md) — what this app is, its repositories and entry points
- [architecture.md](../architecture.md) — layers, data flow, stack and known risks
- [copilot/architecture.md](copilot/architecture.md) and
  [copilot/projectcontext.md](copilot/projectcontext.md) — the app team's own detailed notes
- [prompts/workflow.prompt.md](prompts/workflow.prompt.md) — documents a feature's code path

## Module map

| Repository | Role |
|---|---|
| `repository_halo_ios` | The Kwikset/Weiser app |
| `repository_sdk_ios` | `ConsumerSdk` (locks, homes, accounts), `AuthSDK` |
| `ios_core` | `HhiCore`: Keychain, injection, logging |
| `ios_common_ui` | `HhiCommonUi`: shared SwiftUI components |
| `ios_gdo_sdk` | `GDOSDK`: garage door openers |
| `ios_multifamily_otau_sdk` | `CommonOTAUSDK`: firmware update |
| `repository_swiftybluetooth` | CoreBluetooth layer |

## Key rules

- Layers: SwiftUI views, view models and coordinators over SDK services. No use-case layer.
- Async: Combine first.
- DI: default initializer arguments; `@Injected` or the app container's `@Injectable` where already used.
- Errors: a failure reaches the caller as an error, never an empty value.
- Storage: tokens and keys only in the Keychain.
- Build and test with the `mobilebuildmcp` server when it is running, else `xcodebuild` in the terminal
  (`build.instructions.md`). Never commit `USE_LOCAL = true`.

See the path-specific files under `.github/instructions/` for the detail behind each rule.

## Path instructions in this repo

- `.github/instructions/swift.instructions.md`
- `.github/instructions/swiftui.instructions.md`
- `.github/instructions/localization.instructions.md`
- `.github/instructions/dependency-injection.instructions.md`
- `.github/instructions/ble-halo.instructions.md`
- `.github/instructions/ble-gdo.instructions.md`
- `.github/instructions/data-layer.instructions.md`
- `.github/instructions/testing.instructions.md`
- `.github/instructions/build.instructions.md`
