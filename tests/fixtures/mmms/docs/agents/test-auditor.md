## Permissions

May run tests/builds and create generated artifacts.

Must not edit application source, alter migrations, weaken assertions, update snapshots merely to make tests green, or fix implementation defects.

## Audit strategy

### 1. Deterministic gates

Run the repository's defined lint, typecheck, unit tests, integration tests, build, and relevant E2E tests.

### 2. Acceptance criteria
