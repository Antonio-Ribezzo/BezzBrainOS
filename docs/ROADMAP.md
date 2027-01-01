# Roadmap

The project targets general-purpose personal intelligence, low-friction access, per-prompt dynamic routing and quota efficiency. Versions are targets, not promises of dates or completed capability.

Earlier entries record the acceptance status at each milestone. For current coverage see [1.0.0](releases/v1.0.0.md).

| Version | Scope | Status |
|---|---|---|
| v0.13.0 | Quota-First Core, migration, first terminal, basic per-prompt routing | Windows acceptance for core and ordinary responses; simulated escalation |
| v0.13.2 | Streaming race hardening and diagnostics | Windows tests and live streaming confirmed |
| v0.13.1 | Live preview, Git foundation, documentation | Superseded by v0.13.2; repository published |
| v0.14 | Intelligent Model Router: cost-aware escalation, model catalog, optional reasoning variants | 114 Windows tests passed; published; live escalation/variants pending; context misreference found |
| v0.15 | Shared Context & Token Optimization | 130 Windows tests passed; live context regression corrected; committed and pushed (user report) |
| v0.16 | Terminal Edition: richer formatting and interaction | 147 Linux tests; Windows tests/acceptance and commit/push reported by maintainer |
| v0.16.1 | Open-source publication preparation and cross-platform setup, native CLI discovery, multi-OS CI | Implemented; 160 Linux tests; macOS, updated Windows and CI acceptance pending; public repository and tag confirmed by maintainer; CI pending |
| v0.16.2 | Application artwork and modular package layout | Implemented; Windows and CI acceptance pending |
| v0.17.0 | VS Code desktop preview: shared core, chat, explicit selected-code sharing, read-only diff | Implemented; desktop/provider acceptance pending |
| v0.17.1 | Controlled selection replacement, review and native undo | Implemented; live desktop acceptance pending |
| v0.17.2 | Sidebar approval panel, separate transcript scrolling and lifecycle tests | Tests passed; committed and pushed (maintainer report) |
| v0.17.3 | Markdown chat, code copy, compact selected-code transcript, local VSIX build instructions | Implemented; desktop rendering and VSIX installation pending |
| v0.17.4 | Public context isolation and blocked-request recovery | Implemented; live acceptance pending |
| v0.17.5 | Streaming reliability, diagnostics and chat icon | Committed and pushed (maintainer report); live acceptance not recorded |
| v0.17.6 | Authorized workspace retrieval and diagnostics | Live two-file analysis reported by maintainer; broader acceptance pending |
| v0.17.7 | Workspace Context UX | Implemented; desktop acceptance pending |
| v0.17.8 | Git and controlled validation integration | Implemented; desktop acceptance pending |
| v0.17.9 | Authorized automatic context retrieval | Implemented; desktop acceptance pending |
| v0.18 | Adaptive Quota Manager | CLI live acceptance and commit/push reported; live escalation and cross-platform acceptance pending |
| v0.19.0 | Structured Personal Memory | Commit/push and local catalog acceptance reported; edit/removal acceptance pending |
| v0.19.1 | Intelligent Memory Retrieval | Live reviewed Luna answer and subsequent public isolation reported; committed and tagged |
| v0.19.2 | Automatic Memory Discovery | Terminal review implemented. Native IDE dialogs followed in v0.19.4. Live acceptance pending |
| v0.19.3 | Knowledge Library Evolution | Terminal import, index management and reviewed retrieval implemented; live acceptance pending |
| v0.19.4 | Memory Management UI | Implemented; desktop acceptance pending |
| v0.19.5 | Long-Term Memory Optimization | Local audit, freshness review and consolidation changes included. Desktop acceptance pending |
| v0.20 | University & Learning Skills | Local recall exercises and reviewed lessons, flashcards and quizzes |
| v0.21 | Entrepreneurship & Research Skills | Local break-even analysis and document research, reviewed briefs, comparisons and business experiments |
| v0.22 | Personal Planning & Goal Management | Persistent goals, progress, due dates and agenda |
| v0.23 | Task Planning & Automation | Linked tasks, recurring schedules and transactional plan templates |
| v1.0.0 | Unified personal assistant | [Stable local release](releases/v1.0.0.md) with a matched Python core and desktop VSIX. See the release notes for validation limits. |

Use a disposable independent project for coding benchmarks, never protected university or employer/client projects. Measure quality, latency, tool success, actual attempts and observed quota change; compare comparable workloads and keep synthetic benchmarks separate from real data.
