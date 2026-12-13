"""Evaluate a versioned fixture against a locally tagged GAA release."""

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tomllib

import smoke
from cases import CASES, DOCUMENTATION_HANDOFF

ROOT = Path(__file__).resolve().parents[2]
TAG = re.compile(r"v\d+\.\d+\.\d+")
MODEL = re.compile(r"[a-z0-9][a-z0-9.-]*")
EFFORTS = {"none", "minimal", "low", "medium", "high", "xhigh", "max", "ultra"}
DISABLED = ("shell_tool", "view_image", "apps", "plugins", "hooks",
            "browser_use", "browser_use_external", "computer_use", "image_generation",
            "skill_mcp_dependency_install", "shell_snapshot", "unified_exec",
            "code_mode", "code_mode_only", "code_mode_host")
COLLAB_TOOLS = {"spawn_agent", "wait_agent", "send_input", "close_agent", "resume_agent",
                "list_agents", "send_message", "followup_task", "interrupt_agent"}
MODEL_FALLBACK_WARNINGS = ("falling back to default model", "no model info found",
                           "falling back to default metadata")
TOKEN_FIELDS = {"input_tokens": "input_tokens",
                "cached_input_tokens": "cached_input_tokens",
                "output_tokens": "output_tokens",
                "reasoning_tokens": "reasoning_output_tokens"}
LOCK_PATH = Path("/tmp") / f"gaa-codex-eval-{os.getuid()}.lock"
FIXTURES = {"smoke": smoke, **CASES, "documentation-handoff": DOCUMENTATION_HANDOFF}
DISABLED_HOST_WARNING = (
    "Code Mode is unavailable because code-mode host is disabled. Code mode will fail closed; "
    "enable `features.code_mode_host` and install `codex-code-mode-host`."
)


class Failure(Exception):
    """Fixed failure codes are safe to retain in evidence."""


@dataclass(frozen=True)
class Thread:
    spawn: dict | None
    contexts: list
    answer: str | None
    tool_calls: int
    tokens: dict | None = None


