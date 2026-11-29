# Migrations

## Normal upgrade

```sh
python3 .framework/framework.py update --version latest
```

No manual reconciliation for compatible, integrated projects. `latest` refuses implicit major-version changes. Restart Codex. Explicit version pins and `--dry-run` remain available. Failures leave the previous setup intact on ordinary errors; commit a baseline before running. Do not edit managed files.

## First adoption

From the current trusted framework checkout:

```sh
python3 scripts/framework.py install --project <PROJECT_PATH> --repo <GIT_URL> --version latest
```

The installer selects a profile using the root instructions and validates the profiled source files before writing. It prints the backup location for replaced originals.

- **MMMS** (`../mingming-management-system`). Use `--version v1.2.0` to pin the first release with the MMMS profile and omit `--with-impeccable` to keep the existing skill and hooks. Migration appends shared workflow references and preserves all 12 MMMS roles as project-owned `mmms-*` agents with their original instructions, sandbox modes, models and efforts. Root instructions route MMMS work to these aliases. Project configuration, canonical docs, skills and quality gates stay project-owned.
- **Sprint Poker** (`../sprint-poker`). Migration keeps the project rules, role briefs, domain skills, configuration and Impeccable, and replaces legacy agent-system pointers. For the profiled v1.0.0 installation, use the current trusted checkout once with `python3 scripts/framework.py update --project ../sprint-poker --version latest`.

Unknown legacy setups or changed profiled sources fail before writes. For one-time reconciliation in a clean branch, ask Codex:

> Read AGENTS.md, canonical project rules, existing agent/skill definitions and GAA workflow. Preserve all project-specific constraints, quality gates, model exceptions and handoff requirements. Reconcile duplicate instructions into project-owned rules, add explicit shared workflow/routing references, and retire only demonstrably redundant legacy role files. Verify preserved requirements and references, run the applicable checks, then run the GAA installer. Stop for material conflicts; do not commit or push.

Codex needs the trusted framework checkout to compare the actual payload. Do not delete unique local roles or skills. After successful adoption, future compatible updates use the single command above. Reusable exact-source profiles belong in the framework and require regression tests. Major/schema migrations may require a new trusted bootstrap or a new tested profile.
