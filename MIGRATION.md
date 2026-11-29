# Migrations

## Normal upgrade

```sh
python3 .framework/framework.py update --version latest
```

No manual reconciliation for compatible, integrated projects. `latest` refuses implicit major-version changes. Restart Codex. Explicit version pins and `--dry-run` remain available. Failures leave the previous setup intact on ordinary errors; commit a baseline before running. Do not edit managed files.

## First adoption / v1.0.0 bootstrap

From the current trusted framework checkout:

```sh
# Existing project without framework.lock
python3 scripts/framework.py install --project ../sprint-poker --repo <GIT_URL> --version latest
# Existing v1.0.0 installation
python3 scripts/framework.py update --project ../sprint-poker --version latest
```

The supplied Sprint Poker snapshot has an exact-hash adoption profile. It keeps the original AGENTS.md rules, role briefs, domain skills, Impeccable, config, code and progress; adds shared references and replaces obsolete agent routing/readme text with pointers. Backups of changed originals are printed. It also handles a v1.0.0 install of that unchanged snapshot. No project-specific changes are guessed.

Unknown or changed legacy setups (including MMMS/Ayt Bet until profiled): the installer stops. Use Codex once to prepare a project-specific reconciliation; do not manually compare every file. In a clean branch ask it:

> Read AGENTS.md, canonical project rules, existing agent/skill definitions and GAA workflow. Preserve all project-specific constraints, quality gates, model exceptions and handoff requirements. Reconcile duplicate instructions into project-owned rules, add explicit shared workflow/routing references, and retire only demonstrably redundant legacy role files. Verify preserved requirements and references, run the applicable checks, then run the GAA installer. Stop for material conflicts; do not commit or push.

Codex needs the trusted framework checkout to compare the actual payload. Do not delete unique local roles or skills. After successful adoption, future compatible updates use the single command above. Reusable exact-source profiles belong in the framework and require regression tests. Major/schema migrations may require a new trusted bootstrap or a new tested profile.
