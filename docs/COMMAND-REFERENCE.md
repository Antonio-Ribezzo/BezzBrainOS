# BezzBrainOS command reference

**Applies to v1.0.0.** See [planner and skills](SKILLS-AND-PLANNER.md) for all new commands. This is the consolidated reference for the current Python terminal and VS Code desktop extension. Historical PersonalAIOS interfaces are not included. See [installation](INSTALLATION.md), the [user guide](USER-GUIDE.md) and [VS Code integration](VSCODE-INTEGRATION.md) for setup and deeper workflows.

## 1. Command conventions

- Shell commands run in PowerShell, bash or zsh, before starting BezzBrainOS. Slash commands run at the application's `You >` prompt, not in the operating-system shell.
- Square brackets denote optional arguments; uppercase placeholders must be replaced with actual values. Do not type the brackets or the literal placeholder `ID`. A vertical bar denotes alternatives.
- A command that requests confirmation accepts `YES` case-insensitively in the terminal (`yes` and `Yes` also work; surrounding whitespace is ignored). Other input declines. The IDE uses native confirmation dialogs or reviewed-evidence controls.
- Command names are case-insensitive in the CLI; use lowercase domain, category, profile and tier arguments. Text arguments may contain spaces without enclosing quotation marks at the `You >` prompt.
- Unless explicitly marked as a cloud request, the slash commands below do not invoke a model. The ordinary prompt path uses Python first, then Luna and at most one eligible escalation when cloud is authorized.
- With the optional interactive editor, Tab completes command names; Up/Down navigates in-memory ordinary-prompt history. Ctrl+C cancels input or interrupts a running local operation. Provider cancellation is not confirmed, and attempts may still count. Inspect history before retrying. `/exit` closes the terminal while keeping saved state.

## 2. Start, configure and diagnose

From the trusted checkout on Windows:

```powershell
.\bezz.cmd --status
.\bezz.cmd
```

On macOS/Linux (after the setup in the installation guide):

```sh
./bezz --status
./bezz
```

The options below work with either launcher. `python -B -m bezzbrainos` from the checkout is also supported using the appropriate Python environment.

| Startup option | Purpose and constraints |
|---|---|
| `--help` or `-h` | Show argparse help and exit. |
| `--status` | Check local store, current session, budgets and OpenCode configuration; no inference or authentication/billing verification. Requires an existing initialized store. |
| `--init` | Create an empty data store explicitly. New installation only; refuses an existing data directory. |
| `--migrate` | Copy legacy PersonalAIOS databases to the selected store without overwriting existing files; legacy originals are unchanged. |
| `--legacy-data PATH` | Select the legacy source for migration. |
| `--data PATH` | Select an independent local data directory instead of the checkout's `data/`. The IDE uses the default store only. Never point directly at the legacy data directory. |
| `--plain` | Use plain terminal presentation and input without the optional UI libraries. |
| `--no-stream` | Disable live text preview; final verified answers still appear. |
| `--stream-debug` | Report content-free live event counters for diagnosis. |
| `--adaptive-effort` | Experimental catalog-supported per-call reasoning variants; off by default, no automatic retry. |
| `--opencode-exe PATH` | Use an explicit trusted native OpenCode executable instead of discovery. The `BEZZ_OPENCODE_EXE` environment variable is an alternative. |

`--init`, `--migrate` and `--status` are mutually exclusive. Back up `data/` independently with all processes stopped before updating. Existing users should not initialize or migrate again. Keep personal databases, secrets and backups out of Git. Close the CLI before using the VS Code extension against the same checkout; the shared runtime lock prevents simultaneous operations.

## 3. Conversations and general commands

| Slash command | Purpose | Effect |
|---|---|---|
| `/help` | Display the built-in command list. | Local read |
| `/new [TITLE]` | Create and activate a new conversation (default title: New conversation). Cloud is initially off. | Local write |
| `/sessions` | List saved session IDs, titles and privacy status. | Local read |
| `/resume ID` | Activate a saved session and display recent completed turns. | Local write/read |
| `/history` | Display the last eight saved turns of the active session. | Local read |
| `/exit` | Exit; saved sessions and policy remain available. | Local |

Example: type `/new Database fundamentals`, then `/sessions`. Copy the actual session ID when returning to it with `/resume ID`. The default startup resumes the stored active session if available.

