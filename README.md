<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/brand/sfondo.webp">
    <img alt="BezzBrainOS logo" src="assets/brand/BEZZ-favicon.webp" width="180">
  </picture>
</p>

# BezzBrainOS

Personal Intelligence Operating System — one assistant, one memory, multiple models, every aspect of life.

**1.0.0 · Stable local release** · [Installazione in VS Code (italiano)](integrations/vscode/INSTALLAZIONE.md) · [Release notes and verification](docs/releases/v1.0.0.md)

[Study, research, business and planning](docs/SKILLS-AND-PLANNER.md) share the CLI and VS Code core. Try `/planner help` in the terminal or **Planner** in the sidebar. **Knowledge → Skills** works with your local library.

BezzBrainOS is a general-purpose assistant for everyday life, university studies, entrepreneurship and software development. Its goal is to maximize usefulness per unit of ChatGPT subscription usage, not to maximize cloud or local model calls. One conversation belongs to the application, not to a particular model. The routing decision is renewed for every prompt. Local deterministic tools are preferred when sufficient; GPT-6 Luna answers or selects one authorized higher tier. Local LLMs are optional, not a startup requirement.

Adaptive quota management uses local usage counters, optional rolling weighted limits and a configurable escalation profile. It is not a meter of provider subscription allowance. See [Adaptive quota](docs/ADAPTIVE-QUOTA.md).

Structured personal memory supports local domain/category organization, search, inspection, correction and removal. In the terminal, recognized standalone English/Italian personal declarations now offer local Save/Edit/Ignore review without invoking a model. See [Personal memory](docs/PERSONAL-MEMORY.md). No automatic cloud sharing of stored memories is introduced.

The local [Knowledge Library](docs/KNOWLEDGE-LIBRARY.md) imports trusted TXT, Markdown, DOCX and text PDFs (optional `pypdf`), maintains a searchable catalog and supports reviewed one-time document excerpts. New and refreshed documents remain restricted until explicitly reclassified.

The local memory quality audit flags possible redundant or conflicting statements and entries due for review. Users can reaffirm freshness, edit or remove a record; no automatic deletion, merge or new inference is introduced.

## Quick start

BezzBrainOS is an open-source project, with software licensed under [MIT](LICENSE). The application artwork has [separate terms](assets/brand/LICENSE). The core requires Python 3.12+; cloud inference requires a compatible native OpenCode CLI and your own supported provider authentication. No local model or HTTP server is required. See the [complete installation guide](docs/INSTALLATION.md) for all platforms, provider setup, local data and migration.

Use the extracted 1.0.0 bundle or your matching checkout. Skip the clone commands below when using the bundle. The remote development branch can differ from this local release. Run `--init` only for a new store.

```sh
git clone https://github.com/Antonio-Ribezzo/BezzBrainOS.git
cd BezzBrainOS
```

**Windows (PowerShell)**

```powershell
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements-terminal.txt
.\.venv\Scripts\python.exe -B -m unittest -q
.\bezz.cmd --init
.\bezz.cmd
```

**macOS / Linux**

```sh
sh setup.sh
./bezz --init
./bezz
```

On macOS, if necessary, use `PYTHON=python3.12 sh setup.sh`. On all platforms `--init` is for new installations only; existing users must preserve `data/` and skip initialization and migration. `--migrate` is an optional one-time legacy PersonalAIOS import. Run `--status` for local checks. `/cloud luna` (followed by `YES`) authorizes eligible cloud prompts; `/cloud sol` permits automatic escalation up to Sol, not a fixed Sol session. `/local` revokes consent. `/help` lists commands. Launchers support `--plain`, `--no-stream` and `--stream-debug`.

See [validation coverage](docs/releases/v1.0.0.md) for the Windows desktop release and platform limitations.

## VS Code desktop

The optional local extension connects to the same core using stdio, with shared conversations, streamed previews, locally rendered Markdown, code copying, explicit selected-code sharing, reviewed workspace excerpts and optional editor diagnostics, and read-only native diff previews with explicit, version-checked application in the editor. See [VS Code integration](docs/VSCODE-INTEGRATION.md).

## Documentation

- [Installation on Windows, macOS and Linux](docs/INSTALLATION.md)
- [Bezz da terminale: una giornata tra lavoro e studio (italiano)](docs/TERMINALE.md)
- [Repository layout](docs/PROJECT-STRUCTURE.md)
- [Application artwork](assets/brand/README.md)
- [Architecture and design boundaries](docs/ARCHITECTURE.md)
- [Roadmap](docs/ROADMAP.md)
- [Setup and operator reference](docs/USER-GUIDE.md)
- [Complete command reference (CLI and VS Code)](docs/COMMAND-REFERENCE.md)
- [Knowledge Library](docs/KNOWLEDGE-LIBRARY.md)
- [Git repository workflow and privacy](docs/REPOSITORY.md)
- [Benchmark evidence](docs/benchmarks/RESULTS.md)
- [Skills and planner](docs/SKILLS-AND-PLANNER.md)
- [Terminal Edition](docs/TERMINAL-EDITION.md)
- [Routing and quota proxy](docs/MODEL-ROUTING.md)
- [Context selection and limitations](docs/CONTEXT-OPTIMIZATION.md)
- [Original core release](docs/releases/v0.13.0.md)
- [Historical PersonalAIOS documentation](docs/archive/personalaios/README.md)
- [Changelog](CHANGELOG.md)

## Safety and limitations

Cloud consent and budget are enforced in the host. Privacy heuristics are not a guarantee of detecting all confidential data; do not enter employer/client secrets or credentials. Local data is not automatically transferred. The local ledger measures observed counters, not official Plus quota or billing. OpenCode invokes GPT via the existing authentication: subscription limits still apply. The model cannot execute arbitrary tools. Streaming is best-effort, provisional and requires the provider event stream to be compatible. Only the verified completed response is saved. No automatic retries. Provider interruption is not guaranteed by stopping a local process. The extension targets local desktop workspaces. Autonomous editing, full-project semantic indexing, document generation, research connectors and broader agentic operations remain future work; legacy webapp features are not all available in the new core.

## Development

```sh
python -B -m unittest -q
```

Run with the optional UI libraries installed for the full suite. Without them, the presentation-specific tests are skipped and the core still runs. Unit/integration tests use synthetic data and fake provider responses; they do not consume Plus quota. Keep personal databases, secrets, exports, logs and real project source outside version control. The supplied `.gitignore` is a safety net, not a substitute for reviewing staged files. See [CONTRIBUTING](CONTRIBUTING.md) and [SECURITY](SECURITY.md). Third-party software, authentication and service terms are independent of this project's MIT license.
