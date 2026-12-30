# Evidence from development and acceptance

## Semantic routing benchmark (PersonalAIOS precursor)

Same 24 synthetic prompts, including 20 eligible tools and 4 negative examples. Routing accuracy does not imply correct parameters. MiniLM is classification-only. Local Qwen variants used an Ollama JSON schema; Luna used a textual protocol through OpenCode. These are comparisons of tested systems, not guaranteed model capabilities or quota measurements.

| Backend | Routing accuracy | Complete accuracy | Median |
|---|---:|---:|---:|
| Python baseline | 25% | 25% | 0.048 ms |
| MiniLM | 58.33% | N/A | 4.38 ms |
| Qwen3 0.6B | 29.17% | 20.83% | 1.22 s |
| Qwen3 1.7B | 37.50% | 25% | 1.96 s |
| GPT-6 Luna | 95.83% | 95.83% | 2.29 s |

Luna: 23/24 correct, 0 invalid proposals, 0/4 false activations, P95 3.51 s. One eligible memory request deferred. The small negative set is not proof of general reliability. The user observed displayed usage at 100% remaining after the benchmark; this is not proof that Luna is quota-free.

## BezzBrainOS v0.13.0 — Windows acceptance, 2026-12-30

88 tests passed in 2.545 s; migration copied both legacy databases; CLI started without mandatory local model or HTTP server. Seven conversation prompts succeeded in one session: arithmetic (2), interpreted arithmetic (1), MVC explanation, distributed reservation architecture, summary, business validation. Five Luna calls: 2.95, 2.66, 8.95, 2.66 and 3.62 s; median 2.95 s. Counters for the new core: input 5,428, output 766, reasoning 30 (sum 6,224 observed counters). Imported prior attempts are separate. No live escalation to a higher model was observed; it is covered by simulated tests only. The architecture answer was reasonable for the bounded task, but no rigorous independent quality audit was conducted. CLI displayed completed answers all at once; this prompted v0.13.1.

## v0.13.1

98 automated tests passed on Linux, including actual synthetic subprocess streaming before completion, simulated verified export, fallback, hidden control frames, safe terminal output and isolated cloud configuration. No real GPT invocation or Windows streaming verification was performed when building the patch. Record the real Windows outcome here in a subsequent commit.

## BezzBrainOS v0.14.0 — Windows acceptance, 2026-12-30

114 tests passed in 3.701 s. Registry and weighted proxy displayed correctly; streaming continued. Local arithmetic succeeded without a cloud call. Four Luna turns: opportunity cost (3.47 s), B2B SaaS strategy (15.31 s), summary (2.75 s), dependency injection (5.22 s). The generic summary answered the older reservation architecture rather than the immediately preceding SaaS proposal. This is a context-quality failure despite successful execution and is the reason for prioritizing v0.15. No real escalation or adaptive effort validation was observed. The user reports commit and push of v0.14.

## BezzBrainOS v0.15.0 — offline context-size sample

The same fictional four-exchange transcript is used for both versions; it contains four unrelated topics, with repeated sentences to create longer answers. `benchmark_context.py` contains the exact sample and calls `make_prompt()` with the same authorized tiers. The comparison below was generated from the actual v0.14.0 source and the new v0.15.0 source, without GPT or user data. The metric is the length of the complete serialized prompt in Python characters, including model instructions and context; it is not tokenization, end-to-end latency or Plus quota.

| Request | v0.14 chars | v0.15 chars | Change | Turns v0.14 → v0.15 |
|---|---:|---:|---:|---:|
| Summarize your proposal in three sentences. | 9,513 | 5,479 | −42.4% | 4 → 1 |
| Give a practical example. | 9,495 | 5,461 | −42.5% | 4 → 1 |
| Summarize the distributed reservation system. | 9,515 | 7,609 | −20.0% | 4 → 2 |
| Summarize the entire conversation. | 9,504 | 10,096 | +6.2% | 4 → 4 |

Broad context is intentionally retained when requested, and the extra instruction/metadata overhead can increase prompt size. The sample is synthetic, not a representative workload or quality benchmark. A real quota comparison requires measured provider counters, equivalent tasks and comparable answer quality. 130 tests passed on Linux, including 16 new deterministic context tests; real Windows behavior is pending.