## 4. Cloud authorization and privacy

| Slash command | Purpose | Confirmation / inference |
|---|---|---|
| `/cloud [luna\|terra\|sol\|astra]` | Authorize eligible public requests and history for this session, with the selected maximum tier (default `sol`). This is an escalation ceiling, not a fixed model choice. | `YES`; no inference on configuration |
| `/local` | Revoke this session's cloud authorization. | No inference |
| `/global-local` | Disable cloud globally, independently of existing session consent. | No inference |
| `/global-cloud` | Re-enable global cloud availability; each session still needs consent. | `YES`; no inference |
| `/private` | Permanently lock the active conversation to local use; reconcile linked memory. | `YES`; irreversible in this interface |
| `/public` | Reset the eligible public context window of the active cloud-authorized, non-private session. Old turns remain local. | `YES`; no inference |
| `/share TEXT` | Review and authorize only the supplied text for one-time Luna processing. No prior history or retrieved data is included. | `YES`; at most one cloud call; local fast path may answer first |

Example public session:

```text
/new Database fundamentals
/cloud luna
```

At the confirmation prompt type `YES`, then enter `What is ACID?` as an ordinary question. A simple calculation such as `3*57?` returns 171 through Python, without cloud use.

Ordinary cloud requests are screened for restricted content, multiline input and oversized text (1,600-character automatic-cloud limit). Earlier restricted turns are excluded from eligible history; a clearly standalone public question can establish a new public segment. Ambiguous references to excluded material may be blocked. `/public` does not unlock private sessions, erase chat history, or authorize any old content. For a permanently private session, create a separate public session if necessary.

`/share` requires an already cloud-authorized non-private session and an available budget. It is not a bypass for credentials or explicitly confidential content. The reviewed text and answer may be retained in the local conversation but are not automatically reused in future cloud context. The overall core request limit is 12,000 characters; other interfaces can impose stricter limits. Privacy checks are heuristics, not a complete data-loss prevention system. Share only information you are entitled to disclose. Revoking consent cannot undo previous provider transfers.

## 5. Usage, models and adaptive quota

| Slash command | Purpose |
|---|---|
| `/usage` | Display local execution ledger, daily budget, weighted counters and adaptive statistics. |
| `/models` | Display the local model registry, purpose and relative weights. Does not verify provider availability. |
| `/budget CALLS TOKENS` | Set daily attempt limit (1–1,000) and raw-unit limit (1,000–10,000,000). |
| `/weighted-budget UNITS` | Set a weighted daily limit (0–1,000,000,000); 0 disables this limit. |
| `/quota` | Display profile, pressure, rolling usage, per-model estimates and sample counts. |
| `/quota [off\|balanced\|saver]` | With a profile argument, change the persistent adaptive policy and show its status. |
| `/quota-windows 5H 7D` | Set weighted thresholds for rolling 5-hour and 7-day windows; integer 0–1,000,000,000 each. 0 disables the respective limit. |

All commands in this section are local and do not consume cloud inference quota. Configuration changes persist across sessions. Example values below are illustrative and are **not** provider-recommended limits:

```text
/budget 50 500000
/weighted-budget 0
/quota-windows 0 0
/quota balanced
/quota
```

| Profile | Adaptive ceiling by local pressure |
|---|---|
| `balanced` (default) | Authorized tiers below 70%; Terra at 70% to below 90%; Luna only at 90% or more. |
| `saver` | At most Sol below 50%; Terra at 50% to below 75%; Luna only at 75% or more. |
| `off` | Disable adaptive escalation filtering, not hard budget or privacy checks. |

The effective ceiling never exceeds session authorization. In balanced and saver, estimated remaining capacity and the future Luna reserve may exclude additional tiers. Local pressure is the greatest utilization ratio of enabled daily/rolling limits. `pressure_basis_points: 2400` means 24% local pressure, not 24% of ChatGPT Plus. Raw estimates use recent ledger counters; weighted units apply the versioned registry weights (Luna 1, Terra 10, Sol 20, Astra 80). No monetary or official subscription balance is implied. Unknown/partial counts may incur a conservative estimated charge. Pre-call limits can be exceeded by the final call. Python fast-path operations remain available when cloud is blocked.

