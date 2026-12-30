# Terminal Edition (v0.16)

The terminal is the general-purpose UI for BezzBrainOS. It does not own the intelligence core or a provider session. Rich and prompt-toolkit are optional presentation libraries; the original plain CLI stays available. This release intentionally does not implement a full-screen IDE, multiline prompt editor, or new agent tools.

## Installation

For the current Windows, macOS and Linux setup, see [INSTALLATION.md](INSTALLATION.md). The following Windows example describes the original v0.16 environment.

From the existing repository root (after applying the patch and backing up `data/`):

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-terminal.txt
.\.venv\Scripts\python.exe -B -m unittest -q
.\bezz.cmd
```

The optional top-level package versions match the Linux test environment (Rich 15.0.0, prompt-toolkit 3.0.52); their transitive dependencies are resolved by pip, not fully locked. This is a one-time explicit package installation, not an LLM call. No automatic downloads or installation happen at startup. The launcher uses `.venv\Scripts\python.exe` when present, otherwise `python.exe` from PATH. Existing double-click and desktop launchers continue to call it. If `.venv` already exists, use its interpreter to install requirements instead of recreating it. No PowerShell activation is required. On macOS and Linux, v0.16.1 adds `sh setup.sh` and `./bezz`.

## Interaction

- Markdown headings, lists, tables and fenced code are rendered from the full verified response. Syntax highlighting is local; no code execution. Markdown hyperlinks do not emit clickable terminal hyperlink escapes. Plain mode is available for literal Markdown or unusual terminals.
- While processing, a spinner indicates work. A marked text event updates a transient live preview. The latest preview is bounded to 3600 characters and 12 logical lines, with an explicit omission marker; a small terminal may show fewer lines. The preview is plain text, not partial Markdown. Once the core verifies and saves a response, the pane disappears and the full final Markdown is printed once into scrollback. Very short replies can complete before a visible preview refresh. If live events are unavailable, the spinner remains until final output; no additional call is made.
- `Tab` at the empty prompt or after a slash prefix lists matching commands. It never completes personal data or arguments. Use Up/Down to navigate input history for the current opened conversation. Slash commands are excluded from editor history, including `/share` and `/remember`. Switching/resuming a session or running `/private` or `/public` clears the editor history. It is not loaded from disk and is lost on exit; the core's existing conversation database is unchanged. The editor is single-line; existing core input restrictions still apply.
- `Ctrl+C` during input discards the input without a request; during a running request the existing local interruption logic remains in force. A cancelled/unverified preview is not a completed saved response. Provider cancellation remains unconfirmed. `Ctrl+D`/EOF or `/exit` exits.
- `--plain` disables both optional libraries and restores the original append-only stream. `--no-stream` disables event observation but can retain the Rich spinner and final formatting. `--stream-debug` continues to provide content-free counters; in Rich mode they are printed after the pane closes. `--status` does not invoke a model.

## Validation and limitations

The Rich live pane is deliberately transient rather than a full-screen application. The preview tail is not a replacement for the complete transcript. No interactive UI state is sent to OpenCode. Rich and prompt-toolkit have been tested with synthetic data on Linux; the maintainer subsequently reported successful Windows acceptance and publication of v0.16.0. macOS/Linux real provider validation is still pending. If your terminal is incompatible, start `bezz.cmd --plain`. The optional libraries can be absent, and non-interactive/dumb terminals do not enable the enhanced UI. No automatic retry is introduced. Actual subscription quota is not measured by this release.
