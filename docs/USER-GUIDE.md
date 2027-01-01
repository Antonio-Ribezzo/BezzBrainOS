# User guide

For the current command syntax, startup options and VS Code controls, see the [complete command reference](COMMAND-REFERENCE.md).

The [v0.13.0 guide](releases/v0.13.0.md) describes initial installation, migration, the launcher, all commands, session and privacy behavior, and original acceptance tests. It is an historical reference. Current startup instructions are in the [README](../README.md).

## Install or update

See the [cross-platform installation guide](INSTALLATION.md). Exit via `/exit` and back up `data/` independently before updating. Do not run `--migrate` or `--init` again. Preserve `.git/` and `data/`. The Windows launcher is `bezz.cmd`; on macOS and Linux use `./bezz` after `sh setup.sh`. Run `--status` for local checks and `--plain` for the original display. Optional UI dependencies remain isolated in `.venv`. See [Terminal Edition](TERMINAL-EDITION.md).

## Streaming

Try a non-confidential longer answer in your already authorized session, e.g. `Explain optimistic and pessimistic locking with examples and compare their trade-offs.` The terminal should show `live preview (unverified)` when it receives a marked text delta, followed by verified completion metadata. In Rich mode the preview pane is temporary and bounded; the final response is rendered as Markdown after verification. If the observer is unsupported, the model ignores the marker, or the beginning is missed, a full answer appears when verified, as before. No additional model inference is triggered. `bezz.cmd --no-stream` disables observation. Ctrl+C interrupts the local process/turn; provider cancellation remains unconfirmed. Do not type a new prompt until the terminal is ready.

Run `bezz.cmd --stream-debug` if preview is missing. On a normal authorized, longer prompt, `[Streaming]` prints numeric counters and booleans, not message content or session IDs. Interpret these after the completed response:

- `ready_event=false`, `event_frames=0`: no event received before starting, or the observer returned no frames; check `observer_state` and total frames.
- `text_frames>0`, `matched_frames=0`: no compatible text frame matched this run's session and message.
- `delta_updates>0`, `marked_preview_updates=0`, `final_marked_answer=false`: no marked answer available for preview (if `final_control_frame=true`, no text preview is expected).
- `delta_updates>0`, `marked_preview_updates>0`: the marked preview callback ran; check whether it actually arrived before completion. Counts do not by themselves prove low latency.

The observer waits up to three seconds for a first frame, and keeps up to 128 early text frames (64 Ki characters of text) transiently until session/message binding. Unmatched frames are discarded; nothing is written to disk by diagnostics. The final CLI response and session export verification are unchanged. No inference retry.

## Usage

`/usage` shows distinct engine groups with labels, e.g. `python-general` and `python-semantic`, or imported engines and `bezz-model`. This is not a double count within a group. Budget totals include migrated attempts on the same calendar day. They are not subscription usage percentages. Consult the official account usage page for actual limits.

## Cost-aware routing

See [MODEL-ROUTING.md](MODEL-ROUTING.md). `/models` lists the versioned model catalog, `/usage` includes a local weighted proxy, `/weighted-budget N` sets a daily proxy threshold (0 disables it). The original raw attempt/token budget and session maximum tier still apply. The experimental `--adaptive-effort` flag requests catalog variants; normal startup retains provider defaults until real compatibility is established. No new consent or migration is required because no new data classes are transmitted.

## Context diagnostics (v0.15)

Every completed cloud turn shows `Context: MODE | N included | M omitted | K excerpted | prompt chars: ...`. Counts refer to completed exchanges inside the eligible public context window, not all conversations or turns before a public boundary. A generic follow-up uses the most recent exchange by default; explicit topic words can retrieve older matching exchanges. An older topic might not be retrieved on paraphrase, or beyond the 64-turn search window. If important details are missing, specify the subject or restate the necessary detail; do not assume the model has the full transcript. Use `/history` to view the recent stored exchanges. An excerpt warning indicates that the most recent answer was not sent in full. Full stored history is not changed. The `prompt chars` figures describe the serialized local prompts (one value per actual model call), not tokens or subscription usage. See [CONTEXT-OPTIMIZATION.md](CONTEXT-OPTIMIZATION.md).

## Optional VS Code interface

See [VS Code integration](VSCODE-INTEGRATION.md) for the local development host, explicit cloud consent, shared data and selected-code previews. Close the CLI before using the IDE against the same checkout.

