"""Offline checks for the optional model compatibility audit."""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/evaluation"))
import models
import run
sys.path.pop(0)


class CompatibilityTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        lock = patch.object(run, "LOCK_PATH", self.root / "eval.lock")
        lock.start()
        self.addCleanup(lock.stop)
        self.config = self.root / "config.toml"
        self.config.write_text('model = "sample-sol"\nmodel_reasoning_effort = "medium"\n')
        self.agents = self.root / "agents"
        self.agents.mkdir()

    def agent(self, name, model, effort):
        (self.agents / f"{name}.toml").write_text(
            f'name = "{name}"\nmodel = "{model}"\nmodel_reasoning_effort = "{effort}"\n')

    def check(self, results):
        with (patch.object(run, "runtime_identity", return_value=("codex", Path("auth"))),
              patch.object(run, "runtime_preflight", return_value=("0.174.0", {})),
              patch.object(run, "probe_model", side_effect=results) as probe):
            report = models.check(self.config, self.agents, 30)
        return report, probe

    def test_same_pair_is_probed_once_and_role_overrides_are_reported(self):
        self.agent("planner", "sample-sol", "medium")
        self.agent("worker", "sample-terra", "low")
        original = (self.agents / "worker.toml").read_bytes()
        report, probe = self.check([None, None])
        self.assertEqual(report["status"], "passed")
        self.assertEqual(probe.call_count, 2)
        self.assertEqual(report["probes"][0]["assignments"], ["agent:planner", "controller", "subagent default"])
        self.assertEqual((self.agents / "worker.toml").read_bytes(), original)

    def test_unsupported_pair_names_the_role_and_other_pairs_are_checked(self):
        self.agent("architect", "retired-model", "high")
        report, probe = self.check([run.Failure("unsupported_model"), None])
        self.assertEqual(report["status"], "failed")
        self.assertEqual(probe.call_count, 2)
        self.assertEqual(report["probes"][0]["assignments"], ["agent:architect"])
        self.assertEqual(report["probes"][0]["failure"], "unsupported_model")
        self.assertEqual(report["probes"][1]["status"], "passed")

    def test_account_or_connectivity_failure_leaves_remaining_pairs_unverified(self):
        self.agent("architect", "sample-terra", "high")
        for code in ("authentication_failed", "connectivity_failed", "usage_limit"):
            with self.subTest(code=code):
                report, probe = self.check([run.Failure(code)])
                self.assertEqual(probe.call_count, 1)
                self.assertEqual(report["probes"][1]["status"], "unverified")
                self.assertEqual(report["probes"][1]["failure"], code)

    def test_invalid_routing_pin_is_not_probed_or_substituted(self):
        self.agent("worker", "sample-terra", "not-an-effort")
        report, probe = self.check([None])
        self.assertEqual(report["status"], "failed")
        self.assertEqual(probe.call_count, 1)
        self.assertEqual(report["configuration_issues"][0]["assignments"], ["agent:worker"])

    def test_implicit_role_pin_is_reported_as_unverified(self):
        (self.agents / "worker.toml").write_text('name = "worker"\n')
        report, probe = self.check([None])
        self.assertEqual(report["status"], "failed")
        self.assertEqual(probe.call_count, 1)
        self.assertEqual(report["configuration_issues"][0]["failure"], "implicit_model_configuration")

    def test_error_classification_and_successful_fallback_rejection(self):
        for message, code in (
                ("Model example has been retired", "unsupported_model"),
                ("Reasoning effort 'xhigh' is not supported", "unsupported_reasoning_effort"),
                ("Authentication failed", "authentication_failed"),
                ("Network is unreachable", "connectivity_failed"),
                ("Usage limit reached", "usage_limit"),
                ("Some unrelated option is not supported", "codex_execution_failed")):
            with self.subTest(message=message):
                event = json.dumps({"type": "error", "message": message})
                with self.assertRaisesRegex(run.Failure, f"^{code}$"):
                    run.parse_exec((1, event, ""))
        with self.assertRaisesRegex(run.Failure, "^connectivity_failed$"):
            run.parse_exec((1, "not JSON", "Could not resolve host"))
        with self.assertRaisesRegex(run.Failure, "^unsupported_model$"):
            run.parse_exec((0, "", "No model info found; falling back to default metadata"))
