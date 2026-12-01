## Gate sequence

```mermaid
flowchart LR
    P[Substantial plan] --> PC[Plan check]
    PC --> I[Implementation]
    I --> D[Deterministic gates]
    D --> T[Test audit]
    T --> R[Independent code review]
    R --> Q{Security-sensitive?}
    Q -->|Yes| S[Security review]
    Q -->|No| H[Human review]
    S --> H
    H --> M[Merge]
```

## Pre-execution plan check
