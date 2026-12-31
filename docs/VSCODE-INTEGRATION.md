# VS Code integration (desktop preview)

BezzBrainOS v0.17.0 adds a locally installable VS Code extension. It is an IDE interface to the existing Python core, not a second assistant or an autonomous coding agent. No HTTP server, additional model, direct provider credentials or mandatory coding-agent wrapper is needed. The extension requires VS Code 1.90+ and an initialized, trusted BezzBrainOS checkout running Python 3.12+. OpenCode and provider authentication are separate requirements for cloud calls. The extension targets local desktop VS Code on Windows, macOS and Linux; web and remote workspaces have not been validated.

## Start a development host

First update an existing checkout, run the Python tests, and close the CLI to release its runtime lock. New users should follow [INSTALLATION](INSTALLATION.md) and initialize their data store exactly once. Use a disposable non-confidential example workspace, not real customer, employer or university code.

Windows (PowerShell, from the checkout):

```powershell
node --test integrations/vscode/test/bridge.test.js integrations/vscode/test/edit_review.test.js integrations/vscode/test/sidebar_approval.test.js
$extension = (Resolve-Path integrations/vscode).Path
code --new-window --extensionDevelopmentPath="$extension"
```

macOS / Linux (from the checkout):

```sh
node --test integrations/vscode/test/bridge.test.js integrations/vscode/test/edit_review.test.js integrations/vscode/test/sidebar_approval.test.js
code --new-window --extensionDevelopmentPath="$(pwd)/integrations/vscode"
```

The `code` shell command must be available; on macOS, use VS Code's Shell Command: Install 'code' command in PATH. Alternatively open `integrations/vscode` in VS Code and use the extension development launch configuration (F5). Node 22 is recommended for the offline test command. No npm dependencies are required for development-host execution.

In the Extension Development Host, open a trusted disposable folder, then open the BezzBrainOS activity bar item. Select **Setup**, choose the trusted BezzBrainOS checkout (not the demo folder), and confirm local execution. The extension remembers the chosen absolute path locally; it does not read it from workspace settings. It prefers that checkout's `.venv` interpreter, otherwise the platform Python command. If the `code` command is unavailable, the F5 method is equivalent.

An optional local VSIX can be built with the official VS Code packaging tool:

```sh
cd integrations/vscode
npx --yes @vscode/vsce package --no-dependencies
```

This downloads a third-party build tool if absent; review its version and provenance before running. Install the resulting VSIX using Extensions: Install from VSIX. The extension is not published to the Marketplace. Its local publisher identifier does not claim a registered Marketplace publisher. Development-host startup is sufficient to test it without a packaging download.

## Chat and shared state

Select a conversation or create a new one. New conversations have cloud off. Ordinary questions use the same Python fast path, cloud consent, budget, context optimizer and per-prompt model router as the CLI. `3*57?` should produce 171 without a provider call. Enable cloud only for non-confidential requests with an intended provider subscription; choose the maximum model tier, not a fixed model. A private conversation stays private. The Budget button reports local proxy counters, not official subscription usage. Use Refresh after another interface has modified the store. Reset public context requires explicit confirmation, retains older history locally and excludes it from later automatic prompts.

Both interfaces use the checkout's existing `data/` by default, including sessions, policies and usage records. The sidebar loads up to the last 12 completed turns. No additional transcript is written by the extension. The process-level advisory lock is shared with the CLI, so close the running CLI before using the extension. Multiple VS Code windows cannot concurrently use the same runtime; conflicting operations fail safely. Each bridge request starts a short-lived Python process, which releases the lock on exit. Only the default checkout store is supported by this UI; custom CLI `--data` directories are not selected here.

The core sends provisional text over stdio when compatible provider events are available, followed by a verified final response. The final result replaces the preview. Stop sends a cooperative cancellation signal to the Python process. The host stops its own local model subprocess if possible; remote/provider cancellation is not confirmed, and attempts may still count. A result already saved is not undone. Do not automatically retry an interrupted or ambiguous operation. The sidebar renders text literally, not executable HTML or Markdown; native syntax highlighting is available in editor documents, not in this chat preview.

