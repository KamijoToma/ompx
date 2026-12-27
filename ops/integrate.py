"""Build OMP-X candidates in a disposable clone. No branch is published during planning."""
import argparse
import fnmatch
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

OPS = Path(__file__).resolve().parent


def git(*args, check=True, text=None):
    p = subprocess.run(['git', *args], check=check, input=text, stdout=subprocess.PIPE, text=True)
    return p.stdout.strip() if check else p.returncode


def rev(ref):
    return git('rev-parse', '--verify', ref + '^{commit}')


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def registry():
    entries = json.loads((OPS / 'patches.json').read_text())
    by_id = {item['id']: item for item in entries}
    require(len(entries) == len(by_id) and 'distribution' in by_id, 'Invalid patch registry')
    ordered = []
    while by_id:
        for name, patch in list(by_id.items()):
            require(re.fullmatch('[a-z][a-z0-9-]*', name), 'Invalid patch id')
            if set(patch['depends_on']) <= {p['id'] for p in ordered}:
                ordered.append(by_id.pop(name))
                break
        else:
            raise SystemExit('Unknown dependency or cycle in patch registry')
    return ordered


MODELS = ('kimi-code-cn/k3.2-flash', 'zcode/GLM-5.3-Flash')


def resolve_hunk(name, intent, conflict, models=MODELS):
    url = os.getenv('OMPX_MAGPIE_URL', '')
    key = os.getenv('OMPX_MAGPIE_KEY')
    require(url.startswith('https://') and key, 'Missing maintenance gateway URL or key')
    data = json.dumps({'path': name, 'intent': intent, 'conflict': conflict[0]})
    with tempfile.TemporaryDirectory() as tmp:
        config = Path(tmp) / '.omp' / 'agent' / 'models.yml'
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({'providers': {'magpie': {
            'api': 'openai-completions', 'baseUrl': url, 'authHeader': True,
            'apiKey': 'MAGPIE_API_KEY', 'models': [{'id': model, 'name': model} for model in models],
        }}}))
        env = dict(PATH=os.environ['PATH'], HOME=tmp, MAGPIE_API_KEY=key, PI_AUTO_QA='0', NO_COLOR='1')
        args = ['omp', '--no-tools', '--no-session', '--offline', '--print', '--system-prompt',
                (OPS / 'repair.md').read_text()]
        for model in models:
            try:
                result = subprocess.run([*args, '--model', 'magpie/' + model], input=data, cwd=tmp, env=env,
                                        text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
            except subprocess.TimeoutExpired:
                print(f'{model} timed out')
                continue
            answer = result.stdout.strip()
            if result.returncode or not answer:
                print(f'{model} unavailable (exit {result.returncode})')
                continue
            require(not answer.startswith(('REFUSE', '```')) and len(answer) < 2 * len(conflict[0]), 'OMP refused')
            if name.endswith('CHANGELOG.md'):
                expected = {line.strip() for side in conflict.groups() for line in side.splitlines() if line.strip()}
                lines = [line.strip() for line in answer.splitlines() if line.strip()]
                require(len(lines) == len(expected) and set(lines) == expected, 'Changelog entries changed')
            print(f'Validated {name} via {model}')
            return answer
    raise SystemExit('No maintenance model available')


CONFLICT = re.compile(r'^<<<<<<< [^\n]*\n(.*?)^=======\n(.*?)^>>>>>>> [^\n]*\n', re.M | re.S)


def probe():
    example = CONFLICT.fullmatch('<<<<<<< HEAD\n- Updated search\n=======\n- Added independent reports\n>>>>>>> patch\n')
    for model in MODELS:
        resolve_hunk('CHANGELOG.md', registry()[0]['intent'], example, (model,))


def repair(patch):
    paths = git('diff', '--name-only', '--diff-filter=U', '-z').rstrip('\0').split('\0')
    require(all(p and p in patch['auto_paths'] for p in paths), f'Manual review required: {paths}')
    for name in paths:
        path = Path(name)
        require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(Path.cwd()), 'Unsafe conflict')
        require(not any(fnmatch.fnmatch(name.lower(), pattern) for pattern in (
            '.*', 'ops/*', 'scripts/*', '*auth*', '*update*', '*secret*', '*test.*', '*release*', '*manifest*')),
            'Protected conflict')
        source = path.read_text()
        # Only send conflicting hunks. Large changelogs and unrelated source stay local.
        matches = list(CONFLICT.finditer(source))
        require(0 < len(matches) <= 8 and all(len(m[0]) < 24000 for m in matches), 'Unsupported conflict size')
        for m in reversed(matches):
            answer = resolve_hunk(name, patch['intent'], m)
            source = source[:m.start()] + answer + '\n' + source[m.end():]
        require(not re.search(r'^(<<<<<<<|=======|>>>>>>>)', source, re.M), 'Unresolved markers')
        path.write_text(source)
        git('add', '--', name)
    git('diff', '--cached', '--check')


