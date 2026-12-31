# Structured personal memory

Memory is a separate local collection of user declarations, not the conversation transcript, the knowledge library or the usage ledger. This release adds a local management interface in the terminal. The VS Code core shares the same SQLite database, but a dedicated IDE memory panel is deferred.

## Organization

Each fact has a stable ID, category (`identity`, `goals`, `projects`, `preferences`, `ideas`), domain (`general`, `life`, `study`, `work`, `business`), content, visibility, created/updated timestamps and provenance (manual confirmation and number of originating turns). Domains are organizational labels; they do not grant sharing permission or alter automatic retrieval. An existing fact without domain metadata is shown as `general`. No content migration or reclassification is performed. Equivalent text is deduplicated across domains; edit the existing fact to move it. The existing limit is 1,000 facts, each up to 400 characters.

## Commands

| Command | Effect |
|---|---|
| `/memory` | List all local facts |
| `/memory study` | Filter by domain |
| `/memory study/goals` | Filter by domain and category |
| `/memory all/goals` | Filter category across domains |
| `/memory-search module` | Case-insensitive substring search |
| `/memory-show ID` | Show details and provenance counts |
| `/remember study/goals Finish the sample module.` | Add restricted fact |
| `/remember preferences Prefer concise examples.` | Existing syntax; default domain `general` |
| `/memory-edit ID study/goals Finish the revised module.` | Review and confirm edit; restricted visibility |
| `/forget ID` | Review and confirm removal from active memory |

Replace `ID` with the full identifier shown by `/memory`. No commands above invoke a model or append a chat turn. Edit without an explicit domain retains the current domain. All user-facing writes in this interface create or retain restricted visibility. A denied confirmation makes no mutation. Existing visibility flags are preserved until explicitly edited; none are used to automatically authorize cloud sharing.

## Privacy and deletion

Memory is stored locally in SQLite, not encrypted by the application. Do not store credentials or other sensitive material unnecessarily. Commands and their output may be visible in terminal scrollback or the in-memory input history. The data directory remains outside Git. Back up `data/` independently before updating.

Removing a fact deletes its active row, metadata and source links. Linked conversations are permanently locked to local use; their text remains, as do backups and any provider records. Editing restricts linked conversations as well. This is not a secure physical erasure operation. Removing a memory does not remove independent documents or chat history; later explicit storage of the same text can create a new fact. Existing conversation-scoped deletion rules remain intact. Manual confirmation can preserve a fact after its originating chat is removed.

The automatic prompt builder does not read the management catalog. Stored facts are not automatically sent to GPT, and existing deterministic local retrieval remains available. Domain-aware ranking, reviewed discovery from conversations, document ingestion and a dedicated memory UI are future increments. There is no extra inference or quota consumption for the management commands.