See [Adaptive quota](ADAPTIVE-QUOTA.md) and [Model routing](MODEL-ROUTING.md) for estimation and eligibility details. Check your official provider account separately for entitlements, resets and billing.

## 6. Structured personal memory

The memory catalog is distinct from conversation history and the document library. Management and search commands are local and do not add a chat turn. `/memory-ask` is the explicit exception: it may send a reviewed request to Luna and save a non-reusable cloud turn.

| Slash command | Purpose |
|---|---|
| `/memory [DOMAIN[/CATEGORY]]` | List all memories, filter by domain or by domain/category. Use `all/CATEGORY` across domains, or `all` for all memories. |
| `/memory-search TEXT` | Case-insensitive substring search of the saved catalog. |
| `/memory-find [--domain DOMAIN] QUERY` | Rank up to five relevant local memories by lexical, domain and category matches. No cloud call. |
| `/memory-ask [--domain DOMAIN] QUERY` | Review bounded eligible memories and the current task; type `YES` for one Luna attempt. No automatic reuse. |
| `/memory-show ID` | Display the full memory record, including metadata, provenance counts and last reaffirmation date (if present). |
| `/memory-audit [DOMAIN or all] [DAYS]` | Locally flag possible duplicates, conflicts and review-due records. Default scope: all; default interval: 90 days. |
| `/memory-reaffirm ID` | Confirm a statement is still current; update its local review date only. |
| `/remember [DOMAIN/]CATEGORY TEXT` | Store a restricted local memory; default domain `general`. |
| `/memory-edit ID [DOMAIN/]CATEGORY TEXT` | Review and confirm replacement content and category; explicit domain moves it, otherwise retain current domain. |
| `/forget ID` | Review and confirm deletion from active memory. |

**Domains:** `general`, `life`, `study`, `work`, `business`.

**Categories:** `identity`, `goals`, `projects`, `preferences`, `ideas`.

For example:

```text
/remember study/goals Complete the sample accounting module.
/memory study/goals
/memory-search accounting
/memory all/goals
```

Copy the full ID printed after `Saved locally:` or in `/memory`. If the example ID were `abc123def456`, the following commands would apply to that record (replace it with your actual ID):

```text
/memory-show abc123def456
/memory-edit abc123def456 study/goals Complete the revised sample module.
```

Type `YES` to confirm the edit, inspect the result with `/memory study`, then, if you want to delete that demonstration memory:

```text
/forget abc123def456
```

Confirm with `YES`. `Unknown personal memory` means the supplied ID was not found; list memories again and copy the full identifier, rather than entering `ID` literally.

The current catalog supports up to 1,000 facts of up to 400 characters each. Equivalent text is deduplicated across domains. Existing memories without a domain are shown as `general`. Editing creates/restricts the active record and can permanently restrict linked conversations. Forgetting removes the active record and source links and locks linked conversations to local use; it does not rewrite chats, remove independent documents, purge backups or undo provider transfers. SQLite data is not encrypted by the application. Ordinary chat still does not inject stored facts automatically. See [Personal memory](PERSONAL-MEMORY.md).

### Reviewed memory retrieval

```text
/memory-find --domain study accounting
/memory-ask --domain study Help me plan the sample accounting module.
```

The optional `--domain` restricts the search to that domain; without it, all domains are considered. The ranking is lexical (English/Italian domain and category cues, accent-normalized words), not semantic. Zero matches produce no generic fallback. A review contains at most five ranked facts and 1,800 characters of serialized evidence, plus the task and instructions; ranking does not scan documents or chat history. Private-origin facts and obvious sensitive markers are excluded from cloud review. Read the complete current-request preview, including its task and every statement, and type `YES` only if all content can be shared. Cancel or narrow the query otherwise. The core revalidates the session and snapshot before dispatch and still requires cloud consent, a non-private session and available local budget. Luna is the only permitted tier for the reviewed request. The successful request and response are saved locally with usage provenance, never eligible for automatic cloud context. A later edit or deletion may permanently restrict linked conversations. No extra inference is made to rank facts; filters are not a confidentiality guarantee.

### Automatic discovery from ordinary terminal input (v0.19.2)

Type a short standalone personal declaration rather than a slash command:

```text
I prefer learning through practical examples.
```

