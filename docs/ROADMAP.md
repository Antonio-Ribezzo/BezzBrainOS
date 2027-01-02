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

## Next milestone proposal — BezzBrainOS Linux in a virtual machine

The first [offline desktop prototype and guest procedure](../integrations/linux/README.md) are available for VM testing.

Build a bootable Linux guest that opens directly into a minimal BezzBrainOS desktop. Reuse the 1.0 core for the planner, document library, consent and usage accounting. Choose the distribution, desktop components and model runtimes as each experiment requires them. The VM scenarios use synthetic examples. Each user chooses which tools to use, which preferences to save and which tasks to delegate.

The first walkthrough starts offline. From one keyboard-accessible entry point, open today's agenda, find a passage in a sample document and switch between light and dark themes. Check text legibility, focus visibility and preferences after restarting the guest. Record guest RAM at idle, disk usage, boot time and time to open the agenda with the VM configuration and host hardware.

Include a Memory view in this offline walkthrough. Reuse the [personal memory catalog](PERSONAL-MEMORY.md) as the user's editable record across providers. Let the user find, add, correct and remove a fact directly from the desktop. Test with two independent user profiles. Leave one empty and enter a preference chosen for the other. Edit it, restart and verify that the desktop and terminal retrieve the updated value only for its owner.

Exercise cloud-only, local-only and mixed configurations independently in the VM according to available hardware. Each user chooses their providers, supported sign-in methods or API keys, and any local models they want to run. The offline desktop tools also work before a model is configured. Keep provider credentials outside prompts. Route each task within the user's privacy and spending settings. Show the selected provider, the reason for switching and the observed usage where available. Exercise network loss, exhausted quota and local memory limits with sample data. Compare a cloud-only guest on reduced resources with the same guest running local inference.

Introduce system actions incrementally. An assistant with ordinary user privileges requests named operations from the OS. Start with opening a document and changing the theme. Preview changes to files and request scoped authorization for administrative actions. Verify that a cancelled action has no side effects and that the user can recover the session while the model is unavailable.

The [bootable live ISO](../integrations/linux/LIVE.md) opens the offline desktop directly in a VM. The live session is temporary. Persistent guest storage and installation are subsequent milestones. Physical installation, hardware minimums and provider-specific commitments follow measurements and later design decisions.

## After the VM milestone: continuity across devices

When adding model adapters, build each new task's context from current, relevant records in the user's store, subject to visibility, consent and token limits. Test switching among models enabled by the user. Confirm that a relevant task receives the latest saved preference, an unrelated task omits it and a user who has saved no preference can still complete the task. Verify that declining cloud sharing sends nothing.

Offer optional continuity on desktop and mobile. Each user chooses which devices to link and which data to synchronize. A single-device workspace remains usable offline. The scope includes personal memory, task progress and saved work needed to resume a project. Decide where the shared data lives and how devices authenticate, encrypt data, reconcile offline edits and propagate deletions when designing synchronization.

For the first continuity test, save a task and a result on one device, synchronize the selected project to a second authorized device, update the task there and verify progress on the first device. Confirm that data outside the selected scope stays on its original device. Exercise a conflicting offline edit before testing with personal data.
