# Agent models and cost control

Verified against official documentation on 2026-11-15. This is supporting execution policy; AGENTS.md and canonical specifications retain authority.

## Defaults and role selection

The project controller and unspecified subagents default to `gpt-6.1-sol` with `medium` reasoning. Role files set explicit model and effort values. These are defaults for future local sessions, not changes to an already running conversation. Delegate selectively; the primary agent remains accountable for integration and acceptance.

| Role | Model | Effort | Reason |
| --- | --- | --- | --- |
| Controller | gpt-6.1-sol | medium | Cross-artifact planning, integration, and follow-through |
| worker | gpt-6.1-sol | medium | Default bounded implementation across layers |
| backend | gpt-6.1-sol | high | Durable persistence, vote secrecy, authorization, and ordering |
| frontend | gpt-6.1-terra | medium | Bounded visual UI and accessibility work against established contracts |
| architect | gpt-6.1-sol | high | Cross-boundary decisions and failure/concurrency analysis |
| plan-checker | gpt-6.1-sol | medium | Independent requirements traceability and executable acceptance |
| reviewer | gpt-6.1-sol | high | Correctness, regressions, and maintainability judgment |
| security-reviewer | gpt-6.1-sol | high | Capability security and hidden-vote exposure analysis |
| test-auditor | gpt-6.1-sol | high | Independent evaluation of acceptance and fault coverage |
| docs-researcher | gpt-6-luna | high | Narrow official-document lookups with citations and uncertainty |
| explorer | gpt-6-luna | medium | Bounded file/symbol discovery and factual summaries |
| tester | gpt-6-luna | medium | Execute assigned local checks and summarize actual results |
| documentation | gpt-6-luna | low | Update assigned docs from supplied verified evidence |

The exact mapping is a project judgment, not an OpenAI-prescribed role matrix or measured quality guarantee. OpenAI recommends Sol for demanding work and Luna for narrow, repeatable tasks. Its Terra documentation emphasizes visual reasoning, computer use, and writing; choosing it for bounded frontend work is an inference from those strengths, not a claim that it outperforms Sol at coding. Keep server-state/reconnect logic and ambiguous cross-layer work with Sol. We deliberately use Sol for backend and independent review rather than mechanically copying the archive's older Terra assignments.

## Price reference

USD per million API tokens, Standard processing, short context (up to 272K input tokens), checked 2026-11-15:

| Model | Input | Cached input | Output |
| --- | ---: | ---: | ---: |
| gpt-6-luna | $0.10 | $0.01 | $0.50 |
| gpt-6.1-terra | $1.00 | $0.05 | $5.00 |
| gpt-6.1-sol | $2.00 | $0.10 | $10.00 |
| gpt-6-astra | $10.00 | $1.00 | $50.00 |

These rates compare model economics; they do not predict subscription usage, account limits, or total task cost. Reasoning, context size, retries, tool calls, cache writes, and the inherited service tier affect actual consumption. Fast mode is priced differently; this setup does not select or change the service tier. For API requests above 272K input tokens, consult long-context pricing. Recheck rates when revisiting defaults.

## Escalation and evaluation

- Give each agent one objective, owned paths, relevant contracts, non-goals, expected evidence, and a stopping condition. Avoid passing full chat histories or broad logs.
- A Luna/Terra agent should return uncertainty to the controller when the task requires architectural judgment, security interpretation, complex tracing, or cross-layer state changes. Reassign that bounded task to Sol rather than retrying blindly.
- For persistent hard design/security questions after a focused Sol investigation, consider Astra for a bounded second opinion. It is available in this session's model list but is not a default; the listed Standard input/output rates are five times Sol's. Record why escalation was worthwhile.
- Custom agent files pin model/effort and take precedence over spawn settings in current documented clients. To escalate while preserving a role, pass its brief to a general-purpose agent with the desired model, or deliberately change the role configuration; do not assume a spawn override defeats a pinned role file.
- Cap spawned-agent concurrency at three, plus the primary agent. This is a ceiling, not a target. Use one writer for overlapping paths; independent reads/reviews can run in parallel when authorized and useful.
- The tester reports execution; the test auditor judges coverage and acceptance. Neither passing commands nor an agent's approval alone proves the slice complete.
- Compare outcomes over the first slices: accepted changes, missed defects, retries, latency, and available usage data. Adjust defaults from project evidence; published research does not prove performance on this codebase.

## Archive patterns adopted and omitted

Adopted: a small project config, explicit per-role defaults, narrow role instructions, bounded handoffs, independent plan checks, separate test execution/audit, and durable activation evidence. Added supporting explorer, worker, tester, documentation, and plan-checker roles without creating another backlog or authority hierarchy.

Omitted: obsolete model IDs, other-product rules, auto-installed design tools, hooks referencing absent scripts, and per-agent sandbox settings that current custom-agent documentation says do not override parent permissions. Read-only roles are instructed not to edit; this is a behavioral constraint, not a separate security sandbox. No MCP server, global configuration, production credential, or deployment permission is added.

## Sources and applicability

- [OpenAI custom agents and model routing](https://learn.chatgpt.com/docs/agent-configuration/subagents): role schema, precedence, inherited permissions, complexity-based model guidance, and concurrency settings.
- [GPT-6.1 Sol](https://developers.openai.com/api/docs/models/gpt-6.1-sol): complex coding and supported reasoning levels.
- [GPT-6.1 Terra](https://developers.openai.com/api/docs/models/gpt-6.1-terra): visual/computer-use/writing strengths and supported reasoning levels.
- [OpenAI API pricing](https://developers.openai.com/api/docs/pricing): the price comparison above.
- [Anthropic engineering: multi-agent research system](https://www.anthropic.com/research/multi-agent-research-system): developer experience with explicit task boundaries, stronger orchestration, and effort scaled to complexity. This concerns research, not a coding benchmark; its caution about tightly coupled coding work supports selective delegation rather than a mandatory swarm.

## Activation status

On 2026-11-15 all twelve roles were discovered, launched by name, and completed read-only brief smoke tasks. The session tool schema exposes fixed model/effort values matching their TOMLs; no model-access failures occurred. Provider request/billing traces are not exposed, so this is session activation evidence rather than independent backend attestation. The separate terminal Codex executable remains unrepaired. Recheck discovery after client/configuration changes; do not rely on agents' self-reported model identity.
