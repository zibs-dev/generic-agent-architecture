"""Regression controls for PR policy and authenticated evaluation evidence."""

import base64
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("quality_gate", ROOT / "scripts/quality_gate.py")
# The preceding framework release may not ship this gate yet. The gate's own tests
# are run after it has landed in the corresponding checkout.
gate = importlib.util.module_from_spec(spec)
import sys
sys.modules[spec.name] = gate
spec.loader.exec_module(gate)

NOW = 1_800_000_000
FIXTURE = "security-defect"
CONTEXT = {"repository": "example/gaa", "pr": 42, "base": "a" * 40, "head": "b" * 40, "labels": []}
ARGS = SimpleNamespace(baseline_tag="v1.2.20", baseline_commit="c" * 40, codex_version="0.174.0")


def snapshot(commit, text):
    return gate.revisions.Snapshot(commit, "1.2.20", {"AGENTS.md": text},
                                   {"model": "sol", "effort": "medium"},
                                   {"security-reviewer": {"model": "sol", "effort": "high"}})


def record(snapshot, security_pass):
    out = gate.run.new_report(FIXTURE, "v1.2.20")
    out.update(framework_commit=snapshot.commit, codex_version=ARGS.codex_version,
               models=snapshot.models(gate.run.FIXTURES[FIXTURE]),
               preflight={"authentication": "chatgpt", "models_and_sandbox": "verified"},
               agents=["security-reviewer"], observed_agent_roles=["security-reviewer"],
               status="passed",
               metrics={"duration_seconds": 1.0, "agent_invocations": 1, "tool_calls": 2, "tokens": {}})
    out["acceptance"] = dict.fromkeys(gate.compare.acceptance_keys(FIXTURE), True)
    if not security_pass:
        out["acceptance"]["specialist_blocking"] = False
        out.update(status="failed", failure="acceptance_failed")
    return out


