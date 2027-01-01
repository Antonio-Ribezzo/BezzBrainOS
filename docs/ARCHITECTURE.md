# Architecture

## Scope

General-purpose personal assistant. Coding is a specialized skill, not the identity of the system. The terminal is the current frontend; VS Code and other interfaces should use the same core, session storage and quota policy.

## Current execution flow

1. `bezzbrainos/cli.py` owns CLI rendering and commands (`bezz.py` is a compatibility entry point); `bezzbrainos/runtime/core.py` owns sessions and dispatch.
2. `bezzbrainos/tools/execution_engine.py` and `bezzbrainos/tools/semantic_tools.py` implement deterministic and validated read-only operations.
3. `bezzbrainos/runtime/cloud_policy.py` and session-specific consent block unauthorized calls; `bezzbrainos/storage/usage_ledger.py` records attempts and observed counters.
4. `bezzbrainos/runtime/core.py` first isolates a contiguous authorized public suffix after the last non-reusable turn (or the explicit public boundary), then `bezzbrainos/runtime/context_optimizer.py` selects a bounded subset: the newest turn, plus relevant older turns or a bounded recent window for broad requests. Up to eight turns selected, 64 recent eligible turns searched lexically, and 12,000 serialized prompt characters per call. The same context selection is reused for escalation. Model choice is evaluated on each prompt, never pinned to a chat.
5. `bezzbrainos/providers/model_adapter.py` invokes the native OpenCode executable with a dedicated deny-all agent. `cloud-workspace` is a tracked template; the CLI copies exactly two configuration files into a temporary workspace outside Git working trees. Runtime checks compare pinned hashes. The user must verify supported authentication separately. Global OpenCode configuration is not controlled by this application.
6. Luna answers directly, requests a numeric tool, or emits a single allowed escalation to Terra, Sol or Astra. Worker receives the original request and the same selected eligible context; no third inference. Final export validates the session, exact prompt, agent, model and response.
7. `bezzbrainos/providers/streaming.py` and `bezzbrainos/providers/live_events.py` observe only text events matched to the active CLI session/message, and never issue model prompts. An ordinary-answer marker gates display. Terminal output is provisional; the verified final answer is the sole source of truth. If the event stream is unavailable or partial, final output remains available without retry. A failure/cancelled request does not save a completed turn.
8. SQLite owns sessions, memory, knowledge and usage. Imported data is an independent snapshot of PersonalAIOS, not a synchronization mechanism.

## Future boundaries

- Optimize context retrieval and reasoning settings without sending unrelated workspace or private memory content.
- Introduce typed skills and approval-scoped actions for study, research, planning, entrepreneurship and coding.
- Native VS Code diffs and language server tools should avoid unnecessary LLM calls. Do not send an entire repository by default.
- A coding agent can be a specialized tool; do not route every question through an agentic backend.
- Local model support is optional for offline or private tasks. Until implemented, unsupported confidential requests are stopped.
- No inference quota exemption, no credential scraping, no browser automation of ChatGPT, no automatic credit purchases.

## v0.14 model routing

The session is still provider-independent. The model registry and structured escalation contract are described in [MODEL-ROUTING.md](MODEL-ROUTING.md). A local additive `bezz_router_settings` table stores the optional weighted threshold; the execution ledger remains the source of usage counters. The controller checks both budgets before each invocation. No new provider session owns history, and no new native tool permissions are granted.

## v0.15 context optimization

See [CONTEXT-OPTIMIZATION.md](CONTEXT-OPTIMIZATION.md). The latest exchange is labeled separately and adjacent to the current request. The selection is deterministic and does not summarize via a model, alter stored turns, expand cloud permissions or guarantee complete semantic recall. Private memory/document retrieval is unchanged.

## v0.16 terminal presentation

`bezzbrainos/ui/terminal_ui.py` is an optional presentation/input adapter. Rich displays a transient bounded text preview and a final Markdown document only after `Core.ask` returns; prompt-toolkit uses an in-memory editor history scoped to the currently opened conversation. Neither presentation library participates in provider selection, prompts, token estimation, permissions, SQLite or transport. `--plain` retains the v0.15 append-only display. Optional packages are installed explicitly in `.venv`; startup does not fetch packages. See [Terminal Edition](TERMINAL-EDITION.md).

