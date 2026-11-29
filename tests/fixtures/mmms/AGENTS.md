# Ming Ming Management System — Codex Instructions

## Mission

Build a simple, secure, maintainable, mobile-first management system that helps two parents track Ming Ming's inventory, clothing sizes, appointments, reminders, and related childcare resources.

Prefer the smallest architecture that satisfies the requirements. Do not introduce complexity for hypothetical scale.

## Read before significant work

Read the documents relevant to the task:

- `docs/product/` — product requirements;
- `docs/architecture/` — architecture, ERDs, module boundaries, and technology decisions;
- `docs/deployment/` — NAS and Cloudflare deployment;
- `docs/rules/` — engineering, domain, UI, security, testing, Git, and documentation rules;
- `docs/decisions/` — accepted Architecture Decision Records;
- `docs/exec-plans/active/` — active implementation plans;
- `docs/workstreams/` — current persistent workstream state.

Use the existing project skills when applicable:

- `mingming-engineering`;
- `mingming-childcare-domain`;
- `mingming-quality-gate`.
- `systematic-debugging`. 

### Systematic debugging 

Use `systematic-debugging` when encountering a bug, failing test, build failure, integration failure, performance problem, or other unexpected technical behaviour.

Do not guess-and-patch. 

Before proposing or implementing a fix: 
1. reproduce the problem when feasible; 
2. read and preserve the relevant error evidence; 
3. inspect recent changes and relevant configuration; 
4. trace the failure across component boundaries when necessary; 
5. identify the most likely root cause; 
6. form a specific hypothesis and test it with the smallest useful change. 

Fix the identified root cause rather than only masking the symptom. 

For bug fixes, add a regression test when practical and demonstrate that it fails before the fix and passes afterward. 

After the fix, run all applicable project quality gates. 

If multiple attempted fixes fail, stop adding patches and reconsider the assumptions, root cause, or architecture before continuing. 

Do not persist transient debugging logs, speculative hypotheses, or command dumps as project state. Record only durable findings or decisions that remain relevant after the issue is resolved.

## Engineering principles

Apply OOP, SOLID, KISS, DRY, YAGNI, separation of concerns, dependency inversion, explicit domain boundaries, and secure defaults.

These principles are constraints, not goals in isolation. Do not create abstractions, classes, repositories, services, factories, interfaces, or patterns without a concrete reason.

## Architecture

The application is a modular monolith.

Keep business rules independent from React, Next.js, Prisma, Cloudflare, SMTP, and other infrastructure.

The major modules are:

- Identity;
- Baby Profile;
- Inventory;
- Appointments;
- Notifications;
- Audit.

Do not introduce microservices, Redis, Kubernetes, GraphQL, a separate backend application, or another database without an accepted ADR.

## Agent delegation

For non-trivial work:

1. use `explorer` when the relevant code path is not already understood;
2. use `architect` before meaningful architectural or cross-module changes;
3. use `docs_researcher` when framework/API/version behaviour is uncertain;
4. use `worker` for implementation;
5. run deterministic quality gates;
6. use `test_auditor`;
7. use `reviewer`;
8. use `security_reviewer` when the change is security-sensitive;
9. resolve all blocking findings before declaring completion.

Parallelize read-heavy independent work. Avoid parallel agents editing the same code paths.

### Delegated agent context

Give delegated agents the smallest sufficient context required to perform their role well.

Prefer providing:

- the current slice or task goal;
- relevant acceptance criteria;
- the applicable execution-plan section;
- relevant canonical project documentation and accepted decisions;
- the specific code paths, diff, test failures, or evidence needed for the task.

Do not pass the full controller conversation, unrelated project history, raw chain-of-thought, discarded hypotheses, transient debugging noise, or large unrelated file sets merely because they are available.

Delegated agents may inspect additional repository context when required to complete their task correctly.

Independent review agents should receive enough authoritative context to judge the change without being primed by the implementation agent's reasoning or conclusions.


## Evidence rule

Do not guess current framework, library, Cloudflare, database, browser, or security behaviour.

If behaviour may depend on version or current documentation, verify it using authoritative documentation or an approved documentation tool and record material decisions.

For childcare and medical matters, never invent recommendations, dosage, treatment, milestones, or safety rules.

## Persistent state

Do not use chat history as the project's source of truth.

For non-trivial work:

- create/update an execution plan in `docs/exec-plans/`;
- record stable architectural decisions in `docs/decisions/`;
- update the affected workstream in `docs/workstreams/`;
- move completed execution plans to `docs/exec-plans/completed/`.

Do not store raw chain-of-thought, command dumps, or transient debugging noise as project state.

## Definition of done

A task is not complete merely because code was generated.

As applicable, require:

- acceptance criteria satisfied;
- lint passes;
- typecheck passes;
- unit tests pass;
- integration tests pass;
- build passes;
- relevant end-to-end tests pass;
- database migrations reviewed;
- `test_auditor` has no blocking finding;
- `reviewer` has no blocking finding;
- security-sensitive work passes `security_reviewer`;
- documentation/state is updated.

Humans retain final authority for merge and production deployment.

## Code Review Rules

Flag incorrect behaviour or regressions, broken domain invariants, unnecessary coupling across modules, unsafe authentication/authorization assumptions, missing input validation, unhandled failure paths, concurrency/data consistency defects, silent data loss, missing tests for important behaviour, childcare logic presented as medical fact without an authoritative source, and complexity that violates KISS/YAGNI.

Do not block on formatting or stylistic preferences already enforced by tooling.

### Impeccable

Impeccable is the project's UI/UX design skill.

Use Impeccable only when a vertical slice adds or materially changes user-facing UI/UX.

For applicable UI work:
- use Impeccable for relevant design shaping before implementation when UX decisions are required;
- use its design guidance during implementation;
- run applicable Impeccable audit, hardening, critique, polish, and deterministic checks before completing the slice;
- treat accessibility, usability, responsiveness, and functional findings as quality issues;
- treat purely aesthetic recommendations as advisory unless required by DESIGN.md or the slice acceptance criteria.

Do not invoke Impeccable for backend-only, infrastructure-only, data-only, configuration-only, or other non-UI changes.

Impeccable does not replace the normal agents, tests, Definition of Done, or project quality gates.

DESIGN.md is the durable source of truth for the visual/design system.

PRODUCT.md used by Impeccable is derived design context only. It must not override or compete with canonical Ming Ming requirements, architecture, plans, or other project documentation.

<!-- BEGIN:nextjs-agent-rules -->

## This is NOT the Next.js you know

This version has breaking changes — APIs, conventions, and file structure may all differ from your training data. Read the relevant guide in `node_modules/next/dist/docs/` (resolved from this file's directory; in monorepos the `next` package may not be visible from the repo root) before writing any code. Heed deprecation notices.

This block is written and re-added by `next dev` — verify at `node_modules/next/dist/server/lib/generate-agent-files.js`. Removing it from a diff only re-creates the uncommitted change; committing it with your work keeps the tree clean.

<!-- END:nextjs-agent-rules -->
