# Framework maintenance

This repo owns reusable agent definitions, skills, workflow, templates and installer; application requirements belong in consuming projects. Follow payload/.framework/WORKFLOW.md and keep changes narrow. Keep agent instructions concise and role boundaries explicit. Validate with `python3 -m unittest discover -s tests -v`; add regression tests for installer changes and follow RELEASE_QUALITY.md and exercise representative agent behavior in Codex before publishing a stable tag. Update VERSION and CHANGELOG for releases; never move published tags. Do not commit, push or publish without explicit authorization. Preserve third-party license/provenance.

## Project lifecycle

The primary agent owns orchestration and integration. This checkout uses the [shared workflow](payload/.framework/WORKFLOW.md). Consult [model routing](payload/.framework/MODEL-ROUTING.md) before delegation. Role pool: shared GAA roles. Local role overrides: none.

Use the [canonical document map](docs/STRUCTURE.md). Keep at most one active execution plan in `docs/exec-plans/active/` for non-trivial work, using the [plan template](templates/docs/exec-plans/_TEMPLATE.md). At closeout, retain acceptance and check evidence in [progress](docs/PROGRESS.md), then remove the closed plan.
