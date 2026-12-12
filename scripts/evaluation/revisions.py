"""Load the GAA agent runtime as data from pinned local Git revisions."""

from dataclasses import dataclass
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import tempfile
import tomllib

import run

COMMIT = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})")
RUNTIME_PATH = re.compile(
    r"payload/(?:\.codex/agents/[a-z0-9-]+\.toml|"
    r"\.agents/skills/gaa-[a-z0-9-]+/SKILL\.md|"
    r"\.framework/[A-Z-]+\.md)"
)
ROLE_FIELDS = {"name", "description", "developer_instructions", "model", "model_reasoning_effort"}


def git(*args):
    env = {key: os.environ[key] for key in ("PATH", "LANG", "LC_ALL") if key in os.environ}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_NO_LAZY_FETCH="1")
    result = subprocess.run(["git", "--no-replace-objects", "-C", str(run.ROOT), *args],
                            env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    if result.returncode:
        raise run.Failure("git_identity_unavailable")
    return result.stdout


def resolve(tag, expected, candidate):
    if not run.TAG.fullmatch(tag) or not COMMIT.fullmatch(expected) or not COMMIT.fullmatch(candidate):
        raise run.Failure("unpinned_git_identity")
    if git("rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}").decode().strip() != expected:
        raise run.Failure("baseline_tag_mismatch")
    for commit in (expected, candidate):
        if git("cat-file", "-t", commit).strip() != b"commit":
            raise run.Failure("unpinned_git_identity")


def select_blob(tree, path):
    mode, kind, oid = tree[path]
    if mode != "100644" or kind != "blob" or not COMMIT.fullmatch(oid):
        raise run.Failure("unsafe_runtime_snapshot")
    data = git("cat-file", "blob", oid)
    if len(data) > 256_000:
        raise run.Failure("unsafe_runtime_snapshot")
    return data


def pinned_tree(commit):
    if not COMMIT.fullmatch(commit):
        raise run.Failure("unpinned_git_identity")
    tree = {}
    for entry in git("ls-tree", "-r", "-z", commit, "--", "VERSION", "templates", "payload").split(b"\0"):
        if entry:
            attributes, path = entry.split(b"\t", 1)
            name = os.fsdecode(path)
            if name in tree:
                raise run.Failure("unsafe_runtime_snapshot")
            tree[name] = attributes.decode("ascii").split()
    return tree


def digest_files(files):
    digest = hashlib.sha256()
    for name, data in sorted(files.items()):
        digest.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
    return digest.hexdigest()


def role_configuration(path, data):
    role = tomllib.loads(data.decode())
    if (role.keys() != ROLE_FIELDS or role.get("name") != Path(path).stem
            or any(not isinstance(value, str) or not value.strip() for value in role.values())):
        raise run.Failure("unsafe_runtime_snapshot")
    return run.configuration(role["model"], role["model_reasoning_effort"])


@dataclass(frozen=True)
class Snapshot:
    commit: str
    version: str
    files: dict
    controller: dict
    roles: dict

    @property
    def fingerprint(self):
        return digest_files(self.files)

    def models(self, fixture):
        return {"controller": self.controller, "roles": {role: self.roles[role] for role in fixture.ROLES}}

    def install(self, app):
        for name, data in self.files.items():
            path = app / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(0o600)
        return {"version": self.version, "commit": self.commit, "files": self.files}

    def verify_unchanged(self, app):
        parents = {parent for name in self.files for parent in Path(name).parents}
        seen = set()
        for path in app.rglob("*"):
            if path.is_symlink() or not (path.is_dir() or path.is_file()):
                raise run.Failure("unauthorized_workspace_change")
            relative = path.relative_to(app)
            if path.is_dir():
                if relative not in parents:
                    raise run.Failure("unauthorized_workspace_change")
                continue
            name = relative.as_posix()
            if (name not in self.files or path.stat().st_mode & 0o7777 != 0o600
                    or path.read_bytes() != self.files[name]):
                raise run.Failure("unauthorized_workspace_change")
            seen.add(name)
        if seen != self.files.keys():
            raise run.Failure("unauthorized_workspace_change")


def load(commit, frozen_authority=None):
    tree = pinned_tree(commit)
    version = select_blob(tree, "VERSION").decode("ascii").strip()
    if not run.TAG.fullmatch(f"v{version}"):
        raise run.Failure("invalid_framework_identity")
    files = {path.removeprefix("payload/"): select_blob(tree, path)
             for path in tree if RUNTIME_PATH.fullmatch(path)}
    roles = {}
    for path, data in files.items():
        if not path.startswith(".codex/agents/"):
            continue
        # All discoverable role files are validated, including roles the fixture does not expect.
        roles[Path(path).stem] = role_configuration(path, data)

    config = tomllib.loads(select_blob(tree, "templates/.codex/config.toml").decode())
    controller = run.configuration(config["model"], config["model_reasoning_effort"])
    # Only the fields the evaluator owns cross the boundary. In particular no hooks,
    # MCP servers, provider configs, subprocess commands, or candidate launcher.
    files[".codex/config.toml"] = (
        f'model = "{controller["model"]}"\nmodel_reasoning_effort = "{controller["effort"]}"\n'
    ).encode()
    authority = (select_blob(tree, "templates/AGENTS.md")
                 if frozen_authority is None else frozen_authority)
    spec = importlib.util.spec_from_file_location("gaa_trusted_installer", run.ROOT / "scripts/framework.py")
    framework = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(framework)
    if not framework.integrated(authority):
        raise run.Failure("invalid_framework_identity")
    files["AGENTS.md"] = authority
    # The validation root is irrelevant for the shared payload checks. Avoid treating
    # controller checkout role overrides as part of the evaluated payload.
    with tempfile.TemporaryDirectory(prefix="gaa-runtime-validation-") as directory:
        framework.validate_roles(Path(directory), files)
    return Snapshot(commit, version, files, controller, roles)


def pair(tag, baseline_commit, candidate_commit, allow_models):
    resolve(tag, baseline_commit, candidate_commit)
    baseline = load(baseline_commit)
    candidate = load(candidate_commit, baseline.files["AGENTS.md"])
    if f"v{baseline.version}" != tag:
        raise run.Failure("baseline_tag_mismatch")
    common = baseline.roles.keys() & candidate.roles.keys()
    if not allow_models and (baseline.controller != candidate.controller
                             or any(baseline.roles[name] != candidate.roles[name] for name in common)):
        raise run.Failure("undeclared_model_change")
    return baseline, candidate
