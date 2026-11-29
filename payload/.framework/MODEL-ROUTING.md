# Model routing

The project owns role selection and escalation in root `AGENTS.md` and its referenced policies. Project defaults for the controller and concurrency live in `.codex/config.toml`. A role name in shared guidance describes a responsibility. Select the project-designated role for that responsibility, or the shared role when the project uses the shared pool. References to shared routing defaults apply to shared roles.

Each selected role's TOML defines its model and reasoning effort. GAA releases maintain the shared role files in `.codex/agents/`; project owners maintain their custom role files and any sandbox settings. If a configured role cannot launch, report the failure to the controller for an explicit routing decision.

Use independent reviewers for the applicable gates. Keep delegation flat and give each role only the context it needs.
