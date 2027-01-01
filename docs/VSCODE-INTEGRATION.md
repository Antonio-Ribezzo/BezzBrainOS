# VS Code desktop integration

**Install the packaged extension** · [Guida italiana per installazione, aggiornamento e ripristino](../integrations/vscode/INSTALLAZIONE.md). Install `integrations/vscode/bezzbrainos-1.0.0.vsix` in your regular local profile, reload and select the initialized 1.0.0 root in Setup. The extension checks `VERSION` before launching the core. Setup expects the default `data/conversations.sqlite3`. Development hosts and packaging are optional.

BezzBrainOS 1.0.0 includes a locally installable VS Code extension. It is an IDE interface to the existing Python core, not a second assistant or an autonomous coding agent. No HTTP server, additional model, direct provider credentials or mandatory coding-agent wrapper is needed. The extension requires VS Code 1.90+ and an initialized, trusted BezzBrainOS checkout running Python 3.12+. OpenCode and provider authentication are separate requirements for cloud calls. The extension targets local desktop VS Code on Windows, macOS and Linux; web and remote workspaces have not been validated.

## Start a development host

First update an existing checkout, run the Python tests, and close the CLI to release its runtime lock. New users should follow [INSTALLATION](INSTALLATION.md) and initialize their data store exactly once. Use a disposable non-confidential example workspace, not real customer, employer or university code.

Windows (PowerShell, from the checkout):

```powershell
node --test integrations/vscode/test/bridge.test.js integrations/vscode/test/edit_review.test.js integrations/vscode/test/sidebar_approval.test.js integrations/vscode/test/markdown.test.js integrations/vscode/test/workspace_context.test.js integrations/vscode/test/git_context.test.js integrations/vscode/test/autonomous_context.test.js
$extension = (Resolve-Path integrations/vscode).Path
code --new-window --extensionDevelopmentPath="$extension"
```

macOS / Linux (from the checkout):

```sh
node --test integrations/vscode/test/bridge.test.js integrations/vscode/test/edit_review.test.js integrations/vscode/test/sidebar_approval.test.js integrations/vscode/test/markdown.test.js integrations/vscode/test/workspace_context.test.js integrations/vscode/test/git_context.test.js integrations/vscode/test/autonomous_context.test.js
code --new-window --extensionDevelopmentPath="$(pwd)/integrations/vscode"
```

The `code` shell command must be available; on macOS, use VS Code's Shell Command: Install 'code' command in PATH. Alternatively open `integrations/vscode` in VS Code and use the extension development launch configuration (F5). Node 22 is recommended for the offline test command. No npm dependencies are required for development-host execution.

In the Extension Development Host, open a trusted disposable folder, then open the BezzBrainOS activity bar item. Select **Setup**, choose the trusted BezzBrainOS checkout (not the demo folder), and confirm local execution. The extension remembers the chosen absolute path locally; it does not read it from workspace settings. It prefers that checkout's `.venv` interpreter, otherwise the platform Python command. If the `code` command is unavailable, the F5 method is equivalent.

An optional local VSIX can be built with the official VS Code packaging tool:

```sh
cd integrations/vscode
npx --yes @vscode/vsce package --no-dependencies
```

This downloads a third-party build tool if absent; review its version and provenance before running. On Windows PowerShell, use `npx.cmd --yes @vscode/vsce package --no-dependencies` if script execution policy blocks `npx.ps1`. The expected filename for this release is `bezzbrainos-1.0.0.vsix`. Install it using Extensions: Install from VSIX, or `code --install-extension ./bezzbrainos-1.0.0.vsix` from the extension directory. Close development hosts before testing the installed extension. Setup still points to a trusted local core checkout; VSIX does not embed the core, credentials or runtime data. The extension is not published to the Marketplace. Its local publisher identifier does not claim a registered Marketplace publisher. Development-host startup is sufficient to test it without a packaging download.

## Chat and shared state

