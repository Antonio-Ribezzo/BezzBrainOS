# BezzBrainOS

Personal Intelligence Operating System — one assistant, one memory, multiple models, every aspect of life.

**Current release:** v0.16.0 — Terminal Edition.

BezzBrainOS is a general-purpose assistant for everyday life, university studies, entrepreneurship and software development. Its goal is to maximize usefulness per unit of ChatGPT subscription usage, not to maximize cloud or local model calls. One conversation belongs to the application, not to a particular model. The routing decision is renewed for every prompt. Local deterministic tools are preferred when sufficient; GPT-6 Luna answers or selects one authorized higher tier. Local LLMs are optional, not a startup requirement.

## Start on Windows

Requirements: Python 3.12+, existing OpenCode installation with supported ChatGPT subscription sign-in. No additional Python package is required for the core. Unsloth, Ollama and a BezzBrainOS HTTP server remain unnecessary. Install the optional presentation dependencies in an isolated virtual environment to enable the full Terminal Edition.

```powershell
Set-Location "$HOME\Documents\BezzBrainOS"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-terminal.txt
.\.venv\Scripts\python.exe -B -m unittest -q
.\bezz.cmd --status
.\bezz.cmd
```

First installation only: run `bezz.cmd --migrate` to import PersonalAIOS databases, or `--init` for an empty store. **Do not migrate again when updating an existing BezzBrainOS installation.** Keep independent local backups. `/cloud sol` followed by `YES` authorizes eligible cloud prompts in the current session, not a fixed Sol model. `/local` revokes cloud consent. `/help` shows all commands. `bezz.cmd --no-stream` disables the provisional preview; `bezz.cmd --stream-debug` prints content-free event counters for diagnosis. `bezz.cmd --plain` restores the original append-only terminal (even with the optional libraries installed). `bezz.cmd` automatically uses `.venv` if present; no activation required. `Start-BezzBrainOS.cmd` starts the terminal with a double click; `Install-Launcher.ps1` provides optional desktop shortcut/PATH setup.

## Documentation

- [Architecture and design boundaries](docs/ARCHITECTURE.md)
- [Roadmap](docs/ROADMAP.md)
- [Setup and operator reference](docs/USER-GUIDE.md)
- [Git repository workflow and privacy](docs/REPOSITORY.md)
- [Benchmark evidence](docs/benchmarks/RESULTS.md)
- [Current release notes](docs/releases/v0.16.0.md)
- [Terminal Edition](docs/TERMINAL-EDITION.md)
- [Routing and quota proxy](docs/MODEL-ROUTING.md)
- [Context selection and limitations](docs/CONTEXT-OPTIMIZATION.md)
- [Original core release](docs/releases/v0.13.0.md)
- [Historical PersonalAIOS documentation](docs/archive/personalaios/README.md)
- [Changelog](CHANGELOG.md)

## Safety and limitations

Cloud consent and budget are enforced in the host. Privacy heuristics are not a guarantee of detecting all confidential data; do not enter employer/client secrets or credentials. Local data is not automatically transferred. The local ledger measures observed counters, not official Plus quota or billing. OpenCode invokes GPT via the existing authentication: subscription limits still apply. The model cannot execute arbitrary tools. Streaming is best-effort, provisional and requires the provider event stream to be compatible. Only the verified completed response is saved. No automatic retries. Provider interruption is not guaranteed by stopping a local process. IDE, editing, document generation, research connectors and broader agentic operations remain future work; legacy webapp features are not all available in the new core.

## Development

```powershell
python -B -m unittest -q
```

Run with the optional UI libraries installed for the full suite. Without them, the presentation-specific tests are skipped and the core still runs. Unit/integration tests use synthetic data and fake provider responses; they do not consume Plus quota. Keep personal databases, secrets, exports, logs and real project source outside version control. The supplied `.gitignore` is a safety net, not a substitute for reviewing staged files.
