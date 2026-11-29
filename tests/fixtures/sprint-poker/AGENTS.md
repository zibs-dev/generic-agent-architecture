# AGENTS.md — Sprint Poker Orchestration Authority

## Mission

Implement the smallest reliable, secure, elegant Planning Poker app satisfying `docs/PRODUCT.md` and `docs/NON_FUNCTIONAL.md`. Avoid speculative features, technology churn, and over-engineering.

## Canonical authority hierarchy

1. `docs/PRODUCT.md` + `docs/NON_FUNCTIONAL.md` — required observable behavior and constraints (WHAT and WHY).
2. `docs/ARCHITECTURE.md`, `docs/PROTOCOL.md`, `docs/DATA_MODEL.md`, `docs/DEPLOYMENT.md` — current implementation design (HOW).
3. `docs/TEST_STRATEGY.md`, `docs/DEVELOPMENT_PLAN.md` — validation and execution.
4. `decisions/*.md` and `docs/decisions/*.md` — durable decisions and tradeoffs.

If documents conflict, stop, identify the contradiction, and propose the smallest specific reconciliation. Do not silently reinterpret a product requirement.

## Execution rules

1. Work **one vertical slice** at a time, as sequenced in `docs/DEVELOPMENT_PLAN.md`; choose the smallest demonstrable behavior end-to-end.
2. Before planning non-trivial work, run a **clarification gate**: identify material ambiguities affecting behavior, risk, scope, or acceptance only. For small resolvable implementation decisions, record a default rather than blocking.
3. For non-trivial work, keep one short active plan in `docs/exec-plans/active/`. Separate WHAT/WHY, acceptance/edge cases and non-goals from HOW/implementation steps within that file. See the template; do not create a document bundle.
4. Run **requirements-quality review** before implementation: clarity, completeness, consistency, measurability, negative/error cases, and alignment with canonical docs. This does not validate working code.
5. Cross-check slice spec ↔ plan ↔ contracts ↔ data model ↔ existing behavior; report any mismatch before coding.
6. Implement a minimal vertical slice, with regression tests appropriate to risk. Prefer simple, explicit types and functions.
7. Root-cause-first debugging: reproduce, gather evidence, locate the failing boundary, test a focused hypothesis, fix cause, verify regression. Do not try serial ungrounded patches.
8. Delegate to subagents only where independent work reduces risk or time. Send minimum sufficient context (goal, criteria, canonical decisions, relevant files/diff), not full history. `AGENTS.md` remains the controller.
9. Review **goal-backward**: prove acceptance by user-observable evidence, not by code existence. Do not claim done until applicable gates pass.
10. Keep `docs/PROGRESS.md` as the single completion/progress record: feature outcomes, latest actual verification, unresolved risks and next action. Follow `docs/rules/documentation-rules.md`. On closure, preserve useful decisions/context in their canonical home and remove the finished working plan.
11. Do not push Git branches or tags, publish repository changes, or open/update pull requests on the user's behalf. The user handles Git pushes and remote review updates. Leave requested changes locally for review; do not commit unless explicitly requested. This preference supersedes earlier slice plans that included agent-driven pushes for CI verification.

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

## Documentation and completion

Keep documentation short and current. `docs/STRUCTURE.md` is the reading map. Requirements/contracts describe the product, `docs/DEVELOPMENT_PLAN.md` defines the roadmap, and `docs/PROGRESS.md` records delivery and verification. Update canonical documents only when their content changes. Create an ADR only for a durable architectural tradeoff, not automatically per slice.

Perform all required planning, reviews and checks, but record outcomes once. Do not generate separate per-slice security/design/test reports, completed-plan archives, handoff documents, workstream trackers or copied command logs. Agent handoffs/reviews belong in the conversation; persist only findings needed by the next agent. Read relevant context, not every historical document.

Finish with a short report: delivered behavior; actual test/review outcomes; Docker cleanup/restart, synthetic data and browser result with public local URL/demo steps; unresolved risks and next slice. Link progress instead of repeating the implementation history or file inventory. Documentation-only maintenance requires link/reference checks, not app tests or a Docker restart.
