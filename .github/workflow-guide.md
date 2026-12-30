# Workflow guide

How to use this workflow day to day. It's installed into your app repo by `install.sh`, so it's here
when you need it: setting up Repowise and the MCP servers, what differs between VS Code, Android
Studio and the Copilot CLI, and the daily ticket flow, from starting a ticket to its local commit.

Installing and updating the workflow itself is covered in the
[workflow repo's README](https://github.com/saraths-99/github-workflow/blob/develop/README.md), and the full design reference is in
[`docs/workflow-design.md`](../docs/workflow-design.md). Don't edit this file in the app repo: every
install overwrites it.

## Repowise (optional)

Repowise gives the planners, developer, test writers and reviewers the app's call graph, change
risk and hotspots (through `qatalyst-code-lookup`). Without it they fall back to plain file
search, so nothing breaks — they just see less. `/qatalyst-ticket-start` checks it at the start of
every ticket and, if it isn't ready, asks you to set it up, continue without it, or stop. Set it up
once per developer machine:

1. **Install it** with [uv](https://docs.astral.sh/uv/). It needs Python 3.11 or newer; uv fetches one
   if you don't have it. uv puts the `repowise` program in `~/.local/bin` by default, which is the
   path the `.mcp.json` entry uses (`which repowise` shows yours).

   ```bash
   uv tool install repowise
   ```

2. **Index the app repo**, from its root:

   ```bash
   repowise init --yes --no-prose --no-editor-setup
   ```

   - **An app built from several repos** checked out side by side: run it once from the folder that
     holds them all, not inside one repo. Repowise indexes each repo and links them, so a lookup
     sees a change's callers in the other repos. Keep them current with `repowise update --workspace`
     and check with `repowise status --workspace`.
   - `--no-prose` builds the index from the code alone: no model, no API key, and none of the
     app's code is sent anywhere.
   - `--no-editor-setup` keeps the run to `.repowise/` and nothing else. **Never leave it off.**
     Without it, `init` writes `CLAUDE.md`, `AGENTS.md` and `.vscode/mcp.json` into the app repo,
     re-points machine-wide editor configs at this repo, and wires up every editor it finds.
     None of that belongs in this workflow: `.mcp.json` already starts Repowise for Copilot, a
     second entry in `.vscode/mcp.json` starts it twice, and `AGENTS.md` would compete with
     `copilot-instructions.md`.

3. **Keep the index current** after every commit. `/qatalyst-ticket-start` does this for you: once
   Repowise is ready it checks `repowise hook status --workspace` and, in each repo without the
   hook (and without a post-commit hook of its own), runs `repowise hook install <repo>`. To do it
   yourself:

   ```bash
   repowise hook install --workspace
   ```

   This adds a git post-commit hook that runs `repowise update`. It lives in each repo's
   `.git/hooks`, not in the repo's tracked files. If you remove it with `repowise hook uninstall`,
   the next ticket puts it back; keep your own `.git/hooks/post-commit` in a repo to stop that.

4. **Keep `.repowise/` out of git** — it's a per-machine index. The install adds `.repowise/` to the app
   repo's `.gitignore`; add it to the other repos' `.gitignore` yourself if Repowise created one there.

Check it with `repowise status`. Repowise sends anonymous usage telemetry by default; turn it off
with `repowise telemetry disable` if your project needs that. To remove it from a repo, run
`repowise uninstall --dry-run` to see what it wrote, then `repowise uninstall --all`.

## MCP servers

The agents reach Jira, Confluence and Repowise through MCP servers. The app repo's
`.mcp.json` lists them:

| Server | Used for | Needed? |
|---|---|---|
| `atlassian-rovo` | Reading the ticket and its comments, Confluence pages, moving the ticket to In Progress. It never writes Jira comments | **Yes** — `/qatalyst-ticket-start` reads the ticket's issue type from Jira, so the flow can't start without it. The workflow doesn't use the Bitbucket tools: it never pushes or opens a PR. |
| `repowise` | Code map, callers, change risk | Optional — needs Repowise installed and the repos indexed first (see [Repowise](#repowise-optional)), and its entry filled in as described below |

Keep the server names as they are: the agents find the tools by them (`atlassian-rovo/*`,
`repowise/*`), so a server added under another name is invisible to them. That includes the
Atlassian entry the IDE's MCP registry offers (named `com.atlassian/atlassian-mcp-server`): it points
to the same URL, but under that name the agents don't see its tools. Use `atlassian-rovo` and remove
the registry entry, so only one Atlassian server is listed.

**Fill in the Repowise entry.** The shipped `.mcp.json` has two placeholders in it:

```json
"repowise": {
  "command": "/Users/<USER_PATH>/.local/bin/repowise",
  "args": ["mcp", "<REPOWISE_PROJECT_PARENT_FOLDER>"]
}
```

- `command` is the full path to the `repowise` program (`which repowise` prints it). A full path is
  used because the IDE doesn't always see your shell's `PATH`.
- The second argument is the folder that holds all your repos side by side, the one you ran
  `repowise init` in, so Repowise serves the index for every repo and not just the app repo.
- Both are specific to your machine, so edit your own copy and don't commit it. Install never
  overwrites an existing `.mcp.json`, so your edit survives later installs.
- Until you edit them the `repowise` server fails to start; the ticket flow then offers to continue
  without Repowise.

**VS Code.** VS Code reads `.mcp.json` from the workspace root by itself (the setting
`chat.mcp.workspaceRootConfig.enabled`, on by default). Open the Chat view's tools menu or run
**MCP: List Servers**, start each server, and sign in to Atlassian in the browser when asked. If the
servers don't show up there, add them by hand: Copilot settings › **MCP servers** › add each one,
with the same name, URL or command as in `.mcp.json`.

**Android Studio.**
1. In the Copilot chat, choose **Local** from the agent options (Copilot / Cloud / Local). The
   Local agent loads the app repo's `.mcp.json`; the others don't run against your machine.
2. If the servers still aren't there, add them yourself: Copilot settings › **MCP servers** › add
   each one. That file uses a slightly different layout (`servers`, with headers under
   `requestInit`); [`.github/mcp/jetbrains-mcp.example.json`](https://github.com/saraths-99/github-workflow/blob/develop/.github/mcp/jetbrains-mcp.example.json)
   in this repo has it ready to copy.
3. Sign in to Atlassian when the server says it needs authorization.

**Copilot CLI.** It reads the repo's `.mcp.json` too; servers of your own go in
`~/.copilot/mcp-config.json`.

**Signing in to Atlassian.** The browser sign-in is the default. If your company uses API tokens
instead, add `"Authorization": "Basic <base64 of email:api-token>"` as a header in your *own*
config (VS Code's user MCP settings, Android Studio's `mcp.json`) — never in the repo's `.mcp.json`,
and never commit it.

**If something doesn't connect:**
- *"requires authorization"* — sign in to Atlassian from the server's entry in the MCP list.
- *`repowise` timed out* — Repowise isn't installed or the repo isn't indexed yet (see [Repowise](#repowise-optional)).
- *`invalid_token` for Atlassian* — the sign-in expired or was revoked. Restart the server from
  the MCP list and sign in again. While the server is stopped, the agents get none of its tools,
  including the `executeRead` and `discover` that the log download needs.
- *Atlassian worked before and now fails* — an app repo installed before 0.3.2 still points at the
  retired `https://mcp.atlassian.com/v1/sse`. Install never overwrites `.mcp.json`, so change that
  URL to `https://mcp.atlassian.com/v2/mcp` by hand.

## Your IDE at a glance

The workflow runs in three places, and they don't all support the same things. Find yours here;
the detail behind each row is in the sections named.

| | VS Code | Android Studio | Copilot CLI |
|---|---|---|---|
| **Switch on first** | Nothing | Agent Skills (Settings › GitHub Copilot › Chat › Agent; a preview feature), and choose **Local** in the agent options | Nothing |
| **MCP servers** | `.mcp.json` is read automatically | The Local agent loads `.mcp.json`; otherwise add them by hand from the example file (see [MCP servers](#mcp-servers)) | `.mcp.json`, plus your own in `~/.copilot/mcp-config.json` (see [MCP servers](#mcp-servers)) |
| **How it asks you** | `askQuestions` (click an option) | `ask_questions` (click an option) | `ask_user` |
| **Agent picker** | Only `qatalyst-ticket` shows | Only `qatalyst-ticket` shows | n/a |
| **`model:` pinning** | Works | Not confirmed; if ignored, pick the deep-tier model in the chat yourself | Not confirmed |
| **Token tracking (beta)** | Works | Skipped (VS Code only) | Skipped (VS Code only) |
| **Log download from Jira** | Not yet confirmed | Seen to fail: the agent isn't given the Atlassian `executeRead` and `discover` tools, so you save the log by hand (see below) | Not confirmed |

"Not confirmed" means the docs don't know yet, not that it fails. If you find out on a real run,
update that cell.

**VS Code**

1. Run the install (see the [install steps](https://github.com/saraths-99/github-workflow/blob/develop/README.md#2-one-time-setup)), then fill in the settings block and the two context docs.
2. Start each MCP server from **MCP: List Servers** and sign in to Atlassian when asked (see [MCP servers](#mcp-servers)).
3. To track tokens, add the one setting and reload the window (see [Token usage per ticket](#token-usage-per-ticket-beta--works-in-vs-code)).
4. Start a ticket with `/qatalyst-ticket-start <ticket ID>` or the `qatalyst-ticket` agent.

<!-- Screenshots to add: docs/images/vscode-mcp-list-servers.png, docs/images/token-report.png -->

**Android Studio**

1. Run the install (see the [install steps](https://github.com/saraths-99/github-workflow/blob/develop/README.md#2-one-time-setup)), then fill in the settings block and the two context docs.
2. Turn on Agent Skills, then choose **Local** in the Copilot chat's agent options. Without
   Agent Skills the agents run without their instructions.
3. If the MCP servers don't appear, add them from
   [`.github/mcp/jetbrains-mcp.example.json`](https://github.com/saraths-99/github-workflow/blob/develop/.github/mcp/jetbrains-mcp.example.json) and sign in
   to Atlassian (see [MCP servers](#mcp-servers)).
4. Pick the deep-tier model of the provider you installed (Claude Sonnet 5.5, or GPT-5.6 Sol) in the
   chat's model picker before starting, since `model:` pinning isn't confirmed here.
5. Expect no token report; review commands and edits yourself.
6. For a bug ticket with a log, download the attachment from Jira yourself into
   `.logs/<ticket ID>/raw/` (keep its file name) before the log analysis starts. On a real run, the log analyser
   reported that Android Studio gave it no `executeRead` or `discover` tool, so it couldn't download the
   attachment and asked for the file to be saved there. Once the file is there, tell it and it carries on.
7. Start a ticket the same way: `/qatalyst-ticket-start <ticket ID>` or the `qatalyst-ticket` agent.

<!-- Screenshots to add: docs/images/as-agent-skills-setting.png, docs/images/as-local-agent.png -->

**Copilot CLI**

1. Run the install (see the [install steps](https://github.com/saraths-99/github-workflow/blob/develop/README.md#2-one-time-setup)). The CLI reads `.mcp.json` by itself.
2. Start it from the app repo's root and begin a ticket with `/qatalyst-ticket-start <ticket ID>`;
   the questions come as `ask_user` prompts.

## Daily workflow

### Starting a ticket

**Command:** `/qatalyst-ticket-start <ticket ID>`

**Or, without typing a command:** pick `qatalyst-ticket` from Copilot Chat's custom-agent picker
instead — it's the one agent in this workflow marked `user-invocable: true`, so it's the only one
that shows up there. Selecting it starts the same `qatalyst-ticket-start` flow; if you don't give a
ticket ID with your first message, it offers your open Jira tickets to pick from. Every other agent in
this workflow is `user-invocable: false` — hidden from the picker, only ever reached by one agent
handing off to another, never by picking it yourself.

1. Reads the ticket's Jira issue type against `copilot-instructions.md`'s configured
   `bug_issue_types`; routes to the log-analysis loop automatically for a bug, no separate step. The
   loop doesn't stop at the trimmed log: a Context step goes back to the full log for what the trim and
   digest leave out (the Bluetooth stack's own lines, the lead-up, the app dying or restarting,
   whether the error was already firing earlier, versions, gaps) before it ranks a cause, and
   `log-analysis.md` records what it checked.
2. Hands off to `qatalyst-bug-planner` (for a bug) or `qatalyst-feature-planner` (otherwise), which
   reads the ticket and its Confluence pages, writes to the deterministic
   `specs/<bug|feature>/<ticket ID>/tasks.md` path, and produces one `tasks.md` — a single approval,
   not three. When it shows you the draft it also asks whether to write tests for the ticket. "No tests
   for this ticket" records `**Tests:** none` in `tasks.md`; the developer then ticks tasks on a green
   build, the code reviewer doesn't ask for tests, and the commit message says no tests were written.

   **Simple by default.** The plan's fix is always the easiest change that fixes the cause; a bigger
   fix (a refactor, the same fix in several places) is only listed as an alternative, for you to ask
   for. A small fix (one task, up to about 2 files and 20 lines, nothing new, nothing in the data
   layer, BLE protocol, DI wiring or security-sensitive code) is drafted with no tests and "No tests"
   recommended; pick "Write tests" to have them added. When the analysis isn't sure of the cause, the
   plan is the smallest targeted change at the likeliest point, with the check that would confirm it,
   never a broad "to be safe" one. The developer agent builds just that, and the reviewers don't ask
   for more.

   **When there may be no fix to make.** Before drafting, the planner checks three things: the fix is
   already in the code, it is blocked (a platform, permission, store-policy or other limit it can
   point to), or the evidence is too ambiguous to choose a fix. If it finds one, it shows the finding
   and its evidence and asks: **Do not produce a fix** or **Go with a fix anyway**. "Do not produce a
   fix" writes `.logs/<ticket ID>/no-fix.md` (git-ignored) and ends there: no branch, no Jira move,
   nothing implemented. "Go with a fix anyway" plans the best fix the finding allows, notes the finding
   at the top of `tasks.md`'s Open questions, and repeats it in the commit message. Run
   `/qatalyst-ticket-start <ticket ID>` again later to be asked again.
   **Crashlytics crash tickets.** Attach the exported stack trace as a `.txt` file first; without one
   the flow stops. The crash is analysed for one of four results: fix in the app, needs more evidence,
   no app change needed, or already fixed. Only "fix in the app" goes on to a plan, with tests
   required, and the final diff needs a fresh independent approval before the commit.
   **Tickets that say "not observed on iOS".** If the ticket says so (for example "iOS Behaviour: Issue
   is not observed in iOS"), the workflow treats it as an Android issue: the same firmware and cloud
   work on iOS, so the log analysis and the plan look for the cause and the fix in the Android app,
   including workarounds for Android platform quirks. It will not plan a firmware or cloud/backend
   change as the fix, even if one is possible; those only appear in the report's related areas,
   marked "not a fix target". Only a clear statement in the ticket counts. If the ticket doesn't say,
   or says the issue is also on iOS, nothing changes.
   **When the cause is outside the app.** If the evidence points at the lock's firmware, the backend or
   an SDK (and the ticket isn't "not observed on iOS"), the planner also writes a note for that team to
   `.logs/<ticket ID>/outside-app-note.md`: what was seen with a few redacted log lines, what the app
   sent, expected against actual, the specific question for them, what the app does meanwhile and what
   is still unknown. It is copied into `no-fix.md` when you choose not to produce a fix, and into the
   workflow report. The workflow never sends it; you paste it to the right team.
3. Creates no branch yet, and asks before moving the ticket to In Progress. The work is done on the
   branches your repos are already on. At commit time it asks, for each repo with changes (only
   those), whether to create the ticket branch (`bug/<ticket ID>-<slug>` or
   `feature/<ticket ID>-<slug>`) from its current branch or commit on the current branch.
4. Runs `qatalyst-developer` through every task, then goes straight on to the commit steps below in
   the same chat, without asking first.
   If a task stops moving (the same failure three times, or a build or test command silent for 10
   minutes), `qatalyst-developer` stops and asks what to do instead of carrying on; the same goes
   for a stuck build or test run at the commit step. A run that hangs outright (nothing comes back
   at all) can't announce itself: if the chat shows no progress for a long while, stop it and run
   `/qatalyst-ticket-start <ticket ID>` again, which picks the task up where it was.

**Progress checklist.** From the moment the ticket starts, the chat keeps a checklist of where it
stands, ticked off as each step ends:

1. Ticket started (bug or feature)
2. Log fetched
3. Log analysed (cause found in N passes, or inconclusive)
4. Fix planned and approved
5. Code changes done
6. Reviewed
7. Build and tests
8. Outcome (Successful or Not successful)
9. Committed

Each step shows done, skipped (with why: a feature ticket skips 2 and 3) or failed (with why). In VS
Code it is Copilot Chat's own todo list, updated live in the chat; in Android Studio and the Copilot
CLI it is printed as a markdown checklist each time a step ends. It is also saved to
`.logs/<ticket ID>/progress.md`, so you can open it any time, and a resumed ticket shows it first.

**Picking up where it stopped.** If the chat breaks, or you stop at a question, run
`/qatalyst-ticket-start <ticket ID>` again (in a new chat is fine). It works out where the ticket
is from `tasks.md`, its ticks and any saved progress: an unapproved draft goes back to the approval question,
a half-done ticket continues from the first unticked task, and a finished one goes to the commit
steps. Nothing is re-planned. If the last chat broke in the middle of a task (or of committing),
it tells you so — which task, when it started, how many files are changed — and asks whether to
continue that task keeping its changes, restart it with the changes stashed, or stop.

**One flow, no typing.** From the command (or the picker) to the local commit, the ticket runs as one flow.
Wherever it stops for you, it asks a question with options to click — approve the plan, skip log
analysis for a UI-only bug, commit — using VS Code's `askQuestions` tool, `ask_questions` in
Android Studio, or `ask_user` in the Copilot CLI; the only answer you ever type is what to change when you ask for changes to
`tasks.md`, and what to change in the commit message if you ask to. Approving a terminal command (Allow / Allow all) is Copilot's own prompt. The
`qatalyst-ask-developer` skill holds every question and its options.

**Models.** You don't pick a model, only a provider, once, when you install (see the [install steps](https://github.com/saraths-99/github-workflow/blob/develop/README.md#2-one-time-setup)). With Claude,
starting a ticket switches the chat to Claude Sonnet 5.5, which also runs log analysis, planning and
`qatalyst-developer`; the security and error-handling reviewers run on Claude Sonnet 5.5
(falling back to Sonnet 5), and the code reviewer and every test writer, the router included, on Claude
Haiku 5.5. The independent fix approver is the one
exception to "one provider": it runs on GPT-5.3-Codex (GPT-6.1 Terra as its fallback) with either install,
so your Copilot plan needs those models too. With GPT, the same three tiers run on GPT-5.6 Sol, GPT-6.1 Sol and GPT-6 Luna. Each
agent's `model:` line sets it (the full table is in [docs/workflow-design.md](../docs/workflow-design.md)
§4). Every agent runs on the chosen provider only, so your Copilot plan must include its models; if a
model isn't offered, the agent uses the next one in its list, or the chat's model. Don't switch the
chat to a cheaper model partway through: VS Code won't start a sub-agent on a model that costs more
than the chat's, and the step fails with "exceeds the current model's cost tier".

**In Android Studio:** turn on Agent Skills first (Settings › GitHub Copilot › Chat › Agent; it's a
preview feature) — the ticket flow, planning and the questions are all skills, and without them the
agents run without their instructions. Android Studio's Copilot chat asks its questions with its
own `ask_questions` tool. Its agent picker hides agents by `x-github-copilot-invoke-policy` rather
than `user-invocable`, so every agent here sets both — only `qatalyst-ticket` shows in either IDE.

### Implementation & testing

Developers work `tasks.md` one task at a time. `qatalyst-developer` implements; `qatalyst-test-writer`
covers it with
tests. Project skills (`/qatalyst-new-screen`, `/qatalyst-new-ble-command`, `/qatalyst-new-api-call`, `/qatalyst-room-migration`) handle
the per-layer detail; `/qatalyst-new-feature` orchestrates all of them for a task that spans the stack.
Once the last task is ticked, `qatalyst-developer` writes a workflow report to
`.logs/<ticket ID>/workflow-report.md`: for a bug, how many passes the log analysis took to reach
its fix; then what changed, who depends on it across the repos (the blast radius), the change risk,
and the tests around it, and the areas outside the changed code that could affect the fix: lock firmware,
the other BLE stack, the backend, the platform, third-party SDKs. Each comes with its evidence and
what to check or who to ask; where it is only a possibility it says so. For a small fix it writes a
short report instead: what changed and its direct callers only (ask for the full one if you want it).
It tells you whether Repowise's index was used for it, and which
changed files the index had out of date (run `repowise update --working-tree`, then ask for the
report again). Without Repowise it still writes the report from direct searches and says so. It also
reports its last build and test result, and the commit steps start straight away.

### Committing

Runs as the last step of `/qatalyst-ticket-start`, straight after the last task, or on its own with
**`/qatalyst-ticket-ship`** (after a cancel, say). It makes a local commit and stops: it never pushes,
opens a pull request, reads Pipelines or moves the ticket. You push the branch and open the PR
yourself. It is built to be quick: everything runs once and it asks you one question.

1. Confirms every task is ticked.
2. **Reviews once.** `qatalyst-code-reviewer` runs against the spec, with
   `qatalyst-security-reviewer`/`qatalyst-error-handling-reviewer` when the changed files call for
   them, and `qatalyst-fix-approver` gives its second opinion on a different model (GPT-5.3-Codex, not
   the Claude model that wrote the fix) on the same diff, without waiting for the reviewers. If the
   approver can't start (the model isn't in your picker, or VS Code refuses it as costlier than the
   chat's model), the same check runs on a cheaper GPT model (GPT-6.1 Terra,
   `qatalyst-fix-approver-fallback`); if neither can give an independent verdict, that goes into the
   outcome instead of a question.
3. **Fixes once.** Every comment and finding goes to `qatalyst-developer` in one list; it fixes them
   in one pass, builds, runs the unit tests, and says what it fixed and what it didn't. Nothing is
   reviewed a second time. The workflow report's "Review" and "Independent approval" sections record
   each comment and finding and whether it was fixed.
4. **Builds and tests only if needed.** If the developer already built and ran the tests after its
   last change, that result is used; otherwise it builds once and runs the unit tests of the changed
   modules (just builds when the plan has no tests). It doesn't ask which tests to run.
5. **Says the outcome**: **Workflow outcome: Successful** when every task is ticked, the build and the
   tests pass, and every review comment and approver finding was fixed (or there were none);
   otherwise **Not successful**, with each reason on its own line. Fixes that weren't re-reviewed are
   mentioned. The workflow report gets an "Outcome" section with the same lines.
6. **Asks once**, showing the outcome, each repo's commit title and message, and the files: Commit
   ("Commit anyway" when it wasn't successful, and the message then says what's open), Change the
   message (type what to change), or Cancel. On Commit it sets `isLocalBuild=false` in
   `gradle.properties` in all five repos (you keep it `true` while working), commits in each repo,
   staging only the ticket's files and its spec folder, and puts `isLocalBuild` back to `true`
   afterwards. It tells you the commit and the branch name, and that nothing was pushed. Where token
   tracking is on, it then adds the last calls to the ticket's run file; open the dashboard with
   `report --open` when you want it.

**Commit message.** The title is `<ticket ID> - <what the change does>` (72 characters or fewer, always
starting with the ticket ID). The body is short (8 lines at most): one sentence on
the reason (the root cause for a bug), up to three bullets for the changes grouped by task, and a line on
tests. It is built only from the diff, `tasks.md`
and `log-analysis.md`, and never holds a log excerpt, a secret or an AI sign-off line. It is saved
to `.logs/<ticket ID>/commit-message.md` (git-ignored). If you cancel at the commit question, the
message stays there for you to copy for your own commit, and `/qatalyst-ticket-ship` reuses it as long
as the files haven't changed since.

### Token usage per ticket (Beta — works in VS Code)

The workflow can report how many tokens a ticket used, split by agent and sub-agent and by model.
This feature is in beta and runs in VS Code only: in Android Studio or the Copilot CLI the workflow
skips it and creates no tracker files.
It reads only what Copilot records on your own machine; nothing is uploaded, and your prompts and
code are never recorded. Requires Python 3.9 or newer.

**Turning it on, once per machine:**

- **VS Code:** the setting `"github.copilot.chat.otel.dbSpanExporter.enabled": true`. The install
  adds it to `.vscode/settings.json` for you if that file didn't exist; otherwise add it yourself,
  in that file or your user settings. Tracking also stops if VS Code's own `telemetry.telemetryLevel`
  is `off` (the default, `all`, is fine).

**The setting isn't in the Settings screen.** Searching for `dbSpanExporter` there finds nothing,
and that is normal: it has to be added by hand to a settings JSON file, either your user settings
(**Preferences: Open User Settings (JSON)**) or `.vscode/settings.json` in the app repo. Then:

1. Run **Developer: Reload Window**.
2. Send one message in Copilot Chat.
3. Check that `agent-traces.db` now exists in VS Code's storage for the Copilot Chat extension
   (`~/.config/Code/User/globalStorage/github.copilot-chat/` on Linux,
   `~/Library/Application Support/Code/User/globalStorage/github.copilot-chat/` on macOS).

If it doesn't, check the setting isn't underlined with "Unknown configuration setting" (the
Copilot Chat extension is too old, so update it), and that you're in VS Code and not Android
Studio or the CLI. Only chats held after this are recorded, so a ticket worked before the file
existed reports 0 model calls; start it again to get numbers.

**Where it goes:** one file per run of a ticket, all in one folder,
`.logs/token-tracker/ticket_report/<ticket ID>_<run>.json` (for example `HALOM-14144_1.json`). A run
starts each time `/qatalyst-ticket-start` starts or resumes the ticket, so a ticket you had to resume
after a broken chat has a `_2` file, and the dashboard counts what that cost as a retry.

**How it fills in:** each run file is built up one agent at a time, not all at once at the end.
Each time an agent the workflow started finishes (the log analyser, the planner, the developer, each
reviewer and the approver, and the developer again for review fixes), its calls are appended to the
run's file as a new step. Nothing is shown or opened while that happens. Steps already written never change, so the steps list reads as the order the
agents ran in; an agent that ran twice has two steps. You can append by hand with
`python3 .github/token-tracker/scripts/token_tracker.py step ABC-123`.

**Seeing the usage:** after the commit, `qatalyst-ticket-ship` appends the last calls and says the
ticket's total cost in one line. It doesn't open anything, so the commit isn't held up. To see a
ticket's summary and the dashboard, run:

```bash
python3 .github/token-tracker/scripts/token_tracker.py report ABC-123 --open
```

It appends anything new first and prints the summary (the steps in the order they were appended,
then by agent and by model). `--open` also starts the dashboard and opens it; leave it out to skip
that.

**The dashboard** (`.github/token-tracker/serve_report.py` with `Report.html`) adds up every run file
in `.logs/token-tracker/ticket_report/`: tickets with their cost, time and tokens, tickets per day and
by type, time and cost per workflow step, cost and tokens per day, cost by model, cost by person, and
tickets with more than one run (the retry cost is everything after the first run). Click a ticket for
its steps. It filters by period, person and ticket type, and Refresh re-reads the folder. To start it
yourself:

```bash
python3 .github/token-tracker/serve_report.py
```

It opens `http://127.0.0.1:8765/` and listens on your own machine only; stop it with Ctrl+C (or
`pkill -f serve_report.py` when `--open` started it in the background). `--port` picks another port,
`--no-browser` skips opening it. To see several people's tickets together, copy their run files into
one folder and pass it with `--data-dir`. A file it can't read is listed under "Files with problems"
and the rest still show. Over SSH, `--open` doesn't start it and says what to run instead.

Each run file holds that run's usage and cost, for feeding into other tools:

  ```json
  {
    "ticketId": "HALOM-14163", "run": 1, "executionDatetime": "...", "ticketTitle": "...", "ticketType": "Bug",
    "executor": { "name": "...", "email": "..." }, "priceUnit": "USD", "totalCost": 0.0,
    "startTime": "...", "endTime": null,
    "steps": [ { "stepName": "qatalyst-developer", "appendedAt": "...", "totalCost": 0.0, "calls": [
      { "callId": "vscode:...", "agentName": "...", "model": "...", "timestamp": "...", "inputTokens": 0,
        "cachedInputTokens": 0, "cacheWriteTokens": 0, "outputTokens": 0, "totalCost": 0.0 } ] } ]
  }
  ```

  A step is one agent's calls from one append, and steps are in the order they were appended: an
  agent that ran twice (the developer, before and after the review) has two steps. `callId` is how the
  tracker knows a call is already in the file. On each call `inputTokens` is the fresh input only
  (Copilot's recorded input holds the fresh, cache-read and cache-write tokens together, so the three
  fields don't overlap and add up to it); `cachedInputTokens` and `cacheWriteTokens` are `null` where
  Copilot recorded no cache figures. `totalCost` is in USD and is **Copilot's own figure for that call**
  (it records it per call, in billionths of an AI credit, and 1 AI credit is $0.01), which matched the
  published prices to the digit on the Claude and Codex calls we checked. A call it recorded no cost for is priced
  from your model price sheet if you give one (`--prices SHEET.xlsx`, or the `TOKEN_TRACKER_PRICES`
  environment variable), and is `null` otherwise, left out of the totals and counted in the console
  summary. `endTime` is `null` until the ticket is committed (only the run that committed it gets one,
  so an earlier run that broke stays open). A run with no calls gets no file. `ticketTitle` and `ticketType` come from the
  Jira ticket, `executor` from `git config user.name` and `user.email` (the file stays on your machine).

**How a chat gets counted for a ticket:** `/qatalyst-ticket-start` records the
ticket ID when it starts, and any chat that ran on the ticket's branch counts too. A chat
that did neither (for example, planning started from the `qatalyst-ticket` picker that you abandoned
before a branch was created) isn't counted; run
`python3 .github/token-tracker/scripts/token_tracker.py mark ABC-123` at the start of such a chat to
include it. Skills don't appear as separate rows: they make no model calls of their own.
Copilot deletes its trace data after 7 days, so run `report` (or `collect`) at least weekly on a
long-running ticket; everything it has copied stays in `.logs/token-tracker/`.

**Turning tokens into AI credits.** Given your model price sheet (an `.xlsx` with the columns Model,
Threshold (input tokens), Input, Cached input, Cache write and Output, one row per model and tier),
`token_credits.py` prices a run file, or a `token-usage.html` report from before 0.9.0, mostly for
reports from before costs were recorded (the tracker now writes costs itself):

```bash
python3 .github/token-tracker/scripts/token_credits.py "prices.xlsx" .logs/token-tracker/ticket_report/ABC-123_1.json
```

It works out `tokens / 1,000,000 x the model's rate` (the sheet's prices are USD per 1M tokens) for
every call, input and output separately and added, then divides by $0.01 (1 AI credit = $0.01; change it
with `--usd-per-credit`), using the long-context row when a call's input is over the sheet's threshold. It writes
`token-credits.html` and `token-credits.json` next to the usage file (or into `--out`) and prints a
table by model and by agent. Two things to know: a call on a
model that isn't in the sheet (Copilot's small helper model, for example) is listed under "Not
priced" and left out of the total, never guessed; and the usage file has no cached-token split, so
every input token is priced at the full Input rate, which overstates the credits if part of the
input came from cache. The sheet is yours and isn't stored in this repo.