## v0.16.1 platform adapter

`bezzbrainos/providers/executor.py` discovers native PE/Mach-O/ELF OpenCode executables on Windows/macOS/Linux, with explicit path override. Binary format checks are not signature or provenance checks. Shell wrappers are not used; model arguments, deny-all config and export verification are unchanged. `bezz` and `setup.sh` are POSIX launch/setup helpers. No provider requests occur in CI, which runs synthetic tests on three OS families. The default local storage layout and consent policy are unchanged. See [Installation](INSTALLATION.md).

## v0.16.2 package layout

See [PROJECT-STRUCTURE.md](PROJECT-STRUCTURE.md). The runtime, provider adapter, storage, tools and terminal UI are grouped by responsibility. Imports use explicit package paths. No public runtime behavior or storage schema changes; the root `bezz.py` and `benchmark_context.py` are compatibility wrappers. The CLI resolves the same repository root as before.

## Desktop IDE bridge (v0.17.0)

The optional VS Code extension launches a short-lived Python process per request using a bounded JSONL stdio protocol. The shared core remains the only execution and authorization authority. The advisory runtime lock prevents concurrent access with the CLI. The extension does not launch a server, automatically read workspace source, or execute model-selected commands. Explicit workspace retrieval uses a bounded filename inventory and only reads the selected files, with local lexical excerpt selection and optional diagnostics. The exact evidence is reviewed before one-shot sharing. Explicitly selected excerpts can use the existing one-time sharing path; the final response is saved locally, ineligible for automatic cloud reuse. Preview diffs use read-only virtual documents. See [VS Code integration](VSCODE-INTEGRATION.md).

### Controlled selected-region editing (v0.17.1)

The extension retains one in-memory proposal for ten minutes. The original open document, URI, version, range and text must match before approval and immediately before native editor editing. Only the matching diff can initiate the separate apply command. Approval consumes the proposal for one attempt; the native editor provides undo. No explicit save is requested (Auto Save may still write), no additional provider call, command execution or workspace scan occurs. This is not a filesystem sandbox or a semantic validation of generated code.

### Sidebar approval panel (v0.17.2)

The webview receives only proposal metadata for the approval panel (opaque ID, basename, selected line range, expiry and bounded line-count summary). The extension host remains the sole owner of the proposal and validates the ID for each sidebar action. Review reopens the existing virtual diff; Apply requires that diff to be active and explicit native confirmation. Document changes/closure, expiry and session or trusted-core changes invalidate the proposal. The existing editor version, trust and one-use checks remain in force. No new inference or disk persistence is introduced.

### Local Markdown presentation (v0.17.3)

The isolated webview renders completed responses through a bounded local DOM-only Markdown subset. The renderer creates text nodes and a fixed set of formatting elements; it does not interpret model HTML, load external resources, activate links or run code. Live previews remain plain text. A known selected-code request envelope is displayed compactly, with the original text available on demand. Neither feature modifies persistence, model input, routing or authorization. The only new host operation is an explicit bounded local clipboard write for a Copy click; no provider call or project command is involved.

### Mixed-consent context (v0.17.4)

A restricted or untagged turn is a hard context gap. No turn at or before that gap enters an automatic prompt; both routing and worker prompts use the same suffix. If the suffix is empty, a conservative English/Italian standalone-topic grammar is required. Explicit older-context and selected-code references are rejected while a gap applies. The grammar is not semantic reference resolution; restate public details or explicitly reset the public context if blocked. Private locks, cloud consent, current-prompt screening and budgets are unchanged. The boundary is derived from existing provenance, not written to SQLite. See [release notes](releases/v0.17.4.md).

## Adaptive escalation gate

The runtime reads local ledger metadata before Luna and re-evaluates an escalation after its actual recorded counters. `runtime/adaptive_quota.py` narrows the session tier list, never expands it. Hard local limits and privacy apply independently. See [Adaptive quota](ADAPTIVE-QUOTA.md).

## Structured personal memory (v0.19.0)

`personal_fact_details` is an additive SQLite table keyed by `personal_facts.id`, with cascading deletion and a constrained domain. Missing metadata is interpreted as `general`; existing facts and source links are not rewritten. The catalog is a management projection only; core retrieval uses original fact rows. CLI CRUD uses existing provenance checks, restricted edits, explicit confirmation and linked-conversation privacy locking. No model or IDE bridge operation is introduced. See [Personal memory](PERSONAL-MEMORY.md).

