# Structured personal memory

Memory is a separate local collection of user declarations, not the conversation transcript, the knowledge library or the usage ledger. The terminal provides local management and explicit reviewed retrieval. The VS Code Memory page shares the same SQLite database and supports local management and reviewed retrieval.

## Organization

Each fact has a stable ID, category (`identity`, `goals`, `projects`, `preferences`, `ideas`), domain (`general`, `life`, `study`, `work`, `business`), content, visibility, created/updated timestamps and provenance (manual confirmation and number of originating turns). Domains organize facts and provide ranking cues for explicit retrieval; they do not grant sharing permission. An existing fact without domain metadata is shown as `general`. No content migration or reclassification is performed. Equivalent text is deduplicated across domains; edit the existing fact to move it. The existing limit is 1,000 facts, each up to 400 characters.

## Commands

| Command | Effect |
|---|---|
| `/memory` | List all local facts |
| `/memory study` | Filter by domain |
| `/memory study/goals` | Filter by domain and category |
| `/memory all/goals` | Filter category across domains |
| `/memory-search module` | Case-insensitive substring search |
| `/memory-find --domain study accounting` | Ranked local retrieval (domain optional) |
| `/memory-ask --domain study Plan the sample accounting module.` | Reviewed one-time Luna request (domain optional) |
| `/memory-show ID` | Show details, provenance counts and review date |
| `/memory-audit [DOMAIN or all] [DAYS]` | Read-only local quality report |
| `/memory-reaffirm ID` | Confirm statement is still current |
| `/remember study/goals Finish the sample module.` | Add restricted fact |
| `/remember preferences Prefer concise examples.` | Existing syntax; default domain `general` |
| `/memory-edit ID study/goals Finish the revised module.` | Review and confirm edit; restricted visibility |
| `/forget ID` | Review and confirm removal from active memory |

Replace `ID` with the full identifier shown by `/memory`. Except for confirmed `/memory-ask`, these commands do not invoke a model or append a chat turn. Edit without an explicit domain retains the current domain. All user-facing writes in this interface create or retain restricted visibility. A denied confirmation makes no mutation. Existing visibility flags are preserved until explicitly edited; none are used to automatically authorize cloud sharing.

## Privacy and deletion

Memory is stored locally in SQLite, not encrypted by the application. Do not store credentials or other sensitive material unnecessarily. Commands and their output may be visible in terminal scrollback or the in-memory input history. The data directory remains outside Git. Back up `data/` independently before updating.

Removing a fact deletes its active row, metadata and source links. Linked conversations are permanently locked to local use; their text remains, as do backups and any provider records. Editing restricts linked conversations as well. This is not a secure physical erasure operation. Removing a memory does not remove independent documents or chat history; later explicit storage of the same text can create a new fact. Existing conversation-scoped deletion rules remain intact. Manual confirmation can preserve a fact after its originating chat is removed.

The ordinary prompt builder does not read the management catalog. Stored facts are not automatically sent to GPT, and existing deterministic local retrieval remains available. Reviewed standalone declaration discovery and dedicated memory management are available in the terminal and VS Code.

## Explicit intelligent retrieval (v0.19.1)

`/memory-find QUERY` ranks at most five candidates locally using normalized words, domain hints and category hints in English and Italian. An optional `--domain DOMAIN` before the query is a hard scope filter. A search with no matching evidence produces no fallback. This is bounded lexical ranking, not embeddings or a learned relevance model. Local search may display restricted facts; it does not authorize them for sharing.

`/memory-ask QUERY` prepares an immutable review of the current task and matching facts. Private-origin facts and obvious sensitive markers are excluded. The evidence array is capped at 1,800 serialized characters; the current question is capped at 1,600 characters. Candidates omitted by these filters are not automatically replaced with lower-ranked facts. The preview uses JSON escapes for exact, safe terminal display. Review every statement and the question, then explicitly type `YES` or cancel. Narrow the query or domain to change the selection. The core rechecks the snapshot, session, privacy and budgets; only one Luna attempt is permitted, without previous chat context, documents or escalation. A changed snapshot requires a new review. Ordinary cloud turns remain independent of stored facts.

