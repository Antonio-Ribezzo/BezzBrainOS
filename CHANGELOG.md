# Changelog

## 1.0.0 (local stable release)

- Integrate study and research skills, business calculations and the shared planner from the 1.0 candidates.
- Check the core version before starting Python. Reject non-local selections and missing default stores in Setup.
- Add [Italian installation and upgrade instructions](integrations/vscode/INSTALLAZIONE.md) for the local VSIX and [release notes](docs/releases/v1.0.0.md).

## 1.0.0-rc.2 (local candidate)

- Invalidate stale planner confirmations across independent stores and after inverse changes. Keep the revision and the plan in one transaction.
- Keep slash commands out of ordinary cloud chat. Match accented Italian terms and short abbreviations in local exercises.
- Improve planner prompts and preserve explicit library scopes in VS Code.

## 1.0.0-rc.1 (local candidate)

- Add local study exercises, source comparisons and unit economics. Offer seven reviewed Knowledge Library skills using the same single Luna request, isolation and budget policy.
- Add a local SQLite planner, goals and progress, agenda, recurring tasks and three templates. The terminal and VS Code preview mutations before atomic application.
- Clarify IDE discovery, tighten confirmations and record timestamps, support quoted categories and keep new terminal commands out of ordinary cloud chat.
- See [usage and acceptance](docs/SKILLS-AND-PLANNER.md). Back up the data store before upgrading. Existing databases gain an additive planner table.

## v0.19.5 — Long-Term Memory Optimization

- Add local bilingual lexical memory audit: possible duplicates, explicit polarity/numeric conflicts and review-due records, scoped by domain and configurable age threshold. Suggestions only; no automatic resolution.
- Add explicit reaffirmation and an additive review-date table. Edits invalidate the prior date, deletion cascades; reaffirmation does not modify content, privacy, provenance, ranking or cloud authorization.
- Expose audit and reaffirmation in the terminal and VS Code with existing confirmation and stale-record safeguards. Update help, completion, documentation and tests. No new dependencies or provider calls for quality checks.

## v0.19.4 — Memory Management UI

- Add local Memory and Knowledge pages, native record management and separately reviewed one-shot cloud requests in VS Code.

## v0.19.3 — Knowledge Library Evolution

- Import trusted local UTF-8 TXT/Markdown, DOCX main-body text and optional text PDFs; preserve physical page, paragraph, table-row and line-range references. Reuse bounded SQLite FTS5 chunk retrieval.
- Add local catalog filtering, metadata inspection, confirmed reclassification, refresh and deletion. Refresh atomically replaces index content under the same ID and resets visibility to restricted. Source-linked conversations are locked before restrictive changes, replacement or removal.
- Add `/knowledge-ask` with document/category scope, exact snapshot review, budget/consent checks, stale snapshot rejection and one Luna attempt. Record source references; exclude the resulting turn from automatic cloud reuse.
- Recognize common study/studies/studying and Italian study variants; retain no-match behavior for unrelated queries. Update help, completion, command reference and tests. Optional PDF parser only; no mandatory dependencies.

## v0.19.2 — Automatic Memory Discovery

- Propose restricted local memories from short, recognized English/Italian declaration-only terminal input. No silent storage, no model call; review Save/Edit/Ignore separately for each candidate.
- Infer a domain and category conservatively, skip equivalent existing declarations, and refuse automatic discovery in private sessions. Recognized mixed tasks remain local and require restatement.
- Accept case-insensitive terminal YES confirmations and report cancelled cloud authorization. Check session consent and local budgets before displaying a memory sharing preview.
- Clarify the task-language instruction for reviewed memory requests. Update command reference and tests. No new dependency or database schema.

## v0.19.1 — Intelligent Memory Retrieval

