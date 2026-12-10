"""Qualify an exact main commit and authorize create-only stable publication."""

import argparse
from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from types import SimpleNamespace
import zlib

import quality_gate as gate

SEMVER = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
PILOT_CHECKS = {"install_or_upgrade", "consumer_quality_gates", "representative_codex_pilot"}
CONTROL_PATHS = (".github/workflows/ci.yml", ".github/workflows/quality-gate.yml",
                 ".github/workflows/release.yml", "scripts/quality_gate.py",
                 "scripts/release_gate.py", "scripts/consumer_pilot.py", "scripts/evaluation")


def version(tag):
    match = SEMVER.fullmatch(tag)
    if not match:
        raise gate.GateError("expected a stable SemVer tag")
    return tuple(map(int, match.groups()))


def commit_for(tag):
    return gate.checked_sha(gate.revisions.git("rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}")
                            .decode().strip())


def git_text(commit, path):
    return gate.revisions.git("show", f"{commit}:{path}").decode("utf-8")


def stable_baseline(anchor, anchor_commit, head, tags):
    if anchor not in tags or commit_for(anchor) != gate.checked_sha(anchor_commit):
        raise gate.GateError("approved stable baseline pin is missing or moved")
    stable = [tag for tag in tags if SEMVER.fullmatch(tag)]
    latest = max(stable, key=version)
    commit = commit_for(latest)
    if (version(latest) < version(anchor)
            or gate.revisions.git("merge-base", commit, head).decode().strip() != commit
            or gate.revisions.git("merge-base", anchor_commit, commit).decode().strip() != anchor_commit
            or git_text(commit, "VERSION").strip() != latest[1:]):
        raise gate.GateError("latest stable tag is incompatible with approved release history")
    return latest, commit


def release_metadata(head, baseline, bump, tags):
    tag = "v" + git_text(head, "VERSION").strip()
    candidate = version(tag)
    if tag in tags:
        raise gate.GateError("candidate version already exists")
    position = ("major", "minor", "patch").index(bump)
    previous = version(baseline)
    successor = tuple(n if i < position else n + 1 if i == position else 0
                      for i, n in enumerate(previous))
    if candidate != successor:
        raise gate.GateError("VERSION is not the next version for the declared bump")
    changelog = git_text(head, "CHANGELOG.md")
    sections = re.split(r"^## ", changelog, flags=re.MULTILINE)[1:]
    if (not sections or sections[0].splitlines()[0] != tag[1:]
            or sum(section.splitlines()[0].split()[0] == tag[1:] for section in sections
                   if section.splitlines()[0].split()) != 1):
        raise gate.GateError("CHANGELOG must start with one final heading matching VERSION")
    notes = sections[0].split("\n", 1)[1].strip()
    if not re.search(r"^- \S", notes, re.MULTILINE) or len(notes.encode()) > 10_000:
        raise gate.GateError("CHANGELOG must describe the improvements in a concise release entry")
    return tag, notes


def on_protected_main(repo, head):
    branch = gate.gh_json(f"repos/{repo}/branches/main")
    if branch["protected"] is not True or branch["commit"]["sha"] != head:
        raise gate.GateError("candidate must be the current protected main commit")


def accumulated_labels(repo, baseline, head):
    commits = set(gate.revisions.git("rev-list", f"{baseline}..{head}").decode().splitlines())
    relevant = gate.POLICY_LABELS
    pages = gate.gh_json(f"repos/{repo}/pulls?state=closed&base=main&per_page=100", "--paginate", "--slurp")
    return sorted({label["name"] for page in pages for pr in page
                   if pr.get("merged_at") and pr.get("merge_commit_sha") in commits
                   for label in pr["labels"] if label["name"] in relevant})


def policy_digest():
    files = [Path(__file__), Path(__file__).with_name("consumer_pilot.py")]
    return hashlib.sha256((gate.policy_digest() + gate.revisions.digest_files(
        {path.name: path.read_bytes() for path in files})).encode()).hexdigest()


def require_matching_policy(policy_commit, head):
    baseline = gate.revisions.git("ls-tree", "-r", "-z", policy_commit, "--", *CONTROL_PATHS)
    candidate = gate.revisions.git("ls-tree", "-r", "-z", head, "--", *CONTROL_PATHS)
    if not baseline or baseline != candidate:
        raise gate.GateError("candidate changes trusted gate code; approve and pin the policy separately")