A successful reviewed cloud turn has non-reusable cloud provenance and `reviewed_once` memory-usage links; the one-time authorization does not change fact visibility. Manual restricted facts do not lock the recipient merely because of reviewed use. Subsequent edit, removal or a newly local-only origin can lock linked conversations. This does not undo earlier transfer or erase copies in chat/backup/provider records. Cancelled or failed calls do not create a successful reviewed turn; a failed provider attempt may still have transferred the request and counted against budget. No inference is made for retrieval or review preparation. These filters cannot guarantee that content is shareable: the user must review all data and disclose only what they may share.

## Reviewed automatic discovery (v0.19.2)

The ordinary terminal input path checks short English/Italian personal declarations before model dispatch. For example, `I prefer learning through practical examples.` suggests `study/preferences`; `Il mio obiettivo è completare il corso.` suggests `study/goals`. The local classifier proposes the exact declaration, with at most three candidates per input. Domain hints are lexical; no hint or conflicting hints fall back to `general`. Equivalent normalized text (case, whitespace and trailing punctuation) is skipped, including across domains. No existing fact is overwritten.

Each candidate requires `Save` (or `YES`), `Edit`, or `Ignore`; action names are case-insensitive. Edit requires a complete `DOMAIN/CATEGORY TEXT` replacement and a separate YES confirmation. A declined or invalid edit does not write anything. Every approved fact is restricted and has explicit manual provenance; the review itself is not a saved conversation turn. Ordinary prompts do not automatically retrieve the fact. No model invocation, transcript mining, implicit writes or new schema is involved. `/remember` remains available for deliberate local storage of other statements.

The scanner excludes private sessions, multi-line or mixed-task input, quotations, questions, obvious sensitive markers and unsupported or hypothetical declarations conservatively. Recognized declarations that do not qualify for suggestions are handled locally without inference; restate any independent public task separately. These filters cannot reliably detect all sensitive content, jokes, negations, quotations or embedded instructions; review the proposed text. The IDE exposes the interactive review through native dialogs; the shared core rejects recognized personal declarations from ordinary automatic cloud dispatch.

The common terminal confirmation accepts YES case-insensitively, and `/cloud` reports cancellation. `/memory-ask` checks consent, permanent privacy and budget before preparing its preview; it still checks the current snapshot and policy again before dispatch. The reviewed prompt now explicitly asks the model to answer in the language of the task field unless otherwise requested. This is a prompt instruction, not a guarantee of model compliance or a local language classifier.

## Retrieval vocabulary (v0.19.3)

Study domain cues include `study`, `studies`, `studying`, `learn`, `studio`, `studi`, `studiare` and `studiando`. Domain filters still narrow candidates; no unrelated-memory fallback is introduced. This is a finite lexical vocabulary, not stemming, translation or semantic retrieval.

## Long-term memory quality (v0.19.5)

Use `/memory-audit`, `/memory-audit study 30` or `/memory-audit all 180`. The default threshold is 90 days; 1–3650 integer days are accepted. The IDE **Audit memory** button uses the selected domain and 90-day threshold. The report scans up to the existing 1,000-fact cap and compares pairs only within the same domain and category. It reports at most 50 findings per type and their total counts (pairs, not unique facts). Case/accent normalization, token overlap and narrow polarity/numeric templates are local heuristics. The duplicate rule requires at least three distinct non-stopword tokens for an identical token sequence, or at least four shared tokens with Jaccard overlap of 80% or higher. Opposite explicit polarity with otherwise matching tokens or a differing single numeric value in the same template can be flagged as a possible conflict. No semantic model, translation, inference, truth checking or automatic resolution is involved. Legitimate changes, qualifiers and contextual differences can produce false positives; indirect contradictions, synonyms and cross-domain conflicts can be missed.

Review-due means the interval has elapsed since the later of last content update and explicit reaffirmation, or that a timestamp is unavailable/invalid. Age is not evidence that a statement is wrong. Review the actual text and use `/memory-edit` or `/forget` only if you intend to change or remove it. `/memory-reaffirm ID` or the IDE **Still current** action asks for confirmation of the displayed snapshot and records a separate `reviewed_at` timestamp. It does not change content, visibility, provenance, retrieval ranking, original update timestamp or authorization. Existing records gain no assumed review date; edits clear any previous reaffirmation, and removing a fact removes its review date. The additive SQLite table is created automatically. No model or chat turn is used for these operations; the report itself remains local, and the original reviewed sharing gates are unchanged. No automatic merging, aging-out, archival or suppression of possible duplicates/conflicts is performed.