- Add local bilingual lexical ranking with optional domain scope, category cues and bounded evidence.
- Add `/memory-find` (local only) and `/memory-ask` (review and confirm the exact current request for one Luna attempt). No automatic memory injection into ordinary chat.
- Reject stale snapshots and private-origin facts; record reviewed memory usage without making the turn reusable in cloud history. Edits and removal retain linked-conversation privacy locking.
- Update help, completion and Command Reference. No new dependencies or schema migration.

## v0.19.0 — Structured Personal Memory

- Add local domain metadata with backward-compatible default `general`; preserve existing fact IDs and provenance.
- Add CLI catalog filtering, text search, details, confirmed edit and removal. Manual CLI entries remain restricted.
- No automatic memory extraction or cloud retrieval changes; no new dependencies.

## v0.18.0 — Adaptive Quota Manager

- Persistent balanced, saver and off profiles; rolling 5h/7d weighted local thresholds (disabled by default).
- Forecast-assisted escalation gating with one estimated future Luna call reserved, and recheck after router usage.
- Shared CLI and VS Code profile controls; no provider quota discovery, retry, billing or extra inference.

## v0.17.9 — Autonomous Context Retrieval

- Add explicitly authorized, bounded local source discovery and lexical content ranking without manual file selection. Reuse one-shot reviewed cloud evidence; ordinary chat does not scan the workspace.

## v0.17.8 — Git & Validation Integration

- Review explicitly selected staged Git diffs through the one-use evidence panel. Launch existing workspace-scoped test tasks only after explicit local confirmation; no test output is automatically transferred.

## v0.17.7 — Workspace Context UX

- Show an explicit review/send/cancel panel for immutable one-shot evidence; suggest filename matches without sharing them automatically.

## v0.17.6 — Workspace Intelligence

- Add an explicit Ask workspace action: bounded local filename inventory, user-selected source files, lexical excerpts with relative paths and line numbers.
- Optionally include existing editor diagnostics for selected files; review the exact request in a read-only editor before one-time cloud consent.
- Reuse the existing Luna-only one-shot share, budget, cancellation and non-reusable history policy. No automatic source transmission, writes or test execution.
- Add local retrieval and mocked IDE workflow tests to the cross-platform CI.

## v0.17.5 — Streaming Reliability & Chat Icon

- Accept whitespace-delimited ordinary answer markers without exposing route or tool frames. Use unbuffered Python stdio and retain the IDE webview context when hidden.
- Show bounded, metadata-only live preview diagnostics after a cloud response; retain the verified final-only fallback with no automatic retry.
- Reuse the theme-aware Activity Bar icon in the chat header. Preserve original application artwork.
- Keep isolated prompts compatible with the native provider prefix check.

## v0.17.4 — Public Context Isolation

- Exclude the entire prefix through the last non-reusable turn from automatic cloud context, keeping the later authorized segment. Permit clearly standalone public topics after a gap; reject ambiguous or explicitly older-context requests when isolation applies.
- Keep one-time code sharing, private sessions, current-prompt screening, budgets and manual public boundaries unchanged. No automatic reauthorization, migration or extra inference.
- Restore failed ordinary drafts, remove pending placeholders and expose a confirmed reset action for typed context errors in the IDE. No automatic resubmission.

## v0.17.3 — Markdown Chat & Improved UX

- Render completed assistant messages with a bounded, local DOM-only Markdown subset: headings, emphasis, lists, tables, quotes and fenced code.
- Add basic theme-aware lexical code coloring and a local Copy button. Keep live previews literal until verified.
- Collapse exact known selected-code request envelopes to the user task, with the full saved request available on demand. No prompt, history, core or approval policy changes.
- Add offline renderer, clipboard and webview regression tests; document local VSIX packaging.

## v0.17.2 — Sidebar Approval Panel

- Add Review diff, Apply and Discard controls with selected-region line counts and feedback directly in the IDE sidebar.
- Keep approval and input outside the scrollable transcript; compact views can scroll.
- Reuse native confirmation and version checks; invalidate proposals on document change, closure or expiry, and reject stale proposal identifiers.
- Add offline sidebar and controller lifecycle tests to CI. No new provider calls or dependencies.

