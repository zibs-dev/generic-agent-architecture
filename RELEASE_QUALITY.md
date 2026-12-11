# Release quality

Require the GitHub Actions check **GAA CI** on pull requests into `main`. It waits for the full Linux and macOS matrix, then checks the Git diff and release metadata. The suite validates the agents and skills, clean installs, updates, rollbacks, migration and preservation of consumer-owned files, and integrity failures such as collisions, drift and symlinks. Missing, skipped or failed validation blocks the check.

A release starts when a PR increases `VERSION` and puts the matching release heading and notes first in `CHANGELOG.md`. GitHub Actions runs the same checks on the exact merged commit and publishes its stable tag and GitHub release. Ordinary merges leave `VERSION` unchanged. The repository rules and recovery commands live in the [release runbook](docs/RELEASING.md).

[Local Codex evaluations](docs/TEST_STRATEGY.md#local-codex-smoke-evaluation) are optional experiments using an existing ChatGPT login. They report their own grades, regressions and metrics independently of CI.

For vendor updates, preserve the license and notices, verify the upstream pin, and record locally modified files in the vendored `INSTALLATION.json`. Consuming projects continue to own their application gates.
