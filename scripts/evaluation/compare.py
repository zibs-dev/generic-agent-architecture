"""Compare a pinned stable GAA release and candidate Git commit using local Codex."""

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import platform
from statistics import median
import subprocess
import sys
import tempfile
import stat
import time
from types import SimpleNamespace

import revisions
import run

METRICS = (*run.TOKEN_FIELDS, "uncached_input_tokens", "duration_seconds",
           "tool_calls", "agent_invocations")
GUARDED_METRICS = set(METRICS) - {"cached_input_tokens"}
DIMENSIONS = {
    "correctness": {"smoke", "requirements-clarification", "code-review", "root-cause-debugging",
                    "vertical-slice"},
    "security": {"security-defect"},
    "maintainability": {"architecture-simplicity", "code-review", "root-cause-debugging"},
}
OBSERVED_FAILURES = {
    "unexpected_tool", "runtime_sandbox_mismatch", "agent_invocation_limit",
    "unexpected_agent", "unverified_agent_role", "unauthorized_workspace_change",
}
HALT_FAILURES = {
    "usage_limit", "authentication_failed", "chatgpt_auth_required",
    "unsupported_model", "unsupported_cli_version", "sandbox_unavailable",
}


@dataclass(frozen=True)
class Policy:
    fixtures: tuple
    repetitions: int
    timeout: int
    improvement_metric: str
    minimum_improvement: float
    efficiency_threshold: float
    justifications: dict
    allow_model_changes: bool


def acceptance_keys(name):
    return {"requested_roles_invoked", *run.FIXTURES[name].grade("", {})}


def valid_grade(report, name):
    checks = report.get("acceptance")
    if (not isinstance(checks, dict) or checks.keys() != acceptance_keys(name)
            or any(type(value) is not bool for value in checks.values())):
        return False
    if all(checks.values()):
        return report.get("status") == "passed" and "failure" not in report
    return report.get("status") == "failed" and report.get("failure") == "acceptance_failed"


def metric_values(report):
    metrics = report.get("metrics")
    if not isinstance(metrics, dict) or not isinstance(metrics.get("tokens"), dict):
        return None
    values = {key: (metrics.get(key) if key in {"duration_seconds", "tool_calls", "agent_invocations"}
                    else metrics["tokens"].get(key)) for key in METRICS}
    if any(values[key] is None for key in ("duration_seconds", "tool_calls", "agent_invocations")):
        return None
    for key, value in values.items():
        valid_integer = type(value) is int and value >= 0
        valid_duration = (key == "duration_seconds" and type(value) is float
                          and math.isfinite(value) and value >= 0)
        if value is not None and not (valid_integer or valid_duration):
            return None
    total, cached, uncached = (values[key] for key in
                               ("input_tokens", "cached_input_tokens", "uncached_input_tokens"))
    if total is not None and cached is not None:
        if cached > total or uncached != total - cached:
            return None
    elif uncached is not None:
        return None
    return values


def evidence_state(report, name, snapshot, cli_version):
    if not isinstance(report, dict):
        return "missing_or_invalid_evidence"
    if (type(report.get("schema")) is not int or report["schema"] != 1
            or report.get("framework_commit") != snapshot.commit
            or report.get("framework_version") != f"v{snapshot.version}"
            or report.get("fixture_version") != run.FIXTURES[name].VERSION
            or report.get("models") != snapshot.models(run.FIXTURES[name])
            or report.get("codex_version") != cli_version
            or report.get("preflight") != {"authentication": "chatgpt", "models_and_sandbox": "verified"}):
        return "missing_or_invalid_evidence"
    if report.get("status") == "failed" and report.get("failure") in OBSERVED_FAILURES:
        return "observed_failure"
    metrics = metric_values(report)
    if not valid_grade(report, name) or metrics is None:
        return "missing_or_invalid_evidence"
    if report["acceptance"]["requested_roles_invoked"]:
        expected = sorted(run.FIXTURES[name].ROLES)
        if (report.get("agents") != expected or report.get("observed_agent_roles") != expected
                or metrics["agent_invocations"] != len(expected)):
            return "missing_or_invalid_evidence"
    return "scored"


