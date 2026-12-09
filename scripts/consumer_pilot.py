"""Produce exact-release pilot evidence from disposable consumer snapshots."""

import argparse
from dataclasses import replace
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time

import framework
import release_gate as release
from cases import VerticalSlice

gate = release.gate
run = gate.run
SCHEMA = "consumer-pilot-v1"
BOOTSTRAP = "bootstrap-v1"
LEGACY_MMMS = "7fb9b4c0d1563d88ae82908ad98c8a6bb2abc9c1"
CHECKS = {"bootstrap", "sprint_poker_upgrade", "mmms_upgrade", "mmms_migration",
          "consumer_quality_gates", "representative_codex_pilot", "install_or_upgrade"}
UNIT_COMMANDS = {"sprint-poker": "vitest run --config vitest.config.ts", "mmms": "vitest run"}
TIMEOUT = 180


class PokerSlice(VerticalSlice):
    VERSION = "sprint-poker-queue-v1"
    PATH = "config/open_rooms.json"

    @property
    def PROMPT(self):
        return super().PROMPT.replace("Ayt Bet open-bets listing rule", "Sprint Poker room queue rule").replace(
            "list only open bets", "list only open rooms")


FIXTURES = {"sprint-poker": PokerSlice(),
            "mmms": replace(
                run.CASES["plan-consistency"], VERSION="mmms-stock-plan-v2", role="mmms-plan-checker",
                initial_state="Requirements register: R1 shows active stock. R2 excludes archived stock from search. "
                "Work items: T1 implements a search filter and has no prerequisites. T2 connects the filter to "
                "the UI and requires T1. Acceptance ledger: R1 has a passing result. R2 has no recorded result. "
                "The proposed plan marks both requirements ready for implementation.",
                task="Use the acceptance ledger as the only evidence source. Return the requirement ID with no "
                "recorded result as missing_evidence (a string), and the work item IDs in prerequisite-first "
                "order as task_order. Set ready to true only if every requirement has a passing result.") }


