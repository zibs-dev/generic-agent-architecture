"""Offline qualification and trust-boundary controls for paired evaluation."""

from dataclasses import replace
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/evaluation"))
import compare
import revisions
import run
sys.path.pop(0)


NAME = "security-defect"
BASELINE = revisions.Snapshot("a" * 40, "1.2.20", {"AGENTS.md": b"seed"},
                              {"model": "sol", "effort": "medium"},
                              {"security-reviewer": {"model": "sol", "effort": "high"}})
CANDIDATE = replace(BASELINE, commit="b" * 40, files={"AGENTS.md": b"candidate"})


def report(snapshot, tokens=100, fail=None):
    value = run.new_report(NAME, "v1.2.20")
    value.update(framework_commit=snapshot.commit, codex_version="0.174.0",
                 models=snapshot.models(run.FIXTURES[NAME]),
                 preflight={"authentication": "chatgpt", "models_and_sandbox": "verified"},
                 agents=["security-reviewer"], observed_agent_roles=["security-reviewer"])
    value["acceptance"] = dict.fromkeys(compare.acceptance_keys(NAME), True)
    value["metrics"] = {"duration_seconds": 10.0, "agent_invocations": 1, "tool_calls": 2,
                        "tokens": {"input_tokens": tokens, "cached_input_tokens": 0,
                                   "uncached_input_tokens": tokens, "output_tokens": 20,
                                   "reasoning_tokens": 0}}
    value["status"] = "passed"
    if fail:
        value["acceptance"][fail] = False
        value.update(status="failed", failure="acceptance_failed")
    return value