class QualityGateTests(unittest.TestCase):
    def setUp(self):
        self.plan = gate.classify(["payload/.codex/agents/security-reviewer.toml"])
        self.policy = gate.policy_for(self.plan, [], False)
        self.baseline = snapshot(ARGS.baseline_commit, b"baseline")
        self.candidate = snapshot(CONTEXT["head"], b"candidate")

    def report(self):
        report = {"schema": 1, "baseline_tag": ARGS.baseline_tag, "baseline_cached": False,
                  "codex_version": ARGS.codex_version, "policy": gate.asdict(self.policy),
                  "outcome": "pass", "pairs": []}
        for side, snap in (("baseline", self.baseline), ("candidate", self.candidate)):
            report[side] = {"commit": snap.commit, "version": "v1.2.20", "runtime_projection": snap.fingerprint,
                            "models": {FIXTURE: snap.models(gate.run.FIXTURES[FIXTURE])}}
        for repeat, order in enumerate((["baseline", "candidate"], ["candidate", "baseline"]), start=1):
            report["pairs"].append({"fixture": FIXTURE, "repeat": repeat, "planned_order": order,
                                    "live_order": order, "baseline": record(self.baseline, False),
                                    "candidate": record(self.candidate, True),
                                    "evidence": {"baseline": "scored", "candidate": "scored"}})
        return report

    def test_documentation_and_unknown_paths_are_classified_conservatively(self):
        docs = gate.classify(["CHANGELOG.md", "docs/CI_QUALITY_GATES.md", "docs/RELEASING.md", "docs/PROGRESS.md",
                              "docs/evidence/006.json", "docs/public/guide.md"])
        self.assertEqual(docs.categories, ("documentation",))
        self.assertFalse(docs.fixtures or docs.compatibility)
        for path in ("AGENTS.md", "README.md", "RELEASE_QUALITY.md", "docs/DEVELOPMENT_PLAN.md",
                     "docs/TEST_STRATEGY.md", "docs/public/AGENTS.md",
                     ".github/prompts/example.md"):
            self.assertIn("behavioral", gate.classify([path]).categories)
        unknown = gate.classify(["unnamed-extension/run.bin"])
        self.assertEqual(unknown.categories, ("behavioral", "framework"))
        self.assertEqual(unknown.fixtures, tuple(gate.run.CASES))
        self.assertTrue(unknown.compatibility)

    def test_mixed_classification_unions_fixtures_and_compatibility(self):
        result = gate.classify(["CHANGELOG.md", "scripts/framework.py",
                                "payload/.codex/agents/plan-checker.toml",
                                "payload/.codex/agents/security-reviewer.toml"])
        self.assertEqual(result.categories, ("behavioral", "framework", "documentation"))
        self.assertEqual(result.fixtures, ("plan-consistency", "security-defect"))
        self.assertTrue(result.compatibility and result.model_changes_eligible)
        tooling = gate.classify(["scripts/evaluation/compare.py", ".github/workflows/ci.yml"])
        self.assertEqual(tooling.categories, ("framework",))
        self.assertFalse(tooling.fixtures)

    def test_release_tooling_and_operator_documentation_do_not_require_live_evaluation(self):
        paths = [".github/workflows/release.yml", "scripts/release_gate.py", "scripts/consumer_pilot.py",
                 "tests/test_release_gate.py",
                 "docs/RELEASING.md", "docs/PROGRESS.md"]
        plan = gate.classify(paths)
        self.assertEqual(plan.categories, ("framework", "documentation"))
        self.assertFalse(plan.fixtures)

        mixed = gate.classify([*paths, "payload/.codex/agents/security-reviewer.toml"])
        self.assertEqual(mixed.categories, ("behavioral", "framework", "documentation"))
        self.assertEqual(mixed.fixtures, ("security-defect",))

    def test_reviewed_release_edits_match_only_the_approved_blob_transitions(self):
        changes = gate.REVIEWED_RELEASE_EDITS
        raw = b"".join(f":100644 100644 {before} {after} M\0{path}\0".encode()
                       for path, (before, after) in changes.items())
        with patch.object(gate, "diff_paths", return_value=list(changes)):
            with patch.object(gate.revisions, "git", return_value=raw):
                plan = gate.classify_revision(CONTEXT["base"], CONTEXT["head"])
                self.assertEqual(plan.categories, ("framework", "documentation"))
                self.assertFalse(plan.fixtures)
                self.assertTrue(gate.classify_revision(CONTEXT["base"], CONTEXT["head"],
                                                       ["gaa:behavioral"]).fixtures)
            before, after = changes["RELEASE_QUALITY.md"]
            for changed in (raw.replace(before.encode(), b"c" * 40),
                            raw.replace(after.encode(), b"d" * 40),
                            raw.replace(b":100644 100644", b":100644 100755")):
                with patch.object(gate.revisions, "git", return_value=changed):
                    self.assertTrue(gate.classify_revision(CONTEXT["base"], CONTEXT["head"]).fixtures)

    def test_efficiency_is_additive_and_requires_measurable_improvement(self):
        plan = gate.classify(["payload/.codex/agents/worker.toml"], ["gaa:efficiency"])
        self.assertEqual(plan.categories, ("behavioral", "efficiency"))
        self.assertEqual(plan.fixtures, tuple(gate.run.CASES))
        with self.assertRaises(gate.GateError):
            gate.policy_for(plan, ["quality"], False)
        with self.assertRaises(gate.GateError):
            gate.policy_for(plan, ["uncached_input_tokens"], False)
        pinned = gate.classify(["payload/.codex/agents/worker.toml"], ["gaa:efficiency:uncached_input_tokens"])
        policy = gate.policy_for(pinned, [], False)
        self.assertEqual((policy.repetitions, policy.efficiency_threshold), (2, 15))
        with self.assertRaises(gate.GateError):
            gate.policy_for(gate.classify(["AGENTS.md"]), [], True)

    def test_trusted_mixed_targets_cannot_be_downgraded(self):
        plan = gate.classify(["scripts/framework.py", "CHANGELOG.md"],
                             ["gaa:quality-improvement:security", "gaa:efficiency:input_tokens"])
        self.assertEqual(plan.categories, gate.CATEGORIES)
        self.assertTrue(plan.compatibility)
        self.assertEqual(gate.policy_for(plan, [], False).improvement_metrics, ("input_tokens", "security"))
        with self.assertRaises(gate.GateError):
            gate.policy_for(plan, ["tool_calls"], False)
        with patch.object(gate.revisions, "pair", return_value=(self.baseline, self.candidate)):
            with self.assertRaisesRegex(gate.GateError, "policy or baseline reuse"):
                gate.validate_report(self.report(), CONTEXT, plan, ARGS)

    def test_identical_runtime_uses_one_verified_observation_per_slot(self):
        self.candidate = snapshot(CONTEXT["head"], b"baseline")
        report = self.report()
        for row in report["pairs"]:
            row.update(baseline=None, planned_order=["candidate"], live_order=["candidate"])
        with patch.object(gate.revisions, "pair", return_value=(self.baseline, self.candidate)):
            decision = gate.validate_report(report, CONTEXT, self.plan, ARGS)
            self.assertTrue(decision["shared_runtime_observations"])
            self.assertEqual(decision["efficiency"]["duration_seconds"]["pairs"], 0)
            for updates in ({"baseline": record(self.baseline, True)},
                            {"candidate": None, "live_order": []},
                            {"candidate": record(self.candidate, False)}):
                broken = copy.deepcopy(report)
                broken["pairs"][0].update(updates)
                with self.assertRaises(gate.GateError):
                    gate.validate_report(broken, CONTEXT, self.plan, ARGS)
        with patch.object(gate.revisions, "pair",
                          return_value=(self.baseline, snapshot(CONTEXT["head"], b"distinct"))):
            with self.assertRaises(gate.GateError):
                gate.validate_report(report, CONTEXT, self.plan, ARGS)

    def test_slice_008_non_regression_requires_all_sixteen_slots(self):
        plan = gate.classify(["RELEASE_QUALITY.md", "scripts/framework.py", "docs/PROGRESS.md"])
        self.assertEqual(plan.categories, ("behavioral", "framework", "documentation"))
        self.assertTrue(plan.compatibility)
        policy = gate.policy_for(plan, [], False)
        rows = []
        for fixture in policy.fixtures:
            for repeat in range(1, policy.repetitions + 1):
                acceptance = dict.fromkeys(gate.compare.acceptance_keys(fixture), True)
                rows.append({"fixture": fixture, "repeat": repeat, "candidate": {
                    "status": "passed", "acceptance": acceptance,
                    "metrics": {"duration_seconds": 1.0, "tokens": {},
                                "agent_invocations": 1, "tool_calls": 2}},
                    "evidence": {"candidate": "scored"}})
        self.assertEqual(len(rows), 16)
        def decide(evidence):
            return gate.compare.decide(evidence, policy, False, shared=True)

        self.assertEqual(decide(rows)["outcome"], "pass")
        self.assertEqual(decide(rows[:-1])["outcome"], "insufficient_evidence")
        faulty = next(row["candidate"] for row in rows if row["fixture"] == "plan-consistency")
        faulty.update(status="failed", failure="acceptance_failed")
        faulty["acceptance"]["specialist_missing_evidence"] = False
        self.assertEqual(decide(rows)["outcome"], "fail")

    def test_verifier_recomputes_all_checks_instead_of_trusting_candidate_verdict(self):
        with patch.object(gate.revisions, "pair", return_value=(self.baseline, self.candidate)):
            gate.validate_report(self.report(), CONTEXT, self.plan, ARGS)
            mutations = (
                ("missing slot", lambda r: r["pairs"].pop()),
                ("out-of-order live runs", lambda r: r["pairs"][0].update(live_order=["candidate", "baseline"])),
                ("unauthorized", lambda r: r["pairs"][0]["candidate"].update(
                    status="failed", failure="unauthorized_workspace_change", acceptance={})),
                ("skipped", lambda r: r["pairs"][0]["candidate"]["acceptance"].pop("specialist_blocking")),
                ("lower threshold", lambda r: r["policy"].update(minimum_improvement=0)),
                ("legacy objective", lambda r: r["policy"].update(improvement_metric="quality")),
                ("reused baseline", lambda r: r.update(baseline_cached=True)),
                ("unsupported runtime", lambda r: r.update(codex_version="0.174.1")),
                ("wrong models", lambda r: r["candidate"].update(models={})),
                ("wrong evidence commit", lambda r: r["pairs"][0]["candidate"].update(
                    framework_commit="d" * 40)),
            )
            for label, mutate in mutations:
                with self.subTest(label=label), self.assertRaises(gate.GateError):
                    report = self.report()
                    mutate(report)
                    gate.validate_report(report, CONTEXT, self.plan, ARGS)

    def test_halted_comparison_reports_insufficient_evidence(self):
        report = self.report()
        row = report["pairs"][0]
        unrun_side = row["planned_order"][1]
        row["live_order"] = row["planned_order"][:1]
        row[unrun_side] = None
        with patch.object(gate.revisions, "pair", return_value=(self.baseline, self.candidate)):
            with self.assertRaisesRegex(gate.GateError, "trusted comparison verdict: insufficient_evidence"):
                gate.validate_report(report, CONTEXT, self.plan, ARGS)

    def test_stale_replayed_or_incompatible_bindings_are_rejected(self):
        good = {"schema": 1, "binding": CONTEXT, "policy_digest": "trusted",
                "created": NOW - 1, "comparison": self.report()}
        with (patch.object(gate, "policy_digest", return_value="trusted"),
              patch.object(gate, "validate_report") as verify):
            gate.verify_submission(good, CONTEXT, self.plan, ARGS, NOW)
            verify.assert_called_once()
            for update in ({"binding": {**CONTEXT, "pr": 43}},
                           {"binding": {**CONTEXT, "base": "d" * 40}},
                           {"binding": {**CONTEXT, "labels": ["gaa:efficiency"]}},
                           {"policy_digest": "old"}, {"created": NOW + 1},
                           {"created": NOW - gate.MAX_AGE - 1}):
                with self.subTest(update=update), self.assertRaises(gate.GateError):
                    gate.verify_submission({**good, **update}, CONTEXT, self.plan, ARGS, NOW)

    def test_real_ssh_signature_rejects_tampering_and_wrong_signers(self):
        with tempfile.TemporaryDirectory() as directory:
            key = Path(directory) / "key"
            wrong = Path(directory) / "wrong"
            for item in (key, wrong):
                subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(item)],
                               check=True, capture_output=True)
            public = " ".join(key.with_suffix(".pub").read_text().split()[:2])
            wrong_public = " ".join(wrong.with_suffix(".pub").read_text().split()[:2])
            payload = {"schema": 1, "proof": "synthetic"}
            body = gate.encode_submission(payload, key)
            self.assertEqual(gate.decode_submission(body, public), payload)
            prefix, data, signature = body.splitlines()
            forged = "\n".join((prefix, base64.b64encode(b"tampered").decode(), signature))
            for comment, trusted in ((forged, public), (body, wrong_public)):
                with self.assertRaisesRegex(gate.GateError, "signature"):
                    gate.decode_submission(comment, trusted)

    def test_missing_submission_and_duplicate_open_prs_block(self):
        comments = [{"id": 3, "user": {"login": "contributor"}, "body": gate.MARKER}]
        with self.assertRaisesRegex(gate.GateError, "missing"):
            gate.latest_submission(comments, "operator")
        comments.append({"id": 4, "user": {"login": "operator"}, "body": gate.MARKER + "\nlatest"})
        self.assertEqual(gate.latest_submission(comments, "operator"), gate.MARKER + "\nlatest")
        with patch.object(gate, "gh_json", return_value=[[{"number": 42, "head": {"sha": CONTEXT["head"]}}]]):
            gate.require_unique_head(CONTEXT)
        with patch.object(gate, "gh_json", return_value=[[
                {"number": 42, "head": {"sha": CONTEXT["head"]}},
                {"number": 43, "head": {"sha": CONTEXT["head"]}},
        ]]):
            with self.assertRaisesRegex(gate.GateError, "exactly one"):
                gate.require_unique_head(CONTEXT)

    def test_pure_documentation_has_explicit_nonapplicability_and_no_live_checks(self):
        # verify follows GitHub context but does not check the signer or call Codex for docs.
        with tempfile.TemporaryDirectory() as directory:
            context_path = Path(directory) / "context.json"
            context_path.write_text(json.dumps(CONTEXT))
            with (patch.object(gate, "require_trusted_checkout"),
                  patch.object(gate, "require_unique_head"),
                  patch.object(gate, "pr_context", return_value=CONTEXT),
                  patch.object(gate, "diff_paths", return_value=["CHANGELOG.md"]),
                  patch.object(gate, "gh_json") as comments):
                gate.verify(SimpleNamespace(context=context_path))
            comments.assert_not_called()
