# Shared execution workflow

Root `AGENTS.md` is the controller and project authority; it must reference this workflow. Project canonical docs define WHAT/WHY and approved HOW. Shared rules govern execution; conflicts require reconciliation, not silent overrides.

## Before coding
1. Select one bounded vertical slice (or approved maintenance task). Read only relevant canonical docs and inspect existing behavior. Identify applicable skills and risks; use gaa-engineering for implementation and gaa-quality-gate for verification.
2. Clarification gate: resolve material ambiguity in outcome, scope, constraints, risk or acceptance; record safe implementation defaults. Stop for unresolved material decisions.
3. Requirements-quality gate: check WHAT/WHY, scope, non-goals, measurable acceptance, error/edge cases and canonical consistency. This is not code verification.
4. Plan HOW separately in one short active plan for non-trivial work. Cross-check requirement ↔ task ↔ contract/data model ↔ acceptance evidence; review dependency order, write ownership and applicable checks. Use independent `plan-checker` for material risk where available; otherwise disclose controller review.

## Implement and verify
5. Delegate selectively; one writer per overlapping path. Handoff goal, acceptance, canonical references, owned paths, constraints and expected evidence. No nested delegation. Controller integrates; keep unrelated work intact. Prefer simplest solution; use root-cause debugging.
6. Run project-defined engineering gates relevant to scope (format/lint/types, unit/integration/E2E, build, security and UI/design checks as applicable). Run independent reviews for material risk. Missing, skipped or failed required checks are not passes; report blockers. Do not weaken gates to pass.
7. Goal-backward verification: map each acceptance criterion to observed behavior or executed evidence, including relevant negative paths. Run project-required local demo/browser handoff; use synthetic data, no production changes. Only complete if all required criteria and gates pass.
8. Update the existing development plan/progress and affected canonical docs. Retain durable decisions; remove finished active plan. Report outcome, actual checks, demo evidence if applicable, risks and next action. No routine reports.

## Proportionality and boundaries
Small reversible changes may use a short inline plan and controller review; do not skip material gates. Documentation-only work: verify references/consistency, not unrelated builds or restarts. No commit, push, PR action, real deployment, production resource changes, destructive cleanup or secret exposure without explicit user authorization. Project-approved local operations must be bounded and documented. Read `.framework/DOCUMENTATION.md` and relevant skills when needed.
