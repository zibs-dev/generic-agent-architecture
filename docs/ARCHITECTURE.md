# Framework architecture

| Source | Responsibility |
|---|---|
| `payload/` | Shared agent TOMLs, skills, workflow, and consumer integration profiles and contracts |
| `templates/` | Project-owned defaults seeded at initialization, with a configuration fallback during adoption |
| `scripts/framework.py` | Python installer and integrity checker, shipped as `.framework/framework.py` |
| `optional/` | Opt-in pinned vendor bundle |
| `tests/` | Installer and payload regression suite with disposable projects and consumer fixtures |

The installer resolves a Git release tag, validates the payload and project integration, and records release provenance and managed hashes in `framework.lock`. Codex discovers installed roles and skills in the consuming project. Its root `AGENTS.md` governs orchestration and the project controller integrates the work. See the [usage guide](../README.md#ownership) for the ownership boundary.
