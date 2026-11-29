# Shared execution workflow

Root `AGENTS.md` and its canonical references own project decisions, role selection, gate commands, documentation, and handoff. This workflow supplies shared checkpoints. Use the project's procedure to satisfy each checkpoint and keep every applicable mandatory gate. Escalate actual conflicts to the controller.

## Before coding
1. Select one bounded vertical slice (or approved maintenance task). Read only relevant canonical docs and inspect existing behavior. Identify applicable skills and risks. Use the project's engineering and verification skills. Where the integration calls for both project and GAA skills, apply the shared guidance as a cross-check in the same workflow and reuse evidence from the same scope and environment.
2. Clarification gate: resolve material ambiguity in outcome, scope, constraints, risk or acceptance; record safe implementation defaults. Stop for unresolved material decisions.
3. Requirements-quality gate: check WHAT/WHY, scope, non-goals, measurable acceptance, error/edge cases and canonical consistency. This is not code verification.
4. Plan HOW separately in one short active plan for non-trivial work. Cross-check requirement ↔ task ↔ contract/data model ↔ acceptance evidence; review dependency order, write ownership and applicable checks. For material risk use the project-designated independent plan checker, or the shared `plan-checker` if the project uses the shared role pool. If no independent reviewer is available, disclose controller review and any unmet gate.

## Implement and verify
5. Delegate selectively; one writer per overlapping path. Handoff goal, acceptance, canonical references, owned paths, constraints and expected evidence. No nested delegation. Controller integrates; keep unrelated work intact. Prefer simplest solution; use root-cause debugging.
6. Map each applicable gate to the project command or independent review responsibility that satisfies it. Run the gates and record the results. The implementation owner fixes blocking findings. Rerun impacted checks and obtain independent confirmation of those findings against the final diff before closing the gate. Reuse evidence where its inputs and environment are unchanged. Missing, skipped or failed required checks are not passes.
7. Goal-backward verification: map each acceptance criterion to observed behavior or executed evidence, including relevant negative paths. Run project-required local demo/browser handoff; use synthetic data, no production changes. Only complete if all required criteria and gates pass.
8. Update the existing development plan/progress and affected canonical docs. Retain durable decisions and close the active plan according to the project's archival policy. Report outcome, actual checks, demo evidence if applicable, risks and next action. No routine reports.

## Proportionality and boundaries
Use project risk triggers and mandatory gates. Where the project leaves review selection open, route authorization and other security-boundary changes to an independent security reviewer. Route persistent data integrity, migrations, concurrency and external contracts to independent correctness review. Use independent test audit for material acceptance risk. Record applicable responsibilities in the active plan. Combine reviews only when project policy permits it and the independent reviewer covers each required responsibility.

Small reversible changes may use a short inline plan and controller review; do not skip material gates. Documentation-only work: verify references/consistency, not unrelated builds or restarts. No commit, push, PR action, real deployment, production resource changes, destructive cleanup or secret exposure without explicit user authorization. Project-approved local operations must be bounded and documented. Read `.framework/DOCUMENTATION.md` and relevant skills when needed.
