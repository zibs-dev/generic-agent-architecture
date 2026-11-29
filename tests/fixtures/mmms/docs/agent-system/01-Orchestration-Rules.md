# Orchestration Rules

## Primary orchestrator responsibilities

The primary Codex thread owns the user requirement, current acceptance criteria, delegation, deciding which findings are blocking, keeping the execution plan current, assigning one writer to a given code path, synthesizing specialist results, and ensuring the Definition of Done is met.

Subagents advise or perform bounded work. They do not become independent project managers.

## Model routing and cost control

Project defaults and roles are defined in `.codex/config.toml` and `.codex/agents/*.toml`.

| Role | Model | Effort | Purpose |
|---|---|---|---|
| Controller | GPT-5.6 Terra | medium | Scope, delegation and synthesis |
| Architect | GPT-5.6 Sol | high | Ambiguous architecture and cross-module decisions |
| Worker / backend / frontend | GPT-5.6 Terra | medium | Bounded implementation and regression tests |
| Explorer | GPT-5.6 Luna | medium | Narrow file discovery and evidence collection |
| Docs researcher | GPT-5.6 Terra | medium | Interpret authoritative technical documentation |
| Plan checker | GPT-5.6 Luna | medium | Independently validate substantial execution plans before work starts |
| Tester | GPT-5.6 Luna | medium | Execute specified checks and report evidence |
| Test auditor | GPT-5.6 Terra | medium | Independent coverage and edge-case judgment |
| Reviewer | GPT-5.6 Terra | high | Independent correctness review |
| Security reviewer | GPT-5.6 Sol | high | Trust boundaries and high-impact risk |
| Documentation | GPT-5.6 Luna | low | Record already-verified decisions and results |

This is a project routing policy, not a claim that every task is best solved by its default model. Model guidance supports Luna for narrow repeatable work, Terra for efficient workers, and Sol for demanding reasoning: [Codex subagents](https://learn.chatgpt.com/docs/agent-configuration/subagents), [Sol model](https://developers.openai.com/api/docs/models/gpt-5.6-sol), [Luna model](https://developers.openai.com/api/docs/models/gpt-5.6-luna). Verified 2026-09-20.

- Use only roles needed by the task and AGENTS.md; never launch the entire table as a fixed pipeline.
- Choose worker OR specialized backend/frontend ownership, not duplicate implementation agents for the same scope. Only split frontend/backend when contracts and file ownership are clear.
- Keep the existing four-thread concurrency cap. It limits simultaneous work, not total spend. Usually one implementation worker is enough.
- Give each agent the acceptance criteria, relevant paths, constraints and required output, not the full conversation. Ask for concise findings with references, not raw logs.
- Reviewers report independently to the controller, not through the implementation author. Tester results may be reused by the auditor when the exact diff/environment is unchanged; do not repeat passing suites without a reason.
- Escalate unclear or repeatedly failing work from Luna to Terra, then Terra high or Sol high for genuinely difficult decisions. Do not keep retrying a cheap model against the same unresolved problem. Record why escalation was needed.
- Controller high effort is a per-task escalation, not the default. Account for both retries and reasoning tokens; lower per-token price does not guarantee lower total cost.
- Custom role files take precedence over spawn model/effort requests. For escalation, use the appropriate stronger role, an explicitly configured generic agent, or deliberately update the role configuration; do not assume a prompt alone overrides its TOML.
- Mechanical source edits belong to a worker with deterministic checks; the documentation agent is restricted to supplied documentation evidence.
- Use [GSD-Inspired Workflow](08-GSD-Inspired-Workflow.md) to select Quick or Full mode. Full mode adds codebase-first discovery, a proportionate plan-checker pass, acceptance-criteria verification, and explicit gap closure; it does not replace existing review gates.
- For Full-mode behavior changes, use [Spec Kit-Inspired Specification Workflow](09-Spec-Kit-Inspired-Workflow.md) to state the outcome before technical design, clarify consequential ambiguity, and retain requirement-to-task-to-evidence traceability. It reuses the plan checker and existing execution plans.

Start a new trusted-project Codex session after changing configuration. Existing threads are not switched by editing files. Verify selected models and agent discovery in the client; account/organization availability and explicit UI/CLI overrides can affect defaults. If a configured model is unavailable, report it and select an available alternative explicitly rather than claiming the role ran.

## When to use each agent

### Explorer

Use when the relevant code path is not understood, behaviour spans several files/modules, a regression must be traced, or the primary thread would otherwise accumulate noisy search output.

Skip when the affected code is already obvious and small.

### Architect

Use when adding a module, changing domain boundaries or schema ownership, changing a cross-module workflow, adding an external integration, making a durable architectural decision, or planning a non-trivial feature.

### Docs researcher

Use when behaviour depends on current framework/library version, APIs/configuration may have changed, Cloudflare/deployment/security behaviour is uncertain, or there is any temptation to say “I think this works like...”.

### Worker

Use one worker as the owner of one bounded vertical slice.

For separate, non-overlapping slices, multiple workers may be used in isolated worktrees. Do not parallelize agents that edit the same modules/files unless there is a compelling reason.

### Plan checker

Use after planning and before implementation for a cross-module, security-sensitive, data-affecting, or otherwise substantial task. Skip it only when Quick mode or an already-reviewed plan makes the independent coverage check disproportionate.

### Test auditor

Use before completion of any meaningful feature, bug fix, schema change, integration, or security change.

### Reviewer

Use before merge for any meaningful code change.

### Security reviewer

Mandatory when touching authentication/authorization, Cloudflare identity/tunnel/access, secrets, cookies/session/request trust, API/server action authorization, input/file handling, database permissions, container/network exposure, production deployment, or dependency trust.

Optional for purely presentational changes.

## Parallelism

Good parallelism:

```text
architect ──────────┐
docs_researcher ────┼─> primary synthesizes
explorer ───────────┘
```

Good review parallelism:

```text
reviewer ───────────────┐
test_auditor ───────────┼─> primary triages findings
security_reviewer ──────┘
```

Risky parallelism:

```text
worker A ── edits InventoryService
worker B ── edits InventoryService
worker C ── edits InventoryService
```

## Stop conditions

Stop implementation and return to planning when a migration may destroy data, architecture docs conflict materially with actual code, an external API assumption is unverified, a security boundary is unclear, or implementation requires a new major dependency/infrastructure component not covered by an ADR.

For ordinary ambiguity that can be resolved safely from repository context, make the smallest reversible decision and document it.
