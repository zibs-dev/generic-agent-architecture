---
name: sprint-poker-engineering
description: Apply Sprint Poker's bounded vertical slice implementation and Durable Object correctness rules.
---
# Sprint Poker engineering

1. Read `AGENTS.md` and affected canonical docs.
2. Separate WHAT/WHY slice spec from HOW implementation plan.
3. Enforce one authoritative room coordinator, current round version, host-only privileged mutations, private votes and durable acknowledgments.
4. For WebSockets, reconcile full state on reconnection; never assume client cache is authoritative.
5. Prefer the smallest change and test actual edge cases. Keep one brief active plan; consolidate completion in `docs/PROGRESS.md` and remove the finished plan. Update contracts only when behavior changes; follow `docs/rules/documentation-rules.md`.