Select a conversation or create a new one. New conversations have cloud off. Ordinary questions use the same Python fast path, cloud consent, budget, context optimizer and per-prompt model router as the CLI. `3*57?` should produce 171 without a provider call. Enable cloud only for non-confidential requests with an intended provider subscription; choose the maximum model tier, not a fixed model. A private conversation stays private. The Budget button reports local proxy counters, not official subscription usage. Use Refresh after another interface has modified the store. Reset public context requires explicit confirmation, retains older history locally and excludes it from later automatic prompts.

Both interfaces use the checkout's existing `data/` by default, including sessions, policies and usage records. The sidebar loads up to the last 12 completed turns. No additional transcript is written by the extension. The process-level advisory lock is shared with the CLI, so close the running CLI before using the extension. Multiple VS Code windows cannot concurrently use the same runtime; conflicting operations fail safely. Each bridge request starts a short-lived Python process, which releases the lock on exit. Only the default checkout store is supported by this UI; custom CLI `--data` directories are not selected here.

The core sends provisional text over stdio when compatible provider events are available, followed by a verified final response. The final result replaces the preview. The IDE bridge uses unbuffered Python stdio and keeps the webview context when hidden (in-memory, not additional transcript storage). After a cloud answer, expand the streaming diagnostic summary to see event counts and bridge/webview updates. A final-only result is valid when the observer or the answer marker is unavailable; no synthetic streaming or automatic retry is used. The diagnostic includes no request or response content, paths, IDs or credentials. Stop sends a cooperative cancellation signal to the Python process. The host stops its own local model subprocess if possible; remote/provider cancellation is not confirmed, and attempts may still count. A result already saved is not undone. Do not automatically retry an interrupted or ambiguous operation. Live previews remain literal text, including incomplete code fences. Verified completed assistant messages and saved history use a local Markdown subset with headings, emphasis, inline code, flat lists, tables, quotes and fenced code blocks. Code coloring is lexical, not a language server or full parser; unsupported constructs may render literally. Each complete code block has a Copy button that writes the displayed code to the local clipboard only after a click. Raw HTML, remote images and command links are inert text; no Markdown content loads external resources or executes commands. Very large responses fall back to literal text.

## Selected code and native diff

Select one contiguous region (maximum 6,000 characters) in a local file in a trusted workspace. Right-click and choose one of:

- **BezzBrainOS: Ask about selected code** — enter a question about that excerpt.
- **BezzBrainOS: Preview replacement for selected code** — describe a change. If the response contains exactly one fenced replacement block, VS Code opens a native read-only diff with the original selected excerpt and the proposed excerpt.

Both actions display the exact outbound text for explicit one-time consent. They require a cloud-authorized non-private conversation and use Luna only, through the existing one-shot sharing path. The current question and selected text are sent; no previous history, other files, paths, workspace inventory, diagnostics, Git diff or memory is added automatically. Do not share secrets or restricted source. The existing heuristic screens some credential markers but is not a DLP guarantee. The selected text and response are saved in the local conversation, marked ineligible for automatic cloud reuse. For the exact known selected-code envelopes the sidebar displays the user task and a collapsed **View full request** disclosure. Expand it to inspect the exact stored instructions and excerpt. This is presentation only; storage, the consent preview and outbound prompt remain unchanged. For subsequent standalone public questions, v0.17.4 automatically isolates earlier restricted exchanges. If a request may refer to unavailable context, it is blocked and the sidebar offers a confirmed reset action; the ordinary request draft is restored, not automatically submitted. The older turns remain local. Each additional code question requires a new selection and consent.

The diff compares excerpts, not entire files. In v0.17.2 the **Pending change** panel shows the file basename, selected line range and added/removed excerpt lines (or line totals for large excerpts). Click **Review diff** to reopen the proposal, inspect the entire diff, then click **Apply** while the diff tab is active. Click **Discard** to invalidate it without editing. The Command Palette commands remain available. The chat transcript scrolls independently; in short windows the entire view can scroll. Confirm the original file and line range in the modal. The extension requires the same open document and version captured before inference, plus exact selected text, and checks again after approval and before editing. A stale, closed, expired or already used proposal is rejected. Only one proposal is retained, in memory, for ten minutes. Document changes/closure, expiry, new proposals, session changes, cloud revocation or trusted-installation changes clear the panel; **BezzBrainOS: Discard pending replacement** invalidates it. The original document is not edited when a preview is generated or when approval is declined.

