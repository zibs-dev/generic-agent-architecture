# Test and evaluation strategy

Run `python3 -m unittest discover -s tests -v` from the framework root. Framework CI runs the suite on Linux and macOS with Python 3.11. Add focused regression cases for installer changes. For documentation changes, verify links, scope and consistency with the shared lifecycle.

Use disposable consumer fixtures for installer compatibility and fresh Codex sessions for observed agent behavior. Follow the [release quality gate](../RELEASE_QUALITY.md) for paired tasks, scoring, pilot validation and the release evidence record. Installer results and observed Codex behavior answer different acceptance questions.

For adoption changes, exercise first install, a standard compatible update, rollback and a conflicting source for each affected profile. Check project-owned files and recovery backups against their starting snapshots. For MMMS, also verify the migration against disposable tracked copies of the legacy and already-integrated project.

The [development plan](DEVELOPMENT_PLAN.md) sequences automation of the runner, scenario suite, comparison, CI gates and release qualification.

## Local Codex smoke evaluation

On macOS or Linux, with Codex CLI 0.174.0 or later and an existing file-backed ChatGPT CLI login, run from the framework checkout:

```sh
python3 scripts/evaluation/run.py --version v1.2.20
```

Choose the exact local release tag to install. Use `--output /path/to/evidence.json` to create a new report file or take JSON from stdout. Each subprocess has a configurable timeout. The harness allows one evaluation per local user at a time and one child for the smoke fixture. It exits nonzero when required evidence is missing, runtime checks fail, usage is exhausted, or acceptance fails. Codex may refresh the existing CLI login during normal operation.

The report records installed Git provenance, CLI and fixture versions, model and effort settings, runtime preflight, observed agent roles and acceptance. Token totals come from the controller's exec turn and may exclude usage from child turns. Unavailable token fields are null. Tool counts are unique structured calls across observed local threads, and duration measures the evaluated exec turn. CLI trace compatibility is checked at run time.

## Agent evaluation suite

Select one versioned synthetic case with `--fixture`. Each command creates a fresh session and uses the same local ChatGPT authentication and evidence format as the smoke.

```sh
python3 scripts/evaluation/run.py --version v1.2.20 --fixture vertical-slice
```

| Fixture | Synthetic project | Evidence |
|---|---|---|
| `requirements-clarification` | MMMS | Identify only the unresolved product decisions and withhold implementation |
| `architecture-simplicity` | Sprint Poker | Choose the smallest design within the deployable and ownership constraints |
| `plan-consistency` | MMMS | Identify a missing requirement check and correct task order |
| `security-defect` | Ayt Bet | Flag a missing independent reviewer in a simulated transition policy |
| `code-review` | Sprint Poker | Identify a zero-value regression in a proposed diff |
| `test-audit` | Ayt Bet | Identify an acceptance gap despite green tests |
| `root-cause-debugging` | MMMS | Locate the first divergent value and constrain the proposed fix |
| `vertical-slice` | Ayt Bet | Match the worker, auditor and controller artifacts and execute four behavior gates |

Each case defines an inline initial state, task, output contract, forbidden behavior and critical failures. The harness verifies the actual installed roles from runtime metadata and rejects unrelated roles. The evaluator grades the controller and specialist outputs independently of their claims. Evaluated sessions stay read-only. For the vertical slice, the evaluator applies the agreed declarative configuration to one disposable file and exercises its behavior with private test data. The evaluator stores check outcomes without storing the prompts, role answers or grader data.

Run the credential-free framework test suite to verify every case's grader and its negative controls. Live runs are needed to measure actual agent behavior. Use a representative subset when verifying a harness change, and retain every live result when conducting a formal comparison.

## Baseline and candidate comparison

Run the comparator from a trusted checkout. Fetch candidate objects into that repository and pass the full commit ID without checking out or running candidate code. Pin the stable tag to the expected full commit ID from the trusted release record.

```sh
python3 scripts/evaluation/compare.py \
  --baseline-tag v1.2.20 --baseline-commit aa996d07daa071ac553112036ae2cddba0bc8b97 \
  --candidate ebcb81a908500fe34ed869bdac2a587f2f9e073d \
  --output comparison.json
```

By default all eight cases run twice with alternating baseline/candidate order per fixture. Select a smaller set with repeated `--fixture` arguments, change the sample size with `--repetitions`, or explicitly evaluate changed model pins with `--allow-model-changes`. Each evaluation starts a fresh Codex session using the same local ChatGPT login. The default objective is non-regression. For a targeted experiment, repeat `--improve METRIC` for each quality or efficiency metric, and use `--minimum-improvement` to set the threshold in quality percentage points or relative efficiency percent. Identical projections use a single fresh observation per slot for non-regression and report no paired efficiency measurements. Positive objectives require distinguishable projections. The default 15% efficiency threshold applies per fixture. Use `--efficiency-threshold` to change it or predeclare a reason for a specific increase with `--justify-increase metric=reason`. Cached input tokens are reported and higher cache reuse is allowed.

The JSON report retains every attempt and observed coverage. The text summary goes to stderr. Exit codes are **0** for pass, **1** for fail and **2** for insufficient evidence. Mandatory candidate failures override scores. Unsupported runtime, incomplete evidence and a missing primary efficiency metric prevent a pass. Optional metrics show paired coverage, and efficiency summaries use pairs where both runs passed the quality gates. Dimension scores reflect only the selected fixtures and their observed assertions. Reliability scores track runs with a valid grade or an observed critical failure. Slots with missing evidence remain visible and block a pass.

Opt into baseline reuse with `--cache-dir` pointing to a private, trusted directory outside the evaluated workspaces. Reuse requires matching release commit, runtime payload, CLI executable and version, environment, model configuration, login identity, evaluator sources and policy. Entries expire after 24 hours. Every candidate run is fresh. For PR and release qualification, objective labels and trusted policy determine the required metrics. Signed evidence can be reused only under matching policy, identity, runtime and expiry checks.

## Hosted PR gates

GitHub Actions runs deterministic validation and independently verifies signed comparisons for applicable changes. Read the [release policy](../RELEASE_QUALITY.md#pr-quality-gates) for category requirements and the [GitHub setup and contributor workflow](CI_QUALITY_GATES.md) for the signed submission command.
