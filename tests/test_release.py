import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / "scripts/release.py"
CHECK_TESTS = ROOT / "scripts/check_tests.py"


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        self.repo = self.root / "source"
        self.repo.mkdir()
        self.remote = self.root / "remote.git"
        self.env = {
            **os.environ,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_AUTHOR_NAME": "CI Test",
            "GIT_AUTHOR_EMAIL": "ci@example.invalid",
            "GIT_COMMITTER_NAME": "CI Test",
            "GIT_COMMITTER_EMAIL": "ci@example.invalid",
            "PATH": f"{self.root}{os.pathsep}{os.environ['PATH']}",
            "GAA_TEST_REMOTE": str(self.remote),
        }
        self.git("init", "--quiet", "--initial-branch=main")
        self.git("init", "--quiet", "--bare", str(self.remote))
        self.git("remote", "add", "origin", str(self.remote))
        self.base = self.commit("1.2.0")
        self.git("tag", "-am", "old release", "v1.2.0")
        self.git("push", "origin", "main", "refs/tags/v1.2.0")
        self.original_ref = self.git("rev-parse", "refs/tags/v1.2.0")
        # Use a remote-local release store. Exclusive creation models GitHub
        # rejecting a second release for the same tag.
        gh = self.root / "gh"
        gh.write_text(f"#!{sys.executable}\n" + """\
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

_, command, action, tag, *_ = sys.argv
assert command == "release"
remote = Path(os.environ["GAA_TEST_REMOTE"])
release = remote / (tag + ".json")
if action == "view":
    if not release.is_file():
        sys.exit(1)
    print(release.read_text())
else:
    assert action == "create" and "--verify-tag" in sys.argv
    subprocess.run(["git", "--git-dir", str(remote), "rev-parse",
                    f"refs/tags/{tag}^{{commit}}"], check=True, stdout=subprocess.DEVNULL)
    if os.environ.get("GAA_TEST_FAIL_RELEASE") == "before":
        sys.exit(1)
    with tempfile.TemporaryDirectory(dir=remote) as temp:
        proposed = Path(temp) / "release.json"
        proposed.write_text(json.dumps(dict(tagName=tag, isDraft=False, isPrerelease=False,
                                            notes=sys.stdin.read())))
        try:
            os.link(proposed, release)
        except FileExistsError:
            sys.exit(1)
    if os.environ.get("GAA_TEST_FAIL_RELEASE") == "after":
        sys.exit(1)
""")
        gh.chmod(0o700)

    def invoke(self, *args, **overrides):
        return subprocess.run(args, cwd=self.repo, env={**self.env, **overrides},
                              text=True, capture_output=True)

    def git(self, *args):
        result = self.invoke("git", *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def commit(self, version, changelog=None):
        (self.repo / "VERSION").write_text(f"{version}\n")
        (self.repo / "CHANGELOG.md").write_text(
            changelog if changelog is not None else f"# Changelog\n\n## {version}\n\n- Change.\n"
        )
        self.git("add", "VERSION", "CHANGELOG.md")
        self.git("commit", "--quiet", "--allow-empty", "-m", version)
        return self.git("rev-parse", "HEAD")

    def check(self, base=None):
        return self.invoke(sys.executable, "-I", str(RELEASE), "check", base or self.base)

    def publish(self, version, **env):
        return self.invoke(sys.executable, "-I", str(RELEASE), "publish",
                           f"v{version}", "test/framework", **env)

    def remote_ref(self, tag):
        output = self.git("ls-remote", "--refs", "origin", f"refs/tags/{tag}")
        return output.partition("\t")[0]

    def test_ordinary_merge_at_latest_released_version_has_no_release_intent(self):
        self.commit("1.2.0", "# Changelog\n\n## Unreleased\n\n- Ordinary change.\n")
        result = self.check(self.base)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "")

    def test_unreleased_version_triggers_even_when_push_does_not_change_it(self):
        unreleased = self.commit("1.3.0")
        self.commit("1.3.0", "# Changelog\n\n## 1.3.0\n\n- Change.\n")
        result = self.check(unreleased)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "v1.3.0")

    def test_older_ci_run_cannot_publish_after_a_newer_release(self):
        older = self.commit("1.3.0")
        self.commit("1.3.1")
        self.git("tag", "-am", "newer release", "v1.3.1")
        self.git("checkout", "--detach", older)
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("latest stable release", result.stderr)

    def test_ci_and_cd_workflows_gate_release_on_successful_main_ci(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text()
        cd = (ROOT / ".github/workflows/cd.yml").read_text()
        self.assertRegex(ci, r"(?m)^  push:\n    branches: \[main\]$")
        self.assertRegex(ci, r"(?m)^  pull_request:\n    branches: \[main\]$")
        self.assertNotRegex(ci, r"(?m)^  publish:")
        self.assertIn("actions/upload-artifact@", ci)
        self.assertIn('workflows: ["Framework CI"]', cd)
        self.assertIn("github.event.workflow_run.event == 'push'", cd)
        self.assertIn("github.event.workflow_run.conclusion == 'success'", cd)
        self.assertIn("github.event.workflow_run.head_sha", cd)
        self.assertIn("actions/download-artifact@", cd)
        self.assertIn('test "$tag" = "$CI_TAG"', cd)
        self.assertIn("steps.release.outputs.tag != ''", cd)

    def test_valid_bump_produces_release_for_exact_commit_and_retry_is_idempotent(self):
        candidate = self.commit("1.3.0")
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "v1.3.0")
        for _ in range(2):
            result = self.publish("1.3.0")
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.remote_ref("v1.3.0"), candidate)
        self.assertEqual(self.remote_ref("v1.2.0"), self.original_ref)
        self.assertEqual(json.loads((self.remote / "v1.3.0.json").read_text())["notes"], "- Change.")
        self.assertEqual(len(list(self.remote.glob("*.json"))), 1)

    def test_invalid_or_inconsistent_release_intent_is_rejected(self):
        cases = [
            ("1.02.0", None),
            ("1.1.9", None),
            ("1.3.0", "# Changelog\n\n## 1.2.0\n\n- Old entry.\n"),
            ("1.3.0", "# Changelog\n\n## 1.3.0\n"),
            ("1.3.0", "# Changelog\n\n## 1.3.0\n\n- Entry.\n\n## 1.3.0\n\n- Duplicate.\n"),
            ("1.3.0", "# Changelog\n\n## 1.3.0\n\n- Entry.\n\n## 1.3.0 (draft)\n\n- Duplicate.\n"),
            ("1.3.0", "# Changelog\n\n## 1.3.0\n\n- Trailing whitespace. \n"),
        ]
        for version, changelog in cases:
            with self.subTest(version=version, changelog=changelog):
                self.commit(version, changelog)
                self.assertNotEqual(self.check().returncode, 0)
        self.assertNotEqual(self.check("0" * 40).returncode, 0)

    def test_metadata_rejects_symlink_version(self):
        self.commit("1.3.0")
        version = self.repo / "VERSION"
        version.unlink()
        version.symlink_to("1.3.0")
        self.git("add", "VERSION")
        self.git("commit", "-m", "proposed symlink")
        self.assertIn("VERSION must be a regular file", self.check().stderr)

    def test_concurrent_tag_conflict_does_not_move_existing_tag_or_create_release(self):
        self.commit("1.3.0")
        self.git("push", "origin", f"{self.base}:refs/tags/v1.3.0")
        result = self.publish("1.3.0")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.remote_ref("v1.3.0"), self.base)
        self.assertFalse((self.remote / "v1.3.0.json").exists())
        self.git("fetch", "--tags", "origin")
        self.assertNotEqual(self.check().returncode, 0)

    def test_recover_after_tag_creation(self):
        candidate = self.commit("1.3.0")
        result = self.publish("1.3.0", GAA_TEST_FAIL_RELEASE="before")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.remote_ref("v1.3.0"), candidate)
        self.assertFalse((self.remote / "v1.3.0.json").exists())
        self.git("fetch", "--tags", "origin")
        self.git("checkout", "--detach", candidate)
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "v1.3.0")
        result = self.publish("1.3.0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.remote_ref("v1.3.0"), candidate)
        self.assertTrue((self.remote / "v1.3.0.json").is_file())

    def test_concurrent_publications_converge(self):
        candidate = self.commit("1.3.0")
        command = [sys.executable, "-I", str(RELEASE), "publish", "v1.3.0", "test/framework"]
        processes = [subprocess.Popen(command, cwd=self.repo, env=self.env,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                     for _ in range(2)]
        for process in processes:
            _, errors = process.communicate(timeout=15)
            self.assertEqual(process.returncode, 0, errors.decode())
        self.assertEqual(self.remote_ref("v1.3.0"), candidate)
        self.assertEqual(len(list(self.remote.glob("*.json"))), 1)

    def test_existing_draft_requires_resolution(self):
        candidate = self.commit("1.3.0")
        self.git("push", "origin", f"{candidate}:refs/tags/v1.3.0")
        draft = self.remote / "v1.3.0.json"
        draft.write_text(json.dumps(dict(tagName="v1.3.0", isDraft=True, isPrerelease=False)))
        result = self.publish("1.3.0")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(json.loads(draft.read_text())["isDraft"])

    def test_deterministic_runner_rejects_failed_empty_skipped_and_early_exit(self):
        tests = self.repo / "tests"
        tests.mkdir()
        passing = "import unittest\nclass Example(unittest.TestCase):\n    def test_check(self): pass\n"
        release_checks = tests / "test_release.py"
        release_checks.write_text(passing)
        result = self.invoke(sys.executable, "-I", str(CHECK_TESTS))
        self.assertEqual(result.returncode, 1)
        self.assertIn("Required suite is missing or empty: test_framework.py", result.stderr)
        cases = {
            "pass": ("def test_check(self): pass", 0, True),
            "fail": ("def test_check(self): self.fail()", 1, False),
            "empty": ("pass", 1, False),
            "skip": ("def test_check(self): self.skipTest('unexpected')", 1, False),
            "early exit": ("def test_check(self): __import__('os')._exit(0)", 0, False),
        }
        for label, (body, code, marker) in cases.items():
            with self.subTest(case=label):
                (tests / "test_framework.py").write_text(
                    f"import unittest\nclass Example(unittest.TestCase):\n    {body}\n"
                )
                cache = tests / "__pycache__"
                if cache.exists():
                    shutil.rmtree(cache)
                result = self.invoke(sys.executable, "-I", str(CHECK_TESTS))
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertEqual("GAA deterministic suite completed" in result.stdout.splitlines(), marker)


if __name__ == "__main__":
    unittest.main()
