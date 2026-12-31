# Repository structure

```text
BezzBrainOS/
├── bezzbrainos/
│   ├── __main__.py
│   ├── cli.py
│   ├── ide_bridge.py  # Local JSONL stdio transport
│   ├── runtime/       # Core, routing, policy and context
│   ├── providers/     # Native OpenCode transport, streaming and executable discovery
│   ├── storage/       # SQLite, memory, knowledge, migration and accounting
│   ├── tools/         # Deterministic execution, semantic tools and static analysis
│   └── ui/            # Optional terminal presentation and input
├── integrations/vscode/ # Desktop extension, assets and Node tests
├── tests/             # Unit and integration tests
├── benchmarks/        # Offline, reproducible benchmark code
├── assets/brand/      # Application artwork and icon
├── cloud-workspace/   # Pinned credential-free provider configuration template
├── docs/              # Architecture, guides and release history
├── .github/workflows/ # Multi-platform CI
├── bezz.py            # Stable compatibility entry point
├── benchmark_context.py # Legacy benchmark entry point
├── bezz, bezz.cmd, setup.sh, Start-BezzBrainOS.cmd, Install-Launcher.ps1
├── README.md, LICENSE, CHANGELOG.md, VERSION
└── data/              # Local and ignored; never commit
```

The source package is importable from a repository checkout. Run `python -B -m bezzbrainos` from the root, or use the existing launchers from any directory. The old script `python -B bezz.py` still works. Run `python -B -m unittest -q` for all tests and `python -B -m benchmarks.context` for the offline benchmark (the old benchmark script also works).

The CLI keeps the repository root as its base directory: `data/`, `cloud-workspace/`, the default legacy import path, and the optional virtual environment remain where they were. The change does not install a global Python package, migrate data, change the provider protocol or alter cloud authorization. The IDE uses `bezzbrainos.ide_bridge` to invoke the shared `bezzbrainos.runtime.core` implementation. The boundaries are organizational, not a new process isolation mechanism.

On an existing checkout, apply the Git patch rather than overlaying a ZIP: the patch includes removal/renames of the old root modules. Do not delete the entire checkout, `.git`, `.venv`, or `data/`.
