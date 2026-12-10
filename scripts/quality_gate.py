"""Trusted PR classification, local qualification and signed-evidence verification."""

import argparse
import base64
import binascii
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent / "evaluation"))
import compare
import revisions
import run

ROOT = run.ROOT
MARKER = "<!-- gaa-qualification-v1 -->"
SIGNER = "gaa-evaluator"
NAMESPACE = "gaa-pr-qualification-v1"
MAX_COMMENT = 60_000
MAX_EVIDENCE = 2_000_000
MAX_AGE = 24 * 60 * 60
CATEGORIES = ("behavioral", "efficiency", "framework", "documentation")
QUALITY_LABELS = {"gaa:quality-improvement": "quality",
                  **{f"gaa:quality-improvement:{metric}": metric
                     for metric in sorted(compare.QUALITY_METRICS - {"quality"})}}
EFFICIENCY_LABELS = {f"gaa:efficiency:{metric}": metric for metric in sorted(compare.GUARDED_METRICS)}
POLICY_LABELS = {f"gaa:{name}" for name in CATEGORIES} | QUALITY_LABELS.keys() | EFFICIENCY_LABELS.keys()

ROLE_CASES = {
    "requirements-analyst": ("requirements-clarification",),
    "architect": ("architecture-simplicity", "plan-consistency"),
    "plan-checker": ("plan-consistency",),
    "security-reviewer": ("security-defect",),
    "reviewer": ("code-review",),
    "test-auditor": ("test-audit", "vertical-slice"),
    "explorer": ("root-cause-debugging",),
    "worker": ("vertical-slice",),
    "tester": ("test-audit", "vertical-slice"),
    "frontend": ("vertical-slice",),
    "backend": ("vertical-slice",),
}

# Reviewed operator and release-policy edits from PR #9. Match both blob IDs
# and require regular, non-executable files. Later edits use normal policy.
REVIEWED_RELEASE_EDITS = {
    "README.md": ("31118613347afe96aa00d3802e73fb6dad199021", "dde0eb644e3c8128f7d04526a26bd9e5870fd0dd"),
    "RELEASE_QUALITY.md": ("b7583eaa5de6b85b5ba851f0b0898dbbcf869cd3", "43afe29f9a82495729d9eafbea5b8029465b74d1"),
    "docs/DEVELOPMENT_PLAN.md": ("3067f260e4a80bee9864707cf1b99cd69bd8c4bd",
                                "34e2193acab1ed17ce022df671c41a9c7d906386"),
}


class GateError(Exception):
    """Fixed diagnostic safe for CI output."""


@dataclass(frozen=True)
class Plan:
    categories: tuple
    fixtures: tuple
    compatibility: bool
    model_changes_eligible: bool
    improvement_targets: tuple = ()


