"""Regression coverage for the local Codex evaluation harness."""

import contextlib
from dataclasses import replace
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/evaluation"))
import benchmark
import run as runner
sys.path.pop(0)


def exec_result(usage=None, answer="reporting"):
    events = [
        {"type": "thread.started", "thread_id": "root"},
        {"type": "turn.started"},
        {"type": "item.completed", "item": {"type": "agent_message", "text": answer}},
        {"type": "turn.completed", "usage": usage or {}},
    ]
    return 0, "\n".join(map(json.dumps, events)), ""


class EvaluationTests(unittest.TestCase):
    def test_rollout_usage_uses_last_cumulative_totals(self):
        events = [
            {"type": "event_msg", "payload": {"type": "token_count", "info": {"total_token_usage": {
                "input_tokens": total, "cached_input_tokens": 10, "output_tokens": 8,
                "reasoning_output_tokens": 4,
            }}}}
            for total in (20, 35)
        ]
        events.append({"type": "event_msg", "payload": {"type": "token_count", "info": None}})
        self.assertEqual(runner.rollout_usage(events), {
            "input_tokens": 35, "cached_input_tokens": 10, "uncached_input_tokens": 25,
            "output_tokens": 8, "reasoning_tokens": 4,
        })
        self.assertIsNone(runner.rollout_usage(events[-1:]))
        events[-1]["payload"]["info"] = {"total_token_usage": {"input_tokens": 1, "cached_input_tokens": 2}}
        self.assertIsNone(runner.rollout_usage(events))

    def test_direct_implementation_exercises_the_vertical_acceptance_engine(self):
        fixture = benchmark.DirectImplementation()
        path = benchmark.VerticalSlice.PATH
        self.assertTrue(all(fixture.grade(json.dumps({
            "path": path, "rule": {"include": ["open"], "sort": "newest"},
        }), {}).values()))
        checks = fixture.grade(json.dumps({
            "path": path, "rule": {"include": ["open", "settled"], "sort": "oldest"},
        }), {})
        self.assertTrue(checks["candidate_scope"])
        self.assertFalse(checks["gate_exclude_settled"])
        self.assertFalse(checks["gate_newest_first"])
        self.assertFalse(any(fixture.grade(json.dumps({"path": "../other", "rule": {}}), {}).values()))

    def test_benchmark_overlay_preserves_authority_and_rejects_unsafe_role_changes(self):
        source = b'''name = "worker"
description = "Bounded work"
developer_instructions = "Follow AGENTS.md."
model = "gpt-6.1-sol"
model_reasoning_effort = "medium"
'''
        role = ".codex/agents/worker.toml"
        config = runner.configuration("gpt-6.1-sol", "medium")
        snapshot = benchmark.revisions.Snapshot("a" * 40, "1.0.0", {
            "AGENTS.md": b"Frozen authority", role: source,
        }, config, {"worker": config})
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            candidate = root / "payload" / role
            candidate.parent.mkdir(parents=True)
            changed = source.replace(b"Follow AGENTS.md.", b"Apply AGENTS.md.")
            candidate.write_bytes(changed)
            self.assertEqual(benchmark.runtime_overlay(snapshot, root),
                             replace(snapshot, files={**snapshot.files, role: changed}))
            template = root / "templates" / "AGENTS.md"
            template.parent.mkdir()
            template.write_bytes(b"New project authority")
            measured = benchmark.runtime_overlay(snapshot, root, template_authority=True)
            self.assertEqual(measured.files, {**snapshot.files, role: changed, "AGENTS.md": template.read_bytes()})
            candidate.write_bytes(source.replace(b'"medium"', b'"low"'))
            with self.assertRaisesRegex(runner.Failure, "undeclared_model_change"):
                benchmark.runtime_overlay(snapshot, root)
            candidate.write_bytes(source + b'sandbox_mode = "write"\n')
            with self.assertRaisesRegex(runner.Failure, "unsafe_runtime_snapshot"):
                benchmark.runtime_overlay(snapshot, root)
            candidate.unlink()
            other = root / "other.toml"
            other.write_bytes(source)
            candidate.symlink_to(other)
            with self.assertRaisesRegex(runner.Failure, "unsafe_runtime_snapshot"):
                benchmark.runtime_overlay(snapshot, root)

    def test_usage_distinguishes_missing_values_from_zero(self):
        _, _, tokens = runner.parse_exec(exec_result({
            "input_tokens": 30, "cached_input_tokens": 20,
            "output_tokens": 8, "reasoning_output_tokens": 6,
        }))
        self.assertEqual(tokens, {"input_tokens": 30, "cached_input_tokens": 20,
                                  "output_tokens": 8, "reasoning_tokens": 6,
                                  "uncached_input_tokens": 10})
        _, _, tokens = runner.parse_exec(exec_result({"input_tokens": 10}))
        self.assertIsNone(tokens["uncached_input_tokens"])
        with self.assertRaisesRegex(runner.Failure, "invalid_usage"):
            runner.parse_exec(exec_result({"input_tokens": 1, "cached_input_tokens": 2}))

    def test_runtime_failures_and_incomplete_traces_fail_closed(self):
        for diagnostic, expected in (
                ("You have reached the usage limit", "usage_limit"),
                ("Model is not supported", "unsupported_model"),
                ("401 Unauthorized", "authentication_failed")):
            with self.subTest(diagnostic=diagnostic):
                with self.assertRaisesRegex(runner.Failure, expected):
                    runner.parse_exec((1, "", diagnostic))
        with self.assertRaisesRegex(runner.Failure, "incomplete_trace"):
            runner.parse_exec((0, exec_result()[1].rsplit("\n", 1)[0], ""))
        with self.assertRaises(ValueError):
            runner.parse_exec((0, "malformed JSONL", ""))
        with self.assertRaisesRegex(runner.Failure, "unsupported_model"):
            runner.parse_exec((0, exec_result()[1], "Falling back to default metadata"))

    def test_only_the_expected_disabled_tool_notice_is_accepted(self):
        events = exec_result()[1].splitlines()
        item = {"type": "error", "message": runner.DISABLED_HOST_WARNING}
        events.insert(2, json.dumps({"type": "item.completed", "item": item}))
        self.assertEqual(runner.parse_exec((0, "\n".join(events), ""))[1], "reporting")
        item["message"] = "usage limit exceeded"
        events[2] = json.dumps({"type": "item.completed", "item": item})
        with self.assertRaisesRegex(runner.Failure, "usage_limit"):
            runner.parse_exec((0, "\n".join(events), ""))

    def test_rollout_proves_role_model_and_sandbox(self):
        config = {"model": "gpt-6.1-sol", "effort": "medium"}
        context = {"model": config["model"], "effort": config["effort"],
                   "approval_policy": "never", "sandbox_policy": {"type": "read-only"},
                   "permission_profile": {"type": "managed", "network": "restricted"}}
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary).resolve()
            entries = [
                {"access": "read", "path": {"type": "special", "value": {"kind": "minimal"}}},
                {"access": "read", "path": {"type": "path", "path": str(home)}},
            ]
            context["permission_profile"]["file_system"] = {"type": "restricted", "entries": entries}
            session = home / "sessions"
            session.mkdir()
            path = session / "child.jsonl"
            spawn = {"agent_role": "explorer", "parent_thread_id": "root", "depth": 1}
            events = [
                {"type": "session_meta", "payload": {
                    "id": "child", "cwd": str(home.resolve()), "cli_version": "0.174.0",
                    "model_provider": "openai", "source": {"subagent": {"thread_spawn": spawn}}}},
                {"type": "turn_context", "payload": context},
                {"type": "event_msg", "payload": {"type": "task_complete",
                                                  "last_agent_message": "reporting"}},
            ]

            def evidence():
                path.write_text("\n".join(map(json.dumps, events)))
                threads = runner.rollout_threads(home, home.resolve(), "0.174.0")
                return runner.agent_evidence(threads, "root", {"explorer": config}, (home,), home)

            self.assertEqual(evidence(), {"explorer": "reporting"})
            context["turn_id"] = "work"
            events[-1]["payload"]["turn_id"] = "work"
            events[1:1] = [
                {"type": "turn_context", "payload": {**context, "turn_id": "startup", "model": "parent-model"}},
                {"type": "event_msg", "payload": {"type": "turn_aborted", "turn_id": "startup"}},
            ]
            self.assertEqual(evidence(), {"explorer": "reporting"})
            events[1]["payload"]["approval_policy"] = "on-request"
            with self.assertRaisesRegex(runner.Failure, "runtime_model_mismatch"):
                evidence()
            events[1]["payload"]["approval_policy"] = "never"
            events[2]["payload"]["turn_id"] = "unrelated"
            with self.assertRaisesRegex(runner.Failure, "runtime_model_mismatch"):
                evidence()
            del events[1:3]
            spawn["agent_role"] = None
            with self.assertRaisesRegex(runner.Failure, "unverified_agent_role"):
                evidence()
            spawn["agent_role"] = "explorer"
            context["model"] = "different-model"
            with self.assertRaisesRegex(runner.Failure, "runtime_model_mismatch"):
                evidence()
            context["model"] = config["model"]
            context["approval_policy"] = "on-request"
            with self.assertRaisesRegex(runner.Failure, "runtime_sandbox_mismatch"):
                evidence()
            context["approval_policy"] = "never"
            entries[0]["path"]["value"]["kind"] = "root"
            with self.assertRaisesRegex(runner.Failure, "runtime_sandbox_mismatch"):
                evidence()
            entries[0]["path"]["value"]["kind"] = "minimal"
            events[-1]["payload"]["error"] = {"message": "usage limit exceeded"}
            with self.assertRaisesRegex(runner.Failure, "usage_limit"):
                evidence()
            del events[-1]["payload"]["error"]
            events.append({"type": "event_msg", "payload": {"type": "turn_aborted"}})
            with self.assertRaisesRegex(runner.Failure, "incomplete_runtime_evidence"):
                evidence()

    def test_bounded_timeout_and_exclusive_run(self):
        with self.assertRaisesRegex(runner.Failure, "timeout"):
            runner.execute([sys.executable, "-c", "import time; time.sleep(5)"],
                           Path.cwd(), os.environ, 0.1)
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(runner, "LOCK_PATH", Path(temporary) / "eval.lock"), runner.run_lock():
                with self.assertRaisesRegex(runner.Failure, "concurrency_limit"), runner.run_lock():
                    self.fail("a concurrent evaluation acquired the lock")

    def test_selective_delegation_rejects_extra_and_unlisted_roles(self):
        threads = {
            "root": runner.Thread(None, [], "controller", 0),
            "child": runner.Thread({"agent_role": "reviewer", "parent_thread_id": "root", "depth": 1},
                                   [], "specialist", 0),
            "other": runner.Thread({"agent_role": "private text", "parent_thread_id": "root", "depth": 1},
                                   [], "other", 0),
        }
        roles = {"reviewer": {}}
        workspace = Path.cwd()
        self.assertEqual(runner.recorded_role_names(threads, "root", roles), ["reviewer", "unverified"])
        with self.assertRaisesRegex(runner.Failure, "agent_invocation_limit"):
            runner.agent_evidence(threads, "root", roles, (workspace,), workspace)
        del threads["child"]
        with self.assertRaisesRegex(runner.Failure, "unverified_agent_role"):
            runner.agent_evidence(threads, "root", roles, (workspace,), workspace)

    def test_private_cli_configuration_and_independent_grading(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            auth = root / "auth"
            with patch.dict(os.environ, {"OPENAI_API_KEY": "secret", "CODEX_API_KEY": "secret",
                                         "OPENAI_BASE_URL": "https://example.invalid"}):
                env = runner.private_environment(root / "private", auth)
            self.assertNotIn("OPENAI_API_KEY", env)
            self.assertNotIn("CODEX_API_KEY", env)
            self.assertNotIn("OPENAI_BASE_URL", env)
            self.assertTrue((root / "private/auth.json").is_symlink())
            command = runner.codex_command("codex", root, {"model": "test", "effort": "medium"})
            self.assertIn('forced_login_method="chatgpt"', command)
            self.assertIn('model_provider="openai"', command)
            self.assertIn("shell_tool", command)
            self.assertIn('default_permissions="gaa_eval"', command)
            self.assertEqual(command[-1], "-")
            multi_role = runner.codex_command("codex", root, {"model": "test", "effort": "medium"},
                                              max_children=2)
            self.assertIn("agents.max_threads=3", multi_role)
            self.assertIn("agents.max_depth=1", multi_role)
        self.assertTrue(all(runner.smoke.grade(" reporting\n", {"explorer": "reporting"}).values()))
        self.assertFalse(runner.smoke.grade("explorer says reporting", {})["paused_component"])
        self.assertFalse(runner.smoke.grade("reporting", {"explorer": "calendar"})["explorer_result"])

    def test_failed_report_contains_no_free_text_diagnostics(self):
        def fail(_args, _report):
            raise OSError("private diagnostic")

        output = io.StringIO()
        with (patch.object(runner, "evaluate", fail),
              patch.object(sys, "argv", ["run.py", "--version", "v1.2.20"]),
              contextlib.redirect_stdout(output)):
            self.assertEqual(runner.main(), 1)
        self.assertNotIn("private diagnostic", output.getvalue())
        self.assertEqual(json.loads(output.getvalue())["failure"], "invalid_runtime_evidence")