def scores(rows, side):
    groups = {name: [] for name in (*DIMENSIONS, "instruction_adherence", "reliability", "quality")}
    for row in rows:
        state = row["evidence"][side]
        if state == "missing_or_invalid_evidence":
            continue
        report = row[side]
        checks = report.get("acceptance", {})
        if state != "missing_or_invalid_evidence":
            groups["reliability"].append(state == "scored" and report["status"] == "passed")
        if state != "scored":
            continue
        groups["quality"].extend(checks.values())
        groups["instruction_adherence"].extend(
            value for key, value in checks.items() if key.endswith("_scope") or key == "requested_roles_invoked")
        for group, fixtures in DIMENSIONS.items():
            if row["fixture"] in fixtures:
                groups[group].extend(value for key, value in checks.items()
                                     if not key.endswith("_scope") and key != "requested_roles_invoked")
    return {key: {"score": round(100 * sum(values) / len(values), 4) if values else None,
                  "checks": len(values)} for key, values in groups.items()}


def metric_summary(rows):
    comparable = [(metric_values(row["baseline"]), metric_values(row["candidate"]))
                  for row in rows if all(
        row["evidence"][side] == "scored" and row[side]["status"] == "passed"
        for side in ("baseline", "candidate"))]
    metrics = {}
    for key in METRICS:
        pairs = [(before[key], after[key]) for before, after in comparable]
        pairs = [(before, after) for before, after in pairs if before is not None and after is not None]
        if not pairs:
            metrics[key] = {"pairs": 0}
            continue
        baseline_total = sum(before for before, _ in pairs)
        candidate_total = sum(after for _, after in pairs)
        change = (100 * (candidate_total - baseline_total) / baseline_total
                  if baseline_total else (None if candidate_total else 0))
        metrics[key] = {"pairs": len(pairs), "baseline_median": median(before for before, _ in pairs),
                        "candidate_median": median(after for _, after in pairs),
                        "paired_median_delta": median(after - before for before, after in pairs),
                        "change_percent": change, "increase_from_zero": not baseline_total and candidate_total > 0}
    return metrics


def decide(rows, policy, comparable_projection):
    quality = {side: scores(rows, side) for side in ("baseline", "candidate")}
    efficiency = metric_summary(rows)
    per_fixture = {name: metric_summary([row for row in rows if row["fixture"] == name])
                   for name in policy.fixtures}
    critical, missing, regressions = [], [], []
    expected_slots = {(fixture, repeat) for fixture in policy.fixtures
                      for repeat in range(1, policy.repetitions + 1)}
    if len(rows) != len(expected_slots) or {(row["fixture"], row["repeat"]) for row in rows} != expected_slots:
        missing.append("incomplete_pair_matrix")
    for row in rows:
        label = f'{row["fixture"]}#{row["repeat"]}'
        for side, state in row["evidence"].items():
            if state == "missing_or_invalid_evidence" or side == "baseline" and state != "scored":
                missing.append(f"{label}:{side}")
        state = row["evidence"]["candidate"]
        if state == "observed_failure":
            critical.append(f'{label}:{row["candidate"]["failure"]}')
        elif state == "scored":
            critical.extend(f"{label}:{key}" for key, passed in row["candidate"]["acceptance"].items()
                            if not passed)

    for name, metrics in per_fixture.items():
        for key in sorted(GUARDED_METRICS):
            stats = metrics[key]
            if key in policy.justifications or not stats["pairs"]:
                continue
            change = stats["change_percent"]
            if stats["increase_from_zero"] or change is not None and change > policy.efficiency_threshold:
                regressions.append(f"{name}:{key}")
    metric = policy.improvement_metric
    improvement = None
    if metric == "quality":
        if all(row["evidence"]["candidate"] == "scored" for row in rows) and not missing:
            improvement = quality["candidate"]["quality"]["score"] - quality["baseline"]["quality"]["score"]
    elif rows and efficiency[metric]["pairs"] == len(rows):
        change = efficiency[metric]["change_percent"]
        if change is not None:
            improvement = -change
    if critical:
        outcome = "fail"
    elif missing or improvement is None or not comparable_projection:
        outcome = "insufficient_evidence"
    elif regressions or improvement < policy.minimum_improvement:
        outcome = "fail"
    else:
        outcome = "pass"
    return {"outcome": outcome, "critical_failures": critical, "missing_evidence": missing,
            "efficiency_regressions": regressions, "quality": quality, "efficiency": efficiency,
            "efficiency_by_fixture": per_fixture,
            "improvement": {"metric": metric, "observed": improvement,
                            "minimum": policy.minimum_improvement,
                            "distinct_runtime_projection": comparable_projection,
                            "supported": comparable_projection and not missing and not critical
                            and improvement is not None
                            and improvement >= policy.minimum_improvement}}


