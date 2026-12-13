# GAA command and query guide

GAA does not provide a SQL, REST, or general-purpose data-query API. You can interact
with it in two ways:

1. Run the framework and evaluation commands below from a trusted GAA source checkout,
   or run the installed framework launcher from a consuming project.
2. Give Codex a natural-language task in a project that has GAA installed. These prompts
   are not a fixed query language; see the reusable examples in [PROMPTS.md](../PROMPTS.md).

Replace placeholders such as `PROJECT_PATH` with real paths. Run commands from the
directory shown in each example. Use a trusted framework repository and your normal
Git credentials. Do not put credentials in command arguments or this guide.

## Framework commands

The framework CLI is `python3 scripts/framework.py` in a GAA source checkout and
`python3 .framework/framework.py` in an installed project.

```text
python3 scripts/framework.py {init,install,update,check} [OPTIONS]
```

Run `python3 scripts/framework.py --help` or append `--help` to a subcommand for the
current syntax.

### Initialize a new project

Run from the GAA source checkout. The destination must be empty or contain only `.git`.

```sh
python3 scripts/framework.py init \
  --project ../my-app \
  --repo https://github.com/OWNER/gaa.git \
  --version latest
```

| Option | Required value or default | Meaning |
|---|---|---|
| `--project PATH` | Defaults to `.` | Destination project directory. |
| `--repo URL_OR_PATH` | Required for first install | Trusted Git repository to record in `framework.lock`. |
| `--source URL_OR_PATH` | Optional | Trusted Git URL or local checkout used for this operation only. Use `--repo` as well to record a portable repository in the lock. |
| `--version VERSION` | `latest` | `latest`, `1.3.1`, or `v1.3.1` format: a stable `MAJOR.MINOR.PATCH` release. |
| `--dry-run` | Off | Show planned changes without writing them. |
| `--with-impeccable` | Off | Include the optional pinned Impeccable bundle. |

`init` also seeds project documentation templates. Afterward, initialize the application's
own Git repository if needed, then run its installed `check` command.

### Install into an existing project

Run from a GAA source checkout. The target directory must exist and contain a root
`AGENTS.md`.

```sh
python3 scripts/framework.py install \
  --project ../my-app \
  --repo https://github.com/OWNER/gaa.git \
  --version latest
```

`install` accepts the same options as `init`, plus:

| Option | Required value or default | Meaning |
|---|---|---|
| `--adopt-existing` | Off | Legacy option for first-time adoption of supported project profiles only. It is not a general overwrite switch. |

If existing project files collide with GAA-managed files, installation can fail closed.
Do not delete or overwrite project-owned files to get past a collision; follow
[MIGRATION.md](../MIGRATION.md).

### Update an installed project

Run from a GAA source checkout. The project must already have a valid `framework.lock`.
If `--repo` is omitted, update uses the repository recorded in that lock.

```sh
python3 scripts/framework.py update \
  --project ../my-app \
  --version latest
```

The options are the same as `install` (including `--adopt-existing`, which is only valid
for first-time `install`, not `update`). `latest` does not silently cross a major-version
boundary; use the documented migration and an explicit stable version for a major upgrade.
Use `--dry-run` to inspect proposed changes first.

To use a local checkout for one update without recording it as the project's source:

```sh
python3 scripts/framework.py update \
  --project ../my-app \
  --repo https://github.com/OWNER/gaa.git \
  --source ../generic-agent-architecture \
  --version v1.3.1
```

### Check an installed project

Run from the project root:

```sh
python3 .framework/framework.py check
```

| Option | Required value or default | Meaning |
|---|---|---|
| `--project PATH` | `.` | Project root to check. |
| `--strict-project-contract` | Off | Also require the project's role-instruction hash contract and fail on detected project-role drift. |

The ordinary check verifies the installed release, managed files, roles, skills and
integration. Strict project-contract checking is useful only when the project maintains
`.codex/gaa-role-contract.json`. Passing does not prove live agent behavior or runtime
sandbox enforcement.

