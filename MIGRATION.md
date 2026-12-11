# Migrations

## Normal upgrade

GAA publishes stable tags from version bumps on `main`. The installed launcher reads those Git tags. Project-owned CI and application quality gates still govern upgrades.

```sh
python3 .framework/framework.py update --version latest
```

No manual reconciliation for compatible, integrated projects. `latest` refuses implicit major-version changes. Restart Codex. Explicit version pins and `--dry-run` remain available. Failures leave the previous setup intact on ordinary errors; commit a baseline before running. Do not edit managed files.

If `check` reports managed-file drift, review the diff and restore the listed files from the release commit recorded in `framework.lock` before updating. Exclude managed files from automatic formatting. Compatible upgrades preserve project-owned instructions, role overrides and configuration except for documented, exact-text reconciliations.

### MMMS policy reconciliation in v1.2.7

Run `python3 scripts/framework.py update --project ../mingming-management-system --version v1.2.7` once from the new trusted GAA checkout. The v1.2.6 launcher cannot reconcile the project-owned engineering skill. The new launcher backs up the known policy passages and stops before writing on a conflict. Later compatible updates use the installed launcher.

For v1.2.8, run `python3 scripts/framework.py update --project ../mingming-management-system --version v1.2.8` once from the trusted v1.2.8 checkout. The v1.2.7 launcher cannot reconcile project role files. The new `check` reports deviations from MMMS's declared role configuration separately from managed-file integrity. Inspect runtime behavior in a fresh Codex session when auditing enforcement.

### Sprint Poker routing reconciliation in v1.2.3

Use the trusted v1.2.3 framework checkout to run this upgrade once:

```sh
python3 scripts/framework.py update --project ../sprint-poker --version v1.2.3
```

Earlier installed launchers can install the v1.2.3 payload but cannot execute its new reconciliation during that run. If you already upgraded with an older launcher, rerun the installed `update --version v1.2.3` to apply it. The migration replaces the recognized routing and reviewer passages, backs up the originals, and stops if either passage has a conflicting edit. Subsequent compatible upgrades use the normal command above.

`check` reports known stale integration wording as an advisory, separately from integrity failures. Update the indicated project-owned instructions using the role selection contract in `.framework/MODEL-ROUTING.md`.

## First adoption

From the current trusted framework checkout:

```sh
python3 scripts/framework.py install --project <PROJECT_PATH> --repo <GIT_URL> --version latest
```

The installer selects a profile using the root instructions and validates the profiled source files before writing. It prints the backup location for replaced originals.

- **MMMS** (`../mingming-management-system`). The first-adoption profile supports the legacy agent setup at MMMS commit `7fb9b4c`. Omit `--with-impeccable` to keep the existing skill and hooks. Adoption preserves all 12 roles as project-owned `mmms-*` agents, including their sandbox settings and reasoning efforts. Legacy Terra pins move to GPT-6.1 Terra, and legacy Sol and Luna pins move to GPT-6.1 Sol. The profile aligns the workflow with MMMS's independent Full-mode plan check and updates the existing agent capability test to verify the migrated plan-checker alias and model. The project keeps its application tests, domain and architecture documentation, and workstream state. After adoption, MMMS owns its controller config, roles and routing policy and uses the normal upgrade command.
- **Sprint Poker** (`../sprint-poker`). Migration keeps the project rules, role briefs, domain skills, configuration and Impeccable, and replaces legacy agent-system pointers. For the profiled v1.0.0 installation, use the current trusted checkout once with `python3 scripts/framework.py update --project ../sprint-poker --version latest`.

Unknown legacy setups or changed profiled sources fail before writes. For one-time reconciliation in a clean branch, ask Codex:

> Read AGENTS.md, canonical project rules, existing agent/skill definitions and GAA workflow. Preserve all project-specific constraints, quality gates, model exceptions and handoff requirements. Reconcile duplicate instructions into project-owned rules, add explicit shared workflow/routing references, and retire only demonstrably redundant legacy role files. Verify preserved requirements and references, run the applicable checks, then run the GAA installer. Stop for material conflicts; do not commit or push.

Codex needs the trusted framework checkout to compare the actual payload. Do not delete unique local roles or skills. After successful adoption, future compatible updates use the single command above. Exact-source profiles are one-time compatibility adapters and require regression tests. Ongoing domain and orchestration policy belongs in the consuming project. Major/schema migrations may require a new trusted bootstrap or a new tested profile.
