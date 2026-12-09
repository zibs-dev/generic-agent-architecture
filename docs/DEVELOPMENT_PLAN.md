# Development plan

Execute in the order below. Use the shared lifecycle and select one bounded slice at a time. See [progress](PROGRESS.md) for execution status.

| Slice | Acceptance |
|---|---|
| 001 — Project governance | Canonical docs are linked and verified. Root orchestration, progress and active-plan ownership are explicit. |
| 002 — MMMS automated migration | Exercise MMMS migration end to end and verify preservation, conflict handling and recovery against the supported baseline. |
| 003 — Local Codex evaluation framework | Run a versioned fixture against an installed GAA tag using a fresh local Codex CLI session and ChatGPT authentication. Verify runtime configuration and agent launches, grade independently, and retain JSON evidence for passing and failed runs. |
| 004 — Agent evaluation suite | Verify eight versioned synthetic cases with private deterministic graders, seeded negative controls, observed role selection, and executable acceptance gates for a vertical slice. |
| 005 — Baseline/candidate regression comparison | Compare an exact stable release and candidate commit in repeated matched runs, validate baseline reuse, and report a verdict against critical gates and a predeclared improvement threshold. |
| 006 — Automated CI quality gates | Classify PRs, run applicable deterministic checks, verify signed local Codex comparisons when required, and publish a trusted branch-protection status. |
| 007 — Automated release qualification | Bind accumulated-change qualification to an exact main commit, require signed consumer pilot evidence, and publish an immutable stable tag only from the protected release policy workflow. |
| 008 — Consumer compatibility and pilot validation | Verify bootstrap, Sprint Poker upgrades and MMMS migration in disposable snapshots, validate matched live consumer tasks, and require signed evidence before stable publication. |
| 009 -	Optional self-hosted evaluation runner | - |
| 010 — Token usage investigation and optimisation | Investigate context overhead and unnecessary token use. Benchmark individual agents and orchestration. Improve context selection, documentation loading and delegation efficiency. Demonstrate measurable improvements while preserving quality. |
| 011 — Continuous model lifecycle management | Detect unsupported and retired models, monitor available improvements and evaluate alternative assignments against existing baselines. Optimise routing for quality, reliability and efficiency. Introduce model changes through qualified GAA releases. |
