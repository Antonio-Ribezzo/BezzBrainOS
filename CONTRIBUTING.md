# Contributing to BezzBrainOS

BezzBrainOS is an early-stage, general-purpose personal assistant. Read [architecture](docs/ARCHITECTURE.md) and [roadmap](docs/ROADMAP.md) before proposing changes. Use [installation instructions](docs/INSTALLATION.md) to set up a local environment. For a change, create a branch, keep the scope small, run `python -B -m unittest -q` using the environment interpreter, and update the documentation and changelog where relevant. Include synthetic regression tests. The CI matrix runs on Windows, macOS and Linux without provider calls. Do not require contributors to have a paid AI account to test the core.

Do not submit private conversations, credentials, personal SQLite stores, work/client code or real provider logs. Review the staged diff and use reproducible synthetic examples. Security concerns should follow [SECURITY.md](SECURITY.md). By submitting contributions, you agree to license your contributions under the project's [MIT license](LICENSE); ensure you have the rights to do so. Third-party dependencies and their licenses remain independent.

## Source layout and application artwork

Use the [package layout](docs/PROJECT-STRUCTURE.md) for new modules and tests. Do not edit or replace the supplied [application artwork](assets/brand/README.md) without maintainer approval.