The local engine can propose `study/preferences` and the original statement. Enter `Save` (or `YES`) to store it as a restricted manual memory, `Ignore` (or any unrecognized action) to decline, or `Edit` to revise it. Actions are case-insensitive. With `Edit`, enter a full `DOMAIN/CATEGORY TEXT` replacement, for example `study/preferences Prefer short worked examples.` Then inspect the replacement and confirm with `YES`. An empty replacement or declined confirmation cancels it. `/memory` lists the resulting record and its actual ID.

This review is not a cloud chat turn: no inference or transcript entry is created. At most three new candidates are proposed, only from short declaration-only input matching supported English/Italian patterns. Existing equivalent text is left unchanged. Mixed tasks, ambiguous text, sensitive markers and private sessions do not create automatic proposals; if a declaration is recognized, the terminal does not forward it. Restate any independent public task separately, or use `/remember` for intentional local storage. Classification and filtering are heuristic. The IDE now offers native Save/Edit/Ignore dialogs and the shared automatic cloud gate also blocks recognized declarations. No new slash command is required. `/memory-ask` checks session consent and budget before showing a preview, and still revalidates at dispatch.

### Long-term memory review (v0.19.5)

```text
/memory-audit
/memory-audit study 30
/memory-audit all 180
/memory-show <actual-memory-id>
/memory-reaffirm <actual-memory-id>
```

The review interval accepts integer days from 1 to 3650. Audit compares records within the same domain and category, and reports up to 50 suggestions of each kind with total counts. Possible duplicates are very similar lexical statements; possible conflicts use narrow explicit-negation or differing numeric-value patterns. These checks are not semantic equivalence or truth verification. A review-due record is old or has an invalid timestamp, not necessarily obsolete. Inspect the records and use existing `/memory-edit` or `/forget` if appropriate. Reaffirm only a statement that remains true; this changes its local review date, not the content, updated timestamp, provenance, visibility, retrieval ranking or cloud policy. Editing clears the review date. No automatic merge, archive, removal, rewriting or sharing. All quality operations use local Python/SQLite, with zero inference calls.

## 7. Local knowledge library

| Slash command | Purpose |
|---|---|
| `/documents [CATEGORY]` | List indexed documents, full IDs, visibility and passage counts; optional exact category filter. |
| `/document-import PATH` | Confirm local extraction and import (TXT, Markdown, DOCX, PDF with optional `pypdf`). |
| `/document-show ID` | Show metadata, size, extraction warnings and source basename; not full extracted text. |
| `/document-meta ID VISIBILITY CATEGORY` | Confirm category and visibility change. Choose `restricted`, `personal` or `public`. |
| `/document-refresh ID PATH` | Confirm local replacement from the specified file; preserve ID/title/category, reset visibility to restricted. |
| `/document-delete ID` | Confirm removal of the local indexed text and index rows; original file remains untouched. |
| `/search [--document ID \| --category CATEGORY] QUERY` | Retrieve local excerpts with location and passage number. |
| `/knowledge-ask [--document ID \| --category CATEGORY] QUERY` | Preview eligible excerpts and explicitly authorize one Luna attempt. |

Use the full ID printed after import (not the literal word `ID`). A path is the entire remaining argument, so Windows paths with spaces may be enclosed in double quotes. Categories are free-form labels up to 80 characters; a single-token label such as `study/accounting` or `work/demo` works with `--category` query scope. Scope switches are optional and mutually exclusive. `/documents` accepts an exact category including spaces. Example workflow:

```text
/document-import "C:\Demo\sample course.md"
/documents
/document-show <actual-document-id>
/document-meta <actual-document-id> restricted study/accounting
/search --category study/accounting fixed costs
```

To permit reviewed cloud use of a synthetic or otherwise shareable document, explicitly change its visibility to `personal` or `public`, then authorize the session via `/cloud sol` and use `/knowledge-ask --document <actual-document-id> Explain fixed costs.`. Inspect the entire preview and type `yes` to send; declining or missing matches makes no cloud call. Restricted documents are never candidates for this path. Source labels are references to the supplied excerpts, not externally verified citations. Ordinary prompts never inject library content automatically.