def plan(prefix, upstream, out):
    require(not git('status', '--porcelain', '--untracked-files=no'), 'Use a clean disposable checkout')
    require(not (out / 'plan.json').exists(), 'Choose a fresh output directory')
    patches = registry()
    branches = ['main', 'dist', 'maintenance', *['patch/' + p['id'] for p in patches]]
    old = {b: rev(prefix + b) for b in branches}
    base = rev(upstream)
    require(git('merge-base', '--is-ancestor', old['main'], base, check=False) == 0, 'Upstream history diverged')
    require(old['maintenance'] == rev('HEAD'), 'Run from the selected maintenance commit')
    new = {'main': base}
    integrated = base
    for patch in patches:
        branch = 'patch/' + patch['id']
        head = old[branch]
        git('switch', '--detach', head)
        fork = git('merge-base', head, old['main'])
        require(fork != head and not git('rev-list', '--merges', fork + '..' + head), f'Expected a linear patch: {branch}')
        if fork != base:
            code = git('rebase', '--empty=stop', '--reapply-cherry-picks', '--onto', base, fork, check=False)
            while code:
                repair(patch)
                code = git('-c', 'core.editor=true', 'rebase', '--continue', check=False)
        new[branch] = rev('HEAD')
        require(new[branch] != base, f'Patch disappeared: {branch}')
        if integrated == base:
            integrated = new[branch]
        else:
            tree = git('merge-tree', '--write-tree', integrated, new[branch])
            integrated = git('commit-tree', tree, '-p', integrated, '-p', new[branch], '-m', 'Integrate ' + branch)
    git('switch', '--detach', integrated)
    for name in ['ops', '.github/workflows']:
        require(not Path(name).is_symlink() and not Path('.github').is_symlink(), 'Unsafe overlay')
        git('rm', '-rq', '--ignore-unmatch', '--', name)
    git('restore', '--source', old['maintenance'], '--staged', '--worktree', '--', 'ops')
    workflows = Path('.github/workflows')
    workflows.mkdir(parents=True, exist_ok=True)
    for name in ['sync', 'release']:
        shutil.copyfile(f'ops/{name}.yml', workflows / f'ompx-{name}.yml')
    lock = {'upstream': base, 'maintenance': old['maintenance'], 'patches': {b: new[b] for b in new if b != 'main'}}
    Path('ops/patches.lock.json').write_text(json.dumps(lock, indent=2) + '\n')
    require(not Path('scripts').is_symlink(), 'Unsafe installer directory')
    git('rm', '-q', '--ignore-unmatch', '--', 'scripts/install.ps1', 'scripts/install.sh', 'README.md', 'README.zh-CN.md')
    shutil.copyfile('ops/overview.md', 'README.md')
    shutil.copy2('ops/install.sh', 'scripts/install.sh')
    git('add', '-f', 'ops/patches.lock.json', '.github/workflows', 'scripts/install.sh', 'README.md')
    tree = git('write-tree')
    if tree == git('rev-parse', old['dist'] + '^{tree}'):
        print('Already integrated')
        return
    new['dist'] = git('commit-tree', tree, '-p', old['dist'], '-m', 'Integrate OMP-X on ' + base[:12])
    refs = []
    for branch, sha in new.items():
        if sha != old[branch]:
            refs.append('refs/ompx/' + branch)
            git('update-ref', refs[-1], sha)
    out.mkdir(exist_ok=True, parents=True)
    git('bundle', 'create', str(out / 'candidate.bundle'), *refs, '--not', *old.values())
    (out / 'plan.json').write_text(json.dumps({'old': old, 'new': new}, indent=2) + '\n')