def release_context(args):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repo):
        raise gate.GateError("invalid repository")
    if version("v" + args.codex_version) < (0, 174, 0):
        raise gate.GateError("unsupported approved Codex CLI version")
    head = gate.checked_sha(args.candidate)
    policy_commit = gate.checked_sha(args.policy_commit)
    if gate.revisions.git("rev-parse", "HEAD").decode().strip() != policy_commit:
        raise gate.GateError("run from the pinned release policy checkout")
    if gate.revisions.git("status", "--porcelain").strip():
        raise gate.GateError("release policy checkout must be clean")
    require_matching_policy(policy_commit, head)
    repo = args.repo.lower()
    on_protected_main(repo, head)
    tags = gate.revisions.git("tag", "--list").decode().splitlines()
    baseline, commit = stable_baseline(args.anchor_tag, args.anchor_commit, head, tags)
    tag, notes = release_metadata(head, baseline, args.bump, tags)
    labels = accumulated_labels(repo, commit, head)
    paths = gate.diff_paths(commit, head)
    plan = gate.classify(paths, labels)
    context = {"repository": repo, "head": head, "baseline_tag": baseline, "baseline_commit": commit,
               "tag": tag, "bump": args.bump, "labels": labels, "policy_commit": policy_commit,
               "codex_version": args.codex_version,
               "vendor_changes": any(path.startswith("optional/") for path in paths)}
    return context, plan, notes


def fresh(value, now):
    created = value["created"]
    if type(created) is not int or not 0 <= now - created <= gate.MAX_AGE:
        raise gate.GateError("release evidence is stale or future-dated")
    return created


def validate_comparison(report, context, plan):
    if not plan.fixtures:
        if report is not None:
            raise gate.GateError("unexpected comparison for this release")
        return
    if not isinstance(report, dict):
        raise gate.GateError("required release comparison evidence is missing")
    args = SimpleNamespace(baseline_tag=context["baseline_tag"], baseline_commit=context["baseline_commit"],
                           codex_version=context["codex_version"])
    return gate.validate_report(report, context, plan, args)


def validate_qualification(value, context, plan, now):
    if (value.get("schema") != 1 or value.get("kind") != "release-qualification"
            or value.get("binding") != context or value.get("policy_digest") != policy_digest()):
        raise gate.GateError("qualification does not bind to this release and policy")
    fresh(value, now)
    return validate_comparison(value.get("comparison"), context, plan)


def validate_pilot(value, context, now):
    if (value.get("schema") != 1 or value.get("kind") != "consumer-pilot"
            or value.get("binding") != context or value.get("policy_digest") != policy_digest()
            or value.get("consumer") != "sprint-poker"):
        raise gate.GateError("consumer pilot does not bind to this release and policy")
    fresh(value, now)
    gate.checked_sha(value.get("consumer_commit"))
    checks = value.get("checks")
    if not isinstance(checks, dict) or not PILOT_CHECKS <= checks.keys() or any(
            result is not True for result in checks.values()):
        raise gate.GateError("mandatory consumer pilot checks are missing or failed")
    if context.get("vendor_changes") and checks.get("optional_vendor_provenance") is not True:
        raise gate.GateError("independent optional vendor provenance verification is missing")
    scripts_path = str(Path(__file__).resolve().parent)
    added_scripts_path = scripts_path not in sys.path
    if added_scripts_path:
        sys.path.insert(0, scripts_path)
    try:
        from consumer_pilot import validate_details
    finally:
        if added_scripts_path:
            sys.path.remove(scripts_path)
    validate_details(value, context)


def reuse_comparison(path, key, context, plan, policy, now):
    value = gate.decode_submission(path.read_text(), key)
    created = fresh(value, now)
    if value.get("kind") == "release-qualification":
        validate_qualification(value, context, plan, now)
    else:
        binding = value.get("binding", {})
        if (value.get("schema") != 1 or not binding.get("pr") or binding.get("head") != context["head"]
                or binding.get("repository") != context["repository"] or value.get("policy_digest") != gate.policy_digest()):
            raise gate.GateError("prior evidence does not bind to this candidate and policy")
        validate_comparison(value.get("comparison"), context, plan)
    comparison = value["comparison"]
    if gate.canonical(comparison["policy"]) != gate.canonical(asdict(policy)):
        raise gate.GateError("prior evidence used a different improvement policy")
    return comparison, created


