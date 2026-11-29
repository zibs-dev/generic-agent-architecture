# Codex project agents

Twelve project-scoped custom agents live in `.codex/agents/`: `architect`, `backend`, `frontend`, `reviewer`, `security-reviewer`, `test-auditor`, `docs-researcher`, `explorer`, `worker`, `tester`, `documentation`, and `plan-checker`. Their supporting role briefs remain in `docs/agents/`.

Each TOML file supplies `name`, `description`, `developer_instructions`, and explicit model/reasoning defaults, following the [official custom agent format](https://learn.chatgpt.com/docs/agent-configuration/subagents#custom-agents), checked on 2026-11-15. `.codex/config.toml` defaults the controller and unspecified subagents to Sol/medium and caps spawned concurrency at three. Tools and permissions inherit from the parent session. Read-only role instructions are behavioral constraints, not separate filesystem sandboxes. See [model routing](../docs/agent-system/MODEL-ROUTING.md) for the role matrix, price references, rationale, and escalation.

The primary agent owns orchestration, bounded handoffs, integration, and completion. Delegate only when useful under `AGENTS.md`; do not run every role for every slice. For example: “Use the security-reviewer agent to review this slice's host authorization and vote secrecy. Return findings without editing files.”

Validation: all thirteen TOML files parse; the twelve agent files have unique names, required fields, intended model/effort pairs, and existing role briefs. On 2026-11-15 all twelve roles were discovered and successfully launched in this session, with tool-declared model/effort values matching configuration; each completed a read-only brief check. This verifies session activation, not coding quality or provider billing. The separate terminal Codex executable remains unrepaired. No global settings, hooks, service-tier changes, or permission overrides were added.

Documentation follows [the project policy](../docs/rules/documentation-rules.md): concise progress, relevant contracts and one temporary active plan; no automatic per-slice report files.
