# Model routing

The project owns role selection and escalation in root `AGENTS.md` and its referenced policies. Project defaults for the controller and concurrency live in `.codex/config.toml`. A role name in shared guidance describes a responsibility. Select the project-designated role for that responsibility, or the shared role when the project uses the shared pool. References to shared routing defaults apply to shared roles.

Each selected role's TOML defines its model and reasoning effort. GAA releases maintain the shared role files in `.codex/agents/`; project owners maintain their custom role files and any sandbox settings. If a configured role cannot launch, report the failure to the controller for an explicit routing decision.

In root `AGENTS.md`, name the role pool the project uses, identify any local overrides, and link the shared workflow and routing guidance. Use a `Role pool:` line to name the pool or point to its canonical policy. State any local overrides alongside it. Fresh projects select the shared pool and declare no overrides.

Use independent reviewers for the applicable gates. Keep delegation flat and give each role only the context it needs.

Codex subagents inherit the parent turn’s sandbox and approval policy. Use a read-only parent turn or a separate read-only review session when filesystem isolation is required. Set permissions before launching reviewers and keep the review within that boundary. Role TOML and handoff instructions express intended behavior. Verify the effective boundary in a disposable copy if isolation is an acceptance criterion.
