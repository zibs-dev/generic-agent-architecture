---
name: sprint-poker-quality-gate
description: Review and verify a Sprint Poker slice before completion or merge.
---
# Quality gate

Review complete diff and scope. Run configured format, lint, typecheck, unit/integration tests, build and relevant Playwright E2E. If a command doesn't exist yet, report it honestly; do not claim a pass. Focus security tests on host capabilities, vote secrecy, malformed events, late joins, room expiry, and rejoin credentials. Record one concise verification summary in `docs/PROGRESS.md`; keep only unfinished issues in the active plan. Return review findings in the conversation, not separate report files. Follow `docs/rules/documentation-rules.md`.
