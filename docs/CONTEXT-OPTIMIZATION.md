# Shared Context & Token Optimization — v0.15

## Problem and scope

A real v0.14 session changed from a distributed reservation architecture to an unrelated SaaS launch strategy. An unspecified summary request then summarized the older architecture rather than the newest proposal. The v0.14 prompt used a flat, bounded transcript; the exact cause of the model's mistake cannot be proven from the output alone. This release reduces competing referents and explicitly labels the immediately preceding exchange. It does not repair previously saved answers.

## Host-side selection

1. Existing session consent, private lock and current prompt checks remain authoritative. Since v0.17.4, `public_context_window()` excludes the prefix through the last non-reusable turn before any subset is selected. Restricted turns never enter lexical retrieval; only the contiguous authorized suffix is eligible. A conservative standalone-topic guard applies when the suffix is empty.
2. `bezzbrainos/runtime/context_optimizer.py` always anchors the latest completed exchange in `most_recent_turn`. The current `request` follows it. A generic summary, translation or example without topic terms normally sends only this anchor. For a follow-up to a follow-up, one preceding exchange can also be selected.
3. For topic-bearing requests, lexical matching searches the most recent 64 eligible exchanges, weighting matches in past questions more than matches in answers and downweighting repeated terms. English/Italian stop words remove generic request vocabulary. Older matches are serialized in chronological order with relative turn numbers. Broad requests (for example, summarizing the whole chat) keep a bounded recent window instead of attempting full-history summarization.
4. The prompt may contain at most eight exchanges and at most 12,000 serialized Python characters, including the routing/worker contract. If the newest answer cannot fit, a marked head/tail excerpt is sent instead, retaining the original question. If a useful minimum excerpt cannot fit, the request is blocked rather than silently dropping the recent subject. Older turns are included whole or omitted. The Windows argument-length guard in the adapter still applies.
5. The host prepares one context JSON payload before Luna's call. If Luna requests an allowed escalation, the worker gets the identical payload with its own contract. No separate context-selection call, model-generated summary, retry or additional inference is performed. The next prompt selects context afresh.

## Visibility

Completion diagnostics report selection mode, included, omitted and excerpted turns, and actual local prompt character count per call. `latest_focus` labels a generic follow-up; `recent_and_relevant` labels lexical selection; `broad_recent` labels the bounded recent-window strategy; `new` has no eligible prior exchange. Counts exclude history outside the authorized public boundary and any isolated prefix. The separate `isolated_turns` diagnostic counts the latter. The complete transcript remains in SQLite. An excerpt warning indicates incomplete source material, not a complete summary.

## Limitations

This is a deterministic first implementation, not semantic memory or a tokenizer-based quota estimator. Keyword overlap can miss synonyms, vague references, older exchanges beyond the search window or relevant passages that do not fit. Generic chained follow-ups may require more grounding than one preceding exchange. A very large newest answer can use the entire context budget. A broad request may omit older material and may transmit slightly more characters than v0.14 because of explicit instructions and metadata. No actual reduction in Plus quota is guaranteed; provider overhead, tokenization, output length and reasoning can differ. The model may still misunderstand even a correct context. Future retrieval/compaction should be evaluated on quality as well as efficiency. Private memory and knowledge documents are not automatically retrieved for cloud prompts. No permissions or database schema are changed.

## Validation

The tests exercise the exact serialized payload, the previously observed topic-confusion scenario using a fictional transcript, Italian/English summaries, explicit old-topic recall, bounded search, oversized history, privacy boundaries, and shared context across simulated escalation and de-escalation. The tests do not establish live model answer quality. See [benchmark evidence](benchmarks/RESULTS.md) for a local character-count comparison. Run `python -B -m benchmarks.context` to reproduce the current version's sample without model calls.
