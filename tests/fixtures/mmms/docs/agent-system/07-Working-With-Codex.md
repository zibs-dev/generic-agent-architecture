# Working With Codex — Practical Beginner Workflow

## 1. Start with an outcome, not implementation instructions

Good:

> Implement the first inventory vertical slice: a parent can create a basic inventory item and see it on the stock list. Use the current requirements and architecture. Do not add clothing variants yet.

Avoid:

> Create five controllers, three repositories and these twelve files...

Let the architecture guide implementation rather than prescribing code before exploration.

## 2. Choose the right operating mode

Use Quick mode for a small, reversible change with an obvious path. Use Full mode for a meaningful feature, bug, data change, integration, or security-sensitive task. Full mode starts from repository evidence, states what behavior must change before deciding how, checks a substantial plan before implementation, and closes any discovered gap deliberately. See [GSD-Inspired Workflow](08-GSD-Inspired-Workflow.md) and [Spec Kit-Inspired Specification Workflow](09-Spec-Kit-Inspired-Workflow.md).

## 3. Ask for bounded delegation on non-trivial work

Example:

> Use the explorer to map the relevant code, the architect to produce the smallest design, and the docs researcher for any current Next.js/Prisma behaviour you are unsure about. Create/update the execution plan before implementation. Then use one worker to implement the first vertical slice.

## 4. Make the execution plan the task checkpoint

Before the worker begins, confirm the plan contains:

- goal;
- non-goals;
- acceptance criteria;
- affected modules;
- invariants;
- tests;
- risks;
- security implications.

For a Full-mode behavior change, also confirm its feature specification has requirement IDs, success/failure scenarios, non-goals, consequential open decisions, and task-to-evidence traceability.

This is where you, as product owner, should intervene if Codex misunderstood the feature.

## 5. Let one writer own a vertical slice

For most Ming Ming features, one worker should implement UI + application + domain + persistence changes belonging to that slice.

This is simpler than coordinating separate frontend/backend writer agents.

## 6. Verify deterministically

Do not accept “the code looks correct”. Require actual repository commands to pass.

## 7. Review independently

Example review prompt:

> Review this change before merge. Run the test auditor and reviewer in parallel. If the diff touches identity, Cloudflare, secrets, public endpoints, database permissions, or deployment, also run the security reviewer. Wait for all results, then summarize blockers with file references. Do not let reviewer agents modify the code.

## 8. Close gaps deliberately

The reviewer/test/security agent reports findings. The worker fixes them. Then rerun the relevant gates.

This keeps maker/checker roles separate. Record the failed acceptance criterion in the active plan, make a focused fix, and rerun checks invalidated by that fix.

## 9. Update persistent state

At completion:

- mark/move the execution plan;
- update the workstream;
- create/update ADRs if a durable architecture decision changed;
- update product/architecture docs if behaviour changed.

## 10. Human merge

Read the final summary and inspect the diff. Merge only when the behaviour matches what you want.

## 11. Production is a separate decision

A merged change is not automatically deployed. Production deployment should have its own explicit approval, backup/migration check, health check, and rollback plan.

## Example first phases

### Phase A — repository/bootstrap

Use architect + docs researcher, then worker, reviewer and test auditor.

### Phase B — inventory basic vertical slice

Use explorer if needed + architect + worker + test auditor + reviewer.

### Phase C — clothing variants/size advisory

Use architect + childcare skill + worker + test auditor + reviewer. Verify any external size-guide source before relying on it.

### Phase D — Cloudflare production identity

Use architect + docs researcher + worker + test auditor + reviewer + mandatory security reviewer.

## Token/cost discipline

Do not spawn every agent for every typo.

Use specialists when they create independent value. Parallel subagents consume additional model/tool work, so the right question is not “can I delegate this?” but “will independent context or independent verification materially improve this task?”.