def file_digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def cache_key(baseline, policy, runtime, cli_version):
    cli, auth = runtime
    evaluator_paths = [*Path(__file__).parent.glob("*.py"), run.ROOT / "scripts/framework.py"]
    key = {
        "commit": baseline.commit,
        "runtime_payload": baseline.fingerprint,
        "runtime": [cli_version, file_digest(Path(cli)), platform.platform(), sys.version],
        # Opaque compatibility input only, never persisted or included in the report.
        "login": file_digest(auth),
        "evaluator": revisions.digest_files({path.name: path.read_bytes() for path in evaluator_paths}),
        "policy": vars(policy),
        "models": {name: baseline.models(run.FIXTURES[name]) for name in policy.fixtures},
    }
    return hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()


class BaselineCache:
    TTL_SECONDS = 86_400

    def __init__(self, directory, key):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        status = directory.lstat()
        if directory.is_symlink() or status.st_uid != os.getuid() or status.st_mode & 0o077:
            raise run.Failure("unsafe_baseline_cache")
        self.path = directory / f"{key}.json"

    def read(self, labels, baseline, cli_version):
        try:
            fd = os.open(self.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, encoding="utf-8") as file:
                info = os.fstat(file.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                        or info.st_mode & 0o077 or info.st_size > 8_000_000
                        or not 0 <= time.time() - info.st_mtime < self.TTL_SECONDS):
                    return {}
                cached = json.load(file)
            if set(cached) != set(labels) or not all(
                    evidence_state(cached[label], fixture, baseline, cli_version) == "scored"
                    for label, fixture in labels.items()):
                return {}
            return cached
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return {}

    def write(self, records):
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent,
                                         delete=False) as file:
            staging = Path(file.name)
            try:
                json.dump(records, file, sort_keys=True)
                file.flush()
                os.replace(staging, self.path)
            finally:
                staging.unlink(missing_ok=True)


def comparison(args, policy, report):
    baseline, candidate = revisions.pair(args.baseline_tag, args.baseline_commit, args.candidate,
                                         policy.allow_model_changes)
    participants = {"baseline": baseline, "candidate": candidate}
    for side, snapshot in participants.items():
        report[side] = {"commit": snapshot.commit, "version": f"v{snapshot.version}",
                        "runtime_projection": snapshot.fingerprint,
                        "models": {name: snapshot.models(run.FIXTURES[name]) for name in policy.fixtures}}
    runtime = run.runtime_identity()
    cli_result = run.execute([runtime[0], "--version"], run.ROOT,
                             {key: os.environ[key] for key in ("PATH", "LANG", "LC_ALL") if key in os.environ},
                             policy.timeout)
    prefix = "codex-cli "
    version = cli_result[1].strip()
    if cli_result[0] or not version.startswith(prefix):
        raise run.Failure("unsupported_cli_version")
    version = version.removeprefix(prefix)
    if not run.TAG.fullmatch(f"v{version}") or tuple(map(int, version.split("."))) < (0, 174, 0):
        raise run.Failure("unsupported_cli_version")
    report["codex_version"] = version
    labels = {f"{fixture}#{repeat}": fixture for fixture in policy.fixtures
              for repeat in range(1, policy.repetitions + 1)}
    cache = None
    cached = {}
    if args.cache_dir is not None:
        key = cache_key(baseline, policy, runtime, version)
        cache = BaselineCache(args.cache_dir, key)
        cached = cache.read(labels, baseline, version)
    report["baseline_cached"] = bool(cached)
    rows = report["pairs"]
    verified_probes = set()
    halted = False
    for fixture_index, name in enumerate(policy.fixtures):
        for repeat in range(1, policy.repetitions + 1):
            order = ("baseline", "candidate") if (fixture_index + repeat) % 2 else ("candidate", "baseline")
            label = f"{name}#{repeat}"
            row = {"fixture": name, "repeat": repeat, "planned_order": order, "live_order": [],
                   "evidence": {}}
            rows.append(row)
            for side in order:
                snapshot = participants[side]
                if side == "baseline" and label in cached:
                    record = cached[label]
                elif halted:
                    record = None
                else:
                    settings = SimpleNamespace(fixture=name, version=f"v{snapshot.version}",
                                               model=None, timeout=policy.timeout)
                    row["live_order"].append(side)
                    record = run.collect_report(settings, snapshot, verified_probes, runtime)
                    halted = record.get("failure") in HALT_FAILURES
                row[side] = record
                row["evidence"][side] = evidence_state(record, name, snapshot, version)
    if (cache and not cached and key == cache_key(baseline, policy, runtime, version)
            and all(row["evidence"]["baseline"] == "scored" for row in rows)):
        # A refreshed or replaced login invalidates reuse. Do not bind previous
        # observations to a credential file that changed during this comparison.
        cache.write({f'{row["fixture"]}#{row["repeat"]}': row["baseline"] for row in rows})
    report.update(decide(rows, policy, baseline.fingerprint != candidate.fingerprint))


