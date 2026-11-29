# Test Strategy and Release Gates

## Quality gates per PR

1. Formatting, ESLint, TypeScript no-error typecheck.
2. Vitest unit tests for voting math, eligibility, role transitions, serialization, security.
3. Cloudflare Workers/Durable Objects integration tests using official Worker test tooling and realistic DO state.
4. Production build and Playwright E2E covering happy path and at least core authorization/refresh cases.
5. Review against acceptance criteria and dependency vulnerabilities.
6. After applicable checks pass, perform the local Docker browser handoff described in `docs/deployment/LOCAL_DEVELOPMENT.md`: prune, rebuild/restart, prepare applicable synthetic fixtures, verify the running slice, and open/leave the app available in the browser. Record actual commands, outcomes, and the localhost URL. This is additional acceptance evidence, not a replacement for automated gates or deployed Cloudflare/geographic checks.

