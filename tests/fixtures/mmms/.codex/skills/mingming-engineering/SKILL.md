---
name: mingming-engineering
description: Use when Codex implements, refactors, debugs, or reviews application code in the Ming Ming Management System repository, especially inventory, baby profile, appointments, notifications, identity, persistence, UI, Docker, or cross-module architecture changes. Enforce the repository's modular-monolith architecture, OOP/SOLID/KISS/DRY principles, explicit boundaries, and test-first quality workflow.
---

# Ming Ming Engineering

Read `AGENTS.md` and `ARCHITECTURE.md` before changing code. Read the relevant phase in `IMPLEMENTATION_PLAN.md`.

## Work in vertical slices

Implement one user-visible or domain behavior at a time:

1. Identify the module that owns the behavior.
2. Define or update the domain invariant.
3. Define the application use case and ports it needs.
4. Write focused tests for the behavior and failure cases.
5. Implement infrastructure adapters only after the port is clear.
6. Add the presentation layer last.
7. Run the quality gate.
8. Review the diff for unnecessary abstraction and boundary leaks.

Do not implement adjacent roadmap items merely because they are easy.

## Dependency direction

Preserve:

```text
presentation -> application -> domain
                         ^
                         |
                  infrastructure
```

The domain layer must remain framework-agnostic.

Do not import into domain/application code:

- React or Next.js presentation APIs,
- Prisma generated types as domain models,
- Cloudflare request headers,
- SMTP clients,
- pg-boss job objects.

Translate at adapters/boundaries.

## OOP and SOLID

Use objects/classes when they protect a real invariant or behavior. Good candidates include value objects, policies, aggregates and domain services.

Do not create classes for passive DTOs, one-line wrappers, or speculative extensibility.

Apply SOLID pragmatically:

- one reason to change at the module/class level,
- dependency inversion at external boundaries,
- narrow interfaces driven by consumers,
- behavior substitutability,
- avoid inheritance when composition is simpler.

## KISS / DRY rules

- Prefer explicit code to clever generic frameworks.
- Duplicate a tiny amount of code before inventing a false abstraction.
- Extract shared behavior once two or more cases prove the same concept.
- Do not add Redis, GraphQL, microservices, CQRS frameworks, event buses, or a client state library without an approved architecture decision.

## Inventory invariants

- Mutations are transactional.
- Normal operations cannot produce negative stock.
- Preserve immutable stock movement history.
- Archive/outgrown/donated stock stays auditable.
- Aggregate quantities from active/usable stock according to explicit rules.
- Require a reason for manual corrective adjustments.

## Date/time rules

- Persist instants consistently.
- Treat the household display timezone explicitly.
- Do not compare appointment dates using ad-hoc string logic.
- Make reminder scheduling idempotent.

## Input and errors

- Validate all browser/form/environment/job inputs at the boundary.
- Return typed application errors for expected failures.
- Do not leak database/internal errors directly to the UI.
- Log enough structured context to diagnose failures without logging secrets or sensitive notes unnecessarily.

## Database changes

For every schema change:

1. Update Prisma schema.
2. Create a migration.
3. Review generated SQL for destructive behavior.
4. Add/update integration tests.
5. Confirm backup/rollback implications for production changes.

Never use a manual production schema edit as the implementation.

## UI rules

- Mobile first.
- Keep the main stock flow fast and obvious.
- Prefer server-rendered/server-owned data over unnecessary client global state.
- Use accessible semantic controls.
- Show explicit loading, empty, success and error states.
- Keep destructive actions visually distinct and intentional.

## Completion

Before reporting completion, use the `mingming-quality-gate` skill and provide the commands/tests actually run plus any known limitations.
