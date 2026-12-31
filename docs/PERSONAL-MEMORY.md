# Structured personal memory

Memory is a separate local collection of user declarations, not the conversation transcript, the knowledge library or the usage ledger. The terminal provides local management and explicit reviewed retrieval. The VS Code core shares the same SQLite database, but a dedicated IDE memory panel is deferred.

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
| `/memory-show ID` | Show details and provenance counts |
| `/remember study/goals Finish the sample module.` | Add restricted fact |
| `/remember preferences Prefer concise examples.` | Existing syntax; default domain `general` |
| `/memory-edit ID study/goals Finish the revised module.` | Review and confirm edit; restricted visibility |
| `/forget ID` | Review and confirm removal from active memory |

Replace `ID` with the full identifier shown by `/memory`. Except for confirmed `/memory-ask`, these commands do not invoke a model or append a chat turn. Edit without an explicit domain retains the current domain. All user-facing writes in this interface create or retain restricted visibility. A denied confirmation makes no mutation. Existing visibility flags are preserved until explicitly edited; none are used to automatically authorize cloud sharing.

## Privacy and deletion

Memory is stored locally in SQLite, not encrypted by the application. Do not store credentials or other sensitive material unnecessarily. Commands and their output may be visible in terminal scrollback or the in-memory input history. The data directory remains outside Git. Back up `data/` independently before updating.

Removing a fact deletes its active row, metadata and source links. Linked conversations are permanently locked to local use; their text remains, as do backups and any provider records. Editing restricts linked conversations as well. This is not a secure physical erasure operation. Removing a memory does not remove independent documents or chat history; later explicit storage of the same text can create a new fact. Existing conversation-scoped deletion rules remain intact. Manual confirmation can preserve a fact after its originating chat is removed.

The ordinary prompt builder does not read the management catalog. Stored facts are not automatically sent to GPT, and existing deterministic local retrieval remains available. Reviewed discovery from conversations, document ingestion and a dedicated memory UI are future increments.

## Explicit intelligent retrieval (v0.19.1)

`/memory-find QUERY` ranks at most five candidates locally using normalized words, domain hints and category hints in English and Italian. An optional `--domain DOMAIN` before the query is a hard scope filter. A search with no matching evidence produces no fallback. This is bounded lexical ranking, not embeddings or a learned relevance model. Local search may display restricted facts; it does not authorize them for sharing.

`/memory-ask QUERY` prepares an immutable review of the current task and matching facts. Private-origin facts and obvious sensitive markers are excluded. The evidence array is capped at 1,800 serialized characters; the current question is capped at 1,600 characters. Candidates omitted by these filters are not automatically replaced with lower-ranked facts. The preview uses JSON escapes for exact, safe terminal display. Review every statement and the question, then explicitly type `YES` or cancel. Narrow the query or domain to change the selection. The core rechecks the snapshot, session, privacy and budgets; only one Luna attempt is permitted, without previous chat context, documents or escalation. A changed snapshot requires a new review. Ordinary cloud turns remain independent of stored facts.

A successful reviewed cloud turn has non-reusable cloud provenance and `reviewed_once` memory-usage links; the one-time authorization does not change fact visibility. Manual restricted facts do not lock the recipient merely because of reviewed use. Subsequent edit, removal or a newly local-only origin can lock linked conversations. This does not undo earlier transfer or erase copies in chat/backup/provider records. Cancelled or failed calls do not create a successful reviewed turn; a failed provider attempt may still have transferred the request and counted against budget. No inference is made for retrieval or review preparation. These filters cannot guarantee that content is shareable: the user must review all data and disclose only what they may share.