## Public context isolation (v0.17.4)

After a one-time share or local restricted turn, ask a clearly standalone public question (for example `What is ACID?`) without resetting the conversation. The core excludes the prefix through the last non-reusable exchange and later public follow-ups use only the authorized suffix. A privacy diagnostic counts excluded turns. Ambiguous follow-ups without public context and explicit older-context requests remain blocked. Use `/public` or the IDE reset action with explicit confirmation, then restate non-sensitive details if needed; neither operation authorizes old material. No automatic reauthorization or retry. This is a conservative heuristic, not a DLP or reference-resolution guarantee.

## Adaptive quota (v0.18)

Use `/quota`, `/quota balanced`, `/quota saver`, `/quota off` and `/quota-windows 5H 7D`. See [Adaptive quota](ADAPTIVE-QUOTA.md) for units, defaults and limitations. The VS Code Budget button also changes the shared profile after confirmation.

## Structured personal memory (v0.19.0)

Use `/memory`, `/remember study/goals TEXT`, `/memory study`, `/memory-search TEXT`, `/memory-show ID`, `/memory-edit ID study/goals TEXT` and `/forget ID`. These management operations are local. Use `/memory-find --domain study accounting` for ranked local retrieval or `/memory-ask --domain study Plan the sample accounting module.` for a reviewed one-time Luna request. The optional domain narrows retrieval. Confirm only after inspecting the exact preview. See [Personal memory](PERSONAL-MEMORY.md) for confirmation and deletion semantics.

## Reviewed automatic memory discovery (v0.19.2)

In the terminal, type a standalone statement such as `I prefer learning through practical examples.`. Inspect the proposed domain/category and exact text, then type `Save`, `Edit` or `Ignore`. Edit requires `DOMAIN/CATEGORY TEXT` and a separate confirmation; saved items are restricted manual memories and appear under `/memory`. Review does not create a chat turn or use GPT. Private sessions and recognized mixed or unsupported declarations are not mined; restate independent public tasks separately. The dedicated IDE review remains a future increment. All terminal YES confirmations are case-insensitive. `/memory-ask` requires current cloud consent and budget availability before showing a sharing preview. See [Command Reference](COMMAND-REFERENCE.md) for the complete syntax.

## Knowledge Library (v0.19.3)

Import a trusted local document with `/document-import PATH`, inspect its ID via `/documents`, and search using `/search --document ID QUERY`. TXT, Markdown and DOCX need no extra dependencies; text PDFs require optional `requirements-documents.txt`. New and refreshed documents are restricted. If a document is safe to share, explicitly reclassify it with `/document-meta ID personal CATEGORY`, then use `/knowledge-ask` and confirm the exact excerpt preview. See [Knowledge Library](KNOWLEDGE-LIBRARY.md) and [Command Reference](COMMAND-REFERENCE.md).

## Desktop memory and knowledge management

From the BezzBrainOS sidebar, select **Memory** or **Knowledge**. Both pages use the same local stores as the terminal. Add, edit and delete memories or import, classify, search, refresh and remove document records using native confirmation dialogs. No provider is needed for these operations. The **Ask using evidence** flow previews a fixed read-only snapshot before an explicit send. The current conversation must permit cloud access, and restricted documents cannot be shared. See the [Command Reference](COMMAND-REFERENCE.md) and [VS Code integration guide](VSCODE-INTEGRATION.md).

## Long-term memory review (v0.19.5)

Run `/memory-audit` or `/memory-audit study 30` to see possible redundancies, conflicts and entries due for review. Inspect actual records; similar statements and different numbers may both be valid. Use `/memory-reaffirm ID` to mark a still-current statement, or the existing edit/delete commands to make an explicitly approved change. In VS Code, Memory → **Audit memory** opens the local report, and **Still current** confirms freshness of one record. These operations need no cloud call and do not authorize sharing. See [Personal memory](PERSONAL-MEMORY.md).

## Skills and local planning

See [Skills and planner](SKILLS-AND-PLANNER.md) for the shared CLI and VS Code workflows, persistence, limits and validation. The terminal exposes `/planner`, `/drill`, `/sources`, `/economics` and `/skill`. The sidebar exposes Planner, Economics and Knowledge → Skills. Local results stay outside chat history. Only reviewed document skills use cloud inference.