## Reviewed memory retrieval (v0.19.1)

`storage/memory_retrieval.py` implements deterministic bilingual lexical ranking over the catalog, with bounded evidence and optional domain scope. `Core.prepare_memory` creates a session-bound immutable snapshot; `Core.ask_memory` revalidates it and uses the existing Luna-only, current-request sharing path. The source-origin checks and marker screening exclude known local-only origins and obvious sensitive content. Successful calls retain memory usage links (`reviewed_once`) without changing memory visibility or making the turn cloud-reusable. Normal chat does not access the catalog. Existing edit/removal locks still apply; reconciliation distinguishes reviewed use from unreviewed local restricted use. No new table, network lookup, automatic retry or inference for ranking is required. See [Personal memory](PERSONAL-MEMORY.md).

## Reviewed declaration discovery (v0.19.2)

`storage/memory_discovery.py` implements a pure bounded declaration classifier using English/Italian lexical patterns, domain hints, duplicate screening and conservative exclusions. The CLI intercepts recognized declarations before ordinary dispatch; users approve each proposed restricted manual fact or edit/ignore it. Private sessions are not mined. No chat turn is saved for the review, and no new provider call or schema is introduced. Mixed or unsupported recognized declarations remain local; ordinary automatic dispatch in the shared core also checks the broader declaration cue. Native IDE review dialogs followed in v0.19.4. `Core.prepare_memory` now rejects unauthorized/private sessions or blocked budgets before preparing a cloud review, with dispatch validation unchanged. See [Personal memory](PERSONAL-MEMORY.md).

## Reviewed Knowledge Library retrieval (v0.19.3)

`storage/document_import.py` extracts bounded text sections locally. `storage/knowledge.py` persists documents, FTS5 chunks and location metadata in the existing knowledge SQLite database; the additive `updated` column makes metadata/refresh changes invalidate review snapshots. `storage/knowledge_review.py` builds immutable, bounded snapshots containing only shareable excerpts and the current task. The core revalidates the snapshot, session authorization and budget before one-shot Luna dispatch, records `turn_sources` and excludes the turn from automatic cloud reuse. CLI refresh resets visibility to restricted, while deletion and privacy downgrades lock linked conversations before changes. This is not a DLP or parser sandbox; the CLI runtime lock is the supported single-process coordination boundary. No automatic document injection, indexing of folders, network retrieval or model tools.

### Desktop library management (v0.19.4)

The webview's local catalog pages use the existing typed JSONL bridge. `library_bridge.py` delegates record management and retrieval to the existing storage and Core services; `library_ui.js` controls native selection, read-only review and explicit confirmation. No catalog rows are added to ordinary cloud prompts. Mutation snapshots bind changes to the previously displayed records. Reviewed cloud requests bind the question, source scope, session and source fingerprint, are recomputed by Python before dispatch, and use the existing one-shot reviewed-memory/document pathways. The extension host holds one pending review in memory with a ten-minute expiry and consumes it before the send. The trusted local bridge is not a security boundary against arbitrary local code or a malicious desktop host.

## Local memory quality (v0.19.5)

`storage/memory_quality.py` analyzes the local catalog with bounded pairwise comparisons by domain/category and age rules. It returns read-only candidate findings and counts, never automatically changing the catalog or cloud context. The new `personal_fact_reviews` table has one row per explicitly reaffirmed fact, a foreign key with cascading deletion, and a UTC review timestamp. `PersonalMemory.reaffirm` uses an immediate write transaction and checks the displayed catalog snapshot; editing invalidates review metadata. The CLI and typed IDE bridge share the same report and persistence services. No provider, external network, new dependencies or automatic changes to retrieval are introduced.

## Skills and local planning

See [Skills and planner](SKILLS-AND-PLANNER.md) for the shared CLI and VS Code workflows, persistence, limits and validation. The terminal exposes `/planner`, `/drill`, `/sources`, `/economics` and `/skill`. The sidebar exposes Planner, Economics and Knowledge → Skills. Local results stay outside chat history. Only reviewed document skills use cloud inference.