def classify(paths, labels=(), *, reviewed_release_edits=()):
    categories = {key for key in CATEGORIES if f"gaa:{key}" in labels}
    quality_targets = {QUALITY_LABELS[label] for label in labels if label in QUALITY_LABELS}
    efficiency_targets = {EFFICIENCY_LABELS[label] for label in labels if label in EFFICIENCY_LABELS}
    if quality_targets:
        categories.add("behavioral")
    if efficiency_targets:
        categories.add("efficiency")
    fixtures = set(run.CASES) if quality_targets else set()
    compatibility = False
    model_changes_eligible = False
    all_cases = set(run.CASES)
    for path in paths:
        if (Path(path).name in {"AGENTS.md", "AGENTS.override.md"}
                or path == ".github/copilot-instructions.md" or path.startswith(".github/prompts/")):
            categories.add("behavioral")
            fixtures.update(all_cases)
            if path.startswith("templates/"):
                categories.add("framework")
                compatibility = True
        elif path in reviewed_release_edits:
            categories.add("framework" if path == "RELEASE_QUALITY.md" else "documentation")
        elif (path in {"CHANGELOG.md", "docs/CI_QUALITY_GATES.md", "docs/RELEASING.md", "docs/PROGRESS.md"}
              or re.fullmatch(r"docs/(?:public/.+\.md|evidence/.+\.json)", path)):
            categories.add("documentation")
        elif path == "MIGRATION.md" or path == "scripts/framework.py" or path.startswith((
                "payload/.framework/migrations/", "payload/.framework/reconciliations/",
                "payload/.framework/project-contracts/", "optional/", "tests/fixtures/")):
            categories.add("framework")
            compatibility = True
        elif path == "templates/.codex/config.toml":
            categories.update(("behavioral", "framework"))
            fixtures.update(all_cases)
            model_changes_eligible = compatibility = True
        elif path.startswith("payload/.codex/agents/") and path.endswith(".toml"):
            categories.add("behavioral")
            fixtures.update(ROLE_CASES.get(Path(path).stem, all_cases))
            model_changes_eligible = True
        elif (path in {"PROMPTS.md", "README.md", "RELEASE_QUALITY.md"}
              or path.startswith(("payload/.framework/", "payload/.agents/", "templates/", "docs/", "examples/"))):
            categories.add("behavioral")
            fixtures.update(all_cases)
            if path.startswith("templates/"):
                compatibility = True
                categories.add("framework")
        elif (path in {"VERSION", ".gitignore", "scripts/quality_gate.py", "scripts/release_gate.py",
                       "scripts/consumer_pilot.py"}
              or path.startswith(("scripts/evaluation/", ".github/", "tests/"))):
            categories.add("framework")
            compatibility |= path in {"VERSION", "tests/test_framework.py"}
        else:
            categories.update(("behavioral", "framework"))
            fixtures.update(all_cases)
            compatibility = True
    if not categories:
        categories.add("framework")
    if categories & {"behavioral", "efficiency"} and (not fixtures or "efficiency" in categories):
        fixtures.update(all_cases)
    return Plan(tuple(key for key in CATEGORIES if key in categories),
                tuple(name for name in run.CASES if name in fixtures), compatibility,
                model_changes_eligible, tuple(sorted(quality_targets | efficiency_targets)))


def checked_sha(value):
    if not isinstance(value, str) or not revisions.COMMIT.fullmatch(value):
        raise GateError("invalid Git identity")
    return value


def diff_paths(base, head):
    checked_sha(base)
    checked_sha(head)
    if revisions.git("merge-base", base, head).decode().strip() != base:
        raise GateError("update the PR to the current protected base")
    return [os.fsdecode(path) for path in revisions.git(
        "diff", "--no-ext-diff", "--no-renames", "--name-only", "-z", base, head, "--").split(b"\0") if path]


def classify_revision(base, head, labels=()):
    paths = diff_paths(base, head)
    reviewable = sorted(REVIEWED_RELEASE_EDITS.keys() & set(paths))
    reviewed = set()
    if reviewable:
        raw = revisions.git("diff", "--no-ext-diff", "--no-renames", "--raw", "--no-abbrev", "-z",
                            base, head, "--", *reviewable).split(b"\0")
        for metadata, raw_path in zip(raw[::2], raw[1::2]):
            path = os.fsdecode(raw_path)
            before, after = REVIEWED_RELEASE_EDITS[path]
            expected = f":100644 100644 {before} {after} M".encode("ascii")
            if metadata == expected:
                reviewed.add(path)
    return classify(paths, labels, reviewed_release_edits=reviewed)


def policy_for(plan, improve, allow_models):
    if type(allow_models) is not bool or allow_models and not plan.model_changes_eligible:
        raise GateError("model changes are not declared on an eligible path")
    # The protected base still exercises the former single-target Python API.
    # CLI options and signed claims use lists and never take this legacy route.
    legacy_efficiency = isinstance(improve, str) and improve in compare.GUARDED_METRICS
    if isinstance(improve, str):
        improve = [] if improve == "quality" and "efficiency" not in plan.categories else [improve]
    if not isinstance(improve, (list, tuple)) or any(not isinstance(metric, str) for metric in improve):
        raise GateError("invalid improvement targets")
    selected = set(improve)
    targets = set(plan.improvement_targets)
    if "efficiency" in plan.categories and not targets & compare.GUARDED_METRICS:
        if legacy_efficiency:
            return compare.Policy(plan.fixtures, 2, 120, improve[0], 1, 15, {}, allow_models)
        raise GateError("add a trusted gaa:efficiency:<metric> label")
    if selected - targets or len(selected) != len(improve):
        raise GateError("improvement targets must match trusted classification labels")
    return compare.Policy(plan.fixtures, 2, 120, None, 1, 15, {}, allow_models, tuple(sorted(targets)))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def policy_digest():
    paths = [Path(__file__), ROOT / "scripts/framework.py", *(ROOT / "scripts/evaluation").glob("*.py")]
    return revisions.digest_files({path.relative_to(ROOT).as_posix(): path.read_bytes() for path in paths})


