## Roles

| Role | Type | Writes application code? | Primary responsibility |
|---|---|---:|---|
| Primary Codex | Orchestrator | Sometimes | Own task, delegate, synthesize, resolve findings |
| `explorer` | Built-in | No | Map existing code and behaviour |
| `architect` | Custom | No | Design implementation plan |
| `docs_researcher` | Custom | No | Verify current external behaviour |
| `plan_checker` | Custom | No | Independently validate substantial plans before execution |
| `worker` | Built-in | Yes | Implement bounded vertical slice |
| `test_auditor` | Custom | No source edits | Deterministic verification and test-gap audit |
| `reviewer` | Custom | No | Independent correctness/maintainability review |
| `security_reviewer` | Custom | No | Independent security/privacy review |
| Human | Owner | Yes/approval | Final product, merge, and production authority |

## Why no frontend/backend agents yet

The application is a modular monolith and many features are vertical slices spanning UI, application logic, domain logic, persistence, and tests.

Splitting a small feature across autonomous frontend/backend writers can increase contract drift, duplicated assumptions, merge conflicts, and coordination overhead.

Add specialist writing agents only after evidence shows a stable independent workstream.