Application replaces only the selected range through the native editor with an undo boundary. Review the result, save if needed, or use Undo. BezzBrainOS does not invoke Save; VS Code Auto Save and other installed extensions may act on the changed document. No model output is executed, no project tests are run, no extra inference is made, and no other files are read or modified by this feature. This checks staleness, not syntax, semantics or hostile external filesystem races. Use disposable non-confidential code. Close diff editors when finished; virtual documents remain in memory until a subsequent proposal or unload. The local conversation persists. Git integration and controlled validation remain future work.

## Ask workspace (read-only)

Open a trusted local disposable workspace and click **Ask workspace…** or run **BezzBrainOS: Ask about workspace files**. Enter a question, choose one folder if needed, select up to four files from the bounded filename inventory, and choose source-only or existing editor diagnostics. A local lexical search chooses one numbered excerpt per selected file. Read the exact snapshot in the read-only editor; use **Send reviewed evidence** in the sidebar panel only after checking all content. Review context reopens the exact snapshot. Cancel makes no model call. The approval is one-use, bound to the session and trusted local folder, and expires after ten minutes. Close the preview when finished. The existing session must be cloud-authorized and not private. One-shot sharing uses Luna only and is stored locally as non-reusable history, with no automatic transfer of other history or files. The ordinary chat retains dynamic routing.

The inventory is limited to 240 candidates and common source/text extensions; the list may be incomplete. Each selected file is at most 64 KiB, one excerpt up to 25 lines and 1,100 characters, up to four diagnostics per file (180 characters each), and a 6,200-character request limit before core validation. File names are ranked by question terms, then lines in selected files are ranked lexically; no semantic indexing. Unsaved selected files are refused; save manually if appropriate. Hidden/protected paths, links, nonregular files, unsupported extensions and some credential patterns are rejected. The picker is not a full Git-ignore or secret scanner. Do not select sensitive files; the reviewed snapshot, including diagnostic text, may contain sensitive details. Diagnostic paths or messages may themselves include absolute paths or secrets. Only local trusted folders are supported; checks are defense in depth, not a sandbox against hostile concurrent filesystem changes. The model cannot read other files, execute commands, edit the workspace or access diagnostics on its own. No new model calls are needed for retrieval or review. References in the response are model-generated, not verified hyperlinks.

## Acceptance checks

1. Run the Python and Node tests; open the development host and configure the trusted checkout.
2. Select a saved session, submit `3*57?`, confirm 171 and zero cloud calls. Reopen the CLI after the IDE operation finishes and confirm the same history.
3. Enable cloud with the chosen tier and submit an ordinary public explanation; confirm live text when supported and a final verified answer. Try Stop on a long request only if desired; inspect the saved history before retrying.
4. Open a disposable Python file with a tiny pure function. Select a few lines, ask about them and review the exact consent. Declining must make no provider call.
5. Request a docstring or simple replacement for the same selected excerpt. Review the native diff and verify the source file has not changed. The model may return an invalid format; in that case no diff is opened and there is no retry.
6. Verify the Pending change panel appears and remains accessible with a long transcript. Switch to another editor, use Review diff, click Apply and decline confirmation; verify no edit and that the proposal remains. Click Apply again, confirm and inspect the original editor. Verify the panel clears and Undo restores the original. Generate a second proposal and Discard; no change should occur. Generate another, change the original document, and verify the panel clears and Apply is unavailable.
7. Verify a completed assistant table, a fenced code block with Copy, and a collapsed selected-code request. Expand the full request and confirm the exact text. Confirm streaming remains provisional and the approval panel stays usable.
8. After selected-code sharing, try `Continue.` (blocked with recovery action), then `What is ACID?` (ordinary public answer without reset). Verify a subsequent `Give an example.` uses the new public segment. Confirm the global budget includes both CLI and IDE requests.

