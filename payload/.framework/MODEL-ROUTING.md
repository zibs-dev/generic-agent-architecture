# Model routing and cost

Defaults are extracted from Sprint Poker's tested configuration, not a claim of best quality or current availability. The application owns `.codex/config.toml`; start with controller Sol/medium, three spawned threads, and no nested delegation. Role TOMLs are explicit release defaults. Do not silently substitute a model if launch fails: report and ask the controller to select an available approved model. Read-only is an instruction, not a separate sandbox. Escalate cross-boundary/risky work to architect or high-reasoning review; use narrow discovery/test/documentation roles for factual work. Avoid duplicative agents and full-history handoffs. The controller owns decisions and integration.

| Role | Model | Effort |
|---|---|---|
| architect | gpt-6.1-sol | high |
| backend | gpt-6.1-sol | high |
| frontend | gpt-6.1-terra | medium |
| reviewer | gpt-6.1-sol | high |
| security-reviewer | gpt-6.1-sol | high |
| test-auditor | gpt-6.1-sol | high |
| docs-researcher | gpt-6-luna | high |
| explorer | gpt-6-luna | medium |
| worker | gpt-6.1-sol | medium |
| tester | gpt-6-luna | medium |
| documentation | gpt-6-luna | low |
| plan-checker | gpt-6.1-sol | medium |
| requirements-analyst | gpt-6.1-sol | medium |
| ui-designer | gpt-6.1-terra | medium |
| data-engineer | gpt-6.1-sol | high |
| ml-engineer | gpt-6.1-sol | high |
| devops | gpt-6.1-sol | high |

See [Codex custom agents](https://learn.chatgpt.com/docs/agent-configuration/subagents). Model names are release policy; update centrally after testing. Project-specific exceptions should use a separately named role or a future explicit routing mechanism, not local edits to managed TOMLs.
