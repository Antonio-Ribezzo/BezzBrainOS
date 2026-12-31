# Intelligent model routing — v0.14.0

The goal is quality per unit of subscription usage across everyday tasks, university studies, entrepreneurship and coding, not maximum use of any one model. One session owns the transcript; its model is selected anew for each prompt. The deterministic path runs first, even if the cloud budget is exhausted. Consent, restricted context, the session maximum tier and global Local Only remain hard gates.

## Model catalog

`bezzbrainos/runtime/model_registry.py` is the version-controlled catalog. Standard purchased-credit input/output rates published in OpenAI's pricing page, checked 2026-12-30, give these relative weights (Luna=1). These are not measurements of Plus allowance or actual purchases. Update the catalog through a reviewed code change when pricing or model availability changes. Models need to exist in the user's OpenCode catalog; the listing does not prove access or billing.

| Tier | Model | Weight | Intent |
|---|---|---:|---|
| luna | openai/gpt-6-luna | 1 | Ordinary text, bounded requests, semantic tools |
| terra | openai/gpt-6.1-terra | 10 | Intermediate tasks where suitable |
| sol | openai/gpt-6.2-sol | 20 | Difficult multi-constraint reasoning |
| astra | openai/gpt-6.3-astra | 80 | Exceptional depth only if allowed |

Source: https://learn.chatgpt.com/docs/pricing (Standard input/output credit rates; cached rates differ). No Fast model is selected. Provider availability and actual usage depend on account and workload.

## Contract and execution

Luna receives allowed tiers, weights and bounded reasoning choices. It can produce an ordinary marked answer, a numeric tool proposal, or a single `BEZZ_ROUTE_V2 {"tier":"sol","reason":"complex_reasoning","effort":"medium"}` frame. This frame is not shown in the answer stream. The host rejects duplicate/unknown fields, unknown models, unauthorized tiers, and effort outside the catalog policy. Reasons are bounded labels: `complex_reasoning`, `technical_analysis`, `multi_constraint`, `quality_risk`. Legacy V1 frames remain accepted. The worker receives the original authorized request and eligible transcript, not instructions invented by Luna. A second escalation is refused. No automatic retry or validation inference. The final model, route, reason label and requested variants appear in completion metadata. A reason label is the model's declared classification, not proof that escalation was necessary. No extra inference on ordinary requests.

## Weighted proxy

The local daily counter sums each cloud invocation's observed input, output, reasoning, cache read and cache write counters, multiplied by its model weight. Incomplete counters charge at least 12,000 raw units before weighting, and unrecognized historical models receive the highest catalog weight. This deliberately conservative accounting may double-count reasoning or cached tokens compared with a provider's billing convention. It does NOT calculate credit charges, API cost or actual Plus usage. It includes imported same-day records and failed/interrupted attempts. The optional `/weighted-budget N` threshold is stored locally, defaults to 0 (disabled), and is checked alongside the preexisting daily calls and token limits before each model call. The final call may overshoot the threshold. No purchase or quota extension is performed. `/usage` reports the proxy, incomplete/unmapped counts and limits. Consult the official account usage dashboard separately.

## Reasoning variants (experimental)

By default, the existing provider reasoning setting is unchanged. With `bezz.cmd --adaptive-effort`, the adapter requests `#low` on Luna and the validated effort proposed for the worker. Supported variant names depend on the actual installed OpenCode catalog; compatibility is not verified by this release. The exported session and assistant model metadata must both match the requested variant, otherwise the response is rejected; this verifies reported variant identity, not internal reasoning behavior. There is no automatic retry or fallback that would consume another call. Restart without the flag if unsupported. The flag is optional, not part of standard acceptance. See https://opencode.ai/docs/models#variants.

## Evaluation

Use the same session for arithmetic, routine study, a multi-constraint problem and a follow-up summary, then `/usage`. An escalation is not required merely because the subject is technical; assess answer quality before judging the route. Record observed route, reason, calls, latency and quota dashboard change. Only synthetic non-confidential prompts should be used for testing. The 114 automatic tests use simulated providers. No real comparison with Codex, measured quota savings, or real reasoning variant compatibility is claimed. Context compaction and general-purpose research/IDE integration remain future work.
