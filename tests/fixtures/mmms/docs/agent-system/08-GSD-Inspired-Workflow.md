# GSD-Inspired Workflow

## Purpose

This project borrows the useful parts of GSD Core's context-engineering workflow without installing a second orchestration framework or duplicating its state tree. The repository's existing plans, workstreams, ADRs, quality gates, and human merge authority remain canonical.

The operating loop is:

```text
classify -> discover -> research if uncertain -> plan -> check plan
-> execute bounded task -> deterministic gates -> verify outcome
-> review -> fix through a gap-closure plan when needed -> human merge
```

No stage is a ceremony requirement. Use the lightest mode that still makes the change safe and verifiable.

## Operating Modes

### Quick mode

Use Quick mode for a small, reversible change with an obvious code path, no schema/architecture/security boundary change, and a narrow deterministic check. The controller records the goal, changed path, and check in the final handoff. It does not require a separate execution plan or plan-checker pass.

Examples: correcting a typo, updating a single assertion, or changing non-behavioural copy.

### Full mode

Use Full mode for a vertical slice, meaningful bug fix, cross-module refactor, persistent-data change, external integration, security-sensitive change, or any request that needs a durable handoff. It requires an execution plan and follows the full loop.

The controller may ask a short focused question only when a product, safety, or irreversible decision cannot be safely inferred from repository evidence. Otherwise, start with codebase evidence and state the assumption in the plan.

## Full-Mode Protocol

### 1. Rehydrate trusted state

At the start of a fresh session or resumed task, read the active plan, affected workstream, relevant requirements/rules/ADRs, current `git status`, and the smallest relevant code path. Do not resume from chat history alone.

### 2. Discover and research

Use `explorer` to map unfamiliar paths. Use `docs_researcher` only for externally version-sensitive or uncertain behavior. Capture facts, sources, and unresolved decisions in the plan; do not paste raw exploration logs into persistent state.

### 3. Plan and check

The controller or `architect` produces a bounded plan containing goal, acceptance criteria, non-goals, owned paths/modules, invariants, task order, risks, and verification evidence.

Use `plan_checker` before implementation when the plan is cross-module, security-sensitive, data-affecting, or otherwise substantial. The checker is an inexpensive independent coverage pass, not an architect replacement. Resolve blocker/high findings before assigning a writer.

### 4. Execute atomic tasks

Each task handoff must state:

- goal and acceptance criteria;
- owned paths and prohibited paths;
- supplied evidence and durable decisions;
- required skills and quality checks;
- stop conditions and the next action if blocked.

One writer owns a code path at a time. Parallelize only independent read/research/review work or isolated writers with no overlapping files/contracts. Do not auto-commit, merge, or deploy.

### 5. Verify the outcome, not just commands

The controller and `test_auditor` trace every acceptance criterion to observable behavior and evidence. Deterministic gates are necessary but cannot substitute for that mapping. Use the existing `reviewer` and conditional `security_reviewer` afterward; they remain independent of the writer.

### 6. Close gaps deliberately

If verification or review fails, record the concrete missing behavior, evidence, and likely owner in the active plan. Fix it through a small gap-closure task, then rerun only the checks invalidated by the fix plus any mandatory release gates. Do not repeatedly patch symptoms, downgrade expectations, or mark the plan complete with an unaddressed blocker.

### 7. Close or hand off

Move a completed plan only after acceptance criteria and required gates are evidenced. If work pauses, leave a concise handoff with completed work, decisions, remaining tasks, risks, and the next action. Update the workstream only for durable capability or decision changes.

## Cost Controls

- Do not run research, plan checking, architecture, and every reviewer for routine changes.
- Reuse exact deterministic evidence when the diff and environment have not changed.
- Escalate a failed or ambiguous task once with better context/model capability; do not keep spending on repeated blind retries.
- Prefer one capable vertical-slice writer over frontend/backend split ownership unless the contract is genuinely independent.
- Keep subagent prompts narrow and artifact-backed so every new context starts with the evidence it needs, not the entire conversation.

## Capability Mapping

| GSD-style capability | Ming Ming implementation |
|---|---|
| Context rehydration | Active plans, workstreams, ADRs, `git status`, and narrow codebase discovery |
| Research before planning | Selective `docs_researcher` with authoritative-source evidence |
| Plan checking | Read-only `plan_checker` before substantial execution |
| Atomic execution | Single-owner worker tasks with explicit ownership and stop conditions |
| Verification | Existing deterministic gates plus test-auditor acceptance-criteria traceability |
| Gap closure | Small plan update/task followed by proportionate rerun of invalidated gates |
| Resumability | Repository-backed plans and handoffs, never chat-only state |

## Non-Goals

- Do not install GSD Core, introduce a second command namespace, or duplicate planning state under `.gsd/`.
- Do not auto-advance across a human product/safety decision, auto-commit, auto-merge, or auto-deploy.
- Do not turn all work into a multi-agent pipeline or weaken AGENTS.md, review gates, security rules, or quality gates.
