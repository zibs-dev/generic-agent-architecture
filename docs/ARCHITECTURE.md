# Framework architecture

| Source | Responsibility |
|---|---|
| `payload/` | Shared agent TOMLs, skills, workflow, and consumer integration profiles and contracts |
| `templates/` | Project-owned defaults seeded at initialization, with a configuration fallback during adoption |
| `scripts/framework.py` | Python installer and integrity checker, shipped as `.framework/framework.py` |
| `optional/` | Opt-in pinned vendor bundle |
| `tests/` | Release, installer and payload regressions with disposable projects and consumer fixtures |
| `.github/workflows/ci.yml` and `scripts/release.py` | Deterministic CI and release publication for version bumps on main |

The installer resolves a Git release tag, validates the payload and project integration, and records release provenance and managed hashes in `framework.lock`. Codex discovers installed roles and skills in the consuming project. Its root `AGENTS.md` governs orchestration and the project controller integrates the work. See the [usage guide](../README.md#ownership) for the ownership boundary.

The shared installer selects a single adoption profile from `payload/.framework/migrations/` by the legacy root instructions' SHA-256. It verifies source hashes before applying project-specific replacements and preserving colliding roles under project-owned names where configured. Compatible updates of integrated projects use the existing lock and skip first-adoption profile selection. See the [migration guide](../MIGRATION.md) for supported integrations.

The **GAA CI** job requires the Linux and macOS test matrix and validates release intent from the event base and tested commit. A separate main-push job receives write access only for publication. It creates a Git tag for the tested commit and uses that tag for the GitHub release. [Release runbook](RELEASING.md)

The optional local evaluation harness in `scripts/evaluation/` installs through that same launcher in a disposable workspace. It uses a private Codex home linked to the existing ChatGPT CLI login, with explicit provider, read-only permissions and external tools disabled. The evaluator supplies only the fixture prompt. It reads CLI JSONL and local session metadata to verify the parent and child configuration, grades outside the workspace, and retains an allowlisted JSON report. Temporary session data is removed at closeout.

Paired comparison uses the same runner with a Git blob projection of each revision. The projection includes shared role definitions, GAA skill instructions and shared Markdown policies. It freezes the consumer instructions to the baseline seed and uses a minimal evaluator-controlled Codex config with verified model pins. Installer behavior, migration data, template changes and optional vendor assets are outside this comparison surface. Candidate launchers, hooks and grader files are never run or installed into the comparison workspace.