def qualify(args):
    context, plan, _ = release_context(args)
    report = None
    created = int(time.time())
    policy = gate.policy_for(plan, args.improve, args.allow_model_changes)
    if plan.fixtures:
        if args.reuse:
            try:
                report, created = reuse_comparison(args.reuse, args.reuse_key, context, plan, policy, created)
                print("Reused compatible signed comparison evidence.")
            except (gate.GateError, gate.run.Failure, ValueError, TypeError, KeyError,
                    OSError, zlib.error, subprocess.SubprocessError):
                print("Prior evidence is incompatible. Running a fresh comparison.")
        if report is None:
            settings = SimpleNamespace(baseline_tag=context["baseline_tag"],
                                       baseline_commit=context["baseline_commit"],
                                       candidate=context["head"], cache_dir=None)
            report = {"schema": 1, "baseline_tag": context["baseline_tag"], "policy": asdict(policy), "pairs": []}
            gate.compare.comparison(settings, policy, report)
            with args.report.open("x", encoding="utf-8") as file:
                file.write(json.dumps(report, indent=2, sort_keys=True) + "\n")
            report = json.loads(gate.canonical(report))
        validate_comparison(report, context, plan)
    current, _, _ = release_context(args)
    if current != context:
        raise gate.GateError("release changed during qualification")
    value = {"schema": 1, "kind": "release-qualification", "created": created,
             "binding": context, "policy_digest": policy_digest(), "comparison": report}
    with args.output.open("x", encoding="utf-8") as file:
        file.write(gate.encode_submission(value, args.signing_key) + "\n")
    print(f'Evidence prepared for {context["tag"]}. GitHub Actions still requires deterministic and pilot gates.')


@dataclass(frozen=True)
class QualifiedRelease:
    tag: str
    commit: str
    notes: str
    expires_at: int


def authorize(context, plan, changes, qualification, pilot, deterministic, now):
    decision = validate_qualification(qualification, context, plan, now)
    validate_pilot(pilot, context, now)
    if deterministic != "success":
        raise gate.GateError("required deterministic gates did not pass")
    comparison = qualification.get("comparison")
    behavioral = "Codex comparison was not applicable."
    # A qualified improvement may intentionally fix mandatory failures in the old baseline.
    if comparison is not None:
        slots = len(comparison["pairs"])
        behavioral = f'Codex CLI {context["codex_version"]}. All {slots} candidate slots passed. '
        if decision["shared_runtime_observations"]:
            behavioral += "Each slot used one observation of the identical runtime. No efficiency comparison was made."
        elif decision["improvements"]:
            for metric, target in decision["improvements"].items():
                unit = "percentage points" if metric in gate.compare.QUALITY_METRICS else "% reduction"
                behavioral += f'{metric} improved by {target["observed"]:.2f} {unit}. '
        else:
            behavioral += "Paired evaluation met the non-regression objective."
    notes = (f'{context["tag"]}\n\n{changes}\n\nVerification\n'
             f'- Baseline {context["baseline_tag"]} ({context["baseline_commit"]}).\n'
             f'- Categories {", ".join(plan.categories)}.\n'
             f'- Candidate and protected GitHub Actions deterministic suites passed.\n'
             f'- {behavioral}\n'
             f'- Sprint Poker pilot passed at {pilot["fixtures"]["sprint-poker"]}.\n'
             f'- MMMS upgrade and migration passed at {pilot["fixtures"]["mmms"]} and '
             f'{pilot["fixtures"]["mmms-legacy"]}.\n'
             f'- Fresh application bootstrap passed using {pilot["bootstrap_fixture"]}.\n')
    if context.get("vendor_changes"):
        notes += "- Optional vendor provenance review passed.\n"
    expires_at = min(qualification["created"], pilot["created"]) + gate.MAX_AGE
    return QualifiedRelease(context["tag"], context["head"], notes, expires_at)