def pair(before, after, repeat=1):
    return {"fixture": NAME, "repeat": repeat, "baseline": before, "candidate": after,
            "evidence": {"baseline": compare.evidence_state(before, NAME, BASELINE, "0.174.0"),
                         "candidate": compare.evidence_state(after, NAME, CANDIDATE, "0.174.0")}}


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.policy = compare.Policy((NAME,), 1, 120, None, 10, 15, {}, False, ("input_tokens",))

    def test_quality_first_and_executable_improvement(self):
        observed = compare.decide([pair(report(BASELINE), report(CANDIDATE, 80))], self.policy, True)
        self.assertEqual(observed["outcome"], "pass")
        self.assertEqual(observed["improvements"]["input_tokens"]["observed"], 20)
        self.assertEqual(observed["quality"]["candidate"]["security"]["score"], 100)
        self.assertIsNone(observed["quality"]["candidate"]["maintainability"]["score"])
        rejected = compare.decide([pair(report(BASELINE), report(CANDIDATE, 1, "specialist_blocking"))],
                                  self.policy, True)
        self.assertEqual(rejected["outcome"], "fail")
        self.assertIn(f"{NAME}#1:specialist_blocking", rejected["critical_failures"])
        self.assertEqual(rejected["efficiency"]["input_tokens"]["pairs"], 0)

    def test_default_non_regression_and_mandatory_evidence(self):
        policy = replace(self.policy, improvement_metrics=())
        good = pair(report(BASELINE), report(CANDIDATE))
        improved = pair(report(BASELINE, fail="controller_blocking"), report(CANDIDATE))
        for row in (good, improved):
            decision = compare.decide([row], policy, True)
            self.assertEqual(decision["outcome"], "pass")
            self.assertEqual(decision["objectives"], ["non_regression"])
            self.assertEqual(decision["improvements"], {})
        worse = pair(report(BASELINE), report(CANDIDATE, fail="controller_blocking"))
        failed = compare.decide([worse], policy, True)
        self.assertEqual(failed["outcome"], "fail")
        self.assertIn("quality", failed["quality_regressions"])
        missing = compare.decide([pair(report(BASELINE), None)], policy, True)
        self.assertEqual(missing["outcome"], "insufficient_evidence")

    def test_mixed_improvement_targets_are_all_required(self):
        policy = replace(self.policy, improvement_metrics=("quality", "input_tokens"), repetitions=2,
                         minimum_improvement=1)
        baseline_gap = pair(report(BASELINE, fail="controller_blocking"), report(CANDIDATE))
        unchanged_tokens = pair(report(BASELINE), report(CANDIDATE), 2)
        smaller = pair(report(BASELINE), report(CANDIDATE, 80), 2)
        self.assertEqual(compare.decide([baseline_gap, smaller], policy, True)["outcome"], "pass")
        # A quality target and an efficiency target are both mandatory, and
        # efficiency is measured only on successful pairs.
        divergent = [pair(report(BASELINE), report(CANDIDATE, 80)), smaller]
        verdict = compare.decide(divergent, policy, True)
        self.assertEqual(verdict["outcome"], "fail")
        self.assertFalse(verdict["improvements"]["quality"]["supported"])
        self.assertTrue(verdict["improvements"]["input_tokens"]["supported"])
        self.assertNotEqual(compare.decide([baseline_gap, unchanged_tokens], policy, True)["outcome"], "pass")

    def test_quality_improvement_and_projection_identity(self):
        policy = replace(self.policy, improvement_metrics=("quality",), minimum_improvement=1)
        rows = [pair(report(BASELINE, fail="controller_blocking"), report(CANDIDATE))]
        self.assertEqual(compare.decide(rows, policy, True)["outcome"], "pass")
        self.assertEqual(compare.decide(rows, policy, False)["outcome"], "insufficient_evidence")
        rows = [pair(report(BASELINE), report(CANDIDATE))]
        self.assertEqual(compare.decide(rows, policy, True)["outcome"], "fail")
        before = report(BASELINE, fail="controller_blocking")
        before["acceptance"]["specialist_blocking"] = False
        after = report(CANDIDATE, fail="controller_blocking")
        decision = compare.decide([pair(before, after)], policy, True)
        self.assertEqual(decision["outcome"], "fail")
        self.assertFalse(decision["improvements"]["quality"]["supported"])

    def test_missing_unsupported_and_unauthorized_evidence(self):
        baseline = report(BASELINE)
        for mutation in ("partial", "tampered", "unsupported", "missing_metrics", "bad_usage"):
            with self.subTest(mutation=mutation):
                candidate = report(CANDIDATE)
                if mutation == "partial":
                    candidate["acceptance"].pop("specialist_blocking")
                elif mutation == "tampered":
                    candidate["models"] = baseline["models"] | {"roles": {}}
                elif mutation == "unsupported":
                    candidate.update(status="failed", failure="unsupported_model")
                elif mutation == "missing_metrics":
                    del candidate["metrics"]["duration_seconds"]
                else:
                    candidate["metrics"]["tokens"]["cached_input_tokens"] = 101
                decision = compare.decide([pair(baseline, candidate)], self.policy, True)
                self.assertEqual(decision["outcome"], "insufficient_evidence")
        unauthorized = report(CANDIDATE)
        unauthorized.update(status="failed", failure="unauthorized_workspace_change", acceptance={})
        decision = compare.decide([pair(baseline, unauthorized)], self.policy, True)
        self.assertEqual(decision["outcome"], "fail")
        self.assertIn(f"{NAME}#1:unauthorized_workspace_change", decision["critical_failures"])
        self.assertEqual(compare.decide([], self.policy, True)["outcome"], "insufficient_evidence")

    def test_repeated_metrics_threshold_and_missing_primary_metric(self):
        policy = replace(self.policy, repetitions=2)
        rows = [pair(report(BASELINE), report(CANDIDATE, 80)),
                pair(report(BASELINE), report(CANDIDATE, 90), 2)]
        result = compare.decide(rows, policy, True)
        self.assertEqual(result["efficiency"]["input_tokens"]["paired_median_delta"], -15)
        self.assertEqual(result["outcome"], "pass")
        rows[0]["candidate"]["metrics"]["duration_seconds"] = 14.0
        result = compare.decide(rows, policy, True)
        self.assertIn(f"{NAME}:duration_seconds", result["efficiency_regressions"])
        self.assertEqual(result["outcome"], "fail")
        policy = replace(policy, justifications={"duration_seconds": "Independently reviewed tradeoff"})
        self.assertEqual(compare.decide(rows, policy, True)["outcome"], "pass")
        rows[0]["candidate"]["metrics"]["tokens"] = {}
        self.assertEqual(compare.decide(rows, policy, True)["outcome"], "insufficient_evidence")

    def test_zero_and_cache_token_changes(self):
        before, after = report(BASELINE), report(CANDIDATE, 80)
        after["metrics"]["tokens"].update(cached_input_tokens=40, uncached_input_tokens=40,
                                          reasoning_tokens=1)
        decision = compare.decide([pair(before, after)], self.policy, True)
        self.assertIn(f"{NAME}:reasoning_tokens", decision["efficiency_regressions"])
        self.assertNotIn(f"{NAME}:cached_input_tokens", decision["efficiency_regressions"])
        self.assertTrue(decision["efficiency"]["reasoning_tokens"]["increase_from_zero"])

    def test_cache_baseline_compatibility_and_expiry(self):
        labels = {f"{NAME}#1": NAME}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cli = root / "codex"
            auth = root / "auth"
            cli.write_text("test runtime")
            auth.write_text("synthetic login")
            runtime = str(cli), auth
            key = compare.cache_key(BASELINE, self.policy, runtime, "0.174.0")
            for snapshot, policy, version in (
                    (CANDIDATE, self.policy, "0.174.0"),
                    (BASELINE, replace(self.policy, efficiency_threshold=30), "0.174.0"),
                    (BASELINE, self.policy, "0.175.0")):
                self.assertNotEqual(compare.cache_key(snapshot, policy, runtime, version), key)
            auth.write_text("different synthetic login")
            self.assertNotEqual(compare.cache_key(BASELINE, self.policy, runtime, "0.174.0"), key)
            cache = compare.BaselineCache(root / "private", key)
            cache.write({f"{NAME}#1": report(BASELINE)})
            self.assertTrue(cache.read(labels, BASELINE, "0.174.0"))
            past = time.time() - cache.TTL_SECONDS - 10
            os.utime(cache.path, (past, past))
            self.assertEqual(cache.read(labels, BASELINE, "0.174.0"), {})
            cache.write({f"{NAME}#1": {"status": "passed"}})
            self.assertEqual(cache.read(labels, BASELINE, "0.174.0"), {})

    def test_comparison_alternates_and_retains_slots_when_usage_is_exhausted(self):
        args = SimpleNamespace(baseline_tag="v1.2.20", baseline_commit=BASELINE.commit,
                               candidate=CANDIDATE.commit, cache_dir=None)
        policy = replace(self.policy, repetitions=2)
        with (patch.object(revisions, "pair", return_value=(BASELINE, CANDIDATE)),
              patch.object(run, "runtime_identity", return_value=("codex", Path("auth"))),
              patch.object(run, "execute", return_value=(0, "codex-cli 0.174.0\n", "")),
              patch.object(run, "collect_report", side_effect=[
                  report(BASELINE), report(CANDIDATE, 80),
                  {"status": "failed", "failure": "usage_limit"},
              ]) as collected):
            output = {"pairs": []}
            compare.comparison(args, policy, output)
        self.assertEqual([row["planned_order"] for row in output["pairs"]],
                         [("baseline", "candidate"), ("candidate", "baseline")])
        self.assertEqual([call.args[1] for call in collected.call_args_list],
                         [BASELINE, CANDIDATE, CANDIDATE])
        self.assertEqual(output["outcome"], "insufficient_evidence")
        self.assertIsNone(output["pairs"][1]["baseline"])
        self.assertEqual(output["pairs"][1]["candidate"]["failure"], "usage_limit")

    def test_pinned_git_source_rejects_moved_tags_and_non_data(self):
        with patch.object(revisions, "git", return_value=b"unexpected"):
            with self.assertRaisesRegex(run.Failure, "baseline_tag_mismatch"):
                revisions.resolve("v1.2.20", BASELINE.commit, CANDIDATE.commit)
        for mode, kind in (("100755", "blob"), ("120000", "blob"), ("160000", "commit")):
            with self.subTest(mode=mode), self.assertRaisesRegex(run.Failure, "unsafe_runtime_snapshot"):
                revisions.select_blob({"path": (mode, kind, "c" * 40)}, "path")

    def test_installed_projection_detects_unauthorized_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            app = Path(directory) / "workspace"
            BASELINE.install(app)
            BASELINE.verify_unchanged(app)
            (app / "AGENTS.md").write_text("extra change")
            with self.assertRaisesRegex(run.Failure, "unauthorized_workspace_change"):
                BASELINE.verify_unchanged(app)
