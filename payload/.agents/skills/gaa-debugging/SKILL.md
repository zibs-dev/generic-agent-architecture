---
name: gaa-debugging
description: Use for unexpected behavior, failing tests or broken integrations.
---
# gaa-debugging

1. Reproduce and gather evidence, including recent changes.
2. Locate the boundary where actual behavior diverges.
3. Test one falsifiable hypothesis.
4. Fix root cause minimally; add regression coverage.
5. Verify relevant gates. If repeated failure, revisit assumptions rather than serial patches.
