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