All other document commands are local and do not invoke GPT. More restrictive visibility changes, refresh and deletion lock source-linked conversations permanently to local use; they do not erase old chat text, originals, backups or provider records. PDF support is optional: install `requirements-documents.txt` using the application's virtual environment. See [Knowledge Library](KNOWLEDGE-LIBRARY.md) for parsing limits, security and supported location types.

## 8. VS Code desktop extension

[Installazione in VS Code](../integrations/vscode/INSTALLAZIONE.md) covers the VSIX, the matching core and the local smoke test.

Requires a trusted local workspace, the configured trusted core checkout, Python 3.12+ and compatible provider authentication for cloud operations. The extension and CLI share default-store state. See [VS Code integration](VSCODE-INTEGRATION.md) for launching the development host and local packaging.

### Sidebar controls

| Control | Effect |
|---|---|
| **Setup** | Select and authorize execution of the trusted core checkout. |
| **Refresh** | Reload local state and current approval panels. |
| **New** / **Conversation** | Create or select a conversation. |
| **Maximum cloud tier** / **Enable cloud** | Choose a tier and explicitly authorize eligible public cloud operations. |
| **Disable cloud** | Revoke session authorization. |
| **Reset public context** | Confirm a new public context boundary; preserve previous history. |
| **Budget** | View local budget/pressure and select the shared adaptive profile after confirmation. Daily/rolling limit configuration is in the CLI. |
| **Send** | Submit an ordinary prompt; local fast path or eligible cloud routing. Does not automatically scan the workspace. |
| **Stop** | Request local cancellation of a running bridge operation; provider cancellation is not guaranteed. |
| **Copy** | Copy the displayed code block to the local clipboard. |
| **View full request** | Expand the stored technical request when the presentation collapses it. |
| **Live preview / streaming diagnostics** | Inspect available streaming counts or final-only status. No extra inference. |
| **Ask workspace…** | Select up to four files, optionally include editor diagnostics, and prepare a reviewed snapshot. |
| **Auto context…** | Authorize bounded local discovery and ranking of candidate source files, then review the selected excerpts separately. |
| **Review staged diff…** | Select eligible staged Git changes and prepare an exact reviewed snapshot. No Git writes. |
| **Run test task…** | Select and confirm an existing configured test-group task in the trusted workspace. Local task execution; results stay in the native task terminal. |
| **Review context** | Open the exact read-only evidence snapshot. |
| **Send reviewed evidence** | Authorize a one-time transfer of the reviewed snapshot to Luna. Requires an eligible session and available budget. |
| **Cancel** (workspace panel) | Discard pending evidence without model invocation. |
| **Review diff** | Open the pending selected-range replacement diff. |
| **Apply** | Confirm application of the reviewed replacement to the unchanged selected range. Requires the active reviewed diff and valid proposal; no inference. |
| **Discard** | Invalidate the pending replacement without changing source. |

### Command Palette

Open the Command Palette with Ctrl+Shift+P (Windows/Linux) or Cmd+Shift+P (macOS). The registered commands are:

| Exact command title | Purpose |
|---|---|
| `BezzBrainOS: Select trusted core installation` | Configure trusted local checkout. |
| `BezzBrainOS: Ask about selected code` | Review and authorize a question with the selected excerpt; Luna only. |
| `BezzBrainOS: Preview replacement for selected code` | Review and authorize a selected-range replacement request; Luna only. |
| `BezzBrainOS: Review pending replacement` | Reopen the read-only native diff. |
| `BezzBrainOS: Apply reviewed replacement` | Confirm a valid, reviewed, unchanged range edit. |
| `BezzBrainOS: Discard pending replacement` | Invalidate the edit proposal. |
| `BezzBrainOS: Ask about workspace files` | Prepare manually selected workspace evidence. |
| `BezzBrainOS: Ask workspace with automatic context` | Prepare evidence with bounded local source discovery. |
| `BezzBrainOS: Review staged Git changes` | Prepare staged-diff evidence. |
| `BezzBrainOS: Run configured test task` | Confirm execution of an existing local test task. |

Selected-code commands also appear in the trusted editor context menu when text is selected. They require explicit sharing consent. Edit proposals are one-use, expire after ten minutes, and are checked against the original document/version/range. Application is local and can be undone in the editor; saving remains under normal VS Code behavior.

