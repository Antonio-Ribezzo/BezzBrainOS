# Installation — Windows, macOS and Linux

BezzBrainOS runs locally with Python 3.12+ and SQLite. Rich and prompt-toolkit are optional. No local LLM, HTTP server, Node.js or Docker is required by the Python core. OpenCode is required for cloud inference only; use the supported native CLI v2 distribution for your OS/CPU and configure your own eligible account. Install Git if cloning the public repository. Each machine needs its own Python environment and provider sign-in; never copy `.venv` or authentication stores between machines.

## Windows (PowerShell)

```powershell
git clone https://github.com/Antonio-Ribezzo/BezzBrainOS.git
Set-Location BezzBrainOS
python --version
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements-terminal.txt
.\.venv\Scripts\python.exe -B -m unittest -q
.\bezz.cmd --init
.\bezz.cmd --status
.\bezz.cmd
```

Skip `git clone` and `--init` when updating an existing installation. `Start-BezzBrainOS.cmd` and `Install-Launcher.ps1` provide the existing desktop/PATH conveniences.

## macOS (Terminal, zsh or bash)

Install Python 3.12+ (from python.org or Homebrew, e.g. `brew install python@3.12` if Homebrew is installed) and Git. If Homebrew's versioned interpreter is not your default, select it explicitly with `PYTHON=python3.12`.

```sh
git clone https://github.com/Antonio-Ribezzo/BezzBrainOS.git
cd BezzBrainOS
PYTHON=python3.12 sh setup.sh
./bezz --init
./bezz --status
./bezz
```

Use `sh setup.sh` instead if `python3 --version` is already at least 3.12. Choose an Apple Silicon or Intel OpenCode native build as appropriate (`uname -m`). Do not reuse a Windows executable or virtual environment.

## Linux (bash or another POSIX shell)

Install Git and Python 3.12+ with the venv module from the distribution or your preferred Python installation. On Ubuntu 24.04, for example: `sudo apt install git python3 python3-venv`. On other distributions package names or interpreter versions vary; check `python3 --version` first. Use a supported native OpenCode build for the architecture and C library (glibc/musl).

```sh
git clone https://github.com/Antonio-Ribezzo/BezzBrainOS.git
cd BezzBrainOS
sh setup.sh
./bezz --init
./bezz --status
./bezz
```

`sh setup.sh` creates a local `.venv` if absent, installs the optional terminal packages, makes both launchers executable, and runs tests. `sh setup.sh --plain` skips optional packages; it does not uninstall existing ones. It does not install OpenCode, change shell profiles, initialize user data or invoke a model. `PYTHON=/path/to/python3.12` can select an existing interpreter. `./bezz` works from anywhere through a symlink; it chooses the repo's POSIX `.venv` if present.

To use a global command on macOS/Linux, optionally create a link in your own bin directory (do not overwrite an existing command):

```sh
mkdir -p "$HOME/.local/bin"
ln -s "$(pwd -P)/bezz" "$HOME/.local/bin/bezz"
export PATH="$HOME/.local/bin:$PATH"
bezz --status
```

Run the link command from the repo root. Add the export line to your shell startup file (`~/.zshrc` for zsh or `~/.bashrc` for interactive bash) only if desired. If the checkout moves, update the link. Fish and other shells use different PATH syntax.

## OpenCode: one-time provider setup on each OS

1. Follow the [official OpenCode installation guide](https://opencode.ai/docs) and choose the standalone native binary for the operating system/CPU, or an installation that exposes it. Verify the download via the upstream release information. BezzBrainOS does not download binaries or manage credentials. The v2 transport was developed against the original Windows installation; other versions may have incompatible JSON events/exports or missing models.
2. Start OpenCode directly, configure your own supported ChatGPT subscription authentication and verify the provider/account/billing method in OpenCode. A subscription, model listing, or local status check does not guarantee availability of each model. Do not configure API billing if that is not intended. Provider terms and limits apply.
3. Run `opencode --version` and `opencode models` (or use the actual native executable path). Confirm availability of `openai/gpt-6-luna` and any other tiers you intend to authorize. The catalog is versioned; do not assume future IDs/variants remain valid.
4. Native discovery checks PATH and a small set of common install locations. Windows requires PE `.exe`, macOS Mach-O, Linux ELF. Scripts/shims are not executed. The check is not a signature, architecture, provenance or billing verification. If detection fails, use the actual trusted executable:

```sh
export BEZZ_OPENCODE_EXE="$HOME/.opencode/bin/opencode"
./bezz --status
```

Replace the path with the installed native binary. On Windows use `$env:BEZZ_OPENCODE_EXE = 'C:\path\to\opencode.exe'` and ` .\bezz.cmd --status`. The `--opencode-exe` option works on all three platforms. No shell is used to forward prompts; the isolated pinned provider workspace and export verification are unchanged. Global provider configuration is outside BezzBrainOS's control.

`--status` makes no inference or authentication/billing check. Once a new session is ready, use `3*57?` (171, no cloud call) and `/models`. For a public/non-confidential GPT test, explicitly authorize with `/cloud luna` and `YES`; then ask a short ordinary question. Cloud is off for a new session by default. Local deterministic operations remain usable when OpenCode is absent. Use `/local` to revoke session consent; do not enter sensitive material relying solely on heuristic detection.

## Existing installations and data

Back up local databases after exiting the application; update with `git pull --ff-only` or the matching patch, preserve `.git` and `data/`, and rerun tests. Do not rerun `--init` or `--migrate`. The legacy import is optional for former PersonalAIOS users only; use `--legacy-data PATH --migrate` for non-default legacy layouts. The current default data folder is `data/` in the checkout (ignored by Git); `--data PATH` selects a separate local folder. If moving to a second machine, copy a consistent SQLite snapshot through a private channel while all relevant processes are stopped; never use Git as the transport. Review imported cloud consent and history locally before use. No automatic synchronization.

## Validation status

The core/terminal have real Windows acceptance through v0.16.0 (reported by the maintainer). v0.16.1 adds POSIX launchers, native discovery and a GitHub Actions matrix for Python 3.12/3.13 on Windows, macOS and Linux. Linux local tests and launcher smoke tests were run for this patch. macOS, the new Windows patch, CI jobs, and actual provider streaming/export on macOS/Linux still require validation. Synthetic tests do not exercise GPT or prove provider access. On an incompatible terminal, `./bezz --plain` (or `bezz.cmd --plain`) remains available.

## v0.16.2 repository layout and Windows icon

See [PROJECT-STRUCTURE.md](PROJECT-STRUCTURE.md). Existing launchers and data paths are unchanged. For a new desktop shortcut, `Install-Launcher.ps1` uses the supplied BEZZ icon. To refresh an existing shortcut, remove only the existing `BezzBrainOS.lnk` on the Desktop yourself and rerun the installer. No shortcut is replaced automatically. Terminal rendering remains text-based.
