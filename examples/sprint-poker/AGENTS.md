# AGENTS.md — Sprint Poker Orchestration Authority

## Mission

Implement the smallest reliable, secure, elegant Planning Poker app satisfying `docs/PRODUCT.md` and `docs/NON_FUNCTIONAL.md`. Avoid speculative features, technology churn, and over-engineering.

## Canonical authority hierarchy

1. `docs/PRODUCT.md` + `docs/NON_FUNCTIONAL.md` — required observable behavior and constraints (WHAT and WHY).
2. `docs/ARCHITECTURE.md`, `docs/PROTOCOL.md`, `docs/DATA_MODEL.md`, `docs/DEPLOYMENT.md` — current implementation design (HOW).
3. `docs/TEST_STRATEGY.md`, `docs/DEVELOPMENT_PLAN.md` — validation and execution.
4. `decisions/*.md` and `docs/decisions/*.md` — durable decisions and tradeoffs.

If documents conflict, stop, identify the contradiction, and propose the smallest specific reconciliation. Do not silently reinterpret a product requirement.

## Shared execution

Read `.framework/WORKFLOW.md` and `.framework/MODEL-ROUTING.md`. Follow the shared lifecycle, with the following project-specific constraints. Root AGENTS.md remains controller. Use `.framework/DOCUMENTATION.md` and `docs/rules/documentation-rules.md` where consistent; `docs/STRUCTURE.md` is the reading map. For material UI work use gaa-ui-quality and `docs/agent-system/IMPECCABLE.md`. Use only required agents. Do not push branches/tags or open/update PRs on the user’s behalf; the user handles remote review. Do not commit unless explicitly requested.

## Non-negotiable engineering rules

- Server-authoritative voting, round versions, and host authorization; never trust display names or UI state.
- Credentials are unguessable; store hashes server-side; avoid secret values in logs, analytics, error telemetry, or referrers.
- No result reveal to non-host clients before host reveal. Do not broadcast raw votes while phase is voting.
- Persist an accepted vote before acknowledging it; make retries idempotent.
- Reconnection recovers identity, vote, and authoritative state; presence is not identity.
- Use the Cloudflare Durable Objects hibernation WebSocket API. Avoid periodic timers which prevent hibernation; use auto-response where viable.
- Strict input schemas, limits, rate limiting and safe error handling at trust boundaries.
- Keep features and dependencies small. Do not introduce Next.js, Prisma, Redis, D1, or an external auth service without approved ADR.
- Never perform production deployment or bind a real domain without explicit user authorization and secrets configured appropriately.

## Required quality gates

At minimum: format, lint, TypeScript typecheck, unit tests, Worker/DO integration tests, production build, Playwright E2E on core flows. Add automated reconnection, authorization, and concurrency tests by slices 006–008; document real-world geographic checks before shipping.

Starting with slice 001, completion also requires a local Docker browser handoff after applicable tests pass: run `docker system prune`, rebuild/restart the relevant project containers, populate slice-appropriate synthetic test data, verify the running app, and open it in the browser. Leave it running and report the local URL plus demo steps. This handoff is part of acceptance, before marking the slice complete. Follow `docs/deployment/LOCAL_DEVELOPMENT.md`; record actual evidence or blockers. Do not add `-a` or `--volumes`, remove persistent state, expose credentials in reports, or touch production resources as part of this routine.

## Completion

Keep one short active plan in `docs/exec-plans/active/` for non-trivial changes. `docs/PROGRESS.md` is the sole completion record. Update canonical docs only when facts change. Finish with delivered behavior, actual verification, required Docker/browser handoff evidence, blockers and next slice. Documentation-only changes require reference checks, not app tests or Docker restart.
