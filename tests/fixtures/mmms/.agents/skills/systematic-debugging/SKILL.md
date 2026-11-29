---
name: systematic-debugging
description: Use when diagnosing bugs, test failures, build failures, integration failures, performance problems, or unexpected technical behaviour.
---

# Systematic Debugging

## Purpose

Diagnose technical failures through evidence and root-cause analysis rather than speculative fixes.

The goal is not merely to make the observed symptom disappear. The goal is to understand why the failure occurs, correct the underlying cause, and verify that the correction is durable.

## When to use

Use this skill for:

- failing automated tests;
- application bugs;
- unexpected behaviour;
- build or typecheck failures;
- integration failures;
- performance regressions;
- environment or configuration failures;
- defects discovered while implementing a vertical slice.

Do not invoke this skill for ordinary implementation work where no unexplained failure exists.

## Phase 1 — Investigate

Before changing production code:

1. Read the complete error, warning, stack trace, logs, and relevant diagnostic output.
2. Reproduce the failure consistently when feasible.
3. Record the minimal reproduction conditions.
4. Inspect recent code, dependency, configuration, schema, and environment changes that could explain the failure.
5. Trace inputs, outputs, state, and configuration across relevant component boundaries.
6. Distinguish observed facts from assumptions.

If the issue cannot yet be reproduced, gather additional evidence rather than guessing at a fix.

## Phase 2 — Compare

Look for a known-good equivalent when one exists.

Compare the failing path with:

- a working implementation;
- established project patterns;
- authoritative framework or API documentation;
- previous known-good behaviour.

Identify concrete differences that could explain the failure.

Do not assume that a difference is causal merely because it exists.

## Phase 3 — Hypothesize

Form one explicit root-cause hypothesis.

State:

- what is believed to be failing;
- why the available evidence supports that explanation;
- what observation would confirm or reject it.

Test the hypothesis with the smallest useful experiment.

Change one relevant variable at a time.

If the evidence rejects the hypothesis, return to investigation and form a new one.

## Phase 4 — Fix and verify

Once the root cause is supported by evidence:

1. add or update a regression test when practical;
2. demonstrate the failing behaviour before the fix when feasible;
3. implement the smallest fix that addresses the root cause;
4. avoid unrelated cleanup or opportunistic refactoring;
5. verify the original reproduction no longer fails;
6. run all applicable quality gates;
7. confirm no relevant regression was introduced.

A bug is not resolved merely because one command now succeeds.

## Multi-component failures

For failures crossing boundaries such as:

- browser → Next.js;
- route → service;
- service → database;
- application → external service;
- CI → build/runtime environment;

inspect the boundary explicitly.

Verify:

- what entered the component;
- what left it;
- relevant state;
- relevant configuration;
- expected versus actual behaviour.

Use targeted diagnostic instrumentation where needed, then remove temporary debugging instrumentation unless it provides durable operational value.

## Repeated failed fixes

If several reasonable fix attempts fail:

- stop patching;
- return to root-cause investigation;
- question assumptions;
- reconsider whether the abstraction or architecture itself is incorrect.

Do not stack additional speculative fixes on top of failed ones.

## External or non-deterministic causes

If investigation shows that the failure is genuinely external, timing-dependent, or environmental:

1. document the evidence;
2. implement the appropriate resilience or error handling;
3. add useful logging or monitoring where warranted;
4. verify the resulting failure mode is controlled and understandable.

Do not label an issue external simply because its internal cause has not yet been found.

## Project integration

This skill does not replace:

- `AGENTS.md`;
- the execution plan;
- project testing rules;
- `mingming-quality-gate`;
- `test_auditor`;
- `reviewer`;
- `security_reviewer`;
- the Definition of Done.

`AGENTS.md` remains the orchestration authority.

Use only the agents required for the debugging task.

Persist durable root-cause findings or architectural decisions when they will matter to future work. Do not persist raw command output, temporary logs, discarded hypotheses, or debugging scratch notes.
```
