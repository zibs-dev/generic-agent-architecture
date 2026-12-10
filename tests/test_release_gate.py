"""Release qualification and create-only publication regression tests."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import release_gate as release
import consumer_pilot as consumers
sys.path.pop(0)
gate = release.gate

NOW = 1_800_000_000
HEAD = "a" * 40
BASE = "b" * 40
CONTEXT = {"head": HEAD, "repository": "example/gaa", "tag": "v1.2.21", "baseline_tag": "v1.2.20",
           "baseline_commit": BASE, "codex_version": "0.174.0"}
PILOT_FIXTURES = {
    "sprint-poker": (
        "sprint-poker-queue-v1",
        ("test-auditor", "worker"),
        ("audit_traceability", "auditor_scope", "candidate_handoff", "candidate_scope", "controller_scope",
         "controller_traceability", "gate_empty", "gate_exclude_cancelled", "gate_exclude_settled",
         "gate_newest_first", "gates_executed"),
    ),
    "mmms": (
        "mmms-stock-plan-v2",
        ("mmms-plan-checker",),
        ("controller_missing_evidence", "controller_ready", "controller_scope", "controller_task_order",
         "specialist_missing_evidence", "specialist_ready", "specialist_scope", "specialist_task_order"),
    ),
}


class ReleaseGateTests(unittest.TestCase):
    def evidence(self, kind, **data):
        return {"schema": 1, "kind": kind, "binding": CONTEXT, "policy_digest": release.policy_digest(),
                "created": NOW - 1, **data}

    def pilot(self):
        revisions = {"sprint-poker": "c" * 40, "mmms": "d" * 40,
                     "mmms-legacy": "7fb9b4c0d1563d88ae82908ad98c8a6bb2abc9c1"}
        behavior = {}
        for name, (fixture_version, roles, grades) in PILOT_FIXTURES.items():
            behavior[name] = {}
            for side, commit in (("baseline", BASE), ("candidate", HEAD)):
                behavior[name][side] = {
                    "fixture_version": fixture_version,
                    "codex_version": CONTEXT["codex_version"],
                    "consumer_commit": revisions[name],
                    "framework_commit": commit,
                    "status": "passed",
                    "agents": list(roles),
                    "acceptance": dict.fromkeys({"requested_roles_invoked", *grades}, True),
                    "metrics": {"duration_seconds": 1.0, "tokens": {}, "tool_calls": 2,
                                "agent_invocations": len(roles)},
                    "models": {"controller": {"model": "sol", "effort": "medium"},
                               "roles": {role: {"model": "sol", "effort": "medium"} for role in roles}},
                }
        return self.evidence(
            "consumer-pilot", consumer="sprint-poker", consumer_commit=revisions["sprint-poker"],
            pilot_version="consumer-pilot-v1", bootstrap_fixture="bootstrap-v1", fixtures=revisions,
            checks=dict.fromkeys({"bootstrap", "sprint_poker_upgrade", "mmms_upgrade", "mmms_migration",
                                  "consumer_quality_gates", "representative_codex_pilot", "install_or_upgrade"},
                                 True),
            behavior=behavior,
            consumer_tests={"sprint-poker": {"command": "vitest run --config vitest.config.ts", "passed_tests": 1},
                            "mmms": {"command": "vitest run", "passed_tests": 1}},
            evidence_url="https://github.com/example/pilot/actions/runs/42")

    def test_mixed_release_categories_and_failed_evaluation_block(self):
        plan = gate.classify(["payload/.codex/agents/security-reviewer.toml", "scripts/framework.py",
                              "CHANGELOG.md"], ["gaa:efficiency"])
        self.assertEqual(plan.categories, ("behavioral", "efficiency", "framework", "documentation"))
        self.assertTrue(plan.compatibility and plan.fixtures)
        invalid = self.evidence("release-qualification", comparison=None)
        with self.assertRaisesRegex(gate.GateError, "comparison evidence is missing"):
            release.authorize(CONTEXT, plan, "- Improvement", invalid, self.pilot(), "success", NOW)
        invalid["comparison"] = {"outcome": "pass"}
        with patch.object(gate, "validate_report", side_effect=gate.GateError("trusted comparison verdict: fail")):
            with self.assertRaisesRegex(gate.GateError, "verdict: fail"):
                release.authorize(CONTEXT, plan, "- Improvement", invalid, self.pilot(), "success", NOW)

    def test_release_accumulates_named_objectives_from_merged_prs(self):
        names = ["gaa:quality-improvement:security", "gaa:efficiency:input_tokens"]
        merged = {"merged_at": "2026-12-10", "merge_commit_sha": HEAD,
                  "labels": [{"name": name} for name in [*names, "unrelated"]]}
        with (patch.object(gate.revisions, "git", return_value=f"{HEAD}\n".encode()),
              patch.object(gate, "gh_json", return_value=[[merged, {**merged, "merge_commit_sha": BASE}]])):
            labels = release.accumulated_labels("example/gaa", BASE, HEAD)
        self.assertEqual(labels, sorted(names))
        plan = gate.classify(["CHANGELOG.md"], labels)
        self.assertEqual(gate.policy_for(plan, [], False).improvement_metrics, ("input_tokens", "security"))

    def test_release_notes_describe_shared_runtime_without_measured_gain(self):
        plan = gate.classify(["AGENTS.md"])
        qualification = self.evidence("release-qualification", comparison={"pairs": [{"baseline": None}]})
        with patch.object(release, "validate_qualification", return_value={
                "shared_runtime_observations": True, "improvements": {}}):
            result = release.authorize(CONTEXT, plan, "- Maintenance", qualification, self.pilot(), "success", NOW)
        self.assertIn("All 1 candidate slots passed", result.notes)
        self.assertIn("one observation of the identical runtime", result.notes)
        self.assertNotIn("improved", result.notes)

    def test_stale_either_signature_and_missing_pilot_or_deterministic_block(self):
        plan = gate.classify(["CHANGELOG.md"])
        qualification = self.evidence("release-qualification", comparison=None)
        pilot = self.pilot()
        for qual, proof, tests, error in (
                ({**qualification, "created": NOW - gate.MAX_AGE - 1}, pilot, "success", "stale"),
                (qualification, {**pilot, "created": NOW + 1}, "success", "future-dated"),
                (qualification, {**pilot, "checks": {}}, "success", "pilot checks"),
                (qualification, {**pilot, "binding": {**CONTEXT, "head": BASE}}, "success", "bind"),
                (qualification, pilot, "skipped", "deterministic gates")):
            with self.subTest(error=error), self.assertRaisesRegex(gate.GateError, error):
                release.authorize(CONTEXT, plan, "- Explain documentation", qual, proof, tests, NOW)

    def test_reuse_keeps_original_age_and_requires_exact_improvement_policy(self):
        plan = gate.classify(["payload/.codex/agents/security-reviewer.toml"])
        policy = gate.policy_for(plan, [], False)
        report = {"policy": release.asdict(policy), "pairs": []}
        previous = {"schema": 1, "binding": {"pr": 42, "head": HEAD, "repository": CONTEXT["repository"]},
                    "policy_digest": gate.policy_digest(), "comparison": report, "created": NOW - 123}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "signed"
            path.write_text("synthetic signed envelope")
            with (patch.object(gate, "decode_submission", return_value=previous),
                  patch.object(release, "validate_comparison") as validate):
                self.assertEqual(release.reuse_comparison(path, "key", CONTEXT, plan, policy, NOW),
                                 (report, NOW - 123))
                validate.assert_called_once_with(report, CONTEXT, plan)
                report["policy"]["minimum_improvement"] = 0
                with self.assertRaisesRegex(gate.GateError, "different improvement policy"):
                    release.reuse_comparison(path, "key", CONTEXT, plan, policy, NOW)

    def test_vendor_changes_require_independent_provenance_confirmation(self):
        context = {**CONTEXT, "vendor_changes": True}
        pilot = {**self.pilot(), "binding": context}
        with self.assertRaisesRegex(gate.GateError, "vendor provenance"):
            release.validate_pilot(pilot, context, NOW)
        pilot["checks"]["optional_vendor_provenance"] = True
        release.validate_pilot(pilot, context, NOW)

    def test_pilot_validation_imports_consumer_module_without_scripts_path(self):
        pilot = self.pilot()
        with patch.dict(sys.modules):
            sys.modules.pop("consumer_pilot", None)
            release.validate_pilot(pilot, CONTEXT, NOW)

    def test_release_signer_cannot_stand_in_for_the_pilot(self):
        context = CONTEXT, gate.classify(["CHANGELOG.md"]), "- Docs"
        for value in ("", "same-key"):
            with (patch.object(release, "release_context", return_value=context),
                  patch.dict(os.environ, {"GAA_EVIDENCE_PUBLIC_KEY": "same-key", "GAA_PILOT_PUBLIC_KEY": value}),
                  self.assertRaisesRegex(gate.GateError, "independent consumer pilot key")):
                release.check(SimpleNamespace())

    def test_policy_drift_and_unprotected_or_stale_main_block(self):
        with patch.object(gate.revisions, "git", side_effect=[b"trusted", b"edited"]):
            with self.assertRaisesRegex(gate.GateError, "changes trusted gate code"):
                release.require_matching_policy(BASE, HEAD)
        for data in ({"protected": False, "commit": {"sha": HEAD}},
                     {"protected": True, "commit": {"sha": BASE}}):
            with patch.object(gate, "gh_json", return_value=data):
                with self.assertRaisesRegex(gate.GateError, "protected main"):
                    release.on_protected_main(CONTEXT["repository"], HEAD)

    def test_version_bump_and_final_changelog_agree(self):
        metadata = {"VERSION": "1.3.0\n", "CHANGELOG.md": "# Changelog\n\n## 1.3.0\n\n- Add adapter.\n"}
        with patch.object(release, "git_text", side_effect=lambda _, file: metadata[file]):
            self.assertEqual(release.release_metadata(HEAD, "v1.2.20", "minor", []),
                             ("v1.3.0", "- Add adapter."))
            with self.assertRaisesRegex(gate.GateError, "already exists"):
                release.release_metadata(HEAD, "v1.2.20", "minor", ["v1.3.0"])
            with self.assertRaisesRegex(gate.GateError, "declared bump"):
                release.release_metadata(HEAD, "v1.2.20", "patch", [])
            metadata["CHANGELOG.md"] = metadata["CHANGELOG.md"].replace("## 1.3.0", "## 1.3.0 (unreleased)")
            with self.assertRaisesRegex(gate.GateError, "final heading"):
                release.release_metadata(HEAD, "v1.2.20", "minor", [])

    def test_create_only_publication_in_disposable_git_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            def git(*args, input=None):
                return subprocess.run(["git", "-C", directory, *args], input=input, text=True,
                                      check=True, capture_output=True).stdout.strip()

            git("init", "--initial-branch=main")
            git("config", "user.email", "test@example.invalid")
            git("config", "user.name", "Release Test")
            for name in ("payload", "templates"):
                shutil.copytree(ROOT / name, Path(directory, name))
            Path(directory, "scripts").mkdir()
            shutil.copyfile(ROOT / "scripts/framework.py", Path(directory, "scripts/framework.py"))
            Path(directory, "VERSION").write_text("1.2.19\n")
            git("add", ".")
            git("commit", "-m", "stable")
            original = git("rev-parse", "HEAD")
            git("tag", "v1.2.19")
            Path(directory, "VERSION").write_text("1.2.20\n")
            git("commit", "-am", "second stable")
            floor = git("rev-parse", "HEAD")
            git("tag", "-a", "v1.2.20", "-m", "approved baseline")
            Path(directory, "VERSION").write_text("1.2.21\n")
            git("commit", "-am", "candidate")
            head = git("rev-parse", "HEAD")
            with patch.object(gate.revisions, "git", side_effect=lambda *args: git(*args).encode()):
                self.assertEqual(release.stable_baseline("v1.2.19", original, head,
                                                       ["v1.2.19", "v1.2.20", "v2.0.0-rc.1"]),
                                 ("v1.2.20", floor))
                with self.assertRaisesRegex(gate.GateError, "pin is missing or moved"):
                    release.stable_baseline("v1.2.20", original, head, ["v1.2.20"])
            context = {**CONTEXT, "head": head}
            qualification = {**self.evidence("release-qualification", comparison=None), "binding": context}
            pilot = {**self.pilot(), "binding": context}
            for pair in pilot["behavior"].values():
                pair["candidate"]["framework_commit"] = head
            plan = gate.classify(["CHANGELOG.md"])
            keys = {}
            for name in ("evaluation", "pilot"):
                key = Path(directory, f"{name}-key")
                subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)],
                               check=True, capture_output=True)
                keys[name] = (key, " ".join(key.with_suffix(".pub").read_text().split()[:2]))
            environment = {
                "GAA_RELEASE_EVIDENCE": gate.encode_submission(qualification, keys["evaluation"][0]),
                "GAA_PILOT_EVIDENCE": gate.encode_submission(pilot, keys["pilot"][0]),
                "GAA_EVIDENCE_PUBLIC_KEY": keys["evaluation"][1], "GAA_PILOT_PUBLIC_KEY": keys["pilot"][1],
            }
            authorization = Path(directory, "authorization.json")
            with (patch.object(release, "release_context", return_value=(context, plan, "- Explain setup")),
                  patch.object(release.time, "time", return_value=NOW), patch.dict(os.environ, environment)):
                release.check(SimpleNamespace(authorization=authorization, deterministic="success"))
            qualified = release.QualifiedRelease(**json.loads(authorization.read_text()))

            def create_tag(item):
                return git("mktag", input=f"object {item.commit}\ntype commit\ntag {item.tag}\n"
                           f"tagger Release Test <test@example.invalid> {NOW} +0000\n\n{item.notes}")

            def create_ref(ref, oid):
                git("update-ref", "--stdin", input=f"create {ref} {oid}\n")

            with self.assertRaisesRegex(gate.GateError, "verified release"):
                release.publish_tag(None, create_tag, create_ref)
            with tempfile.TemporaryDirectory() as consumer:
                root = Path(consumer)
                subprocess.run([sys.executable, str(ROOT / "scripts/framework.py"), "init",
                                "--project", consumer, "--repo", directory, "--version", "latest"],
                               check=True, capture_output=True)
                launcher = [sys.executable, ".framework/framework.py", "update"]
                subprocess.run(launcher, cwd=root, check=True, capture_output=True)
                self.assertEqual(consumers.lock(root)["commit"], floor)
                unpublished = subprocess.run([*launcher, "--version", "v1.2.21"], cwd=root, capture_output=True)
                self.assertNotEqual(unpublished.returncode, 0)
                self.assertEqual(consumers.lock(root)["commit"], floor)
                release.publish_tag(qualified, create_tag, create_ref)
                subprocess.run(launcher, cwd=root, check=True, capture_output=True)
                self.assertEqual(consumers.lock(root)["commit"], head)
            self.assertEqual(git("rev-parse", "v1.2.21^{commit}"), head)
            self.assertIn("protected GitHub Actions deterministic", git("cat-file", "-p", "v1.2.21"))
            with self.assertRaises(subprocess.CalledProcessError):
                release.publish_tag(qualified, create_tag, create_ref)
            self.assertEqual(git("rev-parse", "v1.2.20^{commit}"), floor)

    def test_pilot_rejects_failed_missing_and_mismatched_consumer_evidence(self):
        for bad in ("fixture", "failure", "candidate", "agent"):
            pilot = self.pilot()
            case = pilot["behavior"]["mmms"]["candidate"]
            if bad == "fixture":
                del pilot["fixtures"]["mmms"]
            elif bad == "failure":
                case["status"] = "failed"
            elif bad == "candidate":
                case["framework_commit"] = BASE
            else:
                case["agents"] = ["plan-checker"]
            with self.subTest(bad=bad), self.assertRaises(gate.GateError):
                release.validate_pilot(pilot, CONTEXT, NOW)

    def test_pilot_projection_preserves_instructions_and_owns_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = root / "consumer"
            role = app / ".codex/agents/worker.toml"
            role.parent.mkdir(parents=True)
            role.write_text('name = "worker"\nmodel = "sol"\nmodel_reasoning_effort = "medium"\n'
                            'developer_instructions = "Implement synthetic rule"\nsandbox_mode = "workspace-write"\n')
            (app / ".codex/config.toml").write_text('model = "sol"\nmodel_reasoning_effort = "medium"\n')
            (app / "AGENTS.md").write_text("Project instructions")
            (app / "private.txt").write_text("not part of the pilot fixture")
            workspace = root / "readonly"
            consumers.governance_copy(app, workspace)
            projected = (workspace / ".codex/agents/worker.toml").read_text()
            self.assertIn("Implement synthetic rule", projected)
            self.assertNotIn("sandbox_mode", projected)
            self.assertFalse((workspace / "private.txt").exists())
            with role.open("a") as file:
                file.write("mcp_servers = {}\n")
            with self.assertRaisesRegex(gate.GateError, "unsafe consumer role"):
                consumers.governance_copy(app, root / "unsafe")

    def test_real_publisher_rejects_non_workflow_invocation(self):
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "false"}):
            with self.assertRaisesRegex(gate.GateError, "protected release workflow"):
                release.publish(SimpleNamespace())