## Optional local Codex evaluations

These are local experiments, not CI or release requirements. They need a supported Codex
CLI (currently 0.174.0 or later), an existing file-backed ChatGPT CLI login, and network
access. They may consume your ChatGPT usage. Run them from a trusted GAA source checkout.
See the [test strategy](TEST_STRATEGY.md) for what each report means.

### Check model and effort settings

```sh
python3 scripts/evaluation/models.py
python3 scripts/evaluation/models.py --project ../my-app
```

| Option | Required value or default | Meaning |
|---|---|---|
| `--project PATH` | Omit to check GAA shared defaults | Consuming project root. Reads `.codex/config.toml` and `.codex/agents/`. |
| `--timeout SECONDS` | `120` | Positive timeout for each subprocess. |

The command probes explicit model/effort assignments using the local login and prints a
JSON report. Implicit assignments, external role configuration, unsupported settings,
authentication failures, connectivity problems and usage limits are reported rather than
treated as successful probes.

### Evaluate one installed GAA release

```sh
python3 scripts/evaluation/run.py \
  --version v1.3.1 \
  --fixture smoke
```

| Option | Required value or default | Meaning |
|---|---|---|
| `--version vX.Y.Z` | Required | Exact local stable GAA tag to install for the run. The tag must be available to the local checkout. |
| `--fixture NAME` | `smoke` | One fixture from the list below. |
| `--model MODEL_ID` | Use configured controller model | Optional controller-only model override; it does not change role model pins. |
| `--timeout SECONDS` | `120` | Positive timeout per subprocess. |
| `--output PATH` | Print JSON to stdout | Create a new evidence file. The path must not already exist. |

Available fixtures:

| Fixture value | Focus |
|---|---|
| `smoke` | Basic installed-framework task and runtime evidence |
| `requirements-clarification` | Identify unresolved product decisions without implementing |
| `architecture-simplicity` | Choose a bounded design within stated constraints |
| `plan-consistency` | Find missing acceptance coverage or incorrect task order |
| `security-defect` | Detect a simulated security-review failure |
| `code-review` | Find a functional regression in a proposed change |
| `test-audit` | Identify an acceptance gap despite passing tests |
| `root-cause-debugging` | Locate the first divergent value and constrain the fix |
| `vertical-slice` | Coordinate roles and verify executable behavior gates |
| `documentation-handoff` | Preserve verified release facts and mark unrun checks accurately |

Example writing evidence to a new file:

```sh
python3 scripts/evaluation/run.py \
  --version v1.3.1 \
  --fixture documentation-handoff \
  --output /tmp/gaa-doc-handoff.json
```

### Compare a stable release with a candidate commit

```sh
python3 scripts/evaluation/compare.py \
  --baseline-tag v1.3.0 \
  --baseline-commit FULL_BASELINE_COMMIT \
  --candidate FULL_CANDIDATE_COMMIT \
  --fixture plan-consistency \
  --repetitions 2 \
  --output /tmp/gaa-comparison.json
```

| Option | Required value or default | Meaning |
|---|---|---|
| `--baseline-tag vX.Y.Z` | Required | Stable tag to compare against. |
| `--baseline-commit SHA` | Required | Full commit ID that the baseline tag is expected to identify. |
| `--candidate SHA` | Required | Full candidate commit ID. |
| `--fixture NAME` | All comparison-suite fixtures | Repeat to select fixtures. Use fixture values from the previous section; do not repeat a value. |
| `--repetitions N` | `2` | Number of matched repetitions, from 1 through 20. |
| `--timeout SECONDS` | `120` | Positive subprocess timeout. |
| `--improve METRIC` | No improvement target | Repeat to declare metrics that should improve. Without it, the objective is non-regression. |
| `--minimum-improvement NUMBER` | `1` | Positive value up to 100. Quality targets use percentage points; efficiency targets use relative percent reduction. |
| `--efficiency-threshold NUMBER` | `15` | Nonnegative allowed efficiency increase threshold, in percent. |
| `--justify-increase METRIC=REASON` | None | Repeat to explain a specific increase in a guarded metric; the metric may be named only once. |
| `--allow-model-changes` | Off | Required when the candidate intentionally changes model pins. |
| `--cache-dir PATH` | No cache | Private trusted directory for reusable baseline evidence. Candidate runs remain fresh. |
| `--output PATH` | Print JSON to stdout | Create a new comparison evidence file; it must not already exist. |

