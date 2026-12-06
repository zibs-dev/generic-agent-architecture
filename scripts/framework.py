#!/usr/bin/env python3
"""Install, update and verify a pinned Generic Agent Architecture release."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import tomllib

LOCK = 'framework.lock'
SELF = '.framework/framework.py'
MIGRATIONS = '.framework/migrations'
RECONCILIATIONS = '.framework/reconciliations'
WORKFLOW = '.framework/WORKFLOW.md'
ROUTING = '.framework/MODEL-ROUTING.md'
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


def write(root, name, data, mode=0o644):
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
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def drift(root, lock):
    return [n for n,h in lock['files'].items() if (data := read(root, n)) is None or sha(data) != h]


def resolve_version(repo, requested):
    if requested != 'latest':
        version = requested.removeprefix('v')
        if not VERSION_RE.fullmatch(version):
            raise ValueError('Use a stable release: latest, 1.0.0 or v1.0.0')
        return version
    refs = git('ls-remote', '--tags', '--refs', '--', repo)
    versions = [r.split('refs/tags/v', 1)[1] for r in refs.splitlines()
                if 'refs/tags/v' in r and VERSION_RE.fullmatch(r.split('refs/tags/v', 1)[1])]
    if not versions:
        raise ValueError('No stable release tags')
    return max(versions, key=lambda v: tuple(map(int, v.split('.'))))


def validate_roles(root, payload, project_edits=None):
    roles = {}
    for n, d in payload.items():
        if n.startswith('.codex/agents/') and n.endswith('.toml'):
            a = tomllib.loads(d.decode())
            if a.get('name') != PurePosixPath(n).stem or not all(isinstance(a.get(k), str) and a[k].strip() for k in ('name','description','developer_instructions','model','model_reasoning_effort')):
                raise ValueError(f'Invalid agent: {n}')
            if 'AGENTS.md' not in a['developer_instructions']:
                raise ValueError(f'Agent missing project authority: {n}')
            roles[a['name']] = n
        if n.startswith('.agents/skills/gaa-') and n.endswith('/SKILL.md'):
            if not d.decode().startswith(f'---\nname: {PurePosixPath(n).parent.name}\ndescription: '):
                raise ValueError(f'Invalid skill: {n}')
    required = {'architect','backend','frontend','worker','reviewer','security-reviewer','plan-checker','test-auditor','tester','explorer','documentation','docs-researcher','requirements-analyst','ui-designer','data-engineer','ml-engineer','devops'}
    if not required <= roles.keys():
        raise ValueError('Missing baseline agents: ' + ', '.join(sorted(required - roles.keys())))
    for n in ('WORKFLOW.md','MODEL-ROUTING.md','DOCUMENTATION.md','UI.md'):
        if not payload.get('.framework/'+n):
            raise ValueError(f'Missing shared policy: {n}')
    for name in ('engineering','quality-gate','debugging','architecture','ui-quality'):
        if not payload.get(f'.agents/skills/gaa-{name}/SKILL.md'):
            raise ValueError(f'Missing baseline skill: {name}')
    directory = safe(root, '.codex/agents')
    local = {path.relative_to(root).as_posix() for path in directory.glob('*.toml')}
    project_edits = project_edits or {}
    local.update(n for n in project_edits if n.startswith('.codex/agents/') and n.endswith('.toml'))
    for n in sorted(local - payload.keys()):
        data = project_edits[n] if n in project_edits else read(root, n)
        name = tomllib.loads(data.decode()).get('name')
        if not isinstance(name, str) or not name or name in roles:
            raise ValueError(f'Invalid or duplicate local agent: {n}')
        roles[name] = n


def integrated(data):
    return data is not None and all(x.encode() in data for x in (WORKFLOW, ROUTING))


def advise_integration(authority):
    legacy = b'Shared defaults are authoritative for agent routing'
    if legacy in authority:
        print('Advisory: AGENTS.md uses legacy routing language ("Shared defaults are authoritative for agent routing"). '
              'Name the project-selected role pool and any role overrides. Shared model and effort pins apply '
              'to shared roles, as defined in their TOMLs.', file=sys.stderr)
        return

    # Accept the explicit field and the routing prose shipped in adoption profiles.
    text = authority.decode(errors='replace')
    field = re.search(r'^[ \t]*(?:[-*] +)?Role pool:[ \t]*\S', text, re.MULTILINE | re.IGNORECASE)
    selection = re.search(
        r"\b(?:selects|uses|use) (?:GAA['’]s|the) shared role pool\b"
        r"|\b(?:select|use) the project-owned `[^`]+` agent",
        text, re.IGNORECASE,
    )
    if not (field or selection):
        print('Advisory: AGENTS.md has no recognized role-pool declaration. '
              'Name the project-selected role pool and any role overrides.', file=sys.stderr)


def reconcile(root, payload, edits, managed_before=()):
    """Apply release-defined policy edits to recognized integration text only."""
    authority = edits.get('AGENTS.md', read(root, 'AGENTS.md'))
    if not integrated(authority):
        return
    for path, data in payload.items():
        if PurePosixPath(path).parent.as_posix() != RECONCILIATIONS or not path.endswith('.json'):
            continue
        profile = json.loads(data)
        if authority.splitlines()[0] != profile['heading'].encode():
            continue
        documents = profile['documents']
        originals = {name: edits.get(name, read(root, name)) for name in documents}
        if not any(patch['trigger'].encode() in (originals[name] or b'')
                   for name, patch in documents.items()):
            continue
        for name, patch in documents.items():
            parts = PurePosixPath(name).parts
            project_skill = (len(parts) == 4 and parts[:2] == ('.codex', 'skills')
                             and parts[-1] == 'SKILL.md')
            project_role = (len(parts) == 3 and parts[:2] == ('.codex', 'agents')
                            and name.endswith('.toml') and name not in payload and name not in managed_before)
            if not (name == 'AGENTS.md' or name.startswith('docs/') and name.endswith('.md')
                    or project_skill or project_role):
                raise ValueError(f'Invalid integration reconciliation path: {name}')
            original = originals[name]
            before = [text.encode() for text in patch['before']]
            after = patch['after'].encode()
            if not after or not before or not all(before):
                raise ValueError(f'Invalid integration reconciliation text: {name}')
            matches = [text for text in before if original and text in original]
            if original and not matches and original.count(after) == 1:
                continue
            if len(matches) != 1 or original.count(matches[0]) != 1 or after in original:
                raise ValueError(f'Integration reconciliation conflict: {name}; expected known policy text')
            edits[name] = original.replace(matches[0], after, 1)


def expected_project_roles(authority, payload):
    for name, data in payload.items():
        if PurePosixPath(name).parent.as_posix() != '.framework/project-contracts' or not name.endswith('.json'):
            continue
        contract = json.loads(data)
        if authority.splitlines()[0] != contract['heading'].encode():
            continue
        yield from contract['roles'].items()


def project_role_findings(root, roles):
    for role, expected in roles.items():
        path = f'.codex/agents/{role}.toml'
        source = read(root, path)
        if source is None:
            yield f'project role missing: {path}'
            continue
        settings = tomllib.loads(source.decode())
        for key, value in expected.items():
            if settings.get(key) != value:
                yield f'project role {path}: {key} expected {value!r}, found {settings.get(key)!r}'


def project_instruction_findings(root, strict, roles):
    path = '.codex/gaa-role-contract.json'
    source = read(root, path)
    if source is None:
        print('Project role instruction hashes: not configured (optional).')
        hashes = {}
    else:
        hashes = json.loads(source)
    if not isinstance(hashes, dict) or not all(
            re.fullmatch(r'[a-zA-Z0-9_-]+', role)
            and isinstance(digest, str) and re.fullmatch(r'[0-9a-f]{64}', digest)
            for role, digest in hashes.items()):
        raise ValueError(f'Invalid project role instruction contract: {path}')
    if source is not None:
        print(f'Project role instruction hashes: {len(hashes)} configured role(s).')
    if strict:
        if roles:
            missing = roles.keys() - hashes.keys()
            unexpected = hashes.keys() - roles.keys()
            if missing:
                yield f'missing project role instruction hashes in {path}: {", ".join(sorted(missing))}'
            if unexpected:
                yield f'unexpected project role instruction hashes in {path}: {", ".join(sorted(unexpected))}'
        elif not hashes:
            yield f'strict checks require at least one role hash in {path}'
    for role, expected in hashes.items():
        role_path = f'.codex/agents/{role}.toml'
        data = read(root, role_path)
        if data is None:
            yield f'instruction contract role missing: {role_path}'
            continue
        instructions = tomllib.loads(data.decode()).get('developer_instructions')
        if not isinstance(instructions, str) or sha(instructions.encode()) != expected:
            yield f'project role instructions differ from {path}: {role_path}'


def adoption(root, payload, lock):
    """Apply only a tested, exact-source migration. Preserve project-owned policies."""
    authority = read(root,'AGENTS.md')
    if authority is None:
        return {}, set()
    # Integrated projects skip first adoption. Explicit release reconciliations run separately.
    if integrated(authority) and lock:
        return {}, set()
    collisions = {n for n,d in payload.items() if not (lock and n in lock['files']) and (old := read(root,n)) is not None and old != d}
    if integrated(authority) and not collisions:
        return {}, set()
    authority_hash = sha(authority)
    profiles = [json.loads(data) for name, data in payload.items()
                if PurePosixPath(name).parent.as_posix() == MIGRATIONS and name.endswith('.json')]
    matches = [profile for profile in profiles if profile['authority_sha256'] == authority_hash]
    if not matches:
        raise ValueError('No matching tested adoption profile. Project unchanged. See MIGRATION.md for one-time automated reconciliation.')
    if len(matches) != 1:
        raise ValueError('Ambiguous adoption profiles; project unchanged')
    profile = matches[0]
    preserved_roles = profile.get('preserve_roles', {})
    role_models = profile.get('role_models', {})
    if role_models.keys() - preserved_roles.keys():
        raise ValueError('Adoption model changes require a preserved project role')
    for n,h in profile['sources'].items():
        old = read(root,n)
        # v1.0 adoption may already have installed the shared agents.
        if lock and n in lock['files'] and n not in preserved_roles:
            continue
        if old is None or sha(old) != h:
            raise ValueError(f'Adoption profile mismatch: {n}; project unchanged')
    allowed = set(profile['sources']) & collisions
    if collisions - allowed:
        raise ValueError('Unrecognised adoption collision: ' + ', '.join(sorted(collisions - allowed)))
    edits = {'AGENTS.md': authority + profile['append'].encode()}
    for n, text in profile['replace'].items():
        if n not in profile['sources'] or managed(n) or n in (LOCK, 'AGENTS.md'):
            raise ValueError(f'Invalid adoption replacement: {n}')
        edits[n] = text.encode()
    for source, name in preserved_roles.items():
        if (source not in profile['sources'] or source not in payload
                or PurePosixPath(source).parent.as_posix() != '.codex/agents'
                or not source.endswith('.toml') or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name)):
            raise ValueError(f'Invalid adoption role: {source}')
        target = f'.codex/agents/{name}.toml'
        if target in payload or target in edits or read(root, target) is not None:
            raise ValueError(f'Unmanaged collision: {target}')
        original = read(root, source).decode()
        legacy_name = tomllib.loads(original)['name']
        renamed, count = re.subn(r'(?m)^name = "' + re.escape(legacy_name) + r'"$',
                                 f'name = "{name}"', original)
        if count != 1 or tomllib.loads(renamed)['name'] != name:
            raise ValueError(f'Cannot preserve adoption role: {source}')
        if source in role_models:
            model = role_models[source]
            if not re.fullmatch(r'[a-z0-9][a-z0-9.-]*', model):
                raise ValueError(f'Invalid adoption model: {source}')
            updated, count = re.subn(r'(?m)^model = "[^"\n]+"$', f'model = "{model}"', renamed)
            if count != 1 or tomllib.loads(updated).get('model') != model:
                raise ValueError(f'Cannot migrate adoption model: {source}')
            renamed = updated
        edits[target] = renamed.encode()
    return edits, allowed


def apply(args):
    root = Path(args.project).expanduser().resolve()
    lock = load_lock(root)
    if args.action == 'check':
        if not lock:
            raise ValueError('Framework is not installed')
        bad = drift(root, lock)
        if bad:
            raise ValueError('Managed file drift (restore from Git or reconcile centrally):\n  ' + '\n  '.join(bad))
        authority = read(root, 'AGENTS.md')
        if not integrated(authority):
            raise ValueError('Root AGENTS.md does not reference shared workflow and routing')
        payload = {n: read(root, n) for n in lock['files']}
        validate_roles(root, payload)
        pending = {}
        reconcile(root, payload, pending)
        if pending:
            print(f"Advisory: integration reconciliation pending for {', '.join(sorted(pending))}. "
                  f"Run update --version {lock['version']} with this launcher.", file=sys.stderr)
        advise_integration(authority)
        roles = dict(expected_project_roles(authority, payload))
        findings = [*project_role_findings(root, roles),
                    *project_instruction_findings(root, args.strict_project_contract, roles)]
        for finding in findings:
            print(f"{'Contract failure' if args.strict_project_contract else 'Advisory'}: {finding}", file=sys.stderr)
        if args.strict_project_contract and findings:
            raise ValueError('Strict project role contract failed')
        print(f"Verified v{lock['version']} ({len(lock['files'])} managed files). "
              'Project-role checks report declared configuration; runtime enforcement is unverified.')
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
    repository = args.repo or (lock and lock['repository'])
    if not repository:
        raise ValueError('--repo is required for initial installation')
    local = Path(repository).expanduser()
    if local.exists():
        repository = str(local.resolve())
    repo = repository
    if args.source:
        source_path = Path(args.source).expanduser()
        repo = str(source_path.resolve()) if source_path.exists() else args.source
    version = resolve_version(repo,args.version)
    if lock and args.version == 'latest' and version.split('.')[0] != lock['version'].split('.')[0]:
        raise ValueError('Latest tag changes the major version; use its documented migration and an explicit tag')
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
    edits, allowed = adoption(root,payload,lock) if args.action != 'init' else ({},set())
    if args.action != 'init':
        reconcile(root, payload, edits, old)
    desired = {**payload, **seeds, **edits}
    validate_roles(root, payload, edits)
    authority = desired.get('AGENTS.md', read(root, 'AGENTS.md'))
    if not integrated(authority):
        raise ValueError('Root AGENTS.md integration missing')
    backups = {}
    for n,data in desired.items():
        previous = read(root,n)
        if n not in old and previous is not None and previous != data:
            if n not in allowed and n not in edits:
                raise ValueError(f'Unmanaged collision: {n}; preserve or reconcile before installing')
            backups[n] = previous
    # Check all paths (including parents) before mutation.
    changes = {n:data for n,data in desired.items() if read(root,n) != data}
    for n in old.keys() - payload.keys():
        changes[n] = None
    new_lock = {'schema':1,'repository':repository,'version':version,'commit':commit,'with_impeccable':ui,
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
    if Path(repository).is_absolute() or repository.startswith('file:'):
        print('Advisory: framework.lock records a local repository. Use --repo with a portable Git URL and --source for a one-off local checkout.', file=sys.stderr)
    advise_integration(authority)
    if args.dry_run:
        for n,d in changes.items():
            print(('remove ' if d is None else 'write  ')+n)
        return
    originals = {n: read(root, n) for n in changes}
    original_modes = {n: stat.S_IMODE(safe(root, n).stat().st_mode)
                      for n, data in originals.items() if data is not None}
    if backups:
        # Backup outside application repository; never place historical configs/secrets in Git.
        backup_dir = Path(tempfile.mkdtemp(prefix='gaa-adoption-'))
        for n,d in backups.items():
            write(backup_dir, n, d, original_modes[n])
        print(f'Original colliding files backed up to {backup_dir}; retain for recovery.')
    done = []
    try:
        for n,d in changes.items():
            mode = original_modes.get(n, 0o644) if n in edits else 0o644
            write(root, n, d, mode)
            done.append(n)
        if drift(root,new_lock) or not integrated(read(root,'AGENTS.md')):
            raise ValueError('Post-install integrity verification failed')
        validate_roles(root,{n:read(root,n) for n in new_lock['files']})
    except Exception:
        for n in reversed(done):
            write(root, n, originals[n], original_modes.get(n, 0o644))
        raise
    print('PASS: release, agent/skill structure, project integration and managed checksums verified.')
    print('Restart Codex to activate. Live agent behavior is not verified by this script. No commit or push performed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action',required=True)
    for action in ('init','install','update','check'):
        cmd = sub.add_parser(action)
        cmd.add_argument('--project',default='.')
        if action == 'check':
            cmd.add_argument('--strict-project-contract', action='store_true',
                             help='Require configured role instruction hashes and fail on project role drift')
        else:
            cmd.add_argument('--repo',help='Trusted Git repository to record in framework.lock')
            cmd.add_argument('--source',help='Trusted Git URL or local checkout to use for this operation only')
            cmd.add_argument('--version',default='latest',help='Latest stable tag or explicit version')
            cmd.add_argument('--dry-run',action='store_true')
            cmd.add_argument('--with-impeccable',action='store_true',help='Opt into managed pinned vendor skill')
            cmd.add_argument('--adopt-existing',action='store_true',help='Legacy flag; only tested adoption profiles may replace collisions')
    try:
        apply(parser.parse_args())
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        print(f'Error: {exc}',file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
