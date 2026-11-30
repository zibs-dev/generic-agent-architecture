```mermaid
flowchart TD
    U[Parent / Product Owner] --> P[Primary Codex Orchestrator]

    P --> C{Quick or full mode?}
    C -->|Full| E[Built-in Explorer]
    C -->|Full| A[Architect]
    C -->|Full| D[Docs Researcher]
    C -->|Quick| W

    E --> PLAN[Execution Plan]
    A --> PLAN
    D --> PLAN

    PLAN --> PC[Plan Checker]
    PC --> W[Built-in Worker]
    W --> G[Deterministic Quality Gates]

    G --> T[Test Auditor]
    G --> R[Reviewer]
    G --> S{Security-sensitive change?}

    S -->|Yes| SR[Security Reviewer]
    S -->|No| H[Human Review]

    T --> FIX{Blocking findings?}
    R --> FIX
    SR --> FIX

    FIX -->|Yes| W
    FIX -->|No| H

    H --> M[Merge]
    M --> DEP{Production deployment approved?}
    DEP -->|Yes| PROD[Deploy]
```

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