`--improve` accepts these exact metric values:

- Quality: `correctness`, `security`, `maintainability`, `instruction_adherence`,
  `reliability`, `quality`.
- Efficiency: `agent_invocations`, `duration_seconds`, `input_tokens`,
  `cached_input_tokens`, `uncached_input_tokens`, `output_tokens`,
  `reasoning_tokens`, `tool_calls`.

`--justify-increase` is for guarded metrics only: `agent_invocations`,
`duration_seconds`, `input_tokens`, `uncached_input_tokens`, `output_tokens`,
`reasoning_tokens`, and `tool_calls`. A justification is a predeclared reason, not a way
to bypass a failing required check.

The baseline tag and full baseline commit must agree. Use full commit IDs copied from
trusted Git history; do not substitute branch names or shortened hashes.

### Benchmark local runtime changes

```sh
python3 scripts/evaluation/benchmark.py \
  --baseline-commit FULL_BASELINE_COMMIT \
  --output /tmp/gaa-benchmark.json
```

| Option | Required value or default | Meaning |
|---|---|---|
| `--baseline-commit SHA` | Required | Full Git commit ID for the before projection. |
| `--timeout SECONDS` | `120` | Positive subprocess timeout. |
| `--fixture NAME` | Full benchmark | Repeat to select one or more task profiles: `direct-lookup`, `direct-implementation`, `vertical-slice`. |
| `--template-authority` | Off | Include the local new-project `AGENTS.md` seed in the benchmark projection. |
| `--output PATH` | Required | New JSON metrics file; it must not already exist. |

## Release helper commands

`scripts/release.py` is an automation helper, not a normal query interface. CI uses it to
validate release metadata and publish a tag and GitHub release. **Do not run `publish`
manually** unless you are explicitly authorized to create remote release artifacts.

```text
python3 scripts/release.py check BASE_SHA
python3 scripts/release.py publish vX.Y.Z OWNER/REPOSITORY
```

- `check BASE_SHA`: requires the full base commit SHA from the GitHub event. It compares
  `VERSION` with the latest stable tag known to the checkout (or the base `VERSION` if
  there are no stable tags), rejects a version lower than the base, and validates the
  first `CHANGELOG.md` release heading when a release is due. It prints a tag name when
  `VERSION` is newer than the released version, even if it did not change in the latest
  push. If the tag already points at `HEAD`, it also prints that tag for a safe GitHub
  Release retry; otherwise it prints an empty line when no release is due.
- `publish TAG OWNER/REPOSITORY`: `TAG` must exactly match `v` plus the tested `VERSION`;
  the repository must be a GitHub `owner/repository` slug. This command can create or use
  a remote Git tag and GitHub Release.

For the supported release process, see [RELEASING.md](RELEASING.md).

## Natural-language tasks in Codex

There is no exhaustive list of conversational “queries”: describe the desired outcome,
constraints, target files or slice, and what evidence should demonstrate completion. For
example:

- “Initialize this project from my idea; clarify requirements and wait for approval
  before implementation.”
- “Implement Slice 003 from the approved plan. Run its required gates and report the
  evidence and anything still unverified.”
- “Evaluate the installed GAA release read-only. Report findings and checks actually run.”

For fuller starting prompts, use [PROMPTS.md](../PROMPTS.md). Do not ask an agent to
commit, push, deploy, or modify shared resources unless you explicitly authorize that
action.
