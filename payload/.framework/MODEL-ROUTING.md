# Model routing

The project owns role selection and escalation in root `AGENTS.md` and its referenced policies. Project defaults for the controller and concurrency live in `.codex/config.toml`. A role name in shared guidance describes a responsibility. Select the project-designated role for that responsibility, or the shared role when the project uses the shared pool. References to shared routing defaults apply to shared roles.

Each selected role's TOML defines its model and reasoning effort. GAA releases maintain the shared role files in `.codex/agents/`; project owners maintain their custom role files and any sandbox settings. If a configured role cannot launch, report the failure to the controller for an explicit routing decision.

In root `AGENTS.md`, name the role pool the project uses, identify any local overrides, and link the shared workflow and routing guidance. Use a `Role pool:` line to name the pool or point to its canonical policy. State any local overrides alongside it. Fresh projects select the shared pool and declare no overrides.

Use independent reviewers for the applicable gates. Keep delegation flat and give each role only the context it needs.

Codex subagents inherit the parent turn’s sandbox and approval policy. Use a read-only parent turn or a separate read-only review session when filesystem isolation is required. Set permissions before launching reviewers and keep the review within that boundary. Role TOML and handoff instructions express intended behavior. Verify the effective boundary in a disposable copy if isolation is an acceptance criterion.


## Maintaining model assignments

When Codex announces a model change, or a pinned role fails to start, check the [Codex model page](https://learn.chatgpt.com/docs/models) and [changelog](https://learn.chatgpt.com/docs/changelog). Account and workspace access can differ. The TOML files are the routing record.

From a GAA source checkout, run `python3 scripts/evaluation/models.py` for the shared defaults, or add `--project /path/to/consumer` for a project's pins. The optional command groups identical model and effort pairs and probes them using the local ChatGPT login. It reports affected assignments and distinguishes incompatible settings from login, connection, and usage-limit failures. Check implicit assignments, personal profiles, and external role config layers in Codex.

For a proposed routing change, use the [local comparison guide](https://github.com/zibs-dev/generic-agent-architecture/blob/main/docs/TEST_STRATEGY.md#baseline-and-candidate-comparison) and select fixtures for the roles being changed. Compare acceptance and reliability before token use, latency and delegation. Repeat promising results across fresh sessions and different cache conditions. Keep the existing assignment when evidence is inconclusive. If the old model has retired, grade the replacement against independent acceptance criteria and record that a live comparison was unavailable.

Ship supported shared changes through the ordinary GAA release process. Project owners decide whether to update their overrides.
