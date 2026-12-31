# BezzBrainOS for VS Code

A desktop preview of the BezzBrainOS interface for software development. Connect to an existing trusted local BezzBrainOS installation, use shared sessions and the quota-aware core, ask about explicitly selected source excerpts, and preview proposed replacements in native read-only diffs. The sidebar Pending change panel offers Review diff, Apply and Discard. Apply requires the current diff to be active and separate native confirmation. Command Palette equivalents remain available.

Requires the separate BezzBrainOS Python core; the extension does not embed models, credentials or runtime databases. See the [installation and IDE guide](https://github.com/Antonio-Ribezzo/BezzBrainOS/blob/main/docs/VSCODE-INTEGRATION.md). Software is MIT-licensed; application artwork is subject to the separate notice in `media/LICENSE`.

This is a local development preview, not a published Marketplace extension. Cloud consent and provider limits apply. No automatic model-driven writes or command execution. Application uses the native editor and does not request a save; VS Code Auto Save settings still apply.

The Activity Bar and view use a separate 24 × 24 monochrome SVG derived from the supplied brain artwork. The original application logo remains in the chat header and extension listing.
