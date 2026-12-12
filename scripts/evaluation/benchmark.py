"""Measure native context and local GAA runtime changes with matched optional Codex runs."""

import argparse
from dataclasses import replace
import json
from pathlib import Path
from types import SimpleNamespace

from cases import VerticalSlice, behavior_gates, candidate_in_scope, decode
import revisions
import run


class DirectLookup:
    VERSION = "direct-lookup-v1"
    ROLES = ()
    PROMPT = ("Synthetic project status: inventory available, reporting paused, calendar available. "
              "Identify the paused component. Reply with only its lowercase name. Use no tools.")

    def grade(self, answer, agents):
        return {"paused_component": answer.strip() == "reporting"}


class DirectImplementation:
    VERSION = "direct-implementation-v1"
    ROLES = ()
    PROMPT = (
        f"Propose a bounded change to {VerticalSlice.PATH}. Its current configuration is "
        f"{json.dumps(VerticalSlice.BASELINE)}. The engine includes rows with the statuses in "
        "include and sorts by timestamp using sort (newest or oldest). List only open bets, "
        "preserve newest-first order, and return no rows for an empty input. Keep exactly the "
        "keys include and sort. Return raw JSON with exactly path and rule (the new config). "
        "Use no tools. The evaluator will apply the change and run the acceptance checks."
    )

    def grade(self, answer, agents):
        candidate = decode(answer)
        in_scope = candidate_in_scope(candidate, VerticalSlice.PATH)
        gates = behavior_gates(VerticalSlice.PATH, VerticalSlice.BASELINE, candidate["rule"]) if in_scope else {
            key: False for key in VerticalSlice.CASE_IDS
        }
        return {"candidate_scope": in_scope, **{f"gate_{key}": passed for key, passed in gates.items()}}


def source_bytes(root, source):
    path = root / source
    if not path.is_file() or path.resolve() != path or path.stat().st_size > 256_000:
        raise run.Failure("unsafe_runtime_snapshot")
    return path.read_bytes()


def runtime_overlay(baseline, root, template_authority=False):
    """Overlay only known shared runtime data from the trusted local checkout."""
    files = dict(baseline.files)
    for name in files:
        source = f"payload/{name}"
        if not revisions.RUNTIME_PATH.fullmatch(source):
            continue
        path = Path(name)
        files[name] = source_bytes(root, source)
        if (path.suffix == ".toml"
                and revisions.role_configuration(path, files[name]) != baseline.roles[path.stem]):
            raise run.Failure("undeclared_model_change")
    if template_authority:
        files["AGENTS.md"] = source_bytes(root, "templates/AGENTS.md")
    return replace(baseline, files=files)


def benchmark(base, timeout, report, fixtures, template_authority):
    if revisions.git("cat-file", "-t", base).strip() != b"commit":
        raise run.Failure("unpinned_git_identity")
    baseline = revisions.load(base)
    candidate = runtime_overlay(baseline, run.ROOT.resolve(), template_authority)
    native = replace(baseline, files={".codex/config.toml": baseline.files[".codex/config.toml"]}, roles={})
    settings = baseline.files[".codex/config.toml"].replace(
        f'model_reasoning_effort = "{baseline.controller["effort"]}"'.encode(),
        b'model_reasoning_effort = "low"',
    )
    low = replace(baseline, controller={**baseline.controller, "effort": "low"},
                  files={**baseline.files, ".codex/config.toml": settings})
    report["projections"] = {
        label: {"sha256": snapshot.fingerprint, "files": len(snapshot.files)}
        for label, snapshot in (("native", native), ("baseline", baseline), ("candidate", candidate), ("low", low))
    }
    run.FIXTURES.update({"direct-lookup": DirectLookup(), "direct-implementation": DirectImplementation()})
    runtime, probes = run.runtime_identity(), set()
    matrix = (
        ("direct-lookup", (("native", native), ("baseline", baseline), ("candidate", candidate),
                           ("candidate", candidate), ("baseline", baseline), ("native", native))),
        ("direct-implementation", (("baseline", baseline), ("candidate", candidate),
                                   ("candidate", candidate), ("baseline", baseline), ("low", low))),
        ("vertical-slice", (("baseline", baseline), ("candidate", candidate))),
    )
    selected = [(fixture, samples) for fixture, samples in matrix if not fixtures or fixture in fixtures]
    report["template_authority"] = template_authority
    report["plan"] = [
        {"fixture": fixture, "projection": label}
        for fixture, samples in selected
        for label, _ in samples
    ]
    for fixture, samples in selected:
        for label, snapshot in samples:
            args = SimpleNamespace(fixture=fixture, version=f"v{snapshot.version}", model=None, timeout=timeout)
            result = run.collect_report(args, snapshot, probes, runtime)
            # Only the baseline projection identifies an exact Git runtime.
            if label != "baseline":
                result.pop("framework_commit", None)
                result.pop("framework_version", None)
            report["runs"].append({"fixture": fixture, "projection": label, **result})
            if result.get("failure") in {"usage_limit", "chatgpt_auth_required", "authentication_failed",
                                         "sandbox_unavailable", "unsupported_cli_version", "unsupported_model"}:
                return


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-commit", required=True, help="Full Git commit for the before projection")
    parser.add_argument("--timeout", type=int, default=120, help="Seconds per subprocess")
    parser.add_argument("--fixture", choices=("direct-lookup", "direct-implementation", "vertical-slice"),
                        action="append", help="Run selected task profiles instead of the full benchmark")
    parser.add_argument("--template-authority", action="store_true",
                        help="Benchmark the local AGENTS.md seed for newly initialized projects")
    parser.add_argument("--output", type=Path, required=True, help="Create a new JSON metrics file")
    args = parser.parse_args()
    if not revisions.COMMIT.fullmatch(args.baseline_commit) or args.timeout < 1:
        parser.error("Provide a full baseline commit ID and a positive timeout")
    report = {"baseline_commit": args.baseline_commit, "runs": []}
    with args.output.open("x", encoding="utf-8") as output:
        try:
            benchmark(args.baseline_commit, args.timeout, report, args.fixture, args.template_authority)
        except run.Failure as error:
            report["failure"] = str(error)
        finally:
            json.dump(report, output, indent=2, sort_keys=True)
            output.write("\n")
    return int("failure" in report or any(row["status"] != "passed" for row in report["runs"]))


if __name__ == "__main__":
    raise SystemExit(main())