def load(out):
    data = json.loads((out / 'plan.json').read_text())
    old, new = data['old'], data['new']
    names = {'main', 'dist'} | {'patch/' + p['id'] for p in registry()}
    require(set(new) == names and set(old) == names | {'maintenance'}, 'Unexpected refs')
    require(all(re.fullmatch('[0-9a-f]{40}', s) for s in [*old.values(), *new.values()]), 'Invalid object id')
    git('fetch', '--no-tags', str(out / 'candidate.bundle'), 'refs/ompx/*:refs/ompx/*')
    for branch, sha in new.items():
        if sha != old[branch]:
            require(rev('refs/ompx/' + branch) == sha, 'Candidate changed')
        else:
            rev(sha)
    require(rev(new['dist'] + '^') == old['dist'], 'Nonlinear dist history')
    return old, new


def publish(out):
    old, new = load(out)
    require(rev('HEAD') == old['maintenance'], 'Maintenance changed')
    require(git('merge-base', '--is-ancestor', old['main'], new['main'], check=False) == 0, 'Not a fast-forward')
    for branch, expected in old.items():
        require(rev('refs/remotes/origin/' + branch) == expected, f'Branch changed during verification: {branch}')
    lock = json.loads(git('show', new['dist'] + ':ops/patches.lock.json'))
    require(lock == {'upstream': new['main'], 'maintenance': old['maintenance'],
                     'patches': {b: s for b, s in new.items() if b.startswith('patch/')}}, 'Provenance mismatch')
    workflows = {f'.github/workflows/ompx-{name}.yml': f'ops/{name}.yml' for name in ('sync', 'release')}
    require(set(git('ls-tree', '-r', '--name-only', new['dist'], '.github/workflows').splitlines()) == set(workflows),
            'Unexpected workflow set')
    for path, source in workflows.items():
        require(git('rev-parse', new['dist'] + ':' + path) == git('rev-parse', old['maintenance'] + ':' + source),
                f'Workflow mismatch: {path}')
    args = ['push', '--atomic']
    refs = []
    for branch, sha in new.items():
        ref = 'refs/heads/' + branch
        args.append(f'--force-with-lease={ref}:{old[branch]}')
        refs.append(f'{sha}:{ref}')
        if branch.startswith('patch/') and sha != old[branch]:
            refs.append(f'{old[branch]}:refs/heads/snapshot/{new["dist"]}/{branch[6:]}')
    git(*args, 'origin', *refs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['plan', 'checkout', 'publish', 'probe'])
    parser.add_argument('output', type=Path, nargs='?')
    parser.add_argument('--prefix', default='refs/remotes/origin/')
    parser.add_argument('--upstream', default='refs/remotes/upstream/main')
    opts = parser.parse_args()
    if opts.action == 'probe':
        probe()
        raise SystemExit(0)
    require(opts.output, 'Specify the candidate directory')
    output = opts.output.resolve()
    if opts.action == 'plan':
        plan(opts.prefix, opts.upstream, output)
    elif opts.action == 'checkout':
        git('switch', '--detach', load(output)[1]['dist'])
    else:
        publish(output)
