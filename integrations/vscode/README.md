# BezzBrainOS for VS Code

A desktop preview of the BezzBrainOS interface for software development. Connect to an existing trusted local BezzBrainOS installation, use shared sessions and the quota-aware core, ask about explicitly selected source excerpts, and preview proposed replacements in native read-only diffs. The sidebar Pending change panel offers Review diff, Apply and Discard. Apply requires the current diff to be active and separate native confirmation. Command Palette equivalents remain available.

Requires the separate BezzBrainOS Python core; the extension does not embed models, credentials or runtime databases. See the [installation and IDE guide](https://github.com/Antonio-Ribezzo/BezzBrainOS/blob/main/docs/VSCODE-INTEGRATION.md). Software is MIT-licensed; application artwork is subject to the separate notice in `media/LICENSE`.

This is a local development preview, not a published Marketplace extension. Cloud consent and provider limits apply. No automatic model-driven writes or command execution. Application uses the native editor and does not request a save; VS Code Auto Save settings still apply.

The Activity Bar and view use a separate 24 × 24 monochrome SVG derived from the supplied brain artwork. The chat header uses the same theme-aware SVG; the original logo remains in the extension listing.

Completed assistant messages support local Markdown formatting and basic code coloring, with a Copy button for code blocks. Provisional streaming stays literal. Selected-code requests show the user task with an expandable full request. HTML and external links are not active. The extension can be packaged locally as a VSIX using `npx --yes @vscode/vsce package --no-dependencies` from this directory; the trusted Python checkout remains a separate requirement.

Standalone public questions can resume after one-time code sharing without resetting the conversation. Earlier restricted exchanges stay local. Ambiguous blocked requests show an explicit context-reset action and ordinary drafts are restored without resubmission.

Use **Ask workspace…** to select up to four eligible local source files, optionally include their existing editor diagnostics, and review the exact numbered excerpts before one-time sharing with Luna. No automatic source transfer, project-wide semantic indexing, writes or command execution. See the IDE guide for limits.
