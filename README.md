# Generic Agent Architecture (GAA)

Versioned, project-aware engineering agents for Codex. One shared agent pool, one project-owned `AGENTS.md`, one concise execution lifecycle. No prescribed application stack.

## 1. Publish this framework (once)

Requires Git and Python 3.11+. Create your private GitHub repository `generic-agent-architecture`. Extract this directory, review, then run from its root:

```sh
python3 -m unittest discover -s tests -v
git init -b main
git add .
git commit -m "Release Generic Agent Architecture v1.0.0"
git tag -a v1.0.0 -m "GAA v1.0.0"
git remote add origin <YOUR_FRAMEWORK_GIT_URL>
git push -u origin main
git push origin v1.0.0
```

Use your actual SSH/HTTPS URL below. Never embed credentials. Keep a trusted local clone of the framework; private Git access uses your normal credentials. Use immutable tags (protect tags in GitHub if available).

## 2. New application (initialize → define → build)

From the framework checkout, with a new/empty destination:

```sh
python3 scripts/framework.py init --project ../my-app --repo <YOUR_FRAMEWORK_GIT_URL> --version 1.0.0
cd ../my-app
git init -b main
python3 .framework/framework.py check
```

For a new UI application add `--with-impeccable` to `init` (pinned optional vendor skill; manual-first, no automatic engine setup). Omit for backend/data-only projects. The command creates only agent infrastructure and documentation templates, not app source or technology decisions.

1. Open the new project in Codex, trust its configuration and start a fresh session.
2. Give Codex the **new-project prompt** in [PROMPTS.md](PROMPTS.md) with your idea, requirements and constraints. Discuss product and architecture; approve decisions before building.
3. Complete `docs/PROJECT_CONTEXT.md`, product/NFR, architecture, data model, deployment, test strategy and ordered vertical slices. Set project-specific rules, local demo procedure and applicable gates. Mark irrelevant sections N/A. Add specialist roles only if the pool is insufficient; use unique names.
4. Approve Slice 001 (scaffold and CI). Use the slice prompt in PROMPTS.md. Configure real CI gates once scaffold scripts exist. Implement one slice at a time.
5. Commit framework lock, managed files, configuration and canonical docs with the application. New team members need only clone the app; no network download to use installed roles.

## 3. Adopt in an existing application

Start with a clean committed baseline/backup and separate branch. From framework checkout:

```sh
python3 scripts/framework.py install --project ../sprint-poker --repo <YOUR_FRAMEWORK_GIT_URL> --version 1.0.0 --adopt-existing --dry-run
python3 scripts/framework.py install --project ../sprint-poker --repo <YOUR_FRAMEWORK_GIT_URL> --version 1.0.0 --adopt-existing
```

`--adopt-existing` explicitly replaces colliding role/skill files and writes originals to a temporary directory outside the application; retain the backup until reviewed. Without this flag conflicting files stop installation. Existing `AGENTS.md`, `.codex/config.toml` and canonical docs are preserved. Existing Impeccable stays project-owned unless you explicitly opt into managing it. Read [MIGRATION.md](MIGRATION.md) before using the updated agents. Restart Codex; run the smoke checks below. Commit the reviewed migration yourself.

## 4. Upgrade (or roll back) an application

From its root, choose an approved release explicitly:

```sh
python3 .framework/framework.py check
python3 .framework/framework.py update --version 1.1.0 --dry-run
python3 .framework/framework.py update --version 1.1.0
python3 .framework/framework.py check
git status --short
git diff
```

`1.1.0` is an example future release, not included. Review added/removed files too. Restart Codex to load new definitions. Run the smoke checks, then commit the dependency bump. Use the same update command with an earlier available version to roll back. No automatic upgrades, commits, pushes or deployments. Never edit managed files locally; update the framework centrally. If `check` detects drift, restore the reviewed files from Git or migrate your changes to project-owned extensions before upgrading. The lock records release, Git commit and SHA-256 for each managed file. Updates refuse modified/missing managed files, mutable same-version tags and unmanaged collisions; obsolete unchanged managed files are removed. Files are atomically replaced individually with best-effort rollback on ordinary write errors; use a clean Git baseline (not a crash-transactional package manager).

## 5. Improve and release the framework

Edit `payload/` (shared source), `templates/` (new-project defaults), `scripts/` (installer) or optional pinned vendor bundle. Run tests and agent evaluations; update `VERSION` and `CHANGELOG.md`; commit, tag `vX.Y.Z` and push yourself. Patch = compatible fixes; minor = compatible capabilities; major = breaking process/schema changes. Never reuse a release tag. Document any project migration. Existing projects update deliberately; templates are seeded only at init, never overwritten by dependency bumps. If a future installer schema breaks compatibility, release instructions must explain how to use the new trusted checkout to migrate.

## Ownership

| Framework-managed (upgraded) | Project-owned (preserved) |
|---|---|
| `.codex/agents/` managed role files | `.codex/config.toml`, uniquely named custom agents |
| `.agents/skills/gaa-*` | Other project skills, local tooling |
| `.framework/` shared workflow + installer | Root `AGENTS.md`, application code, CI, canonical docs |
| Optional managed Impeccable bundle | Existing unmanaged Impeccable unless adopted |
| `framework.lock` | Project-specific rules, tests, diagrams, deployment |

Source lives in `payload/`; runtime files are copied to Codex discovery paths. The controller is root AGENTS.md, not an additional spawned agent. `test-auditor` provides independent goal-backward audit. See `payload/.framework/MODEL-ROUTING.md` for all role defaults.

## Codex smoke checks (each adoption or upgrade)

In a fresh trusted session, ask Codex to list discovered roles, then spawn `explorer` and `plan-checker` on a small read-only task. Check role/model/effort, bounded handoff and no edits. For a UI project, verify the skill and approved design checks are available. Review an actual slice before wider rollout; passing installer tests is not proof of agent quality. Explicitly report unavailable models/permissions rather than silently substituting. See [official custom agents](https://learn.chatgpt.com/docs/agent-configuration/subagents).
