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
