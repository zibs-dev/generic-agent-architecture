#!/usr/bin/env python3
"""Install, update and verify a pinned Generic Agent Architecture release."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

LOCK = 'framework.lock'
SELF = '.framework/framework.py'
VERSION_RE = re.compile(r'[0-9]+\.[0-9]+\.[0-9]+\Z')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*args, cwd=None):
    return subprocess.check_output(['git', *args], cwd=cwd, text=True).strip()


def safe(root, name):
    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts or '..' in path.parts or str(path) != name:
        raise ValueError(f'Unsafe path: {name}')
    result = root
    for part in path.parts:
        result = result / part
        if result.is_symlink():
            raise ValueError(f'Symlink not supported: {result}')
    return result


def read(root, name):
    path = safe(root, name)
    if not path.exists():
        return None
    if not path.is_file():
        raise ValueError(f'Not a regular file: {path}')
    return path.read_bytes()


def managed(name):
    return (name.startswith(('.framework/', '.codex/agents/', '.agents/skills/gaa-'))
            or name.startswith('.agents/skills/impeccable/'))


def load_lock(root):
    data = read(root, LOCK)
    if data is None:
        return None
    lock = json.loads(data)
    if lock.get('schema') != 1 or not VERSION_RE.fullmatch(lock['version']):
        raise ValueError('Unsupported lock schema/version')
    if not isinstance(lock['files'], dict) or not all(managed(n) and re.fullmatch('[0-9a-f]{64}', h) for n, h in lock['files'].items()):
        raise ValueError('Invalid managed-file manifest')
    return lock


def collect(directory):
    files = {}
    for path in sorted(directory.rglob('*')):
        if path.is_symlink():
            raise ValueError(f'Symlink in release: {path}')
        if path.is_file():
            files[path.relative_to(directory).as_posix()] = path.read_bytes()
    return files


def write(root, name, data):
    path = safe(root, name)
    if data is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    # Atomic replacement of each file; no permission changes to application files.
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix='.gaa-')
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def drift(root, lock):
    return [n for n,h in lock['files'].items() if (data := read(root, n)) is None or sha(data) != h]


def apply(args):
    root = Path(args.project).expanduser().resolve()
    lock = load_lock(root)
    if args.action == 'check':
        if not lock:
            raise ValueError('Framework is not installed')
        bad = drift(root, lock)
        if bad:
            raise ValueError('Managed file drift (restore from Git or reconcile centrally):\n  ' + '\n  '.join(bad))
        print(f"Verified v{lock['version']} ({len(lock['files'])} managed files)")
        return
    if args.action == 'update' and not lock:
        raise ValueError('Not installed; use init or install')
    if args.action in ('init','install') and lock:
        raise ValueError('Already installed; use update')
    if args.action == 'init' and root.exists() and any(root.iterdir()):
        if any(p.name != '.git' for p in root.iterdir()):
            raise ValueError('init requires an empty project (or only .git); use install for existing projects')
    if args.action == 'install' and not root.is_dir():
        raise ValueError('install requires an existing project directory')
    if args.action == 'install' and read(root, 'AGENTS.md') is None:
        raise ValueError('Existing project needs a root AGENTS.md; create it or use init')
    if lock and drift(root, lock):
        raise ValueError('Managed file drift; run check and restore/reconcile before update')
    repo = args.repo or (lock and lock['repository'])
    if not repo:
        raise ValueError('--repo is required for initial installation')
    local = Path(repo).expanduser()
    if local.exists():
        repo = str(local.resolve())
    version = args.version
    if not VERSION_RE.fullmatch(version):
        raise ValueError('Use a semantic version such as 1.0.0 (without v)')
    if args.adopt_existing and (lock or args.action != 'install'):
        raise ValueError('--adopt-existing is only for first install into an existing project')
    ui = args.with_impeccable or bool(lock and lock.get('with_impeccable'))
    with tempfile.TemporaryDirectory(prefix='gaa-release-') as tmp:
        source = Path(tmp)/'source'
        git('clone','--quiet','--depth','1','--branch',f'v{version}','--',repo,str(source))
        commit = git('rev-parse',f'refs/tags/v{version}^{{commit}}',cwd=source)
        if commit != git('rev-parse','HEAD',cwd=source) or (source/'VERSION').read_text().strip() != version:
            raise ValueError('Release tag, commit and VERSION disagree')
        if lock and version == lock['version'] and commit != lock['commit']:
            raise ValueError('Release tag moved; refuse mutable version')
        payload = collect(source/'payload')
        if '.framework/WORKFLOW.md' not in payload or not any(n.startswith('.codex/agents/') for n in payload):
            raise ValueError('Incomplete release payload')
        payload[SELF] = (source/'scripts/framework.py').read_bytes()
        if ui:
            vendor = collect(source/'optional')
            if '.agents/skills/impeccable/SKILL.md' not in vendor:
                raise ValueError('Optional Impeccable bundle missing')
            payload.update(vendor)
        if not all(managed(n) for n in payload):
            raise ValueError('Release includes paths outside managed namespaces')
        seeds = collect(source/'templates') if args.action == 'init' else {}
        if args.action == 'install' and read(root,'.codex/config.toml') is None:
            seeds['.codex/config.toml'] = (source/'templates/.codex/config.toml').read_bytes()
    old = lock['files'] if lock else {}
    desired = {**payload, **seeds}
    backups = {}
    for n,data in desired.items():
        previous = read(root,n)
        if n not in old and previous is not None and previous != data:
            if not (args.adopt_existing and n in payload and n.startswith(('.codex/agents/','.agents/skills/'))):
                raise ValueError(f'Unmanaged collision: {n}; preserve or reconcile before installing')
            backups[n] = previous
    # Check all paths (including parents) before mutation.
    changes = {n:data for n,data in desired.items() if read(root,n) != data}
    for n in old.keys() - payload.keys():
        changes[n] = None
    new_lock = {'schema':1,'repository':repo,'version':version,'commit':commit,'with_impeccable':ui,
                'files':{n:sha(d) for n,d in sorted(payload.items())}}
    data = (json.dumps(new_lock,indent=2)+'\n').encode()
    if read(root,LOCK) != data:
        changes[LOCK] = data
    # Refuse blocked parents before any writes, even if the target does not exist.
    for n in changes:
        target = safe(root,n)
        for parent in target.parents:
            if parent.exists() and not parent.is_dir():
                raise ValueError(f'Parent is not a directory: {parent}')
    print(f"{args.action}: {'v'+lock['version']+' -> ' if lock else ''}v{version} ({commit[:12]})")
    print(f'{sum(d is not None for d in changes.values())} writes, {sum(d is None for d in changes.values())} removals; {len(backups)} adoption collisions')
    if args.dry_run:
        for n,d in changes.items():
            print(('remove ' if d is None else 'write  ')+n)
        return
    if backups:
        # Backup outside application repository; never place historical configs/secrets in Git.
        backup_dir = Path(tempfile.mkdtemp(prefix='gaa-adoption-'))
        for n,d in backups.items():
            write(backup_dir,n,d)
        print(f'Original colliding files backed up to {backup_dir}; keep until reviewed.')
    originals = {n:read(root,n) for n in changes}
    done = []
    try:
        for n,d in changes.items():
            write(root,n,d)
            done.append(n)
    except Exception:
        for n in reversed(done):
            write(root,n,originals[n])
        raise
    print('Done. Review git diff/status, then restart Codex in the trusted project. No commit or push performed.')
    if args.action == 'install':
        print('Existing AGENTS.md/docs preserved: integrate .framework/WORKFLOW.md and reconcile legacy agents/skills before use.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action',required=True)
    for action in ('init','install','update','check'):
        cmd = sub.add_parser(action)
        cmd.add_argument('--project',default='.')
        if action != 'check':
            cmd.add_argument('--repo',help='Trusted Git URL or local release repository')
            cmd.add_argument('--version',required=True,help='Exact release version without v')
            cmd.add_argument('--dry-run',action='store_true')
            cmd.add_argument('--with-impeccable',action='store_true',help='Opt into managed pinned vendor skill')
            cmd.add_argument('--adopt-existing',action='store_true',help='Explicit first-install replacement of colliding role/skill files (backup created)')
    try:
        apply(parser.parse_args())
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        print(f'Error: {exc}',file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
