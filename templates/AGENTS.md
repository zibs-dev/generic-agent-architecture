# AGENTS.md — Project orchestration authority

Build the smallest reliable solution satisfying the project's approved requirements. Read `.framework/WORKFLOW.md` before execution and `.framework/MODEL-ROUTING.md` before delegation. The primary agent owns integration, decisions and completion.

## Agent routing

Role pool: GAA's shared role pool. Shared role TOMLs define model and effort.
Local role overrides: None.

## Canonical project context
Read `docs/STRUCTURE.md` and `docs/PROJECT_CONTEXT.md`; product/non-functional requirements define WHAT/WHY, architecture/contracts and approved ADRs define HOW, test strategy and development plan define checks and sequence. Stop on contradictions; propose reconciliation. Do not implement against unresolved placeholders.

## Project rules
Follow non-negotiable project constraints and test/demo commands in the canonical docs. For UI changes use gaa-ui-quality and the project's Impeccable policy. Select only required agents and skills. Do not edit framework-managed files; propose framework improvements separately.

Follow the shared workflow, including one vertical slice, clarification, requirements review, plan cross-check, implementation, actual quality gates, goal-backward verification and progress update. Do not commit, push, create/update PRs or deploy without explicit user authorization.
