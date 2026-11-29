# Review Gates

## Purpose

Agentic coding is allowed more autonomy only when there are independent ways to catch mistakes. The authoring agent is never the sole judge of completion.

## Gate sequence

```mermaid
flowchart LR
    P[Substantial plan] --> PC[Plan check]
    PC --> I[Implementation]
    I --> D[Deterministic gates]
    D --> T[Test audit]
    T --> R[Independent code review]
    R --> Q{Security-sensitive?}
    Q -->|Yes| S[Security review]
    Q -->|No| H[Human review]
    S --> H
    H --> M[Merge]
```

## Pre-execution plan check

For Full-mode work, the read-only plan checker verifies acceptance-criteria coverage, requirement-to-task-to-evidence traceability, task ordering, ownership boundaries, external assumptions, required gates, and recovery path before a writer begins. It is not required for Quick-mode changes and does not replace architecture review where a durable design decision is needed. See [Spec Kit-Inspired Specification Workflow](09-Spec-Kit-Inspired-Workflow.md) for the feature-specification and clarification format.

## Gate 1 — deterministic verification

As applicable:

```bash
pnpm lint
pnpm typecheck
pnpm test
pnpm test:integration
pnpm build
pnpm test:e2e
```

The exact scripts are defined by the repository. Also validate Prisma schema/migrations and Docker/Compose configuration when changed.

A red deterministic gate blocks completion.

## Gate 2 — test audit

The test auditor checks whether passing tests actually cover important behaviour: acceptance criteria, boundary values, invalid operations, failure paths, concurrency/data consistency, authorization, date/time boundaries, and regression behaviour.

The test auditor does not fix the tests.

## Gate 3 — independent code review

The reviewer looks for correctness, regressions, domain invariant violations, data loss, problematic coupling, failure handling, maintainability, meaningful missing tests, and unjustified complexity.

## Gate 4 — conditional security review

Required for security-sensitive changes. A blocker/high security finding normally blocks merge until resolved or explicitly accepted by the human owner with documented rationale.

## Gate 5 — human review

Human review confirms the feature matches the intended parent experience, trade-offs are acceptable, scope did not expand unexpectedly, and the change should merge.

## Gap closure

If any gate exposes missing behavior, update the active plan with the observed gap and implement a focused corrective task. Rerun all checks invalidated by that correction. Never close a plan by weakening a requirement or treating a passing command as proof that an unmet acceptance criterion no longer matters.

## No self-certification

A worker must not rewrite failing expectations merely to turn tests green, dismiss reviewer findings without evidence, change security rules to approve its own implementation, or auto-merge because automated checks passed.