def finite_number(raw):
    try:
        value = float(raw)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected a finite number") from exc
    if not math.isfinite(value):
        raise argparse.ArgumentTypeError("expected a finite number")
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-tag", required=True)
    parser.add_argument("--baseline-commit", required=True, help="Expected full commit ID for the stable tag")
    parser.add_argument("--candidate", required=True, help="Full candidate commit ID")
    parser.add_argument("--fixture", choices=run.FIXTURES, action="append",
                        help="Repeat to select cases. Default: all eight suite cases")
    parser.add_argument("--repetitions", type=int, default=2)
    parser.add_argument("--timeout", type=int, default=120, help="Seconds per subprocess")
    parser.add_argument("--improve", choices=("quality", *sorted(GUARDED_METRICS)), required=True)
    parser.add_argument("--minimum-improvement", type=finite_number, required=True,
                        help="Quality percentage points or relative metric reduction percent")
    parser.add_argument("--efficiency-threshold", type=finite_number, default=15)
    parser.add_argument("--justify-increase", action="append", default=[], metavar="METRIC=REASON")
    parser.add_argument("--allow-model-changes", action="store_true")
    parser.add_argument("--cache-dir", type=Path, help="Private trusted directory for baseline reuse")
    parser.add_argument("--output", type=Path, help="Create a new JSON comparison file")
    args = parser.parse_args()
    fixtures = tuple(args.fixture or run.CASES)
    if (len(set(fixtures)) != len(fixtures) or not 1 <= args.repetitions <= 20 or args.timeout < 1
            or not 0 < args.minimum_improvement <= 100 or args.efficiency_threshold < 0):
        parser.error("Use unique fixtures, 1–20 repetitions, positive timeout and improvement, and nonnegative threshold")
    justifications = {}
    for value in args.justify_increase:
        metric, separator, reason = value.partition("=")
        if not separator or metric not in GUARDED_METRICS or not reason.strip() or metric in justifications:
            parser.error("Each increase justification must name a unique guarded metric and a reason")
        justifications[metric] = reason.strip()
    policy = Policy(fixtures, args.repetitions, args.timeout, args.improve, args.minimum_improvement,
                    args.efficiency_threshold, justifications, args.allow_model_changes)
    report = {"schema": 1, "outcome": "insufficient_evidence", "baseline_tag": args.baseline_tag,
              "requested_baseline_commit": args.baseline_commit, "requested_candidate_commit": args.candidate,
              "policy": vars(policy), "pairs": []}
    try:
        comparison(args, policy, report)
    except run.Failure as exc:
        report["failure"] = str(exc)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.TimeoutExpired):
        report["failure"] = "invalid_comparison_evidence"
    evidence = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.output is None:
        print(evidence, end="")
    else:
        try:
            with args.output.open("x", encoding="utf-8") as file:
                file.write(evidence)
        except OSError:
            print(evidence, end="")
            print("Unable to create the requested comparison file.", file=sys.stderr)
            return 2
    print(summary(report), file=sys.stderr)
    return {"pass": 0, "fail": 1, "insufficient_evidence": 2}[report["outcome"]]


def summary(report):
    if "failure" in report:
        return f'Comparison {report["outcome"]}. {report["failure"]}.'
    target = report["improvement"]
    lines = [f'Comparison {report["outcome"]}. {len(report["pairs"])} matched slots.',
             f'Intended improvement {target["metric"]}: observed {target["observed"]}, '
             f'required {target["minimum"]}, supported {target["supported"]}.']
    dimensions = []
    for key, before in report["quality"]["baseline"].items():
        after = report["quality"]["candidate"][key]["score"]
        if before["score"] is not None or after is not None:
            dimensions.append(f'{key.replace("_", " ")} {before["score"]} → {after}')
    if dimensions:
        lines.append("Quality scores, baseline → candidate. " + ", ".join(dimensions) + ".")
    if not target["distinct_runtime_projection"]:
        lines.append("The two evaluated runtime projections are identical.")
    for key in ("critical_failures", "efficiency_regressions", "missing_evidence"):
        if report[key]:
            lines.append(f'{key.replace("_", " ")}: {", ".join(report[key])}.')
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
