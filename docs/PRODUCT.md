# Product requirements

GAA gives engineering teams working in Codex a reusable, versioned agent workflow that they can adopt without giving up project-specific engineering decisions. Framework maintainers need evidence that candidate releases deliver their intended changes and remain suitable for consumers.

- Support initialization, adoption of supported projects, deliberate upgrades, integrity checks and rollback to compatible releases. The [usage guide](../README.md) and [migration guide](../MIGRATION.md) define the supported paths.
- Provide reusable roles and skills with explicit authority, a bounded slice lifecycle and independent verification where project gates require it. Consumers own domain requirements, stack, role selection and local gates.
- Automatically publish versioned releases after the [deterministic checks](../RELEASE_QUALITY.md) pass.

Application implementation, domain rules and deployment remain with the consuming project.