def publish_tag(qualified, create_object, create_ref):
    if not isinstance(qualified, QualifiedRelease):
        raise gate.GateError("publication requires a verified release")
    oid = gate.checked_sha(create_object(qualified))
    # The ref endpoint must be create-only. A duplicate leaves existing tags untouched.
    create_ref(f"refs/tags/{qualified.tag}", oid)


def check(args):
    context, plan, notes = release_context(args)
    evidence_key = os.environ.get("GAA_EVIDENCE_PUBLIC_KEY", "")
    pilot_key = os.environ.get("GAA_PILOT_PUBLIC_KEY", "")
    if not pilot_key or pilot_key == evidence_key:
        raise gate.GateError("independent consumer pilot key is required")
    qualification = gate.decode_submission(os.environ.get("GAA_RELEASE_EVIDENCE", ""), evidence_key)
    pilot = gate.decode_submission(os.environ.get("GAA_PILOT_EVIDENCE", ""), pilot_key)
    if not args.authorization:
        validate_qualification(qualification, context, plan, time.time())
        validate_pilot(pilot, context, time.time())
        if args.plan_output:
            with args.plan_output.open("x", encoding="utf-8") as file:
                json.dump(context, file)
        print(f'{context["tag"]} evidence valid. Deterministic validation is required.')
        return
    release = authorize(context, plan, notes, qualification, pilot, args.deterministic, time.time())
    with args.authorization.open("x", encoding="utf-8") as file:
        json.dump(asdict(release), file)


def publish(args):
    if (os.environ.get("GITHUB_ACTIONS"), os.environ.get("GITHUB_REF")) != ("true", "refs/heads/release-policy"):
        raise gate.GateError("publication is restricted to the protected release workflow")
    record = json.loads(args.authorization.read_bytes())
    version(record["tag"])
    gate.checked_sha(record["commit"])
    release = QualifiedRelease(**record)
    if type(release.expires_at) is not int or time.time() > release.expires_at:
        raise gate.GateError("release evidence expired before publication")
    repo = os.environ["GITHUB_REPOSITORY"]
    on_protected_main(repo, release.commit)

    def post(endpoint, data):
        result = subprocess.run(["gh", "api", "--hostname", "github.com", "--method", "POST",
                                 f"repos/{repo}/git/{endpoint}", "--input", "-"],
                                input=gate.canonical(data), capture_output=True, check=True, timeout=30)
        return json.loads(result.stdout)

    publish_tag(release, lambda item: post("tags", {"tag": item.tag, "object": item.commit,
                                                    "type": "commit", "message": item.notes})["sha"],
                lambda name, oid: post("refs", {"ref": name, "sha": oid}))
    print(f"Published {release.tag} at {release.commit}.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("context", "qualify", "verify"):
        command = commands.add_parser(name)
        for option in ("repo", "candidate", "policy-commit", "anchor-tag", "anchor-commit", "codex-version"):
            command.add_argument(f"--{option}", required=True)
        command.add_argument("--bump", choices=("major", "minor", "patch"), required=True)
    local = commands.choices["qualify"]
    local.add_argument("--improve", action="append", default=[])
    local.add_argument("--allow-model-changes", action="store_true")
    local.add_argument("--signing-key", type=Path, required=True)
    local.add_argument("--output", type=Path, required=True)
    local.add_argument("--report", type=Path, required=True)
    local.add_argument("--reuse", type=Path)
    local.add_argument("--reuse-key", default="")
    verify = commands.choices["verify"]
    verify.add_argument("--authorization", type=Path)
    verify.add_argument("--deterministic", default="")
    verify.add_argument("--plan-output", type=Path)
    publisher = commands.add_parser("publish")
    publisher.add_argument("--authorization", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "context":
            binding, plan, _ = release_context(args)
            print(json.dumps({"binding": binding, "policy_digest": policy_digest(), "plan": asdict(plan)},
                             indent=2, sort_keys=True))
        else:
            {"qualify": qualify, "verify": check, "publish": publish}[args.command](args)
    except (gate.GateError, gate.run.Failure) as exc:
        print(f"Release blocked. {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, subprocess.SubprocessError):
        print("Release blocked. Evidence, configuration, or create-only publication failed.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
