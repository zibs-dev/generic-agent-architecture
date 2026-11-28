import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]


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
        (cls.repo/'payload/.agents/skills/gaa-debugging/SKILL.md').unlink()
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
        root=app/'AGENTS.md'; root.write_text('project authority')
        config=app/'.codex/config.toml'; config.write_text('# project config')
        custom=app/'.codex/agents/local.toml'; custom.write_text('local agent')
        skill=app/'.agents/skills/gaa-debugging/SKILL.md'; self.assertTrue(skill.exists())
        self.call(app,'update','--version',self.next,'--dry-run',installed=True)
        self.assertTrue(skill.exists())
        self.call(app,'update','--version',self.next,installed=True)
        self.assertFalse(skill.exists()); self.assertEqual(doc.read_text(),'project requirements')
        self.assertEqual(root.read_text(),'project authority'); self.assertEqual(config.read_text(),'# project config')
        self.assertEqual(custom.read_text(),'local agent')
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

    def test_existing_conflict_and_adoption(self):
        app=self.base/'existing'; app.mkdir(); (app/'AGENTS.md').write_text('domain rules')
        (app/'.codex/agents').mkdir(parents=True); agent=app/'.codex/agents/architect.toml'; agent.write_text('old role')
        (app/'.codex/config.toml').write_text('project config')
        (app/'docs').mkdir(); (app/'docs/PROGRESS.md').write_text('existing progress')
        self.call(app,'install',*self.install_args(),ok=False)
        self.assertEqual(agent.read_text(),'old role'); self.assertFalse((app/'framework.lock').exists())
        self.call(app,'install',*self.install_args(),'--adopt-existing','--dry-run'); self.assertEqual(agent.read_text(),'old role')
        out=self.call(app,'install',*self.install_args(),'--adopt-existing')
        backup=Path(out.split('backed up to ')[1].split(';')[0])
        try:
            self.assertEqual((backup/'.codex/agents/architect.toml').read_text(),'old role')
        finally:
            shutil.rmtree(backup)
        self.assertEqual((app/'AGENTS.md').read_text(),'domain rules')
        self.assertEqual((app/'.codex/config.toml').read_text(),'project config')
        self.assertEqual((app/'docs/PROGRESS.md').read_text(),'existing progress')
        self.call(app,'check',installed=True)

    def test_optional_vendor(self):
        app=self.base/'ui'; self.call(app,'init',*self.install_args(),'--with-impeccable')
        skill=app/'.agents/skills/impeccable/SKILL.md'; self.assertTrue(skill.exists())
        self.assertTrue((skill.parent/'LICENSE').exists()); self.call(app,'check',installed=True)
        self.call(app,'update','--version',self.next,installed=True)
        self.assertTrue(skill.exists()); self.call(app,'check',installed=True)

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
