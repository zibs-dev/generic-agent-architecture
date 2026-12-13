# Release quality

Require the GitHub Actions check **GAA CI** on pull requests into `main`. It waits for the full Linux and macOS matrix, then checks the Git diff and release metadata. The suite validates the agents and skills, clean installs, updates, rollbacks, migration and preservation of consumer-owned files, and integrity failures such as collisions, drift and symlinks. Missing, skipped or failed validation blocks the check.

A release is published by the separate **Framework CD** workflow after **Framework CI** succeeds for a push to `main`. CD binds the release context to that exact CI commit and rechecks it before publication. Publication requires `VERSION` to be newer than the latest stable tag and the matching release heading and notes first in `CHANGELOG.md`; a version lower than the pre-push `VERSION` or an already superseded CI candidate is rejected. An already-bumped but unpublished version can release on a later push. When the version equals the latest stable tag, no new tag is created; a retry may finish creating the GitHub Release for a tag already pointing at that exact CI commit. The repository rules and recovery commands live in the [release runbook](docs/RELEASING.md).

[Local Codex evaluations](docs/TEST_STRATEGY.md#local-codex-smoke-evaluation) are optional experiments using an existing ChatGPT login. They report their own grades, regressions and metrics independently of CI.

For vendor updates, preserve the license and notices, verify the upstream pin, and record locally modified files in the vendored `INSTALLATION.json`. Consuming projects continue to own their application gates.
