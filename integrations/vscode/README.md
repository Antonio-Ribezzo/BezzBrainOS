# BezzBrainOS for VS Code

Install `bezzbrainos-1.0.0.vsix` in your desktop profile with **Extensions: Install from VSIX**. Open a trusted local folder, select the BezzBrainOS icon and use **Setup** to choose the root of your initialized 1.0.0 installation. This is the folder containing `VERSION`, `bezzbrainos/` and `data/`. Test with `3*57?` before enabling cloud. The terminal and extension share conversations, budget settings, the library and the local planner.

La guida italiana si trova in `integrations/vscode/INSTALLAZIONE.md` nella distribuzione locale.

- **Planner** shows upcoming tasks, progress and recurring activities. Pick a date and title, review the proposed changes, then confirm to save them.
- **Economics** calculates the break-even point from fixed costs, unit price and variable cost per unit.
- **Knowledge → Skills** offers local exercises and source lookup. For a quiz, lesson, research brief or business analysis, review the selected passages before sending them once to Luna.
- **Memory** lets you review declarations, audit saved information and confirm which records are current.

Enter slash commands in the terminal. Use the sidebar actions in VS Code. For code changes the Pending change panel offers Review diff, Apply and Discard. Apply requires the current diff to be active and separate native confirmation.

Requires the separate BezzBrainOS Python core; the extension does not embed models, credentials or runtime databases. See the [installation and IDE guide](https://github.com/Antonio-Ribezzo/BezzBrainOS/blob/main/docs/VSCODE-INTEGRATION.md). Software is MIT-licensed; application artwork is subject to the separate notice in `media/LICENSE`.

The stable desktop extension is distributed locally as a VSIX. Cloud consent and provider limits apply. Code edits require explicit review and approval. VS Code Auto Save settings apply.

The Activity Bar and view use a separate 24 × 24 monochrome SVG derived from the supplied brain artwork. The chat header uses the same theme-aware SVG; the original logo remains in the extension listing.

Completed assistant messages support local Markdown formatting and basic code coloring, with a Copy button for code blocks. Provisional streaming stays literal. Selected-code requests show the user task with an expandable full request. HTML and external links are not active. The extension can be packaged locally as a VSIX using `npx --yes @vscode/vsce package --no-dependencies` from this directory; the trusted Python checkout remains a separate requirement.

Standalone public questions can resume after one-time code sharing without resetting the conversation. Earlier restricted exchanges stay local. Ambiguous blocked requests show an explicit context-reset action and ordinary drafts are restored without resubmission.

Use **Ask workspace…** to select up to four eligible local source files, optionally include their existing editor diagnostics, and review the exact numbered excerpts before one-time sharing with Luna. No automatic source transfer, project-wide semantic indexing, writes or command execution. See the IDE guide for limits.
