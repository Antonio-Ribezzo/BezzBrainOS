# Knowledge Library

## Purpose and storage

The library stores extracted document text, metadata and local FTS5 passages in `data/knowledge.sqlite3`, independently of personal facts and conversation history. The originals are not moved, copied as binaries, edited or deleted. Only their basename is stored by the importer, not the absolute path. Extracted text and metadata are not encrypted by the application. Protect the local data directory and backups; never commit them.

Exit the CLI/IDE and back up the data store before upgrading. Existing documents, IDs and privacy metadata are preserved. The additive `updated` column is initialized automatically; legacy records without metadata remain restricted. The supported runtime lock prevents simultaneous CLI/IDE writers. Low-level storage methods are not independent authorization APIs.

## Import formats and locations

| Format | Extracted content | Location reference |
|---|---|---|
| TXT | UTF-8 or UTF-8 BOM text | Physical line range (blocks of up to 50 lines) |
| Markdown | Text with heading-aware sections; fenced code remains text | Physical line range and optional heading |
| DOCX | UTF-8 OOXML main-body paragraph text and table rows | Paragraph/heading or table/row, not rendered page |
| PDF | Extractable text only, using optional `pypdf` | Physical PDF page number, not printed page label |

For PDF support, install the optional dependency into the existing virtual environment, separately from the terminal UI:

```powershell
.\.venv\Scripts\python.exe -m pip install -U -r requirements-documents.txt
```

```sh
.venv/bin/python -m pip install -U -r requirements-documents.txt
```

Use trusted files only. No OCR, encrypted PDF support, macro execution, embedded file extraction, remote link fetching, original layout rendering or table/formula interpretation. DOCX headers, footnotes, images, drawings, complex formatting and unsupported XML structures are not extracted. PDF extraction can miss text or lose reading order and mathematical notation. Inspect local results against the original. Images-only documents need external OCR before importing. If some pages have no text, the catalog records a warning.

The local input limit is 25 MiB per file, 1,500 PDF pages, 8 MiB uncompressed main DOCX XML, 20,000 sections and at most 2,000,000 extracted characters including section separators. Input must be a regular file; direct symbolic links are rejected. The parser limits are not a complete resource sandbox, antivirus scanner or document security guarantee; a malicious/compressed PDF may consume substantial memory before text limits are checked. Do not import untrusted documents. For larger sources, split them explicitly and keep track of the page numbering in each part.

## Manage locally

From the `You >` terminal prompt, import an exact file path. Confirm only after checking the path:

```text
/document-import "C:\Demo\sample course.md"
/documents
```

Copy the complete ID printed after `Imported locally:`. Below, replace `<id>` with that full value; do not type the placeholder literally.

```text
/document-show <id>
/document-meta <id> restricted study/accounting
/documents study/accounting
/search --document <id> fixed costs
/search --category study/accounting fixed costs
```

Categories are free-form exact labels; use `domain/project` as a convention. They are not separate project or personal-memory databases. One category is stored per document; query category labels cannot contain spaces, but `/documents` can filter any exact category. Scope switches `--document` and `--category` are mutually exclusive. Search is lexical FTS5/BM25, not embeddings or a model summary. Up to three passages are retrieved; passages are at most 1,000 characters with up to 150-character overlap within each source section. Chunk locations refer to their containing page/section, not exact offsets within it. Queries are tokenized with a bounded vocabulary and common stop words; unrelated terms can still rank due to OR matching. No full-document synthesis is implied.

```text
/document-refresh <id> "C:\Demo\revised course.md"
/document-delete <id>
```

Refresh extracts the replacement before changing indexed text, keeps the ID/title/category/creation time and updates source basename, format, warnings and modification time. The index replacement and visibility reset to `restricted` are one transaction. Linked conversations are conservatively locked before a replacement or removal. If the second database write fails after locking, the lock remains; the original documents and old chat text are never rewritten. Deletion removes the active document and FTS index records, not backups, physical remnants in SQLite, provider records or original files. More restrictive visibility changes also lock linked conversations. These operations are confirmed and have no cloud inference cost.

## Reviewed question answering

New documents start `restricted`: searchable locally, excluded from cloud retrieval. `personal` and `public` make a document eligible for a review, not automatic sharing. Only reclassify sources you are allowed to disclose, e.g. a synthetic demo:

```text
/document-meta <id> personal study/accounting
/cloud sol
/knowledge-ask --document <id> Explain fixed costs.
```

Each confirmation accepts `YES` case-insensitively. Inspect the exact preview before authorizing. `/knowledge-ask` checks session consent and budget before preparing a review and again at dispatch; private sessions are blocked. A restricted document is never selected. Eligibility screening skips obvious sensitive markers, but cannot ensure secrecy or reliably classify all content. The preview includes the current task and at most three excerpts (bounded to 4,500 JSON characters), title, location, passage number and local evidence labels. It does not include file paths, full documents, previous chat, or personal-memory retrieval. A document update, metadata change or changed retrieval selection invalidates the snapshot. Confirming an unchanged snapshot authorizes one Luna attempt only, no escalation. Cancelling or no eligible matching passages makes no call. The final answer contains a local footer listing supplied references, not independent validation of the model's claims. Source links are saved in conversation history, and the turn cannot be automatically reused in a later cloud prompt. Ask an independent public question or reset the public context if needed.

Ordinary chat and the VS Code sidebar do not automatically retrieve documents. Document-specific management is available in the terminal and the dedicated Knowledge tab in VS Code (v0.19.4+).
