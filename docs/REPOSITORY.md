# Public repository workflow

The project is prepared for open-source publication under the [MIT license](../LICENSE). The repository is for source code, tests, credential-free configuration templates, documentation and reproducible synthetic benchmarks. It is not a personal memory backup. Keep `data/`, SQLite files and sidecars, recovery records, logs, exports, personal documents, employer/client source, model weights, secrets and authentication stores local. `.gitignore` is a safety net, not a secret detector. Review each staged change before committing.

## Before making an existing private repository public

- Confirm that you have the right to publish and license every tracked file, including historical documentation and any third-party contributions. Check employment/IP obligations where applicable. The MIT license covers the project's own material, not third-party software or provider terms.
- Audit **all branches and tags**, not only the current checkout. A deleted or renamed file can remain in older commits. Check commit author names/emails, issues, pull requests, wikis, releases/attachments and Actions logs for sensitive content. Review remote branches/tags on GitHub as well. If a sensitive item is found, keep the repository private; remove it from reachable history and relevant remote surfaces, and rotate exposed credentials before publication. Do not rely on making a public repository private again to undo copies.
- Historical docs were generalized in v0.16.1 to remove project-specific references from the current tree. Earlier commits/tags still contain the original wording, including a protected project name and the original installation-path example. Decide whether those historical details are suitable for public disclosure; otherwise clean the history or publish a separately reviewed clean snapshot. This patch does not rewrite history.

Local starting checks (run inside the repository after fetching all accessible remote refs):

```sh
git fetch --all --tags
git status --short
git ls-files
git check-ignore -v data/conversations.sqlite3 data/knowledge.sqlite3
git rev-list --objects --all
git log --all --format="%h %an <%ae> %s"
git log --all --name-status --format="%h %s"
git log --all -G 'api[_-]?key|gh[pousr]_|github_pat_|BEGIN .*PRIVATE KEY|password|token' --oneline
```

The last command is a heuristic; it matches legitimate test fixtures and references to security concepts, and can miss secrets. Review results locally, not in a public issue or paste. Use a dedicated secret scanner across Git history if available. Inspect the existing remote URL locally; do not share it if it embeds credentials. These checks are not a certification of a safe history.

After reviewing the content, commit and push the license, public docs and setup changes while the remote is still private. Confirm the new CI results. In GitHub, open repository **Settings → General → Danger Zone → Change repository visibility** and follow the confirmation for Public. See [GitHub visibility documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/managing-repository-settings/setting-repository-visibility). Enable applicable secret scanning and push protection. Protect `main` and use PR reviews/status checks when appropriate. No BezzBrainOS script changes repository visibility.

## Clone and contribute

```sh
git clone https://github.com/Antonio-Ribezzo/BezzBrainOS.git
cd BezzBrainOS
```

See the [installation guide](INSTALLATION.md). Keep `main` as the tested baseline; work on feature branches and submit pull requests. Update `CHANGELOG.md` and `docs/releases/` together with the code. Tag verified releases. Preserve meaningful historical release notes, while keeping personal data out. No GitHub API calls are made by BezzBrainOS. See [CONTRIBUTING](../CONTRIBUTING.md) and [SECURITY](../SECURITY.md).