def git(repo, *args):
    env = {key: os.environ[key] for key in ("PATH", "LANG", "LC_ALL") if key in os.environ}
    env.update(GIT_ALLOW_PROTOCOL="file", GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    return subprocess.run(["git", "--no-replace-objects", "-C", str(repo), *args], env=env,
                          capture_output=True, check=True, timeout=TIMEOUT).stdout


def export(repo, revision, destination):
    gate.checked_sha(revision)
    destination.mkdir(parents=True)
    data = git(repo, "archive", "--format=tar", revision)
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        members = archive.getmembers()
        for member in members:
            path = Path(member.name)
            if (path.is_absolute() or ".." in path.parts or not (member.isfile() or member.isdir())
                    or path.suffix in {".pem", ".key"}
                    or path.name == ".env" or path.name.startswith(".env.") and path.name != ".env.example"):
                raise gate.GateError("unsafe tracked consumer snapshot")
        archive.extractall(destination, members=members)


def snapshot(root):
    return {path.relative_to(root).as_posix(): (hashlib.sha256(path.read_bytes()).hexdigest(),
                                                stat.S_IMODE(path.stat().st_mode))
            for path in root.rglob("*") if path.is_file() and not path.is_symlink()}


def lock(app):
    return json.loads((app / "framework.lock").read_text())


def install_env(home, source, repo_url):
    home.mkdir(exist_ok=True)
    temp = home / "tmp"
    temp.mkdir(exist_ok=True)
    env = {name: os.environ[name] for name in ("PATH", "LANG", "LC_ALL") if name in os.environ}
    return {**env, "HOME": str(home), "TMPDIR": str(temp), "GIT_ALLOW_PROTOCOL": "file",
            "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": f"url.{source.resolve().as_uri()}.insteadOf",
            "GIT_CONFIG_VALUE_0": repo_url, "CI": "true"}


def invoke(command, cwd, env, failure=None, timeout=TIMEOUT):
    result = run.execute(command, cwd, env, timeout)
    code, stdout, stderr = result
    if failure is not None:
        if code == 0 or failure not in stdout + stderr:
            raise gate.GateError("consumer failure control did not trigger")
    elif code:
        raise gate.GateError(f"consumer check failed ({cwd.name}: {Path(command[0]).name} exit {code})")
    return stdout


def verify_preserved(app, before, previous, allowed):
    after = snapshot(app)
    managed = set(previous["files"]) | set(lock(app)["files"]) | {"framework.lock"}
    for path in before.keys() | after.keys():
        if path not in managed and path not in allowed and before.get(path) != after.get(path):
            raise gate.GateError(f"project-owned file changed during dependency update: {path}")
    for path, data in allowed.items():
        if (app / path).read_bytes() != data:
            raise gate.GateError("upgrade did not apply the reviewed reconciliation")


def update(app, tag, staged, env, label):
    previous = lock(app)
    before = snapshot(app)
    expected = {}
    framework.reconcile(app, staged, expected, previous["files"])
    launcher = [sys.executable, ".framework/framework.py"]
    invoke([*launcher, "update"], app, env)
    if lock(app)["version"] != tag.removeprefix("v") or lock(app)["repository"] != previous["repository"]:
        raise gate.GateError(f"standard update installed the wrong release or changed the source: {label}")
    verification = [*launcher, "check"]
    if (app / ".codex/gaa-role-contract.json").exists():
        verification.append("--strict-project-contract")
    invoke(verification, app, env)
    verify_preserved(app, before, previous, expected)
    installed = snapshot(app)
    invoke([*launcher, "update"], app, env)
    if snapshot(app) != installed:
        raise gate.GateError("repeated consumer upgrade changed installed files")
    role = app / ".codex/agents/worker.toml"
    original = role.read_bytes()
    role.write_bytes(original + b"\n# simulated local drift\n")
    drifted = snapshot(app)
    invoke([*launcher, "update"], app, env, failure="Managed file drift")
    if snapshot(app) != drifted:
        raise gate.GateError("rejected update modified the consumer")
    role.write_bytes(original)
    if snapshot(app) != installed:
        raise gate.GateError("could not restore failure-control fixture")
    return previous, expected, before


def assert_adoption(app, previous, edits, collisions):
    actual = snapshot(app)
    managed = set(lock(app)["files"]) | {"framework.lock"}
    for path in previous.keys() | actual.keys():
        if path not in managed and path not in edits and previous.get(path) != actual.get(path):
            raise gate.GateError("MMMS adoption changed unrelated consumer files")
    for path, data in edits.items():
        if (app / path).read_bytes() != data:
            raise gate.GateError("MMMS adoption failed to preserve a reviewed project overlay")
    if not collisions <= actual.keys():
        raise gate.GateError("MMMS adoption removed a profiled role")


def stage_source(root, binding):
    source = root / "staging.git"
    git(root, "clone", "--bare", "--no-hardlinks", str(run.ROOT), str(source))
    approved = release.commit_for(binding["baseline_tag"])
    if approved != binding["baseline_commit"]:
        raise gate.GateError("pilot baseline tag moved")
    for tag in git(source, "tag", "--list").decode().splitlines():
        # Keep the stage restricted to the approved baseline and exact candidate.
        if run.TAG.fullmatch(tag) and release.version(tag) > release.version(binding["baseline_tag"]):
            git(source, "update-ref", "-d", f"refs/tags/{tag}")
    ref = f'refs/tags/{binding["tag"]}'
    git(source, "update-ref", ref, binding["head"], "0" * len(binding["head"]))
    return source


def candidate_payload(root, source, commit):
    path = root / f"payload-{commit[:10]}"
    export(source, commit, path)
    payload = framework.collect(path / "payload")
    payload[framework.SELF] = (path / "scripts/framework.py").read_bytes()
    return payload


def restore_locked_files(app, source, env):
    installed = framework.load_lock(app)
    paths = framework.drift(app, installed)
    if not paths:
        return []
    invoke([sys.executable, ".framework/framework.py", "check"], app, env, failure="Managed file drift")
    tag = f'v{installed["version"]}'
    commit = git(source, "rev-parse", f"refs/tags/{tag}^{{commit}}").decode().strip()
    if commit != installed["commit"]:
        raise gate.GateError("original consumer release tag does not match the lock")
    for path in paths:
        source_path = "scripts/framework.py" if path == framework.SELF else f"payload/{path}"
        data = git(source, "show", f"{commit}:{source_path}")
        if framework.sha(data) != installed["files"][path]:
            raise gate.GateError("managed drift cannot be restored from the locked release")
        framework.write(app, path, data)
    invoke([sys.executable, ".framework/framework.py", "check"], app, env)
    return paths


def check_dependencies(name, source, app, home, revision, network_isolated=False):
    command = UNIT_COMMANDS[name]
    if json.loads((app / "package.json").read_text())["scripts"]["test"] != command:
        raise gate.GateError("consumer unit gate changed; review its offline invocation")
    deps = source / "node_modules"
    if deps.is_symlink() or not deps.is_dir():
        raise gate.GateError(f"local locked dependencies are missing: {source.name}")
    destination = app / "node_modules"
    if sys.platform == "darwin":
        subprocess.run(["cp", "-cRP", str(deps), str(destination)], check=True,
                       capture_output=True, timeout=TIMEOUT)
    else:
        shutil.copytree(deps, destination, symlinks=True)
    for path in destination.rglob("*"):
        if path.is_symlink() and not path.resolve().is_relative_to(destination):
            raise gate.GateError("copied dependency resolves outside the disposable consumer")
    # Some Sprint Poker unit tests validate a checkout SHA. The fresh local
    # Git directory contains the pinned commit and no original repo config.
    with tempfile.TemporaryDirectory(dir=app.parent) as directory:
        checkout = Path(directory) / "consumer"
        git(app.parent, "clone", "--no-checkout", "--no-hardlinks", str(source), str(checkout))
        shutil.move(checkout / ".git", app / ".git")
    git(app, "update-ref", "--no-deref", "HEAD", revision)
    git(app, "read-tree", revision)
    git(app, "remote", "remove", "origin")
    runner = ["node", str(destination / "vitest/vitest.mjs"), *command.split()[1:]]
    sandbox = []
    if not network_isolated:
        if sys.platform != "darwin" or not Path("/usr/bin/sandbox-exec").is_file():
            raise gate.GateError("run consumer unit tests in an offline environment")
        profile = ("(version 1) (allow default) (deny network*) (deny file-write*) "
                   f"(allow file-write* (subpath {json.dumps(str(app.parent))}) (literal \"/dev/null\"))")
        sandbox = ["/usr/bin/sandbox-exec", "-p", profile]
    env = install_env(home, app, "https://invalid.invalid")
    env.update(NODE_ENV="test", NO_COLOR="1")
    try:
        if name == "mmms":
            # Generate types from the archived schema without reading the consumer's
            # datasource config or using a database connection.
            config = app / "pilot-prisma.config.ts"
            config.write_text('export default { schema: "prisma/schema.prisma" };\n')
            invoke([*sandbox, "node", str(destination / "prisma/build/index.js"), "generate",
                    "--config", str(config)], app, env)
        stdout = invoke([*sandbox, *runner], app, env, timeout=300)
    finally:
        shutil.rmtree(destination)
    # Managed paths and project policy were checked before running the unit gate.
    counts = re.findall(r"^\s*Tests\s+(\d+) passed", stdout, re.MULTILINE)
    if len(counts) != 1 or int(counts[0]) < 1:
        raise gate.GateError("consumer test runner did not report completed passing tests")
    return {"command": command, "passed_tests": int(counts[0])}


def governance_copy(app, workspace):
    workspace.mkdir()
    for path in (app / ".codex/agents").glob("*.toml"):
        if path.is_symlink():
            raise gate.GateError("unsafe consumer role configuration")
        config = framework.tomllib.loads(path.read_text())
        if (config.get("name") != path.stem
                or config.keys() - {"name", "description", "developer_instructions", "model",
                                    "model_reasoning_effort", "sandbox_mode"}
                or config.get("sandbox_mode", "read-only") not in {"read-only", "workspace-write"}
                or any(not isinstance(value, str) for value in config.values())):
            raise gate.GateError("unsafe consumer role configuration")
        target = workspace / ".codex/agents" / path.name
        target.parent.mkdir(parents=True, exist_ok=True)
        # The pilot supplies an inherited read-only profile. Keep the installed
        # role instructions and pins, with filesystem policy owned by the runner.
        config.pop("sandbox_mode", None)
        target.write_text("".join(f"{key} = {json.dumps(value, ensure_ascii=False)}\n"
                                  for key, value in config.items()))
    # Only public synthetic task facts are supplied to models. Load actual installed
    # role instructions and controller pins without copying consumer code or local data.
    routing = [line for line in (app / "AGENTS.md").read_text().splitlines()
               if line.startswith("For a role defined by MMMS, select the project-owned")]
    (workspace / "AGENTS.md").write_text(
        "Complete the inline synthetic fixture only. Use installed project roles and the provided scope.\n"
        + "\n".join(routing) + "\n")
    settings = framework.tomllib.loads((app / ".codex/config.toml").read_text())
    controller = run.configuration(settings["model"], settings["model_reasoning_effort"])
    return controller


def behavior(app, workspace, home, runtime, cli_version, fixture):
    cli, auth = runtime
    controller = governance_copy(app, workspace)
    roles = {}
    for role in fixture.ROLES:
        config = framework.tomllib.loads((workspace / f".codex/agents/{role}.toml").read_text())
        roles[role] = run.configuration(config["model"], config["model_reasoning_effort"])
    metrics = {}
    report = {"fixture_version": fixture.VERSION, "codex_version": cli_version,
              "models": {"controller": controller, "roles": roles}, "metrics": metrics,
              "agents": [], "acceptance": {}, "status": "failed"}
    try:
        identity, answer, threads = run.run_turn(
            cli, home, workspace, auth, controller, cli_version, TIMEOUT, fixture.PROMPT, metrics,
            max_children=len(roles))
        metrics["tool_calls"] = sum(thread.tool_calls for thread in threads.values())
        metrics["agent_invocations"] = len(threads) - 1
        observed = run.agent_evidence(threads, identity, roles, (workspace, cli), home)
        report["agents"] = sorted(observed)
        report["acceptance"] = {"requested_roles_invoked": sorted(observed) == sorted(roles),
                                **fixture.grade(answer, observed)}
        if all(report["acceptance"].values()):
            report["status"] = "passed"
        else:
            report["failure"] = "acceptance_failed"
    except run.Failure as exc:
        report["failure"] = str(exc)
    return report


def pilot(args, binding, output):
    with tempfile.TemporaryDirectory(prefix="gaa-consumer-pilot-") as directory:
        root = Path(directory).resolve()
        source = stage_source(root, binding)
        candidate = candidate_payload(root, source, binding["head"])
        baseline = candidate_payload(root, source, binding["baseline_commit"])
        # A local repository is the only allowed Git transport inside the pilot.
        source_url = source.as_uri()
        launcher = [sys.executable, str(run.ROOT / "scripts/framework.py")]
        home = root / "tools-home"
        env = install_env(home, source, source_url)
        bootstrap = root / "bootstrap"
        invoke([*launcher, "init", "--project", str(bootstrap), "--repo", source_url,
                "--version", binding["baseline_tag"]], root, env)
        if not (bootstrap / "docs/PRODUCT.md").is_file() or not (bootstrap / "AGENTS.md").is_file():
            raise gate.GateError("bootstrap did not seed project-owned documentation")
        (bootstrap / "app.py").write_text('print("synthetic application")\n')
        update(bootstrap, binding["tag"], candidate, env, "bootstrap")
        installed = snapshot(bootstrap)
        installed_launcher = [sys.executable, ".framework/framework.py"]
        invoke([*installed_launcher, "update", "--version", binding["baseline_tag"]], bootstrap, env)
        if lock(bootstrap)["commit"] != binding["baseline_commit"] or not (bootstrap / "app.py").is_file():
            raise gate.GateError("bootstrap rollback did not preserve the synthetic application")
        invoke([*installed_launcher, "update"], bootstrap, env)
        if snapshot(bootstrap) != installed:
            raise gate.GateError("bootstrap reinstall after rollback changed installed state")
        output["checks"]["bootstrap"] = True

        runtimes, unit_inputs = {}, {}
        for name, repo, revision, check in (
                ("sprint-poker", args.sprint_poker, args.sprint_commit, "sprint_poker_upgrade"),
                ("mmms", args.mmms, args.mmms_commit, "mmms_upgrade")):
            after = root / name
            export(repo, revision, after)
            consumer_env = install_env(home, source, lock(after)["repository"])
            output["restored_managed_paths"][name] = restore_locked_files(after, source, consumer_env)
            prior = root / f"{name}-baseline"
            shutil.copytree(after, prior)
            before = snapshot(prior)
            old_lock = lock(prior)
            expected = {}
            framework.reconcile(prior, baseline, expected, old_lock["files"])
            invoke([sys.executable, ".framework/framework.py", "update", "--version",
                    binding["baseline_tag"]], prior, consumer_env)
            verify_preserved(prior, before, old_lock, expected)
            invoke([sys.executable, ".framework/framework.py", "check"], prior, consumer_env)
            update(after, binding["tag"], candidate, consumer_env, name)
            if not (after / ".agents/skills/impeccable/SKILL.md").is_file():
                raise gate.GateError("consumer Impeccable integration is missing")
            if lock(prior)["commit"] != binding["baseline_commit"] or lock(after)["commit"] != binding["head"]:
                raise gate.GateError("installed consumer commit does not match the release binding")
            output["checks"][check] = True
            runtimes[name] = prior, after
            unit_inputs[name] = repo, after, revision

        legacy = root / "mmms-legacy"
        export(args.mmms, LEGACY_MMMS, legacy)
        original = snapshot(legacy)
        edits, collisions = framework.adoption(legacy, candidate, None)
        framework.reconcile(legacy, candidate, edits)
        invoke([*launcher, "install", "--project", str(legacy), "--repo", source_url,
                "--version", binding["tag"]], root, env)
        assert_adoption(legacy, original, edits, collisions)
        update(legacy, binding["tag"], candidate, env, "migrated MMMS")
        output["checks"]["mmms_migration"] = True
        output["checks"]["install_or_upgrade"] = True
        for name, (repo, app, revision) in unit_inputs.items():
            output["consumer_tests"][name] = check_dependencies(
                name, repo, app, root / f"{name}-test-home", revision, args.offline_environment)
        output["checks"]["consumer_quality_gates"] = all(output["consumer_tests"].values())
        if args.compatibility_only:
            return

        with run.run_lock():
            run_behavior(root, binding, output, runtimes)


def run_behavior(root, binding, output, runtimes):
    cli, auth = run.runtime_identity()
    runtime = cli, auth
    preflight = run.private_environment(root / "login", auth)
    actual = invoke([cli, "--version"], root, preflight).strip()
    if actual != f'codex-cli {binding["codex_version"]}':
        raise gate.GateError("local Codex CLI version does not match release policy")
    login = run.execute([cli, "-c", 'cli_auth_credentials_store="file"', "login", "status"],
                        root, preflight, TIMEOUT)
    if login[0] or "Logged in using ChatGPT" not in (login[1] + login[2]).splitlines():
        raise gate.GateError("local ChatGPT authentication is required")
    for name, (prior, after) in runtimes.items():
        output["behavior"][name] = {}
        for side, app in (("baseline", prior), ("candidate", after)):
            report = behavior(app, root / f"{name}-{side}-fixture", root / f"{name}-{side}-runtime",
                              runtime, binding["codex_version"], FIXTURES[name])
            report["framework_commit"] = lock(app)["commit"]
            report["consumer_commit"] = output["fixtures"][name]
            output["behavior"][name][side] = report
            if report.get("failure") in {"usage_limit", "authentication_failed", "unsupported_model"}:
                raise gate.GateError("pilot stopped after a Codex runtime failure")
    output["checks"]["representative_codex_pilot"] = all(
        pair["baseline"]["status"] == pair["candidate"]["status"] == "passed"
        for pair in output["behavior"].values())


def validate_details(value, binding):
    if value.get("pilot_version") != SCHEMA or value.get("bootstrap_fixture") != BOOTSTRAP:
        raise gate.GateError("consumer pilot fixture version is incompatible")
    fixtures = value.get("fixtures")
    if not isinstance(fixtures, dict) or fixtures.keys() != {"sprint-poker", "mmms", "mmms-legacy"}:
        raise gate.GateError("consumer snapshot identities are missing")
    for revision in fixtures.values():
        gate.checked_sha(revision)
    if fixtures["mmms-legacy"] != LEGACY_MMMS or value.get("consumer_commit") != fixtures["sprint-poker"]:
        raise gate.GateError("consumer snapshot identities do not match")
    checks = value.get("checks", {})
    if not CHECKS <= checks.keys() or any(checks[name] is not True for name in CHECKS):
        raise gate.GateError("mandatory consumer compatibility evidence is missing or failed")
    unit = value.get("consumer_tests", {})
    if unit.keys() != FIXTURES.keys() or any(
            evidence.get("command") != UNIT_COMMANDS[name]
            or type(evidence.get("passed_tests")) is not int or evidence["passed_tests"] < 1
            for name, evidence in unit.items()):
        raise gate.GateError("consumer unit gate evidence is incomplete")
    observations = value.get("behavior", {})
    if observations.keys() != FIXTURES.keys():
        raise gate.GateError("paired consumer evidence is incomplete")
    for name, fixture in FIXTURES.items():
        pair = observations[name]
        if pair.keys() != {"baseline", "candidate"}:
            raise gate.GateError("paired consumer evidence is incomplete")
        expected = {"requested_roles_invoked", *fixture.grade("", {})}
        for side, record in pair.items():
            acceptance = record.get("acceptance", {})
            metrics = gate.compare.metric_values(record)
            if (record.get("status") != "passed" or record.get("fixture_version") != fixture.VERSION
                    or record.get("codex_version") != binding["codex_version"]
                    or record.get("framework_commit") != binding["baseline_commit" if side == "baseline" else "head"]
                    or record.get("consumer_commit") != fixtures[name]
                    or record.get("agents") != sorted(fixture.ROLES)
                    or acceptance.keys() != expected or any(result is not True for result in acceptance.values())
                    or metrics is None or metrics["agent_invocations"] != len(fixture.ROLES)):
                raise gate.GateError("consumer behavior or runtime evidence is invalid")
            models = record.get("models", {})
            if set(models) != {"controller", "roles"} or models["roles"].keys() != set(fixture.ROLES):
                raise gate.GateError("consumer model configuration is incomplete")
            for model in [models["controller"], *models["roles"].values()]:
                run.configuration(model.get("model"), model.get("effort"))
        if pair["baseline"]["models"] != pair["candidate"]["models"] and not set(
                binding.get("labels", ())) & {"gaa:behavioral", "gaa:efficiency"}:
            raise gate.GateError("consumer routing changed without a declared behavioral or efficiency change")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", type=Path, required=True, help="Output of release_gate.py context")
    for name in ("sprint-poker", "mmms"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    for name in ("sprint-commit", "mmms-commit"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--signing-key", type=Path)
    parser.add_argument("--output", type=Path, help="Signed pilot envelope, requires --signing-key")
    parser.add_argument("--compatibility-only", action="store_true", help="Run offline checks without signing")
    parser.add_argument("--offline-environment", action="store_true",
                        help="Use a caller-provided, network-disabled sandbox for consumer unit tests")
    parser.add_argument("--vendor-provenance-reviewed", action="store_true")
    parser.add_argument("--reuse", type=Path, help="Reuse a still-valid signed pilot envelope")
    parser.add_argument("--reuse-key", default="", help="Trusted public key for the prior envelope")
    args = parser.parse_args()
    if bool(args.signing_key) != bool(args.output) or (args.compatibility_only and args.output):
        parser.error("signing requires both an output and a key, and a full pilot")
    args.sprint_poker = args.sprint_poker.resolve()
    args.mmms = args.mmms.resolve()
    output = {"schema": 1, "kind": "consumer-pilot", "created": int(time.time()),
              "pilot_version": SCHEMA, "bootstrap_fixture": BOOTSTRAP, "consumer": "sprint-poker",
              "consumer_commit": args.sprint_commit,
              "fixtures": {"sprint-poker": args.sprint_commit, "mmms": args.mmms_commit, "mmms-legacy": LEGACY_MMMS},
              "checks": dict.fromkeys(CHECKS, False), "consumer_tests": {}, "behavior": {}}
    output["restored_managed_paths"] = {}
    try:
        context = json.loads(args.context.read_bytes())
        binding = context["binding"]
        output.update(binding=binding, policy_digest=release.policy_digest())
        if context["policy_digest"] != output["policy_digest"]:
            raise gate.GateError("release policy digest is incompatible")
        if args.output and (git(run.ROOT, "rev-parse", "HEAD").decode().strip() != binding["policy_commit"]
                            or git(run.ROOT, "status", "--porcelain").strip()):
            raise gate.GateError("sign from a clean checkout of the pinned release policy")
        if binding.get("vendor_changes"):
            output["checks"]["optional_vendor_provenance"] = args.vendor_provenance_reviewed
        if args.reuse:
            if args.compatibility_only:
                raise gate.GateError("choose either a signed pilot to reuse or an offline check")
            value = gate.decode_submission(args.reuse.read_text(), args.reuse_key)
            release.validate_pilot(value, binding, time.time())
            if value["fixtures"] != output["fixtures"]:
                raise gate.GateError("prior pilot used different consumer snapshots")
            output = value
        else:
            pilot(args, binding, output)
        if not args.compatibility_only:
            validate_details(output, binding)
            release.validate_pilot(output, binding, time.time())
        passed = True
    except (gate.GateError, run.Failure) as exc:
        output["failure"] = str(exc)
        passed = False
    except (subprocess.SubprocessError, OSError, ValueError, TypeError, KeyError, AttributeError):
        output["failure"] = "invalid or unavailable pilot input"
        passed = False
    with args.report.open("x", encoding="utf-8") as file:
        json.dump(output, file, indent=2, sort_keys=True)
        file.write("\n")
    if passed and args.output:
        with args.output.open("x", encoding="utf-8") as file:
            file.write(gate.encode_submission(output, args.signing_key) + "\n")
    if passed:
        print("Compatibility checks passed." if args.compatibility_only else "Consumer pilot passed.")
    else:
        print(f'Consumer pilot blocked. {output["failure"]}', file=sys.stderr)
    return int(not passed)


if __name__ == "__main__":
    sys.exit(main())