## v0.17.1 — Controlled Selection Editing

- Add explicit review/apply and discard commands for the current selected-code diff.
- Require the same open local document, version and selected text, current diff, Workspace Trust, and confirmation. Single-use proposals expire after ten minutes.
- Use native editor replacement and undo; no explicit save, shell execution, extra inference or workspace scan. VS Code Auto Save settings still apply.
- Add offline review lifecycle tests to CI.

## v0.17.0 — VS Code Integration (desktop preview)

- Add a local JSONL stdio bridge using the shared core, runtime lock, policies and SQLite store.
- Add a native VS Code sidebar, session selection, cloud consent, budget, streaming and cooperative cancellation.
- Add explicit one-time sharing of selected code and read-only native replacement diffs. No file edits or shell tools.
- Add Node tests to the existing cross-platform CI matrix.

## v0.16.2 — Application Artwork & Repository Structure

- Preserve the three supplied BEZZ WebP originals; use the logo in README and the converted ICO in newly created Windows shortcuts.
- Move Python implementation into responsibility-based subpackages, tests into `tests/`, and the benchmark into `benchmarks/`.
- Preserve launcher commands, runtime data paths, and compatibility entry points.
- CI runs on branch pushes, pull requests and manual dispatch, not tag pushes.
- Document artwork usage terms and the project layout.

## v0.16.1 — Open Source & Cross-Platform Setup

MIT license, public-repository documentation, contributor/security guidance, generalized personal project references in the current tree, POSIX setup and launcher, native Windows/macOS/Linux OpenCode discovery, cross-platform CI, LF shell attributes and local OS ignore rules. Existing core and data unchanged. 160 Linux tests passed (153 passed and seven optional skips without site packages); macOS and updated Windows acceptance pending. Git history and remote visibility are not changed by the patch. See `docs/releases/v0.16.1.md`.

## v0.16.0 — Terminal Edition

Optional Rich Markdown, syntax-highlighted code and tables, transient progressive answer pane with spinner, and a prompt-toolkit single-line editor with in-memory per-session history and slash-command completion. Plain fallback, independent optional UI dependencies and automatic Windows virtual-environment launcher. Core, routing, context, privacy and verified-answer semantics unchanged. 147 Linux tests passed with UI dependencies; 140 passed and 7 optional tests skipped without site packages. See `docs/releases/v0.16.0.md`.

## v0.15.0 — 2026-12-30

Deterministic recent-turn anchoring, bounded lexical retrieval from eligible session history, explicit excerpt markers and identical context for router and worker. Context diagnostics show selected/omitted/excerpted turns and prompt characters. No summary inference, data migration, permission expansion or new dependency. 130 tests passed on Linux and Windows; user confirmed the live continuity regression was corrected and the release pushed to GitHub. See `docs/releases/v0.15.0.md`.

## v0.14.0 — 2026-12-30

Versioned model catalog, constrained cost-aware escalation with structured reason and effort, optional weighted daily threshold, per-call variant experiment, and route diagnostics. Existing consent, local fast path, data and streaming preserved. See `docs/releases/v0.14.0.md`.

## v0.13.2 — 2026-12-30

Streaming startup/race hardening and optional content-free `--stream-debug` counters. Verified 102 tests on Linux. Windows: 102 tests passed and live streaming confirmed; no additional inference, migration or provider configuration changes.

## v0.13.1 — 2026-12-30

Streaming preview, ordinary-answer framing, verified final reconciliation, isolated provider runtime workspace, usage engine labels, repository documentation and privacy-oriented Git ignore rules. 98 tests passed on Linux; Windows live validation pending.

## v0.13.0 — 2026-12-30

Renamed PersonalAIOS to BezzBrainOS. Independent quota-first core and terminal, SQLite migration, session-owned history, dynamic per-prompt routing, budget and consent. 88 tests passed on Linux and Windows; user verified first acceptance sequence. See `docs/releases/v0.13.0.md`.
