# Development plan

Use the shared lifecycle and select one bounded slice at a time. Slice 012 supersedes the qualification requirements introduced in Slices 006–008. See [progress](PROGRESS.md) for verified outcomes.

| Slice | Acceptance |
|---|---|
| 001 — Project governance | Canonical docs are linked and verified. Root orchestration, progress and active-plan ownership are explicit. |
| 002 — MMMS automated migration | Exercise MMMS migration end to end and verify preservation, conflict handling and recovery against the supported baseline. |
| 003 — Local Codex evaluation framework | Run a versioned fixture against an installed GAA tag using a fresh local Codex CLI session and ChatGPT authentication. Verify runtime configuration and agent launches, grade independently, and retain JSON evidence for passing and failed runs. |
| 004 — Agent evaluation suite | Verify eight versioned synthetic cases with private deterministic graders, seeded negative controls, observed role selection, and executable acceptance gates for a vertical slice. |
| 005 — Baseline/candidate regression comparison | Compare an exact stable release and candidate commit in repeated matched runs, validate baseline reuse, and report a verdict against critical gates and non-regression and any predeclared improvement thresholds. |
| 006 — Automated CI quality gates | Classify PRs, run applicable deterministic checks, verify signed local Codex comparisons when required, and publish a trusted branch-protection status. |
| 007 — Automated release qualification | Bind accumulated-change qualification to an exact main commit, require signed consumer pilot evidence, and publish an immutable stable tag only from the protected release policy workflow. |
| 008 — Consumer compatibility and pilot validation | Validate supported consumer paths and the required pilot scenarios, and feed the results into objective-aware qualification. |
| 009 -	Optional self-hosted evaluation runner | - |
| 010 — Token usage investigation and optimisation | Measure native and GAA context and compare direct lookup, single-agent implementation, and independently audited work at matched model settings. Retain usage and acceptance evidence. Reduce redundant shared instructions and scope handoffs while preserving gates and routing. |
| 011 — Continuous model lifecycle management | Check model and effort pins with optional authenticated Codex probes. Compare targeted routing alternatives with existing fixtures and retain current pins when results are inconclusive. Follow model notices and ship demonstrated improvements through ordinary GAA releases. |
| 012 — GAA simplification and developer experience | Require one deterministic CI result. Publish version bumps automatically. Preserve optional local evaluation and tested consumer compatibility. |
