# Development plan

Execute in the order below. Use the shared lifecycle and select one bounded slice at a time. See [progress](PROGRESS.md) for execution status.

| Slice | Acceptance |
|---|---|
| 001 — Project governance | Canonical docs are linked and verified. Root orchestration, progress and active-plan ownership are explicit. |
| 002 — MMMS automated migration | Exercise MMMS migration end to end and verify preservation, conflict handling and recovery against the supported baseline. |
| 003 — Codex evaluation framework | Run a versioned scenario in a fresh disposable Codex session and retain reproducible results, including blocked or failed runs. |
| 004 — Agent evaluation suite | Score representative role and lifecycle behavior against fixed acceptance evidence. |
| 005 — Baseline/candidate regression comparison | Compare matched runs against predeclared quality criteria and improvement targets. |
| 006 — CI quality gates | Enforce applicable automated checks in CI and surface missing or failing evidence. |
| 007 — Automated release qualification | Produce an auditable qualification decision that blocks stable release when required evidence is missing or fails. |
| 008 — Consumer compatibility and pilot validation | Validate supported consumer paths and the required pilot scenarios, and feed the results into qualification. |
