---
name: mingming-quality-gate
description: Use before Codex declares a Ming Ming Management System coding task complete, before merge/release, or when reviewing a proposed change. Run and report the appropriate type, lint, unit, integration, end-to-end, build, security, architecture-boundary, migration, and childcare-safety checks; never hide failing checks.
---

# Ming Ming Quality Gate

Do not say work is complete until the applicable checks have been run or a concrete reason is given for each check that could not run.

## 1. Diff review

Inspect the complete diff and check:

- Does the change implement only the requested scope?
- Is the owning module correct?
- Did framework/infrastructure concerns leak into domain/application code?
- Was a new dependency or abstraction added without a current need?
- Are naming and error paths understandable?
- Are secrets, tokens, real email addresses or sensitive sample data present?

## 2. Static checks

Run the repository's canonical commands. Expected baseline:

```bash
pnpm typecheck
pnpm lint
```

Do not add `@ts-ignore`, `eslint-disable`, unsafe casts or `any` merely to make checks pass unless the reason is technically necessary and documented.

## 3. Tests

Run focused tests first, then the full applicable suite:

```bash
pnpm test
```

For UI, auth, routing, or complete user-journey changes, run relevant Playwright tests.

For database behavior, run integration tests against a real test PostgreSQL instance when repository tooling provides it.

## 4. Production build

Run:

```bash
pnpm build
```

A development server working is not a substitute for a successful production build.

## 5. Database/migration gate

If schema changed:

- migration exists,
- generated SQL reviewed,
- destructive changes explicitly called out,
- integration test passes,
- production backup/restore implications considered.

## 6. Identity/security gate

For auth or production-boundary changes verify:

- invalid/missing Cloudflare Access JWT rejected,
- issuer and audience validated,
- verified email maps to enabled application user,
- no raw header trust,
- no production development bypass,
- no public database exposure introduced,
- no secret appears in logs/client bundle/repository.

## 7. Inventory gate

For inventory mutations verify:

- transactionality,
- non-negative quantity rule,
- movement/audit history,
- idempotency where retry is possible,
- correct aggregation of archived/outgrown/expired states.

## 8. Notification gate

For reminders/jobs verify:

- stable dedupe key,
- retry behavior,
- restart behavior,
- reschedule/cancel behavior,
- timezone behavior,
- no duplicate user notification under normal retry.

## 9. Childcare safety gate

For childcare/health changes invoke/read `mingming-childcare-domain` and verify:

- no unsupported medical advice,
- no age-only forced clothing fit conclusion,
- sourced/configurable rules where appropriate,
- parent confirmation for outgrown clothing,
- user-entered health data is not expanded beyond need.

## 10. Completion report

Report succinctly:

1. what changed,
2. checks actually run and their result,
3. migrations/dependencies added,
4. any known limitation or follow-up,
5. any architecture/documentation change.

Never describe an unrun check as passing.
