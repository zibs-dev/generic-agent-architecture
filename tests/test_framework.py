import json
import hashlib
import importlib.util
import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'tests/fixtures'


def run(*args, cwd=None):
    return subprocess.run(args, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


class FrameworkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        cls.repo = cls.base / 'release'
        shutil.copytree(ROOT, cls.repo, ignore=shutil.ignore_patterns('.git','__pycache__'))
        def g(*args):
            p = run('git', *args, cwd=cls.repo)
            if p.returncode:
                raise RuntimeError(p.stdout)
        g('init','-b','main'); g('config','user.name','Test'); g('config','user.email','test@example.invalid')
        cls.version = (cls.repo/'VERSION').read_text().strip()
        g('add','.'); g('commit','-m','test release'); g('tag','v'+cls.version)
        major,minor,patch = map(int,cls.version.split('.'))
        cls.next = f'{major}.{minor}.{patch+1}'
        (cls.repo/'VERSION').write_text(cls.next+'\n')
        with (cls.repo/'payload/.framework/WORKFLOW.md').open('a') as f:
            f.write('\nTest next release.\n')
        (cls.repo/'payload/.framework/obsolete.txt').write_text('new release file')
        g('add','-A'); g('commit','-m','test update'); g('tag','v'+cls.next)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def call(self, project, action, *args, ok=True, installed=False):
        script = project/'.framework/framework.py' if installed else ROOT/'scripts/framework.py'
        result = run(sys.executable,str(script),action,'--project',str(project),*args)
        self.assertEqual(result.returncode == 0,ok,result.stdout)
        return result.stdout

    def install_args(self):
        return ['--repo',str(self.repo),'--version',self.version]

    def project_fixture(self, profile, suffix):
        app = self.base / f'{profile}-{suffix}'
        shutil.copytree(FIXTURES / profile, app)
        return app

    def snapshot(self, root):
        return {p.relative_to(root).as_posix(): p.read_bytes()
                for p in root.rglob('*') if p.is_file()}

    def adoption_backup(self, output):
        backup = Path(output.split('backed up to ')[1].split(';')[0])
        self.addCleanup(shutil.rmtree, backup)
        return self.snapshot(backup)

    def test_mmms_adoption_upgrade_and_rollback(self):
        app = self.project_fixture('mmms', 'lifecycle')
        config = '.codex/config.toml'
        (app / config).chmod(0o600)
        for name in ('src/app.ts', '.github/workflows/continuous-integration.yml',
                     'docs/product/functional-requirements.md', 'docs/workstreams/inventory.md',
                     'DESIGN.md', 'PRODUCT.md', '.agents/skills/impeccable/SKILL.md',
                     'tests/unit/inventory.test.ts', 'docs/decisions/ADR-001.md',
                     'docs/exec-plans/active/current.md',
                     '.agents/skills/impeccable/scripts/impeccable'):
            path = app / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f'Existing {name}\n')
        hook = app / '.agents/skills/impeccable/scripts/impeccable'
        hook.chmod(0o755)
        before = self.snapshot(app)
        self.call(app, 'install', *self.install_args(), '--dry-run')
        self.assertEqual(self.snapshot(app), before)
        output = self.call(app, 'install', *self.install_args())
        backup = self.adoption_backup(output)
        original_roles = {n: d for n, d in before.items() if n.startswith('.codex/agents/')}
        self.assertEqual(len(original_roles), 12)
        routing = 'docs/agent-system/01-Orchestration-Rules.md'
        project_edits = {'AGENTS.md', config, routing, 'docs/rules/testing-rules.md',
                         'docs/agent-system/00-Agent-System-Overview.md',
                         'docs/agent-system/07-Working-With-Codex.md',
                         'docs/agents/test-auditor.md',
                         'docs/agent-system/03-Review-Gates.md',
                         'docs/agent-system/08-GSD-Inspired-Workflow.md',
                         'docs/agent-system/09-Spec-Kit-Inspired-Workflow.md',
                         'tests/unit/agent-system-capabilities.test.ts',
                         'docs/workstreams/foundation.md',
                         '.codex/skills/mingming-engineering/SKILL.md'}
        self.assertEqual(backup, {name: before[name] for name in project_edits | original_roles.keys()})
        model_upgrade = {
            'gpt-5.6-sol': 'gpt-6.1-sol',
            'gpt-5.6-terra': 'gpt-6.1-terra',
            'gpt-5.6-luna': 'gpt-6.1-sol',
        }
        for name, original in original_roles.items():
            alias = f'mmms-{Path(name).stem}'
            local = (app / f'.codex/agents/{alias}.toml').read_text()
            expected = tomllib.loads(original.decode())
            expected['name'] = alias
            expected['model'] = model_upgrade[expected['model']]
            actual = tomllib.loads(local)
            if alias == 'mmms-test-auditor':
                self.assertIn('Reuse verified applicable results', actual['developer_instructions'])
                profile = json.loads((ROOT / 'payload/.framework/reconciliations/mmms.json').read_text())
                patch = profile['documents']['.codex/agents/mmms-test-auditor.toml']
                expected['developer_instructions'] = expected['developer_instructions'].replace(
                    patch['before'][0], patch['after'])
            self.assertEqual(actual, expected)
            self.assertEqual((app / name).read_bytes(), (ROOT / 'payload' / name).read_bytes())
        authority = (app / 'AGENTS.md').read_bytes()
        self.assertTrue(authority.startswith(before['AGENTS.md']))
        self.assertIn(b'mmms-test-auditor', authority[len(before['AGENTS.md']):])
        self.assertIn(b'docs/agent-system/01-Orchestration-Rules.md', authority)
        expected_config = tomllib.loads(before[config].decode())
        expected_config['model'] = 'gpt-6.1-terra'
        expected_config['agents']['default_subagent_model'] = 'gpt-6.1-terra'
        self.assertEqual(tomllib.loads((app / config).read_text()), expected_config)
        self.assertIn(b'.codex/agents/mmms-*.toml', (app / routing).read_bytes())
        self.assertNotIn(b'GPT-5.6', (app / routing).read_bytes())
        self.assertIn(b'from the actual configured role', (app / routing).read_bytes())
        self.assertIn(b'.framework/UI.md', authority)
        handoff = (app / 'docs/rules/testing-rules.md').read_bytes()
        for step in (b'stop all local Docker containers', b'docker system prune', b'recreate',
                     b'seed canonical categories', b'populate only deterministic', b'explicit user authorization'):
            self.assertIn(step, handoff)
        self.assertIn(b'Use gaa-engineering and gaa-quality-gate alongside', authority)
        self.assertIn(b'project-owned `mmms-*`', (app / 'docs/agent-system/00-Agent-System-Overview.md').read_bytes())
        overview = (app / 'docs/agent-system/00-Agent-System-Overview.md').read_bytes()
        self.assertIn(b'Controller assigns an authorized fix owner', overview)
        self.assertIn(b'roles when needed', overview)
        handoff_policy = (app / 'docs/agent-system/07-Working-With-Codex.md').read_bytes()
        self.assertIn(b'owner authorized for the affected paths', handoff_policy)
        self.assertIn(b'independent confirmation against the final diff', handoff_policy)
        self.assertIn(b'requires independent plan-checker coverage before implementation', handoff_policy)
        self.assertNotIn(b'The worker fixes them.', handoff_policy)
        auditor_brief = (app / 'docs/agents/test-auditor.md').read_bytes()
        self.assertIn(b'read-only evidence audit prohibits edits and artifact generation', auditor_brief)
        self.assertIn(b'Reuse verified results for the same diff, test inputs, and environment', auditor_brief)
        review_gates = (app / 'docs/agent-system/03-Review-Gates.md').read_bytes()
        self.assertIn(b'independent reviews in parallel', review_gates)
        self.assertIn(b'independent confirmation against the final diff', review_gates)
        self.assertIn(b'Every Full-mode plan requires independent coverage', review_gates)
        self.assertIn(b'P[Full-mode plan]', review_gates)
        for name in ('08-GSD-Inspired-Workflow.md', '09-Spec-Kit-Inspired-Workflow.md'):
            workflow = (app / 'docs/agent-system' / name).read_bytes()
            self.assertIn(b'independent', workflow)
            self.assertIn(b'plan, scope, and evidence are unchanged', workflow)
        capabilities = (app / 'tests/unit/agent-system-capabilities.test.ts').read_bytes()
        self.assertIn(b'.codex/agents/mmms-plan-checker.toml', capabilities)
        self.assertIn(b'GPT-6.1 Sol | medium', (app / routing).read_bytes())
        self.assertIn(b'docs/exec-plans/active/', (app / '.codex/skills/mingming-engineering/SKILL.md').read_bytes())
        for name in before.keys() - original_roles.keys() - project_edits:
            self.assertEqual((app / name).read_bytes(), before[name], name)
        self.assertEqual((app / config).stat().st_mode & 0o777, 0o600)
        self.assertEqual(hook.stat().st_mode & 0o777, 0o755)
        installed = self.snapshot(app)
        lock = json.loads(installed['framework.lock'])
        self.assertFalse(lock['with_impeccable'])
        self.assertFalse(any('/mmms-' in name for name in lock['files']))
        self.call(app, 'check', installed=True)
        self.call(app, 'update', installed=True)
        upgraded = self.snapshot(app)
        self.assertEqual(json.loads(upgraded['framework.lock'])['version'], self.next)
        self.assertEqual({n: d for n, d in upgraded.items()
                          if n not in lock['files'] and n != 'framework.lock'
                          and n != '.framework/obsolete.txt'},
                         {n: d for n, d in installed.items() if n not in lock['files'] and n != 'framework.lock'})
        self.call(app, 'check', installed=True)
        self.call(app, 'update', '--version', self.version, installed=True)
        self.call(app, 'check', installed=True)
        self.assertEqual(self.snapshot(app), installed)

    def test_mmms_conflicts_leave_project_unchanged(self):
        for label, name, content, message in (
            ('authority', 'AGENTS.md', '# local change', 'No matching tested adoption profile'),
            ('source', '.codex/agents/worker.toml', '# local change', 'Adoption profile mismatch'),
            ('alias', '.codex/agents/mmms-worker.toml', '# local change', 'Unmanaged collision'),
            ('shared', '.codex/agents/devops.toml', '# local change', 'Unrecognised adoption collision'),
            ('role-name', '.codex/agents/local.toml', 'name = "mmms-worker"', 'duplicate local agent'),
        ):
            with self.subTest(label=label):
                app = self.project_fixture('mmms', label)
                with (app / name).open('ab') as f:
                    f.write(f'\n{content}\n'.encode())
                before = self.snapshot(app)
                output = self.call(app, 'install', *self.install_args(), ok=False)
                self.assertIn(message, output)
                self.assertEqual(self.snapshot(app), before)

    def test_mmms_failed_write_restores_original_files(self):
        app = self.project_fixture('mmms', 'failed-write')
        config = '.codex/config.toml'
        role = '.codex/agents/worker.toml'
        (app / config).chmod(0o600)
        (app / role).chmod(0o640)
        before = self.snapshot(app)
        spec = importlib.util.spec_from_file_location('framework', ROOT / 'scripts/framework.py')
        framework = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(framework)
        backup = self.base / 'failed-write-backup'
        backup.mkdir()
        write = framework.write
        resolved_app = app.resolve()

        def fail_lock(root, name, data, mode=0o644):
            if root == resolved_app and name == 'framework.lock':
                raise OSError('simulated lock write failure')
            write(root, name, data, mode)

        mkdtemp = tempfile.mkdtemp

        def make_temp(*args, **kwargs):
            if kwargs.get('prefix') == 'gaa-adoption-':
                return str(backup)
            return mkdtemp(*args, **kwargs)

        argv = ['framework.py', 'install', '--project', str(app), *self.install_args()]
        diagnostics = io.StringIO()
        with (patch.object(framework, 'write', side_effect=fail_lock),
              patch.object(framework.tempfile, 'mkdtemp', side_effect=make_temp),
              patch.object(sys, 'argv', argv),
              redirect_stdout(diagnostics), redirect_stderr(diagnostics)):
            self.assertEqual(framework.main(), 1)
        self.assertIn('simulated lock write failure', diagnostics.getvalue())
        self.assertEqual(self.snapshot(app), before)
        self.assertEqual(len(self.snapshot(backup)), 25)
        for root in (app, backup):
            self.assertEqual((root / config).stat().st_mode & 0o777, 0o600)
            self.assertEqual((root / role).stat().st_mode & 0o777, 0o640)

    def test_mmms_role_contract_reports_missing_role_and_sandbox_drift(self):
        app = self.project_fixture('mmms', 'role-contract')
        self.adoption_backup(self.call(app, 'install', *self.install_args()))
        self.assertNotIn('Advisory:', self.call(app, 'check', installed=True))
        (app / '.codex/agents/mmms-reviewer.toml').unlink()
        auditor = app / '.codex/agents/mmms-test-auditor.toml'
        auditor.write_text(auditor.read_text().replace('sandbox_mode = "workspace-write"',
                                                       'sandbox_mode = "read-only"'))
        before = self.snapshot(app)
        output = self.call(app, 'check', installed=True)
        self.assertIn('project role missing: .codex/agents/mmms-reviewer.toml', output)
        self.assertIn("sandbox_mode expected 'workspace-write', found 'read-only'", output)
        self.assertIn('runtime enforcement is unverified', output)
        self.assertEqual(self.snapshot(app), before)

    def test_opt_in_project_role_instruction_contract(self):
        app = self.project_fixture('mmms', 'instruction-contract')
        self.adoption_backup(self.call(app, 'install', *self.install_args()))
        self.assertIn('instruction hashes: not configured (optional)', self.call(app, 'check', installed=True))
        output = self.call(app, 'check', '--strict-project-contract', installed=True, ok=False)
        self.assertIn('missing project role instruction hashes', output)
        self.assertIn('Strict project role contract failed', output)
        self.assertNotIn('Verified v', output)
        path = app / '.codex/agents/mmms-reviewer.toml'
        original = path.read_text()
        instructions = tomllib.loads(original)['developer_instructions']
        digest = hashlib.sha256(instructions.encode()).hexdigest()
        contract = app / '.codex/gaa-role-contract.json'
        contract.write_text(json.dumps({'mmms-reviewer': digest}))
        output = self.call(app, 'check', installed=True)
        self.assertIn('instruction hashes: 1 configured role(s)', output)
        self.assertNotIn('Advisory:', output)
        output = self.call(app, 'check', '--strict-project-contract', installed=True, ok=False)
        self.assertIn('mmms-plan-checker', output)
        hashes = {p.stem: hashlib.sha256(tomllib.loads(p.read_text())['developer_instructions'].encode()).hexdigest()
                  for p in (app / '.codex/agents').glob('mmms-*.toml')}
        contract.write_text(json.dumps(hashes))
        output = self.call(app, 'check', '--strict-project-contract', installed=True)
        self.assertIn('Verified v', output)
        self.assertIn('runtime enforcement is unverified', output)
        contract.write_text(json.dumps({**hashes, 'unexpected': digest}))
        output = self.call(app, 'check', '--strict-project-contract', installed=True, ok=False)
        self.assertIn('unexpected project role instruction hashes', output)
        contract.write_text(json.dumps(hashes))
        path.write_text(original.replace('Read AGENTS.md', 'Read only AGENTS.md', 1))
        before = self.snapshot(app)
        self.assertIn('project role instructions differ', self.call(app, 'check', installed=True))
        output = self.call(app, 'check', '--strict-project-contract', installed=True, ok=False)
        self.assertIn('Contract failure: project role instructions differ', output)
        self.assertNotIn('Verified v', output)
        self.assertEqual(self.snapshot(app), before)

    def test_real_sprint_poker_profile_still_applies(self):
        app = self.project_fixture('sprint-poker', 'legacy')
        before = self.snapshot(app)
        output = self.call(app, 'install', *self.install_args())
        backup = self.adoption_backup(output)
        self.assertEqual(backup['.codex/agents/architect.toml'], before['.codex/agents/architect.toml'])
        self.assertTrue((app / 'AGENTS.md').read_bytes().startswith(before['AGENTS.md']))
        self.assertIn(b'GAA model routing', (app / 'docs/agent-system/MODEL-ROUTING.md').read_bytes())
        self.assertIn(b'Sprint Poker selects', (app / 'AGENTS.md').read_bytes())
        self.assertIn(b'Review is read-only.', (app / 'docs/agents/reviewer.md').read_bytes())
        for role in ('architect', 'docs-researcher', 'security-reviewer', 'test-auditor'):
            brief = (app / f'docs/agents/{role}.md').read_bytes()
            self.assertIn(b'Review is read-only.', brief)
            self.assertNotIn(b'scoped implementation', brief)
        for role in ('frontend', 'backend'):
            name = f'docs/agents/{role}.md'
            self.assertEqual((app / name).read_bytes(), before[name])
        self.assertIn(b'server-state/reconnect', (app / 'docs/agent-system/MODEL-ROUTING.md').read_bytes())
        self.assertIn(b'pnpm audit --audit-level high', (app / 'docs/TEST_STRATEGY.md').read_bytes())
        ui = 'docs/agent-system/IMPECCABLE.md'
        policy = (app / ui).read_bytes()
        self.assertIn(b'once against the final diff', policy)
        self.assertIn(b'Report the scan as unavailable.', policy)
        self.assertIn(b'required Playwright and manual browser checks', policy)
        self.assertNotIn(b'placeholder scaffold', policy)
        self.assertEqual(policy.split(b'## Installation and provenance')[1].split(b'## Use')[0],
                         before[ui].split(b'## Installation and provenance')[1].split(b'## Use')[0])
        self.assertEqual(policy.split(b'## Review decisions and boundaries')[1],
                         before[ui].split(b'## Review decisions and boundaries')[1])
        for name in ('.codex/config.toml', '.codex/skills/sprint-poker-quality-gate/SKILL.md'):
            self.assertEqual((app / name).read_bytes(), before[name])
        installed = self.snapshot(app)
        self.call(app, 'update', installed=True)
        self.call(app, 'check', installed=True)
        self.assertEqual(json.loads((app / 'framework.lock').read_text())['version'], self.next)
        self.call(app, 'update', '--version', self.version, installed=True)
        self.call(app, 'check', installed=True)
        self.assertEqual(self.snapshot(app), installed)

    def test_sprint_poker_adoption_source_conflict_leaves_project_unchanged(self):
        app = self.project_fixture('sprint-poker', 'adoption-conflict')
        source = app / 'docs/agent-system/MODEL-ROUTING.md'
        with source.open('ab') as stream:
            stream.write(b'\nLocal routing exception.\n')
        before = self.snapshot(app)
        output = self.call(app, 'install', *self.install_args(), ok=False)
        self.assertIn('Adoption profile mismatch: docs/agent-system/MODEL-ROUTING.md', output)
        self.assertEqual(self.snapshot(app), before)

    def test_sprint_poker_upgrade_reconciles_known_policy(self):
        app = self.project_fixture('sprint-poker', 'reconciliation')
        self.adoption_backup(self.call(app, 'install', *self.install_args()))
        rules = json.loads((ROOT / 'payload/.framework/reconciliations/sprint-poker.json').read_text())
        for name, patch in rules['documents'].items():
            path = app / name
            path.write_text(path.read_text().replace(patch['after'], patch['before'][0])
                            + '\nUnrelated project note.\n')
        before = self.snapshot(app)
        self.call(app, 'update', '--dry-run', installed=True)
        self.assertEqual(self.snapshot(app), before)
        output = self.call(app, 'update', installed=True)
        self.assertEqual(self.adoption_backup(output), {n: before[n] for n in rules['documents']})
        for name, patch in rules['documents'].items():
            self.assertEqual((app / name).read_bytes(),
                             before[name].replace(patch['before'][0].encode(), patch['after'].encode()))
        self.assertNotIn('Advisory:', self.call(app, 'check', installed=True))
        after = self.snapshot(app)
        self.call(app, 'update', installed=True)
        self.assertEqual(self.snapshot(app), after)

    def test_sprint_poker_policy_conflict_prevents_upgrade(self):
        app = self.project_fixture('sprint-poker', 'reconciliation-conflict')
        self.adoption_backup(self.call(app, 'install', *self.install_args()))
        reviewer = app / 'docs/agents/reviewer.md'
        reviewer.write_text(reviewer.read_text().replace('Review is read-only.',
                            'Advisory or scoped implementation only. Custom project exception.'))
        before = self.snapshot(app)
        output = self.call(app, 'update', installed=True, ok=False)
        self.assertIn('Integration reconciliation conflict: docs/agents/reviewer.md', output)
        self.assertEqual(self.snapshot(app), before)

    def test_sprint_poker_upgrade_adds_mandatory_routing_reference(self):
        app = self.project_fixture('sprint-poker', 'routing-reference')
        self.adoption_backup(self.call(app, 'install', *self.install_args()))
        authority = app / 'AGENTS.md'
        current = authority.read_bytes()
        requirement = b'Read `docs/agent-system/MODEL-ROUTING.md` before selecting or accepting delegated work. '
        self.assertIn(requirement, current)
        profile = json.loads((ROOT / 'payload/.framework/reconciliations/sprint-poker.json').read_text())
        patch = profile['documents']['AGENTS.md']
        legacy = current.replace(patch['after'].encode(), patch['before'][-1].encode())
        self.assertNotEqual(legacy, current)
        authority.write_bytes(legacy)
        before = self.snapshot(app)
        self.assertIn('integration reconciliation pending for AGENTS.md', self.call(app, 'check', installed=True))
        output = self.call(app, 'update', installed=True)
        self.assertEqual(self.adoption_backup(output), {'AGENTS.md': legacy})
        installed = self.snapshot(app)
        self.assertEqual(installed['AGENTS.md'], current)
        lock = json.loads(installed['framework.lock'])
        for name in before.keys() - lock['files'].keys() - {'AGENTS.md', 'framework.lock'}:
            self.assertEqual(installed[name], before[name], name)
        self.assertNotIn('Advisory:', self.call(app, 'check', installed=True))

    def test_agent_and_skill_schema(self):
        agents = sorted((ROOT/'payload/.codex/agents').glob('*.toml'))
        self.assertGreaterEqual(len(agents),17)
        seen=set()
        for p in agents:
            a=tomllib.loads(p.read_text()); self.assertEqual(a['name'],p.stem)
            self.assertNotIn(a['name'],seen); seen.add(a['name'])
            for key in ('description','developer_instructions','model','model_reasoning_effort'):
                self.assertTrue(a[key])
            self.assertIn('AGENTS.md',a['developer_instructions'])
        for p in (ROOT/'payload/.agents/skills').glob('*/SKILL.md'):
            self.assertTrue(p.read_text().startswith(f'---\nname: {p.parent.name}\ndescription: '))
        self.assertTrue(tomllib.loads((ROOT/'templates/.codex/config.toml').read_text())['agents'])

    def test_new_init_upgrade_rollback(self):
        app=self.base/'new'
        self.call(app,'init',*self.install_args(),'--dry-run'); self.assertFalse(app.exists())
        self.call(app,'init',*self.install_args())
        self.call(app,'check',installed=True)
        doc=app/'docs/PRODUCT.md'; doc.write_text('project requirements')
        root=app/'AGENTS.md'; root.write_text('project authority .framework/WORKFLOW.md .framework/MODEL-ROUTING.md')
        config=app/'.codex/config.toml'; config.write_text('# project config')
        custom=app/'.codex/agents/local.toml'; custom.write_text('name = "local"\n')
        skill=app/'.agents/skills/gaa-debugging/SKILL.md'; self.assertTrue(skill.exists())
        self.call(app,'update','--version',self.next,'--dry-run',installed=True)
        self.assertTrue(skill.exists())
        self.call(app,'update','--version','latest',installed=True)
        self.assertTrue(skill.exists()); self.assertEqual(doc.read_text(),'project requirements')
        self.assertEqual(root.read_text(),'project authority .framework/WORKFLOW.md .framework/MODEL-ROUTING.md'); self.assertEqual(config.read_text(),'# project config')
        self.assertEqual(custom.read_text(),'name = "local"\n')
        self.call(app,'check',installed=True)
        self.call(app,'update','--version',self.version,installed=True)
        self.assertTrue(skill.exists()); self.call(app,'check',installed=True)
        self.assertEqual(json.loads((app/'framework.lock').read_text())['version'],self.version)

    def test_drift_blocks_update(self):
        app=self.base/'drift'; self.call(app,'init',*self.install_args())
        path=app/'.codex/agents/architect.toml'; path.write_text('local edit')
        self.call(app,'check',installed=True,ok=False)
        self.call(app,'update','--version',self.next,installed=True,ok=False)
        self.assertEqual(path.read_text(),'local edit')
        self.assertEqual(json.loads((app/'framework.lock').read_text())['version'],self.version)

    def test_one_off_source_keeps_portable_lock_repository(self):
        app = self.base / 'source-override'
        output = self.call(app, 'init', *self.install_args())
        self.assertIn('framework.lock records a local repository', output)
        lock_path = app / 'framework.lock'
        self.assertEqual(json.loads(lock_path.read_text())['repository'], str(self.repo.resolve()))

        repository = 'https://example.invalid/gaa.git'
        output = self.call(app, 'update', '--repo', repository, '--source', str(self.repo),
                           '--version', self.next, installed=True)
        self.assertNotIn('framework.lock records a local repository', output)
        lock = json.loads(lock_path.read_text())
        self.assertEqual(lock['repository'], repository)
        self.assertEqual(lock['version'], self.next)

        self.call(app, 'update', '--source', str(self.repo), '--version', self.version, installed=True)
        lock = json.loads(lock_path.read_text())
        self.assertEqual(lock['repository'], repository)
        self.assertEqual(lock['version'], self.version)
        self.call(app, 'check', installed=True)

    def test_existing_conflict_and_adoption(self):
        app=self.base/'existing'; app.mkdir(); (app/'AGENTS.md').write_text('domain rules')
        (app/'.codex/agents').mkdir(parents=True); agent=app/'.codex/agents/architect.toml'; agent.write_text('old role')
        (app/'.codex/config.toml').write_text('project config')
        (app/'docs').mkdir(); (app/'docs/PROGRESS.md').write_text('existing progress')
        self.call(app,'install',*self.install_args(),ok=False)
        self.assertEqual(agent.read_text(),'old role'); self.assertFalse((app/'framework.lock').exists())
        self.call(app,'install',*self.install_args(),'--adopt-existing',ok=False)
        self.assertEqual(agent.read_text(),'old role')
        self.assertFalse((app/'framework.lock').exists())
        self.assertEqual((app/'AGENTS.md').read_text(),'domain rules')

    def test_integrated_existing_project(self):
        app=self.base/'integrated'; app.mkdir()
        authority='Project rules. Read .framework/WORKFLOW.md and .framework/MODEL-ROUTING.md.'
        (app/'AGENTS.md').write_text(authority)
        self.call(app,'install',*self.install_args())
        output = self.call(app, 'check', installed=True)
        self.assertIn('AGENTS.md has no recognized role-pool declaration', output)
        self.assertIn('Verified v', output)
        root = app / 'AGENTS.md'
        self.assertEqual(root.read_text(), authority)
        root.write_text(authority + '\nRole pool: Project specialists.\nLocal role overrides: None.\n')
        self.assertNotIn('Advisory:', self.call(app, 'check', installed=True))

    def test_duplicate_role_blocks(self):
        app=self.base/'duplicate'; self.call(app,'init',*self.install_args())
        path=app/'.codex/agents/local.toml'; path.write_text('name = "architect"')
        self.call(app,'update','--version',self.next,installed=True,ok=False)
        self.assertEqual(json.loads((app/'framework.lock').read_text())['version'],self.version)

    def test_stale_routing_declaration_is_advisory(self):
        app = self.base / 'stale-routing'
        self.call(app, 'init', *self.install_args())
        root = app / 'AGENTS.md'
        current = root.read_bytes()
        self.assertIn(b"Role pool: GAA's shared role pool.", current)
        self.assertIn(b'Local role overrides: None.', current)
        legacy = current + b'\nShared defaults are authoritative for agent routing.\n'
        root.write_bytes(legacy)
        output = self.call(app, 'check', installed=True)
        self.assertIn('AGENTS.md uses legacy routing language', output)
        self.assertIn('Verified v', output)
        self.assertEqual(root.read_bytes(), legacy)
        output = self.call(app, 'update', '--version', self.next, installed=True)
        self.assertIn('Name the project-selected role pool', output)
        self.assertEqual(root.read_bytes(), legacy)
        root.write_bytes(current)
        output = self.call(app, 'check', installed=True)
        self.assertNotIn('Advisory:', output)

    def test_invalid_release_blocks(self):
        app=self.base/'invalid'; self.call(app,'init',*self.install_args())
        repo=self.base/'invalid-release'; shutil.copytree(self.repo,repo)
        (repo/'VERSION').write_text('99.0.0\n')
        (repo/'payload/.codex/agents/security-reviewer.toml').unlink()
        for args in [('add','-A'),('commit','-m','bad release'),('tag','v99.0.0')]:
            self.assertEqual(run('git',*args,cwd=repo).returncode,0)
        self.call(app,'update','--repo',str(repo),'--version','99.0.0',installed=True,ok=False)
        self.assertEqual(json.loads((app/'framework.lock').read_text())['version'],self.version)

    def test_exact_profile_adoption_and_mismatch(self):
        repo=self.base/'profile-release'; shutil.copytree(self.repo,repo)
        authority=b'Project rules: keep security gates.\n'
        legacy=b'name = "architect"\n'
        h=lambda x: hashlib.sha256(x).hexdigest()
        profile={'authority_sha256':h(authority),'sources':{'.codex/agents/architect.toml':h(legacy)},'append':'\nRead .framework/WORKFLOW.md and .framework/MODEL-ROUTING.md.\n','replace':{}}
        (repo/'payload/.framework/migrations/sprint-poker.json').write_text(json.dumps(profile))
        version='1.9.9'; (repo/'VERSION').write_text(version+'\n')
        for args in [('add','-A'),('commit','-m','profile fixture'),('tag','v'+version)]:
            self.assertEqual(run('git',*args,cwd=repo).returncode,0)
        for label, content, ok in [('match',legacy,True),('mismatch',legacy+b'# changed',False)]:
            app=self.base/label; app.mkdir(); (app/'AGENTS.md').write_bytes(authority)
            (app/'.codex/agents').mkdir(parents=True); agent=app/'.codex/agents/architect.toml'; agent.write_bytes(content)
            out=self.call(app,'install','--repo',str(repo),'--version',version,ok=ok)
            if ok:
                self.assertTrue((app/'AGENTS.md').read_bytes().startswith(authority)); self.call(app,'check',installed=True)
                backup=Path(out.split('backed up to ')[1].split(';')[0]); self.assertEqual((backup/'.codex/agents/architect.toml').read_bytes(),legacy); shutil.rmtree(backup)
            else:
                self.assertEqual(agent.read_bytes(),content); self.assertEqual((app/'AGENTS.md').read_bytes(),authority); self.assertFalse((app/'framework.lock').exists())

    def test_optional_vendor(self):
        app=self.base/'ui'; self.call(app,'init',*self.install_args(),'--with-impeccable')
        vendor = app / '.agents/skills/impeccable'
        installation = json.loads((vendor / 'INSTALLATION.json').read_text())
        self.assertRegex(installation['commit'], r'^[0-9a-f]{40}$')
        self.assertEqual(installation['source_path'], vendor.relative_to(app).as_posix())
        self.assertTrue(installation['local_modifications'])
        records = {name: (vendor / name).read_bytes()
                   for name in ('SKILL.md', 'LICENSE', 'NOTICE.md', 'INSTALLATION.json')}
        self.assertTrue(all(records.values()))
        self.call(app, 'check', installed=True)
        self.call(app,'update','--version','latest',installed=True)
        for name, content in records.items():
            self.assertEqual((vendor / name).read_bytes(), content)
        self.call(app, 'check', installed=True)

    def test_symlink_rejected(self):
        app=self.base/'symlink'; app.mkdir(); (app/'AGENTS.md').write_text('project')
        target=self.base/'outside'; target.mkdir(); (app/'.codex').symlink_to(target,target_is_directory=True)
        self.call(app,'install',*self.install_args(),ok=False)
        self.assertEqual(list(target.iterdir()),[])

    def test_nonexistent_release_no_writes(self):
        app=self.base/'bad-tag'; self.call(app,'init','--repo',str(self.repo),'--version','99.99.99',ok=False)
        self.assertFalse(app.exists())


if __name__ == '__main__':
    unittest.main()