def gh_json(endpoint, *options):
    result = subprocess.run(["gh", "api", "--hostname", "github.com", endpoint, *options],
                            capture_output=True, check=True, timeout=60)
    return json.loads(result.stdout)


def pr_context(repo, number):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or type(number) is not int or number < 1:
        raise GateError("invalid repository or PR number")
    pr = gh_json(f"repos/{repo}/pulls/{number}")
    if pr["state"] != "open" or pr["base"]["ref"] != "main" or pr["base"]["repo"]["full_name"].lower() != repo.lower():
        raise GateError("PR must be open against the protected main branch")
    return {"repository": repo.lower(), "pr": number, "base": checked_sha(pr["base"]["sha"]),
            "head": checked_sha(pr["head"]["sha"]), "labels": sorted(label["name"] for label in pr["labels"]
                                                                     if label["name"] in POLICY_LABELS)}


def require_unique_head(context):
    endpoint = f'repos/{context["repository"]}/pulls?state=open&base=main&per_page=100'
    pages = gh_json(endpoint, "--paginate", "--slurp")
    numbers = {pr["number"] for page in pages for pr in page if pr["head"]["sha"] == context["head"]}
    if numbers != {context["pr"]}:
        raise GateError("each head commit must belong to exactly one open main PR")


def ssh_sign(data, key):
    with tempfile.TemporaryDirectory(prefix="gaa-evidence-") as directory:
        path = Path(directory) / "submission"
        path.write_bytes(data)
        subprocess.run(["ssh-keygen", "-Y", "sign", "-f", str(key), "-n", NAMESPACE, str(path)],
                       stdout=subprocess.DEVNULL, check=True, timeout=60)
        return path.with_suffix(".sig").read_bytes()


def ssh_verify(data, signature, public_key):
    if not re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/=]+", public_key):
        raise GateError("trusted evidence key is missing or invalid")
    with tempfile.TemporaryDirectory(prefix="gaa-evidence-") as directory:
        allowed = Path(directory) / "allowed"
        sig = Path(directory) / "signature"
        allowed.write_text(f"{SIGNER} {public_key}\n", encoding="ascii")
        sig.write_bytes(signature)
        result = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", str(allowed), "-I", SIGNER,
                                 "-n", NAMESPACE, "-s", str(sig)],
                                input=data, capture_output=True, timeout=20)
        if result.returncode:
            raise GateError("evaluation evidence signature is invalid")


def encode_submission(value, key):
    raw = canonical(value)
    if len(raw) > MAX_EVIDENCE:
        raise GateError("comparison evidence exceeds the size limit")
    data = zlib.compress(raw)
    signature = ssh_sign(data, key)
    body = "\n".join((MARKER, base64.b64encode(data).decode(), base64.b64encode(signature).decode()))
    if len(body) > MAX_COMMENT:
        raise GateError("comparison evidence exceeds the GitHub comment limit")
    return body


def decode_submission(body, public_key):
    if not isinstance(body, str) or len(body) > MAX_COMMENT:
        raise GateError("evaluation evidence exceeds the size limit")
    lines = body.splitlines()
    if len(lines) != 3 or lines[0] != MARKER:
        raise GateError("invalid evidence envelope")
    data, signature = (base64.b64decode(value, validate=True) for value in lines[1:])
    ssh_verify(data, signature, public_key)
    decoder = zlib.decompressobj()
    raw = decoder.decompress(data, MAX_EVIDENCE + 1)
    if len(raw) > MAX_EVIDENCE or not decoder.eof or decoder.unused_data:
        raise GateError("invalid compressed evidence")
    value = json.loads(raw)
    if not isinstance(value, dict) or canonical(value) != raw:
        raise GateError("invalid noncanonical evidence")
    return value


