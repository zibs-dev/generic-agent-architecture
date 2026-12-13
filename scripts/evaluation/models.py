"""Check explicit GAA model and effort settings using the local ChatGPT login."""

import argparse
import json
from pathlib import Path
import tempfile
import tomllib

import run


STOP = {"usage_limit", "authentication_failed", "chatgpt_auth_required",
        "connectivity_failed", "sandbox_unavailable"}
ACTIONS = {
    "invalid_model_configuration": "Check the TOML model and effort.",
    "implicit_model_configuration": "Check the effective settings in Codex, or pin model and effort explicitly.",
    "invalid_routing_file": "Check that the routing TOML is present and valid.",
    "external_role_config": "Check this external role's effective model and effort in Codex.",
    "unsupported_model": "Check Codex model availability for this account and select a replacement explicitly.",
    "unsupported_reasoning_effort": "Select an effort supported by this model and check it again.",
    "runtime_model_mismatch": "Inspect the requested and effective models in Codex before changing routing.",
    "runtime_effort_mismatch": "Check that Codex honors the configured effort for this model.",
    "chatgpt_auth_required": "Sign in to the local Codex CLI using ChatGPT.",
    "chatgpt_file_auth_required": "Configure file-backed ChatGPT CLI authentication per the local evaluation guide.",
    "authentication_failed": "Verify the ChatGPT CLI login and try again.",
    "usage_limit": "Retry after your ChatGPT usage limit resets.",
    "connectivity_failed": "Check the connection to Codex and retry.",
    "unsupported_cli_version": "Use Codex CLI 0.174.0 or later.",
    "codex_unavailable": "Put the Codex CLI on PATH.",
    "concurrency_limit": "Wait for the local Codex evaluation or compatibility check to finish.",
    "sandbox_unavailable": "Run from a terminal that allows Codex to start its read-only sandbox.",
}


def inventory(config_file, agent_dir):
    assignments, issues = {}, []

    def read(path):
        try:
            return tomllib.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            issues.append({"assignments": [path.name], "failure": "invalid_routing_file"})
            return None

    def add(name, model, effort):
        if model is None or effort is None:
            issues.append({"assignments": [name], "failure": "implicit_model_configuration"})
            return
        try:
            assignments[name] = run.configuration(model, effort)
        except run.Failure as exc:
            issues.append({"assignments": [name], "failure": str(exc)})

    settings = read(config_file)
    if settings is not None:
        controller = (settings.get("model"), settings.get("model_reasoning_effort"))
        add("controller", *controller)
        agents = settings.get("agents", {})
        if not isinstance(agents, dict):
            issues.append({"assignments": ["subagent default"], "failure": "invalid_routing_file"})
        else:
            model = agents.get("default_subagent_model", controller[0])
            effort = agents.get("default_subagent_reasoning_effort")
            if effort is None and model == controller[0]:
                effort = controller[1]
            add("subagent default", model, effort)
            for name, value in agents.items():
                if isinstance(value, dict) and "config_file" in value:
                    issues.append({"assignments": [f"agent:{name}"], "failure": "external_role_config"})
    for path in sorted(agent_dir.glob("*.toml")):
        data = read(path)
        if data is not None:
            name = data.get("name")
            if not isinstance(name, str) or not run.MODEL.fullmatch(name) or f"agent:{name}" in assignments:
                issues.append({"assignments": [path.name], "failure": "invalid_routing_file"})
                continue
            add(f"agent:{name}", data.get("model"), data.get("model_reasoning_effort"))
    return assignments, issues


def check(config_file, agent_dir, timeout):
    assignments, issues = inventory(config_file, agent_dir)
    report = {"status": "failed", "configuration_issues": issues, "probes": []}
    stopped = None
    with run.run_lock(), tempfile.TemporaryDirectory(prefix="gaa-model-check-") as directory:
        root = Path(directory).resolve()
        workspace = root / "probe"
        workspace.mkdir()
        groups = run.group_model_assignments(assignments)
        if groups:
            try:
                cli, auth = run.runtime_identity()
                version, _ = run.runtime_preflight(cli, auth, root, timeout)
                report["codex_version"] = version
                report["authentication"] = "chatgpt"
            except run.Failure as exc:
                stopped = report["runtime_failure"] = str(exc)
        for index, ((model, effort), affected) in enumerate(groups.items()):
            result = {"model": model, "effort": effort, "assignments": affected, "status": "unverified"}
            report["probes"].append(result)
            if stopped:
                result["failure"] = stopped
                continue
            try:
                run.probe_model(cli, auth, root / f"session-{index}", workspace,
                                {"model": model, "effort": effort}, version, timeout)
            except run.Failure as exc:
                failure = str(exc)
                result.update(status="failed", failure=failure)
                if failure in STOP:
                    stopped = failure
            else:
                result["status"] = "passed"
    for entry in [*issues, *report["probes"]]:
        if "failure" in entry:
            entry["action"] = ACTIONS.get(entry["failure"], "Verify the configuration in Codex and retry.")
    if not issues and report["probes"] and all(item["status"] == "passed" for item in report["probes"]):
        report["status"] = "passed"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, help="Check this project's .codex settings instead of the shared defaults")
    parser.add_argument("--timeout", type=int, default=120, help="Seconds per subprocess")
    args = parser.parse_args()
    if args.timeout < 1:
        parser.error("--timeout must be positive")
    config = args.project / ".codex" if args.project else run.ROOT / "templates/.codex"
    agents = config / "agents" if args.project else run.ROOT / "payload/.codex/agents"
    try:
        report = check(config / "config.toml", agents, args.timeout)
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError, run.Failure) as exc:
        report = {"status": "failed", "runtime_failure": str(exc) if isinstance(exc, run.Failure)
                  else "invalid_runtime_evidence"}
    if "runtime_failure" in report:
        report["action"] = ACTIONS.get(report["runtime_failure"], "Check local Codex and retry.")
    print(json.dumps(report, indent=2, sort_keys=True))
    return int(report["status"] != "passed")


if __name__ == "__main__":
    raise SystemExit(main())