9. Use Ask workspace to select two disposable source files, inspect numbered excerpts, decline, then repeat and approve. Check that the unselected file is absent, optionally include existing diagnostics, and inspect the response citations.

Automated tests use temporary databases and synthetic data. See [1.0.0 verification](releases/v1.0.0.md) for desktop and provider coverage.

## Staged Git review and local validation

Use **Review staged diff…** in a trusted local repository root with Git available on PATH. Stage changes yourself, choose up to four eligible source files, enter a question, and inspect the exact diff snapshot before sending it with the evidence panel. Only staged/index changes are considered; unstaged/untracked content is not included. Native Git runs without a shell, external diff or text conversion, with bounded output and a timeout. Linked/worktree repositories, unsupported paths, binary diffs and credential-looking text are refused. No Git writes, staging, commits, pushes or automatic retry. Review the snapshot for sensitive information even if screening succeeds.

**Run test task…** lists existing test-group tasks scoped to the selected workspace folder. Inspect the task configuration, choose a task and confirm execution. Tasks may run arbitrary project code, modify files or access the network; use only trusted disposable code. Results appear in the native VS Code task terminal; launch is not a test-pass result. No task output is automatically read or shared, and the model cannot choose commands or launch tasks.

## Automatic workspace context

Write a question with source identifiers or specific keywords and choose **Auto context…** (the composer draft is offered for editing), or invoke **BezzBrainOS: Ask workspace with automatic context**. Select a trusted local folder if needed and explicitly authorize local reading. Inventory is capped at 240 candidate paths; rank names first and attempt at most 32 eligible source files of up to 64 KiB each. Unsaved, linked, unsupported, oversized and credential-looking content is skipped; name/content relevance scores select up to four files. The same numbered excerpts and request budget as manual retrieval apply. The result is a lexical sample, not a complete project index; no-match or over-budget requests can be narrowed or prepared manually. No automatic diagnostics are added.

Local read authorization does not authorize cloud sharing. Review the exact read-only snapshot and click **Send reviewed evidence** separately, or cancel. The model receives only the explicitly reviewed excerpt snapshot through the existing one-shot Luna path. Ordinary chat never initiates this scan, and the model has no file or command tools. No writes, persistent indexing, embeddings or extra inference calls.

## Local Memory and Knowledge pages

Use the Memory or Knowledge tab to consult and manage the shared SQLite stores. Filters affect the catalog; the domain/project selector also scopes reviewed requests. Native dialogs collect changes and explicitly confirm mutations. Source files are never deleted or overwritten. Import and refresh only trusted local files. PDF support still requires the optional document requirements. Local search opens a virtual read-only editor. The library approval panel binds the exact review to the current session and installation for ten minutes; it sends only after review and explicit confirmation. Python regenerates the snapshot and enforces existing core policies. Switch back to Assistant to view the result. The bridge exposes only typed operations, not CLI or shell execution. Catalog contents are rendered as inert text. Recognition of ordinary declarations uses the same local heuristic as the CLI; review is manual.

## Local memory quality review (v0.19.5)

The Memory tab has **Audit memory** (read-only, selected domain or all domains, default 90 days) and **Still current** per record. The audit opens a local virtual text editor with possible duplicates, conflicts and review-due IDs. It does not send anything to a model or automatically modify entries. Inspect the corresponding records; reaffirm a still-current statement using the native confirmation, or use existing Edit/Delete after checking the exact content. The bridge validates the current record snapshot before reaffirmation. Refresh the catalog after terminal changes. No change to cloud permissions or reviewed context reuse is implied. The audit is heuristic and can miss or misclassify relationships. The CLI supports a configurable review interval; see [Command Reference](COMMAND-REFERENCE.md).

## Skills and local planning

See [Skills and planner](SKILLS-AND-PLANNER.md) for the shared CLI and VS Code workflows, persistence, limits and validation. The terminal exposes `/planner`, `/drill`, `/sources`, `/economics` and `/skill`. The sidebar exposes Planner, Economics and Knowledge → Skills. Local results stay outside chat history. Only reviewed document skills use cloud inference.
