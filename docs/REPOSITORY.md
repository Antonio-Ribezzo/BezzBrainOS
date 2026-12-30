# Private GitHub repository

The repository is for the source code, tests, configuration templates without credentials, documentation and reproducible synthetic benchmarks. It is not a personal memory backup. Even a private GitHub repository is an external service. Keep `data/`, actual SQLite files and sidecars, recovery records, logs, exports, personal documents, employer/client source, model weights, secrets and authentication stores local. `.gitignore` excludes common formats and directories, but does not detect every secret. Review every staged file before committing and pushing.

## Create the first remote

1. Create a new repository at https://github.com/new, named `BezzBrainOS`, choose **Private**. Do not initialize a README, license or gitignore; those files can be maintained locally. Do not invite collaborators by default.
2. In PowerShell, from the existing BezzBrainOS root:

```powershell
Set-Location "$HOME\Documents\BezzBrainOS"
git init -b main
git check-ignore -v data/conversations.sqlite3 data/knowledge.sqlite3
git add --dry-run -- .
git add -- .
git diff --cached --name-only
git diff --cached --stat
git diff --cached
```

If a database, credential or personal file is staged, stop, unstage it (`git rm --cached -- PATH`, or `-r` for a directory), add an ignore rule, and review again. Never commit a secret to remove it later; it would remain in Git history. Do not use `git add -f`. Once reviewed:

```powershell
git commit -m "feat: initialize BezzBrainOS quota-first core and streaming diagnostics"
git remote add origin https://github.com/<YOUR-GITHUB-USERNAME>/BezzBrainOS.git
git push -u origin main
git tag -a v0.13.2 -m "BezzBrainOS v0.13.2"
git push origin v0.13.2
```

Replace the username placeholder with the actual private repository owner; verify `git remote -v` and private visibility before pushing. If Git was already initialized, inspect `git status` and `git remote -v` rather than overwriting existing history. Use normal Git Credential Manager/GitHub authentication, never store a PAT in a tracked file or remote URL. No GitHub API calls are made by BezzBrainOS.

## Future workflow

Keep `main` as the tested baseline; work on feature branches when changes are substantial. Test before commit. Update `CHANGELOG.md` and `docs/releases/` together with the code. Tag verified releases. Store full documentation in Markdown. Keep historical release notes read-only as historical context, not current operational instructions.