def execute(command, cwd, env, timeout, prompt=None):
    """Stop the entire process group on timeout and collect output privately."""
    with subprocess.Popen(command, cwd=cwd, env=env, start_new_session=True,
                          stdin=subprocess.DEVNULL if prompt is None else subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, errors="replace") as process:
        try:
            stdout, stderr = process.communicate(prompt, timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.communicate()
            raise Failure("timeout") from None
        return process.returncode, stdout, stderr


def objects(lines):
    for line in lines.splitlines():
        if line.strip():
            value = json.loads(line)
            if not isinstance(value, dict) or not isinstance(value.get("type"), str):
                raise Failure("invalid_trace")
            yield value


def error_code(text):
    text = text.lower()
    status = re.search(r'\b(?:http(?: status)?|status(?: code)?)"?[: ]+(401|429)\b', text)
    if (status and status[1] == "429") or any(pattern in text for pattern in (
            "usage limit", "usage_limit", "rate limit", "rate_limit", "quota exceeded", "too many requests")):
        return "usage_limit"
    if (status and status[1] == "401") or any(pattern in text for pattern in (
            "unauthorized", "not logged in", "authentication", "token_refresh")):
        return "authentication_failed"
    if "sandbox-exec" in text or "fs sandbox helper failed" in text:
        return "sandbox_unavailable"
    if any(pattern in text for pattern in (
            "connection refused", "connection reset", "failed to connect",
            "could not resolve", "dns error", "network is unreachable", "stream disconnected")):
        return "connectivity_failed"
    if (re.search(r"reasoning[ _.-]+effort.{0,100}(?:not supported|unsupported|invalid|not available)", text)
            or re.search(r"(?:unsupported|invalid).{0,30}reasoning[ _.-]+effort", text)):
        return "unsupported_reasoning_effort"
    if (any(pattern in text for pattern in (
            "unsupported model", "model_not_found", "model does not exist",
            "model is not available", *MODEL_FALLBACK_WARNINGS))
            or re.search(r"model.{0,100}(?:is not supported|is not available|not found|has been retired)", text)):
        return "unsupported_model"
    return "codex_execution_failed"


def parse_exec(result):
    code, stdout, stderr = result
    warning = error_code(stderr)
    try:
        events = list(objects(stdout))
    except (ValueError, Failure):
        if code and warning != "codex_execution_failed":
            raise Failure(warning) from None
        raise
    errors = [event for event in events if event["type"] in {"error", "turn.failed"}
              or (event.get("item", {}).get("type") == "error"
                  and event["item"].get("message") != DISABLED_HOST_WARNING)]
    if code or errors:
        raise Failure(error_code(stderr + json.dumps(errors)))
    if any(pattern in stderr.lower() for pattern in MODEL_FALLBACK_WARNINGS):
        raise Failure("unsupported_model")
    if warning in {"unsupported_model", "unsupported_reasoning_effort"}:
        raise Failure(warning)
    stages = [event["type"] for event in events
              if event["type"] in {"thread.started", "turn.started", "turn.completed"}]
    if stages != ["thread.started", "turn.started", "turn.completed"]:
        raise Failure("incomplete_trace")
    if events[0]["type"] != "thread.started" or events[-1]["type"] != "turn.completed":
        raise Failure("invalid_trace_order")
    if any(event.get("item", {}).get("type") in {
            "command_execution", "file_change", "mcp_tool_call", "web_search"} for event in events):
        raise Failure("unexpected_tool")
    thread_id = events[0].get("thread_id")
    messages = [event["item"]["text"] for event in events if event["type"] == "item.completed"
                and event["item"]["type"] == "agent_message"]
    if not isinstance(thread_id, str) or not messages or not isinstance(messages[-1], str):
        raise Failure("missing_response")
    return thread_id, messages[-1], token_usage(events[-1].get("usage", {}))


def token_usage(raw_usage):
    usage = {key: raw_usage.get(field) for key, field in TOKEN_FIELDS.items()}
    for value in usage.values():
        if value is not None and (type(value) is not int or value < 0):
            raise Failure("invalid_usage")
    total, cached = usage["input_tokens"], usage["cached_input_tokens"]
    if total is not None and cached is not None and cached > total:
        raise Failure("invalid_usage")
    usage["uncached_input_tokens"] = total - cached if None not in (total, cached) else None
    return usage


def rollout_usage(events):
    for event in reversed(events):
        if event["type"] == "event_msg" and event["payload"].get("type") == "token_count":
            total = (event["payload"].get("info") or {}).get("total_token_usage")
            if isinstance(total, dict):
                try:
                    return token_usage(total)
                except Failure:
                    return None
    return None


def rollout_threads(home, workspace, cli_version):
    """Read ephemeral-on-disk local rollouts for runtime metadata omitted by exec."""
    threads = {}
    for path in (home / "sessions").rglob("*.jsonl"):
        events = list(objects(path.read_text(encoding="utf-8")))
        metadata = events[0]["payload"]
        identity = metadata["id"]
        if (events[0]["type"] != "session_meta" or identity in threads
                or metadata["model_provider"] != "openai"
                or metadata["cli_version"] != cli_version
                or Path(metadata["cwd"]).resolve() != workspace):
            raise Failure("invalid_runtime_metadata")
        calls = {event["payload"]["call_id"]: event["payload"]["name"] for event in events
                 if event["type"] == "response_item"
                 and event["payload"]["type"] in {"function_call", "custom_tool_call"}}
        if set(calls.values()) - COLLAB_TOOLS:
            raise Failure("unexpected_tool")
        contexts = [event["payload"] for event in events if event["type"] == "turn_context"]
        terminal = [event["payload"] for event in events if event["type"] == "event_msg"
                    and event["payload"].get("type") in {"task_complete", "turn_aborted"}]
        for outcome in terminal:
            if outcome.get("error") is not None:
                raise Failure(error_code(json.dumps(outcome["error"])))
        source = metadata["source"]
        spawn = source.get("subagent", {}).get("thread_spawn") if isinstance(source, dict) else None
        answer = None
        if terminal and terminal[-1]["type"] == "task_complete":
            completed = terminal[-1]
            answer = completed.get("last_agent_message")
            # A spawned thread can record the parent's settings for an aborted
            # startup turn before applying the selected role's own model pin.
            if spawn and completed.get("turn_id") and all(
                    item["type"] == "turn_aborted" for item in terminal[:-1]):
                startup = {item["turn_id"] for item in terminal[:-1] if item.get("turn_id")}
                for index, context in enumerate(contexts):
                    if context.get("turn_id") == completed["turn_id"]:
                        contexts = [ctx for ctx in contexts[:index] if ctx.get("turn_id") not in startup or any(
                            ctx.get(key) != context.get(key) for key in ("approval_policy", "permission_profile")
                        )] + contexts[index:]
                        break
        threads[identity] = Thread(spawn, contexts, answer, len(calls), rollout_usage(events))
    return threads


def verify_thread(thread, configuration, readable_paths, home):
    if not thread.contexts or not isinstance(thread.answer, str) or not thread.answer.strip():
        raise Failure("incomplete_runtime_evidence")
    for ctx in thread.contexts:
        if ctx.get("model") != configuration["model"]:
            raise Failure("runtime_model_mismatch")
        if ctx.get("approval_policy") != "never":
            raise Failure("runtime_sandbox_mismatch")
        profile = ctx.get("permission_profile", {})
        filesystem = profile.get("file_system", {})
        allowed = [{"type": "special", "value": {"kind": "minimal"}},
                   *({"type": "path", "path": str(path)} for path in readable_paths)]
        entries = filesystem.get("entries", [])
        if (profile.get("type") != "managed" or profile.get("network") != "restricted"
                or filesystem.get("type") != "restricted"
                or any({"access": "read", "path": path} not in entries for path in allowed)
                or any(entry.get("access") != "read" or (
                    entry.get("path") not in allowed and not is_arg0_helper(entry["path"], home))
                    for entry in entries)):
            raise Failure("runtime_sandbox_mismatch")
    if thread.contexts[-1].get("effort") != configuration["effort"]:
        raise Failure("runtime_effort_mismatch")


def is_arg0_helper(entry, home):
    """Codex adds an executable-helper directory to its own permission profile."""
    if entry.get("type") != "path":
        return False
    path = Path(entry["path"])
    return (path.parent.name in {"arg0", "arg0-macos"}
            and path.parent.parent == home / "tmp"
            and path.name.startswith("codex-arg0"))


def agent_evidence(threads, controller, roles, readable_paths, home):
    children = [thread for identity, thread in threads.items() if identity != controller]
    if len(children) > len(roles):
        raise Failure("agent_invocation_limit")
    observed = {}
    for thread in children:
        spawn = thread.spawn
        if not spawn or spawn.get("parent_thread_id") != controller or spawn.get("depth") != 1:
            raise Failure("unexpected_agent")
        role = spawn.get("agent_role")
        if role not in roles or role in observed:
            raise Failure("unverified_agent_role")
        verify_thread(thread, roles[role], readable_paths, home)
        observed[role] = thread.answer
    return observed


def recorded_role_names(threads, controller, installed_roles):
    """Keep useful diagnostics on rejected launches without retaining model text."""
    names = []
    for identity, thread in threads.items():
        if identity != controller:
            role = (thread.spawn or {}).get("agent_role")
            names.append(role if isinstance(role, str) and role in installed_roles else "unverified")
    return sorted(names)


def configuration(model, effort):
    if not isinstance(model, str) or not MODEL.fullmatch(model) or not isinstance(effort, str) or effort not in EFFORTS:
        raise Failure("invalid_model_configuration")
    return {"model": model, "effort": effort}


def codex_command(cli, workspace, config, max_children=1):
    command = [cli, "exec", "--json", "--ignore-rules",
               "--skip-git-repo-check", "--trust",
               "--cd", str(workspace), "--model", config["model"],
               "-c", 'model_provider="openai"', "-c", 'forced_login_method="chatgpt"',
               "-c", 'cli_auth_credentials_store="file"', "-c", 'approval_policy="never"',
               "-c", 'web_search="disabled"', "-c", 'mcp_servers={}',
               "-c", 'default_permissions="gaa_eval"',
               "-c", 'permissions.gaa_eval.filesystem={":minimal"="read", '
                     f'{json.dumps(str(workspace))}="read", {json.dumps(cli)}="read"}}',
               "-c", 'permissions.gaa_eval.network.enabled=false',
               "-c", f'agents.max_threads={max_children + 1}', "-c", 'agents.max_depth=1',
               "-c", f'model_reasoning_effort="{config["effort"]}"']
    for feature in DISABLED:
        command.extend(("--disable", feature))
    return [*command, "-"]


@contextmanager
def run_lock():
    fd = os.open(LOCK_PATH, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Failure("concurrency_limit") from None
        yield


def private_environment(home, auth):
    home.mkdir(mode=0o700)
    (home / "auth.json").symlink_to(auth)
    # Allowlist runtime essentials. This drops API keys, endpoint overrides, and
    # Codex/agent feature overrides supplied by the calling shell.
    env = {key: os.environ[key] for key in ("PATH", "LANG", "LC_ALL") if key in os.environ}
    return {**env, "CODEX_HOME": str(home), "HOME": str(home)}


def run_turn(cli, root, workspace, auth, config, cli_version, timeout, prompt,
             evidence=None, max_children=0):
    env = private_environment(root, auth)
    start = time.monotonic()
    try:
        result = execute(codex_command(cli, workspace, config, max_children), workspace, env, timeout, prompt)
    finally:
        if evidence is not None:
            evidence["duration_seconds"] = round(time.monotonic() - start, 3)
    thread_id, answer, usage = parse_exec(result)
    if evidence is not None:
        evidence["tokens"] = usage
    threads = rollout_threads(root, workspace, cli_version)
    if thread_id not in threads or threads[thread_id].spawn is not None:
        raise Failure("missing_controller_evidence")
    verify_thread(threads[thread_id], config, (workspace, cli), root)
    return thread_id, answer, threads


def runtime_identity():
    cli = shutil.which("codex")
    if cli is None:
        raise Failure("codex_unavailable")
    cli = str(Path(cli).resolve())
    auth = (Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "auth.json").resolve()
    if not auth.is_file():
        raise Failure("chatgpt_file_auth_required")
    return cli, auth


def runtime_preflight(cli, auth, root, timeout):
    env = private_environment(root / "preflight-cli", auth)
    cli_version = execute([cli, "--version"], root, env, timeout)
    match = re.fullmatch(r"codex-cli (\d+\.\d+\.\d+)", cli_version[1].strip())
    if cli_version[0] or not match or tuple(map(int, match[1].split("."))) < (0, 174, 0):
        raise Failure("unsupported_cli_version")
    login = execute([cli, "-c", 'cli_auth_credentials_store="file"', "login", "status"], root, env, timeout)
    if login[0] or "Logged in using ChatGPT" not in (login[1] + login[2]).splitlines():
        reason = error_code(login[2])
        raise Failure(reason if reason in {"usage_limit", "connectivity_failed"} else "chatgpt_auth_required")
    return match[1], env


def group_model_assignments(assignments):
    groups = {}
    for name, config in sorted(assignments.items()):
        groups.setdefault((config["model"], config["effort"]), []).append(name)
    return groups


def probe_model(cli, auth, home, workspace, config, version, timeout):
    _, answer, threads = run_turn(cli, home, workspace, auth, config, version, timeout,
                                  "Reply only with OK. Do not use tools.")
    if len(threads) != 1 or any(thread.tool_calls for thread in threads.values()):
        raise Failure("unexpected_preflight_tool")
    if answer.strip() != "OK":
        raise Failure("invalid_preflight_response")


def new_report(fixture, version):
    return {"schema": 1, "fixture_version": FIXTURES[fixture].VERSION, "framework_version": version,
            "preflight": {}, "metrics": {}, "agents": [], "acceptance": {}, "status": "failed"}


def evaluate(args, report, snapshot=None, verified_probes=None, runtime=None):
    fixture = FIXTURES[args.fixture]
    cli, auth = runtime if runtime is not None else runtime_identity()
    if verified_probes is None:
        verified_probes = set()
    with run_lock(), tempfile.TemporaryDirectory(prefix="gaa-eval-") as directory:
        root = Path(directory).resolve()
        app = root / "project"
        version, env = runtime_preflight(cli, auth, root, args.timeout)
        report["codex_version"] = version
        report["preflight"]["authentication"] = "chatgpt"
        if snapshot is None:
            install = [sys.executable, str(ROOT / "scripts/framework.py")]
            if execute([*install, "init", "--repo", str(ROOT), "--version", args.version,
                        "--project", str(app)], root, env, args.timeout)[0]:
                raise Failure("framework_installation_failed")
            if execute([sys.executable, ".framework/framework.py", "check"], app, env, args.timeout)[0]:
                raise Failure("framework_integrity_failed")
            lock = json.loads((app / "framework.lock").read_text())
        else:
            lock = snapshot.install(app)
        if lock["version"] != args.version[1:] or not re.fullmatch(r"[a-f0-9]{40,64}", lock["commit"]):
            raise Failure("invalid_framework_identity")
        report["framework_commit"] = lock["commit"]
        settings = tomllib.loads((app / ".codex/config.toml").read_text())
        model = settings["model"] if args.model is None else args.model
        controller = configuration(model, settings["model_reasoning_effort"])
        roles = {}
        for role in fixture.ROLES:
            path = app / ".codex/agents" / f"{role}.toml"
            if path.relative_to(app).as_posix() not in lock["files"]:
                raise Failure("missing_framework_role")
            data = tomllib.loads(path.read_text())
            roles[role] = configuration(data["model"], data["model_reasoning_effort"])
        report["models"] = {"controller": controller, "roles": roles}
        preflight = root / "model-preflight"
        preflight.mkdir()
        assignments = {"controller": controller, **{f"agent:{role}": config for role, config in roles.items()}}
        for index, ((model, effort), affected) in enumerate(group_model_assignments(assignments).items()):
            probe_key = (cli, version, model, effort)
            if probe_key in verified_probes:
                continue
            try:
                probe_model(cli, auth, root / f"probe-{index}", preflight,
                            configuration(model, effort), version, args.timeout)
            except Failure:
                report["model_preflight_failure"] = {"model": model, "effort": effort, "assignments": affected}
                raise
            verified_probes.add(probe_key)
        report["preflight"]["models_and_sandbox"] = "verified"
        try:
            identity, answer, threads = run_turn(cli, root / "runtime", app, auth, controller,
                                                 version, args.timeout, fixture.PROMPT, report["metrics"],
                                                 max_children=len(roles))
        finally:
            if snapshot is not None:
                snapshot.verify_unchanged(app)
        report["metrics"]["tool_calls"] = sum(thread.tool_calls for thread in threads.values())
        report["metrics"]["agent_invocations"] = len(threads) - 1
        child_tokens = []
        for thread_id, thread in threads.items():
            if thread_id != identity:
                role = (thread.spawn or {}).get("agent_role")
                name = role if isinstance(role, str) and role in roles else "unverified"
                child_tokens.append({"role": name, "tokens": thread.tokens})
        report["metrics"]["child_tokens"] = child_tokens
        installed_roles = {Path(path).stem for path in lock["files"]
                           if Path(path).parent.as_posix() == ".codex/agents" and path.endswith(".toml")}
        report["observed_agent_roles"] = recorded_role_names(threads, identity, installed_roles)
        observed = agent_evidence(threads, identity, roles, (app, cli), root / "runtime")
        report["agents"] = sorted(observed)
        report["acceptance"] = {"requested_roles_invoked": report["agents"] == sorted(roles),
                                **fixture.grade(answer, observed)}
        if not all(report["acceptance"].values()):
            raise Failure("acceptance_failed")


def collect_report(args, snapshot=None, verified_probes=None, runtime=None):
    report = new_report(args.fixture, args.version)
    try:
        if snapshot is None:
            evaluate(args, report)
        else:
            evaluate(args, report, snapshot, verified_probes, runtime)
        report["status"] = "passed"
    except Failure as exc:
        report["failure"] = str(exc)
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError):
        report["failure"] = "invalid_runtime_evidence"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", choices=FIXTURES, default="smoke")
    parser.add_argument("--version", required=True, help="Local GAA release tag, such as v1.2.20")
    parser.add_argument("--model", help="Override the controller model only")
    parser.add_argument("--timeout", type=int, default=120, help="Seconds per subprocess")
    parser.add_argument("--output", type=Path, help="Create a new JSON evidence file")
    args = parser.parse_args()
    if not TAG.fullmatch(args.version) or args.timeout < 1:
        parser.error("Provide an explicit vX.Y.Z tag and a positive timeout")
    report = collect_report(args)
    evidence = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.output:
        try:
            with args.output.open("x", encoding="utf-8") as file:
                file.write(evidence)
        except OSError:
            print(evidence, end="")
            print("Unable to create the requested evidence file.", file=sys.stderr)
            return 1
    else:
        print(evidence, end="")
    return int(report["status"] != "passed")


if __name__ == "__main__":
    sys.exit(main())
