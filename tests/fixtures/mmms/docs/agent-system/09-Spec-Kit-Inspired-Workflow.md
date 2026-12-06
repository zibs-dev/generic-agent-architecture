# Spec Kit-Inspired Specification Workflow

## Purpose

This project adopts GitHub Spec Kit's strongest practices: specify the user/system outcome before technical design, clarify consequential ambiguity early, trace requirements through tasks and evidence, analyze artifacts for drift, and converge implementation against the specification.

`AGENTS.md`, the rules, accepted ADRs, and canonical product documentation are this repository's constitution. Existing execution plans and workstreams remain the only task state. Do not install Spec Kit, create `.specify/`, or duplicate specifications and templates.

## When It Applies

Use this workflow for Full-mode product features, meaningful behavior changes, cross-module work, data changes, integrations, and security-sensitive changes. It is unnecessary for Quick-mode mechanical changes with an obvious outcome.

For an existing codebase, write a specification only for the requested change. Do not attempt to retroactively specify unrelated behavior.

## Feature Specification

Before technical planning, add a concise **Feature specification** section to the active execution plan. It must express the what and why, not implementation choices:

- **Outcome:** the user or system result to create;
- **Requirements:** stable `R1`, `R2`, and so on, each independently testable;
- **Scenarios:** observable success and important failure/edge cases;
- **Success criteria:** concrete evidence that proves the outcome;
- **Constraints:** applicable product, domain, privacy, security, accessibility, and compatibility boundaries;
- **Out of scope:** nearby work that must not be pulled in;
- **Open decisions:** only questions whose answer changes behavior, safety, cost, data shape, or irreversible work.

Use canonical requirements by reference where possible. Do not duplicate them merely to make a template look complete.

## Clarify Before Planning

Start codebase-first. Ask the product owner only focused questions that block a safe behavior decision; do not ask speculative technical-stack questions that belong in planning. Record the answer, assumption, or deliberate deferral in the specification.

If a material requirement remains unresolved, stop before implementation. If the ambiguity is safely reversible and bounded, document the assumption and proceed.

## Plan, Tasks, and Traceability

The technical plan explains how the specification will be achieved. Break it into small ordered tasks with a single owner. Each task records its covered requirement IDs and its proof.

| Task | Covers | Owner | Verification |
|---|---|---|---|
| Validate server input | R1, R3 | worker | unit and integration failure cases |
| Persist an authorized change | R1, R2 | worker | transaction and audit integration test |
| Present the parent flow | R1 | frontend/worker | mobile browser scenario |

The table is illustrative. Keep a task only when it represents real work. A task without a requirement or a requirement without a task is a drift signal for the plan checker.

## Analyze Before Execution

For substantial Full-mode work, `plan_checker` performs a read-only specification/plan/task analysis before implementation. It checks:

- requirements and scenarios are complete enough to plan;
- technical choices do not contradict product constraints or ADRs;
- every requirement has task and verification coverage;
- tasks are ordered safely and have clear ownership;
- no task introduces unapproved scope;
- open decisions are resolved, deferred safely, or explicitly blocking.

Resolve blocker/high findings by correcting the specification, plan, or tasks. Never make the artifacts appear consistent by weakening a real requirement.

## Converge After Execution

The controller and test auditor compare the implemented system against every requirement, scenario, and success criterion. Passing commands are evidence, not convergence by themselves.

If behavior is missing or partial, append a focused gap-closure task to the active plan, preserve the original requirement, implement the correction, and rerun invalidated gates. Mark the plan complete only when the traceability table has evidence for every requirement or the human owner has explicitly changed scope.

## Bug Fixes

For a bug, use the existing systematic-debugging loop as the compact specification:

1. state the observed symptom and expected behavior;
2. preserve error evidence and identify the root-cause hypothesis;
3. implement the smallest corrective change;
4. add a regression test when practical;
5. validate the original symptom and affected quality gates.

Do not turn a bug fix into a broad feature specification unless discovery proves a durable product decision is missing.

## Capability Mapping

| Spec Kit capability | Ming Ming implementation |
|---|---|
| Constitution | `AGENTS.md`, rules, ADRs, canonical product docs |
| Specify | Feature specification section in an active execution plan |
| Clarify | Focused product questions or recorded reversible assumptions |
| Plan | Existing execution-plan design and task order |
| Tasks | Single-owner task table with requirement IDs and proof |
| Analyze | Existing `plan_checker` cross-artifact traceability review |
| Implement | Existing worker/backend/frontend roles |
| Converge | Test-auditor/controller requirement-to-evidence check plus gap closure |

## Non-Goals

- Do not install `specify-cli`, create slash commands, or add a `.specify/` state tree.
- Do not replace canonical product requirements, ADRs, AGENTS.md, review gates, or human authority.
- Do not require elaborate specs for Quick-mode work or use traceability tables as paperwork without an actual behavioral requirement.
