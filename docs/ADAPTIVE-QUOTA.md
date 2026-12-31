# Adaptive quota manager

This feature uses only execution metadata already stored in the local SQLite ledger. It cannot read or predict the official ChatGPT Plus allowance, external usage, billing, provider reset dates or entitlement. No provider quota endpoint, additional inference, automatic purchase or retry is used. Catalog weights are inherited from v0.14; they are illustrative relative weights, not a billing formula.

## Profiles

| Profile | Below first threshold | Middle pressure | High pressure |
|---|---|---|---|
| balanced (default) | Session-authorized tiers below 70% | Terra ceiling at 70–<90% | Luna only at 90% or more |
| saver | Sol ceiling below 50% | Terra ceiling at 50–<75% | Luna only at 75% or more |
| off | Session-authorized tiers | Same | Same |

Pressure is the largest fraction used among enabled local daily attempts, raw daily units, weighted daily units and rolling weighted windows. Profile cannot increase session consent, bypass privacy, or disable hard limits. Deterministic Python operations still work at exhausted limits. Reviewed one-time source sharing is still restricted to Luna. No reasoning variant is forced by this release.

In balanced/saver, each candidate worker must fit the remaining limits based on an estimated cost. One future Luna request is reserved in attempts and estimated units; before routing, both the current and future Luna costs are included. Estimates use the 75th percentile of up to 32 recent model-specific charged counters over seven days when at least three samples exist (minimum 2,000 raw units). With fewer samples, use at least 4,000. Unknown/partial counts charge at least 12,000 and unknown historical models use the highest catalog weight. These are conservative heuristics, not statistical guarantees. Prompt length, output and reasoning can exceed estimates. The initial Luna call retains the existing pre-call threshold behavior; after Luna the eligibility gate is evaluated again, and a disallowed route is rejected without a retry or silent downgrade. Even the final call can overshoot a local threshold. The router is encouraged to answer directly when escalation is limited and disclose limitations.

## Local controls

- `/quota` reports profile, pressure, sample counts, raw estimates and rolling weighted counters.
- `/quota balanced`, `/quota saver`, `/quota off` persist a global local profile. VS Code Budget offers the same profile selector.
- `/quota-windows 5H 7D` sets the local rolling weighted thresholds, integer 0..1,000,000,000; 0 disables each independently. Defaults are 0, not inferred Plus allowances. A run ages out by its local recorded start timestamp; windows do not track provider resets.
- `/budget CALLS TOKENS` and `/weighted-budget UNITS` retain their existing semantics. Off disables adaptive escalation filtering, not enabled rolling limits or other hard gates.

Settings use a new additive SQLite table, initialized automatically for an existing store. No conversation or memory changes. The terminal and IDE share the same settings. The existing single-runtime lock remains required. `/usage` includes the new aggregate counters. No prompt, source content or personal memory is read by this estimator or sent as quota telemetry.

## Evaluation

Use synthetic prompts and fake provider responses to compare choices under different local budgets. For live evaluation, use a small set of non-sensitive tasks, separately note the official dashboard before/after, and judge quality as well as local counts. Do not equate pressure or estimated units with actual subscription quota. The current policy may reject worthwhile escalations; switch to off if necessary while retaining explicit hard limits.