def validate_report(report, context, plan, args):
    proposed = report["policy"]
    if proposed.get("improvement_metric") is not None or not isinstance(proposed.get("improvement_metrics"), (list, tuple)):
        raise GateError("comparison policy or baseline reuse is incompatible")
    policy = policy_for(plan, proposed["improvement_metrics"], proposed["allow_model_changes"])
    if canonical(proposed) != canonical(asdict(policy)) or report["baseline_cached"] is not False:
        raise GateError("comparison policy or baseline reuse is incompatible")
    if type(report["schema"]) is not int or report["schema"] != 1 or report["baseline_tag"] != args.baseline_tag:
        raise GateError("baseline identity is incompatible")
    baseline, candidate = revisions.pair(args.baseline_tag, args.baseline_commit, context["head"],
                                         policy.allow_model_changes)
    if report["codex_version"] != args.codex_version:
        raise GateError("Codex version does not match trusted policy")
    expected_slots = [(name, repeat) for name in policy.fixtures for repeat in range(1, policy.repetitions + 1)]
    rows = report["pairs"]
    if not isinstance(rows, list) or [(row["fixture"], row["repeat"]) for row in rows] != expected_slots:
        raise GateError("required comparison slots are missing or invalid")
    for side, snapshot in (("baseline", baseline), ("candidate", candidate)):
        expected = {"commit": snapshot.commit, "version": f"v{snapshot.version}",
                    "runtime_projection": snapshot.fingerprint,
                    "models": {name: snapshot.models(run.FIXTURES[name]) for name in policy.fixtures}}
        if report[side] != expected:
            raise GateError("comparison identity, projection or models do not match")
    shared = compare.shared_runtime(policy, baseline, candidate)
    for index, row in enumerate(rows):
        fixture = row["fixture"]
        order = list(compare.slot_order(index // policy.repetitions, row["repeat"], shared))
        live_order = row.get("live_order")
        if (row.get("planned_order") != order or not isinstance(live_order, list)
                or live_order != order[:len(live_order)]):
            raise GateError("comparison runs are missing or out of order")
        if any((row.get(side) is not None) != (side in live_order) for side in ("baseline", "candidate")):
            raise GateError("comparison run evidence does not match the execution order")
        row["evidence"] = {
            side: compare.evidence_state(row.get(side), fixture, snapshot, args.codex_version)
            for side, snapshot in (("baseline", baseline), ("candidate", candidate))
        }
    decision = compare.decide(rows, policy, baseline.fingerprint != candidate.fingerprint, shared)
    if decision["outcome"] != "pass":
        raise GateError(f'trusted comparison verdict: {decision["outcome"]}')
    return decision


def verify_submission(value, context, plan, args, now):
    if (type(value["schema"]) is not int or value["schema"] != 1 or value["binding"] != context
            or value["policy_digest"] != policy_digest()):
        raise GateError("evaluation evidence does not bind to this PR and policy")
    created = value["created"]
    if type(created) is not int or not 0 <= now - created <= MAX_AGE:
        raise GateError("evaluation evidence is stale or future-dated")
    validate_report(value["comparison"], context, plan, args)


def latest_submission(comments, login):
    signed = [comment for comment in comments if comment["user"]["login"].lower() == login.lower()
              and (comment.get("body") or "").startswith(MARKER)]
    if not signed:
        raise GateError("missing signed evaluation evidence")
    return max(signed, key=lambda comment: comment["id"])["body"]


def require_trusted_checkout(context):
    if revisions.git("rev-parse", "HEAD").decode().strip() != context["base"]:
        raise GateError("run from a trusted checkout of the exact PR base commit")


def qualify(args):
    context = pr_context(args.repo, args.pr)
    require_trusted_checkout(context)
    require_unique_head(context)
    if revisions.git("status", "--porcelain").strip():
        raise GateError("trusted checkout must be clean")
    plan = classify_revision(context["base"], context["head"], context["labels"])
    policy = policy_for(plan, args.improve, args.allow_model_changes)
    if not plan.fixtures:
        print("Behavioral evidence not applicable. GitHub Actions runs deterministic validation.")
        return
    settings = SimpleNamespace(baseline_tag=args.baseline_tag, baseline_commit=args.baseline_commit,
                               candidate=context["head"], cache_dir=None)
    report = {"schema": 1, "baseline_tag": args.baseline_tag, "policy": asdict(policy), "pairs": []}
    compare.comparison(settings, policy, report)
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(report, file, indent=2, sort_keys=True)
        file.write("\n")
    print(compare.summary(report))
    # Revalidate the serialized shape and the current GitHub PR before signing.
    if pr_context(args.repo, args.pr) != context:
        raise GateError("PR changed during qualification")
    validate_report(json.loads(canonical(report)), context, plan, args)
    if args.submit:
        if args.signing_key is None:
            raise GateError("provide the trusted local signing key")
        value = {"schema": 1, "binding": context, "created": int(time.time()),
                 "policy_digest": policy_digest(), "comparison": report}
        body = encode_submission(value, args.signing_key)
        subprocess.run(["gh", "api", "--hostname", "github.com",
                        f"repos/{args.repo}/issues/{args.pr}/comments", "--method", "POST", "--input", "-"],
                       input=canonical({"body": body}), stdout=subprocess.DEVNULL, check=True, timeout=60)
        print("Signed evaluation evidence submitted.")


def verify(args):
    context = json.loads(args.context.read_bytes())
    require_trusted_checkout(context)
    if context != pr_context(context["repository"], context["pr"]):
        raise GateError("PR changed during validation")
    require_unique_head(context)
    plan = classify_revision(context["base"], context["head"], context["labels"])
    print("Categories " + ", ".join(plan.categories))
    print("Migration and compatibility " + ("required" if plan.compatibility else "not applicable"))
    if not plan.fixtures:
        print("Behavioral and efficiency comparisons not applicable.")
        return
    comments = gh_json(f'repos/{context["repository"]}/issues/{context["pr"]}/comments?per_page=100',
                       "--paginate", "--slurp")
    login = os.environ.get("GAA_EVIDENCE_LOGIN", "")
    if not login:
        raise GateError("trusted evidence submitter is not configured")
    body = latest_submission((comment for page in comments for comment in page), login)
    verify_submission(decode_submission(body, os.environ.get("GAA_EVIDENCE_PUBLIC_KEY", "")),
                      context, plan, args, time.time())
    print("Signed comparisons passed the trusted policy.")


def common(parser):
    parser.add_argument("--baseline-tag", required=True)
    parser.add_argument("--baseline-commit", required=True)
    parser.add_argument("--codex-version", required=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    context = commands.add_parser("context")
    context.add_argument("--repo", required=True)
    context.add_argument("--pr", required=True, type=int)
    context.add_argument("--unique-head", action="store_true")
    check = commands.add_parser("verify")
    common(check)
    check.add_argument("--context", required=True, type=Path)
    local = commands.add_parser("qualify")
    common(local)
    local.add_argument("--repo", required=True)
    local.add_argument("--pr", required=True, type=int)
    local.add_argument("--improve", action="append", default=[])
    local.add_argument("--allow-model-changes", action="store_true")
    local.add_argument("--signing-key", type=Path)
    local.add_argument("--submit", action="store_true")
    local.add_argument("--output", type=Path, default=Path("qualification.json"))
    args = parser.parse_args()
    try:
        if args.command == "context":
            binding = pr_context(args.repo, args.pr)
            if args.unique_head:
                require_unique_head(binding)
            print(canonical(binding).decode())
        elif args.command == "verify":
            verify(args)
        else:
            qualify(args)
    except (GateError, run.Failure) as exc:
        print(f"Quality gate failed. {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, binascii.Error,
            subprocess.SubprocessError, zlib.error):
        print("Quality gate failed. Invalid or unavailable evidence.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
