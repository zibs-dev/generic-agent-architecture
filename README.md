# Generic Agent Architecture (GAA)

Versioned, project-aware engineering agents for Codex. One shared agent pool, one project-owned `AGENTS.md`, one concise execution lifecycle. No prescribed application stack.

See the [GAA project documentation](docs/STRUCTURE.md) for requirements, architecture, verification and the development roadmap.

## 1. Publish or release this framework

Requires Git and Python 3.11+. Use your existing private GitHub repository `generic-agent-architecture`. Copy this release into its checkout (including hidden files). After the release quality gate, run from its root:

```sh
python3 -m unittest discover -s tests -v
git add .
git commit -m "Release Generic Agent Architecture v1.2.20"
git tag -a v1.2.20 -m "GAA v1.2.20"
git push origin main
git push origin v1.2.20
```

Use your actual SSH/HTTPS URL below. Never embed credentials. Keep a trusted local clone of the framework; private Git access uses your normal credentials. Use immutable tags (protect tags in GitHub if available).

## 2. New application (initialize → define → build)

From the framework checkout, with a new/empty destination:

```sh
python3 scripts/framework.py init --project ../my-app --repo <YOUR_FRAMEWORK_GIT_URL> --version latest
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

## 3. Adopt an existing application

From a trusted framework checkout, with a clean Git baseline:

```sh
python3 scripts/framework.py install --project ../sprint-poker --repo <YOUR_FRAMEWORK_GIT_URL> --version latest
```

Automatic adoption covers profiled Sprint Poker and MMMS snapshots. See [MIGRATION.md](MIGRATION.md) for profile requirements, backups and how to reconcile unknown legacy configurations. Restart Codex after success.

## 4. Upgrade or roll back

From the application root:

```sh
python3 .framework/framework.py update --version latest
```

To fetch a tag from a trusted local checkout for one operation, add `--source /path/to/gaa`. The lock keeps its existing repository. To also set or repair the repository recorded in the lock, pass `--repo <YOUR_FRAMEWORK_GIT_URL>`. Use the current trusted framework launcher for this option if the installed launcher predates it.

Or specify a stable tag (`--version v1.2.15`). `latest` refuses implicit major-version changes. Publish stable tags only after the central quality gate. `--dry-run` is optional; `check` reruns validation. A successful update checks the release, agents, skills, project integration and installed hashes. Local drift, duplicate roles, unknown collisions and invalid releases fail closed. The previous lock remains on ordinary write failures. The project owns its instructions, configuration and domain rules. Restart Codex to activate. No automatic commit, push or deployment. Roll back using an earlier compatible tag; one-time adoption edits are project-owned and are not reversed by a dependency rollback. For v1.0.0 projects use the current trusted framework checkout once (see MIGRATION.md).

## 5. Improve and release the framework

Edit `payload/` (shared source), `templates/` (new-project defaults), `scripts/` (installer) or optional pinned vendor bundle. Run tests and agent evaluations ([RELEASE_QUALITY.md](RELEASE_QUALITY.md)); update `VERSION` and `CHANGELOG.md`; commit, tag `vX.Y.Z` and push yourself. Patch = compatible fixes; minor = compatible capabilities; major = breaking process/schema changes. Never reuse a release tag. Document any project migration. Existing projects update deliberately; templates are seeded only at init, never overwritten by dependency bumps. If a future installer schema breaks compatibility, release instructions must explain how to use the new trusted checkout to migrate.

## Ownership

| Framework-managed (upgraded) | Project-owned (preserved) |
|---|---|
| `.codex/agents/` managed role files | `.codex/config.toml`, uniquely named custom agents |
| `.agents/skills/gaa-*` | Other project skills, local tooling |
| `.framework/` shared workflow + installer | Root `AGENTS.md`, application code, CI, canonical docs |
| Optional managed Impeccable bundle | Existing unmanaged Impeccable unless adopted |
| `framework.lock` | Project-specific rules, tests, diagrams, deployment |

Source lives in `payload/`; runtime files are copied to Codex discovery paths. Root `AGENTS.md` defines project role selection, and the controller owns integration. `test-auditor` provides independent goal-backward audit. Each role's TOML defines its model and effort.

Projects can opt into instruction drift advisories with `.codex/gaa-role-contract.json`. Map each selected role file stem to the lowercase SHA-256 of its parsed `developer_instructions` value encoded as UTF-8. Update those hashes when the project approves instruction changes. The file is project-owned. `check` reports missing roles or mismatches as advisories alongside managed-file integrity. With `check --strict-project-contract`, missing or empty instruction hashes and any detected role drift cause a nonzero exit. If GAA supplies a declared role set for the project, the hash keys must match that set exactly. Effective sandbox enforcement requires separate runtime evidence.

## Codex smoke checks (central release and pilot, not each project update)

In a fresh trusted session, ask Codex to list discovered roles, then spawn `explorer` and `plan-checker` on a small read-only task. Check role/model/effort, bounded handoff and no edits. For a UI project, verify the skill and approved design checks are available. Review an actual slice before wider rollout; passing installer tests is not proof of agent quality. Explicitly report unavailable models/permissions rather than silently substituting. See [official custom agents](https://learn.chatgpt.com/docs/agent-configuration/subagents).

## Post-upgrade review prompt

Paste this into a fresh, trusted Codex chat rooted in the upgraded project. Before committing an integration, verify the exact staged snapshot in a disposable copy if it differs from the working tree.

```text
Critically review this project's installed GAA version. Start with framework.lock
and run python3 .framework/framework.py check. Read root AGENTS.md, the shared
workflow and routing guidance, and the relevant project config, role TOMLs,
role briefs, skills, and canonical gate instructions.

Could two agents reasonably make different decisions about which role to
launch, what that role may do, which gates must run, who can make fixes, or
what evidence is required to finish? Look for conflicting instructions,
duplicate steps, missing handoffs, stale references, and lost project-specific
capabilities. Check UI and Impeccable requirements where applicable. If the
previous setup is available locally, use it to verify what changed.

Where the client supports it, use the project-selected read-only roles to
independently check the highest-risk findings. Report which roles actually
launched. Distinguish declared model, effort, and sandbox settings from
independently observed runtime behavior. Report any discrepancy.

Report findings in severity order, with file and line references, the decision
an agent could get wrong, who owns the fix, and the smallest correction. Flag
recurring setup fixes that GAA should deliver through an upgrade. List checks
actually run and what remains unverified. Keep this review read-only.
```