Workspace discovery is lexical, not a complete semantic index. The inventory is capped at 240 paths; automatic retrieval attempts at most 32 eligible source files. Up to four excerpts are selected, with per-file and total size limits. A local reading authorization does not imply cloud authorization. Review the exact snapshot before sending; approvals are one-use and expire after ten minutes. Code and diagnostic filters cannot guarantee confidentiality. Git review includes selected staged changes, not unstaged/untracked changes. Test tasks can run arbitrary project code and access resources; inspect their configuration and run only trusted tasks. Launching a task is not proof of passing tests. No task output is automatically sent to a model. Permanent private-session locking and full quota limit configuration remain CLI features. Personal-memory and document management are available in the terminal and the local desktop sidebar.

## 9. Troubleshooting

| Symptom | Action |
|---|---|
| `Unknown command` | Use `/help` inside BezzBrainOS; check the current release. |
| `Unknown personal memory` | Run `/memory`, copy the actual complete ID and substitute it in the command. |
| Missing public context | Restate non-sensitive details, or explicitly reset the public window using `/public` in an authorized non-private session. Do not expose restricted history. |
| Cloud not authorized | Check session consent, permanent private status and global local-only mode; authorize only shareable requests. A cancelled `/cloud` leaves policy unchanged; `YES`, `Yes` and `yes` all confirm. |
| No new eligible memory candidate | Check for equivalent existing text, mixed tasks, unsupported phrasing or sensitive markers. Use `/remember` for an intentional local declaration, or restate a separate public task. |
| Cloud budget reached | Inspect `/usage` and `/quota`; wait for the applicable local window to change or deliberately adjust a local limit. Do not treat this as provider quota. |
| OpenCode unavailable | Run the launcher with `--status`; verify trusted native executable discovery and provider configuration independently. |
| No live preview | Run with `--stream-debug`, or expand the IDE streaming diagnostic; a verified final-only response is possible. No automatic retry. |
| Runtime already in use | Close the other CLI or conflicting IDE operation; do not remove a live lock. |
| Pending review no longer valid | Prepare a fresh snapshot or proposal; never apply stale edits. |

## 10. Maintenance contract

The source of truth is `bezzbrainos/cli.py` (`HELP`, `command`, `main`), `bezzbrainos/ui/terminal_ui.py` (`COMMANDS`), `integrations/vscode/package.json` (registered command titles), and `integrations/vscode/extension.js` (sidebar behavior). Storage, policy and runtime modules define actual validation and authorization constraints. When adding, renaming or removing a command or option, update this reference, built-in help/completion where applicable, the relevant feature guide and tests in the same change. Keep the version applicability line aligned with the release. Use synthetic examples only; never put personal records, confidential code, credentials or private project details in public docs. A documented command is not a guarantee of upstream provider access or live desktop acceptance.

### VS Code Memory and Knowledge pages (v0.19.4+)

The Assistant, Memory and Knowledge tabs share the same local core installation. Memory lists local declarations, supports domain/category and text filters, Add memory, Edit and Delete. **Audit memory** opens a local report using the selected domain (90-day interval); **Still current** confirms the displayed record and updates its review date. The category and text filters affect only catalog listing. Knowledge lists document metadata and supports project/title filtering, Import document, Metadata, Refresh file, Search, Ask and Delete. Only trusted local desktop workspaces are supported. These operations do not require GPT. Use Refresh to reload records; up to 2,000 documents are listed, 30 records per page.

Ask using evidence uses the current conversation and domain/project filter (the memory category and catalog text filters affect listing only). Review the exact read-only `library-review.txt`, then click Send reviewed evidence and explicitly confirm. Cancel or expiry sends nothing. The core recomputes the review before sending and refuses stale snapshots. Only Luna is used, with existing privacy, budget and source-link rules. The query and answer are excluded from automatic cloud reuse.

Recognized personal declarations in ordinary Assistant requests now trigger local Save/Edit/Ignore review, matching the terminal workflow. There is no automatic cloud call or saved chat turn.

## Skills and local planning

See [Skills and planner](SKILLS-AND-PLANNER.md) for the shared CLI and VS Code workflows, persistence, limits and validation. The terminal exposes `/planner`, `/drill`, `/sources`, `/economics` and `/skill`. The sidebar exposes Planner, Economics and Knowledge → Skills. Local results stay outside chat history. Only reviewed document skills use cloud inference.