## Selected code and native diff

Select one contiguous region (maximum 6,000 characters) in a local file in a trusted workspace. Right-click and choose one of:

- **BezzBrainOS: Ask about selected code** — enter a question about that excerpt.
- **BezzBrainOS: Preview replacement for selected code** — describe a change. If the response contains exactly one fenced replacement block, VS Code opens a native read-only diff with the original selected excerpt and the proposed excerpt.

Both actions display the exact outbound text for explicit one-time consent. They require a cloud-authorized non-private conversation and use Luna only, through the existing one-shot sharing path. The current question and selected text are sent; no previous history, other files, paths, workspace inventory, diagnostics, Git diff or memory is added automatically. Do not share secrets or restricted source. The existing heuristic screens some credential markers but is not a DLP guarantee. The selected text and response are saved in the local conversation, marked ineligible for automatic cloud reuse. For subsequent ordinary cloud questions use a new conversation or explicitly reset the public context window. Each additional code question requires a new selection and consent.

The diff compares excerpts, not entire files. In v0.17.2 the **Pending change** panel shows the file basename, selected line range and added/removed excerpt lines (or line totals for large excerpts). Click **Review diff** to reopen the proposal, inspect the entire diff, then click **Apply** while the diff tab is active. Click **Discard** to invalidate it without editing. The Command Palette commands remain available. The chat transcript scrolls independently; in short windows the entire view can scroll. Confirm the original file and line range in the modal. The extension requires the same open document and version captured before inference, plus exact selected text, and checks again after approval and before editing. A stale, closed, expired or already used proposal is rejected. Only one proposal is retained, in memory, for ten minutes. Document changes/closure, expiry, new proposals, session changes, cloud revocation or trusted-installation changes clear the panel; **BezzBrainOS: Discard pending replacement** invalidates it. The original document is not edited when a preview is generated or when approval is declined.

Application replaces only the selected range through the native editor with an undo boundary. Review the result, save if needed, or use Undo. BezzBrainOS does not invoke Save; VS Code Auto Save and other installed extensions may act on the changed document. No model output is executed, no project tests are run, no extra inference is made, and no other files are read or modified by this feature. This checks staleness, not syntax, semantics or hostile external filesystem races. Use disposable non-confidential code. Close diff editors when finished; virtual documents remain in memory until a subsequent proposal or unload. The local conversation persists. Diagnostics, Git and authorized workspace retrieval remain future work.

## Acceptance checks

1. Run the Python and Node tests; open the development host and configure the trusted checkout.
2. Select a saved session, submit `3*57?`, confirm 171 and zero cloud calls. Reopen the CLI after the IDE operation finishes and confirm the same history.
3. Enable cloud with the chosen tier and submit an ordinary public explanation; confirm live text when supported and a final verified answer. Try Stop on a long request only if desired; inspect the saved history before retrying.
4. Open a disposable Python file with a tiny pure function. Select a few lines, ask about them and review the exact consent. Declining must make no provider call.
5. Request a docstring or simple replacement for the same selected excerpt. Review the native diff and verify the source file has not changed. The model may return an invalid format; in that case no diff is opened and there is no retry.
6. Verify the Pending change panel appears and remains accessible with a long transcript. Switch to another editor, use Review diff, click Apply and decline confirmation; verify no edit and that the proposal remains. Click Apply again, confirm and inspect the original editor. Verify the panel clears and Undo restores the original. Generate a second proposal and Discard; no change should occur. Generate another, change the original document, and verify the panel clears and Apply is unavailable.
7. Reset public context or select a fresh conversation, then verify ordinary chat still works. Confirm the global budget includes both CLI and IDE requests.

Automated tests use temporary SQLite databases, synthetic subprocesses and fake provider responses. The extension UI, actual OpenCode streaming through VS Code and the native diff command require real desktop acceptance. The project is early-stage software, not a security sandbox.
