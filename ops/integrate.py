"""Build OMP-X candidates in a disposable clone. No branch is published during planning."""
import argparse
import difflib
import runpy
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

OPS = Path(__file__).resolve().parent
WORKFLOWS = ('sync', 'release', 'check', 'follow', 'status')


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


sandbox = runpy.run_path(str(OPS / 'sandbox.py'))
MODELS = sandbox['MODELS']


def ask_omp(name, payload, prompt, models=MODELS):
    url = os.getenv('OMPX_MAGPIE_URL', '')
    key = os.getenv('OMPX_MAGPIE_KEY')
    require(url.startswith('https://') and key, 'Missing maintenance gateway URL or key')
    data = json.dumps({'path': name, **payload})
    with tempfile.TemporaryDirectory() as tmp:
        config = Path(tmp) / '.omp' / 'agent' / 'models.yml'
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({'providers': {'magpie': {
            'api': 'openai-completions', 'baseUrl': url, 'authHeader': True,
            'apiKey': 'MAGPIE_API_KEY', 'models': [{'id': model, 'name': model} for model in models],
        }}}))
        env = dict(PATH=os.environ['PATH'], HOME=tmp, MAGPIE_API_KEY=key, PI_AUTO_QA='0', NO_COLOR='1')
        args = ['omp', '--no-tools', '--no-session', '--offline', '--print', '--system-prompt',
                (OPS / prompt).read_text()]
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
            require(not answer.startswith(('REFUSE', '```')), 'OMP refused')
            print(f'Received {name} via {model}')
            return answer
    raise SystemExit('No maintenance model available')


TEST = re.compile(r'packages/[\w-]+/tests?/(?:[\w-]+/)*[\w.-]+\.(?:test|spec)\.tsx?', re.ASCII)
MANIFEST = 'packages/coding-agent/package.json'
CATALOG = 'packages/catalog/src/compat/rules.json'
RULES = CATALOG.removesuffix('.json')
BRAND = {'description', 'homepage', 'bugs', 'repository', 'bin'}


def merged_manifest():
    base, upstream, downstream = [json.loads(git('show', f':{n}:{MANIFEST}')) for n in (1, 2, 3)]
    changed = {k for k in base.keys() | downstream.keys() if base.get(k) != downstream.get(k) or
               (k in base) != (k in downstream)}
    require(changed and changed <= BRAND and all(k in downstream and upstream.get(k) in (base.get(k), downstream[k])
            for k in changed), 'Unexpected manifest changes or competing edits')
    upstream.update({k: downstream[k] for k in changed})
    require(upstream.get('bin') == {'ompx': 'src/cli.ts'}, 'Unexpected CLI mapping')
    return json.dumps(upstream, indent='\t', ensure_ascii=False) + '\n'


def resolve_catalog():
    folder = OPS.parent / 'catalog'
    inputs = subprocess.check_output(['git', 'ls-files', '--stage', '-z', '--', RULES])
    require(hashlib.sha256(inputs).hexdigest() == (folder / 'inputs').read_text().strip(),
            'Catalog inputs differ from the isolated build')
    data = (folder / 'rules.json').read_bytes()
    require(len(data) <= 8_000_000 and json.loads(data)['version'] == 1, 'Invalid compiled catalog')
    Path(CATALOG).write_bytes(data)
    git('add', '--', CATALOG)
    print('Regenerated catalog from verified KDL inputs', flush=True)


def source_allowed(name):
    return (re.fullmatch(r'(?:packages|crates)/[\w-]+/src/[\w./-]+', name) and
            not any(p.startswith('.') for p in Path(name).parts) and
            not re.search(r'auth|token|secret|release|updat|manifest|credential|permission|(?:^|[./])tests?[./]|\.spec\.', name, re.I))


def verify_changes(files, conflicts, patch):
    require(set(conflicts) <= files.keys(), 'Missing conflict resolution')
    review = []
    for name, text in files.items():
        path = Path(name)
        require(path.resolve() == Path.cwd() / name and path.is_file(), 'Unsafe output path: ' + name)
        if name.endswith('/CHANGELOG.md') and name in conflicts:
            before = path.read_text().splitlines()
            expected = {s.strip() for s in before if s.strip() and not s.startswith(('<<<<<<<', '=======', '>>>>>>>'))}
            require(expected == {s.strip() for s in text.splitlines() if s.strip()}, 'Preserve changelog entries')
            continue
        require(source_allowed(name) and name != CATALOG, 'Protected change: ' + name)
        delta = list(difflib.unified_diff(path.read_text().splitlines(), text.splitlines(), name, name))
        require(not any(re.match(r'^\+.*(?:@ts-|eslint-disable|oxlint-disable|biome-ignore)', s) for s in delta),
                'Unsafe suppression')
        review.extend(delta)
    if review:
        require(len(review) <= 600 and sum(map(len, review)) <= 48000, 'Repair too large for independent review')
        verdict = ask_omp('independent review', dict(intent=patch['intent'], diff=review), 'rebase-review.md', (MODELS[1],))
        require(verdict == 'ACCEPT', 'Independent review rejected the proposed source changes')
    return files


def merge_test_rows(name):
    # Reconstruct diff3 from the index, never from a model's proposed resolution.
    error = 'Manual test conflict resolution required: ' + name
    with tempfile.TemporaryDirectory() as tmp:
        paths = []
        for stage in (2, 1, 3):
            path = Path(tmp) / str(stage)
            data = subprocess.check_output(['git', 'show', f':{stage}:{name}'])
            require(not re.search(rb'^(?:<<<<<<<|\|{7}|=======|>>>>>>>)', data, re.M), error)
            path.write_bytes(data)
            paths.append(path)
        result = subprocess.run(['git', 'merge-file', '-p', '--diff3', '-L', 'upstream', '-L', 'base',
                                 '-L', 'patch', *paths], stdout=subprocess.PIPE)
    # Only two nonempty insertions at the same point are safe. Never union replacements.
    row = rb'[ \t]*(?:"(?:[^"\\\r\n]|\\.)*"|[a-zA-Z_$][\w$]*),[ \t]*\r?\n'
    insertion = re.compile(rb'^<<<<<<< upstream\n((?:' + row + rb')+)\|{7} base\n=======\n((?:' + row +
                           rb')+)>>>>>>> patch\n', re.M)
    def join(match):
        prefix = result.stdout[:match.start()]
        table = re.search(rb'(?m)^[ \t]*(?:it|test)\.each\(\[\r?\n(?:' + row + rb')*\Z', prefix)
        require(table, error)
        return match[1] + match[2]
    merged, count = insertion.subn(join, result.stdout)
    require(0 < count == result.returncode < 127, error)
    Path(name).write_bytes(merged)
    git('add', '--', name)
    print('Preserved both sets of test cases:', name, flush=True)


def repair(patch, out):
    conflicts = git('diff', '--name-only', '--diff-filter=U').splitlines()
    require(conflicts, 'Rebase stopped without a file conflict. Check for an absorbed patch.')
    for name in conflicts:
        path = Path(name)
        stages = git('ls-files', '-u', '--', name).splitlines()
        require(path.resolve() == Path.cwd() / name and len(stages) == 3 and
                all(row.startswith('100644 ') for row in stages), 'Unsafe conflict type')
    for name in conflicts.copy():
        if TEST.fullmatch(name):
            require(name in patch['tests'], 'Unregistered test conflict: ' + name)
            merge_test_rows(name)
            conflicts.remove(name)
    if CATALOG in conflicts and patch['id'] == 'proxy-models':
        resolve_catalog()
        conflicts.remove(CATALOG)
    if MANIFEST in conflicts and patch['id'] == 'distribution':
        expected = merged_manifest()
        if conflicts == [MANIFEST] and os.getenv('GITHUB_EVENT_NAME') == 'workflow_dispatch':
            # Exercise the real conflict on manual runs. The exact merge is also the independent oracle.
            task = dict(operation='manifest', patch=patch['id'], conflicts=conflicts.copy(), commit=rev('REBASE_HEAD'))
            def compare(files):
                require(json.loads(files[MANIFEST]) == json.loads(expected), 'Manifest disagrees with field ownership')
                return files
            try:
                sandbox['repair'](task, compare, MODELS)
                print('Native OMP manifest repair matched the independent field merge', flush=True)
            except SystemExit:
                print('::warning::Manifest rehearsal failed. Using verified deterministic merge.')
        Path(MANIFEST).write_text(expected)
        git('add', '--', MANIFEST)
        conflicts.remove(MANIFEST)
        print('Resolved manifest by field ownership', flush=True)
    if conflicts:
        task = dict(operation='rebase', patch=patch['id'], intent=patch['intent'],
                    tests=patch['tests'], conflicts=conflicts, commit=rev('REBASE_HEAD'), upstream=rev('HEAD'))
        files = sandbox['repair'](task, lambda proposed: verify_changes(proposed, conflicts, patch))
        for name, text in files.items():
            Path(name).write_text(text)
        git('add', '--', *files)
        print('Validated isolated OMP repair:', ', '.join(files), flush=True)
    git('diff', '--cached', '--check')
    review = out / 'repairs'
    review.mkdir(parents=True, exist_ok=True)
    (review / f'verified-{rev("REBASE_HEAD")}.diff').write_text(git('diff', '--cached', '--no-ext-diff', 'HEAD') + '\n')


def adapt_title_fixtures():
    # Upstream adds literal expectations alongside the existing branded fixtures.
    # The model never edits tests. Only change the leading product glyph in strings.
    name = 'packages/coding-agent/test/terminal-title-state.test.ts'
    path = Path(name)
    require(path.resolve() == Path.cwd() / name and path.is_file(), 'Unsafe title fixture')
    source = path.read_text()
    branded = re.sub(r'"π(?=[: ])', '"OMPX', source)
    if branded != source:
        path.write_text(branded)
        git('add', '--', name)
        tip = git('commit-tree', git('write-tree'), '-p', 'HEAD', '-m', 'Adapt upstream terminal title fixtures to OMPX')
        git('switch', '--detach', tip)


def plan(prefix, upstream, out, trial=False):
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
        # A refreshed patch may already include upstream commits newer than the mirror.
        fork = git('merge-base', head, base)
        require(fork != head, f'Empty patch: {branch}')
        for merge in git('rev-list', '--merges', fork + '..' + head).splitlines():
            # A GitHub merge button can wrap an otherwise linear repair in a redundant merge.
            parents = git('show', '-s', '--format=%P', merge).split()
            require(len(parents) == 2 and git('merge-base', '--is-ancestor', *parents, check=False) == 0
                    and git('diff', '--quiet', parents[1], merge, check=False) == 0, f'Nonlinear patch: {branch}')
        if fork != base:
            code = git('rebase', '--empty=stop', '--reapply-cherry-picks', '--onto', base, fork, check=False)
            while code:
                repair(patch, out)
                code = git('-c', 'core.editor=true', 'rebase', '--continue', check=False)
            if patch['id'] == 'distribution':
                adapt_title_fixtures()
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
    for name in WORKFLOWS:
        shutil.copyfile(f'ops/{name}.yml', workflows / f'ompx-{name}.yml')
    lock = {'upstream': base, 'maintenance': old['maintenance'], 'patches': {b: new[b] for b in new if b != 'main'}}
    Path('ops/patches.lock.json').write_text(json.dumps(lock, indent=2) + '\n')
    require(not Path('scripts').is_symlink(), 'Unsafe installer directory')
    git('rm', '-q', '--ignore-unmatch', '--', 'scripts/install.ps1', 'scripts/install.sh', 'README.md', 'README.zh-CN.md')
    shutil.copyfile('ops/overview.md', 'README.md')
    for name in ('install.sh', 'install.ps1'):
        shutil.copy2('ops/' + name, 'scripts/' + name)
    git('add', '-f', 'ops/patches.lock.json', '.github/workflows', 'scripts/install.sh', 'scripts/install.ps1', 'README.md')
    if trial:
        # The deliberately broken build exists only in the disposable candidate bundle.
        for file in ('rex.ts', 'request.ts'):
            path = Path('packages/coding-agent/src/subprocess/terminal-launch') / file
            require(path.resolve() == Path.cwd() / path and path.is_file(), 'Invalid trial path')
            text = path.read_text()
            damaged, count = re.subn(r'(?m)^(import [^\n]+ from "[^"\n]+)";', r'\1;', text, count=1)
            require(count == 1, 'No trial import found')
            path.write_text(damaged)
            git('add', '--', str(path))
    tree = git('write-tree')
    if tree == git('rev-parse', old['dist'] + '^{tree}'):
        print('Already integrated')
        return
    new['dist'] = git('commit-tree', tree, '-p', old['dist'], '-m', 'Integrate OMP-X on ' + base[:12])
    write_candidate(out, old, new, trial)


def write_candidate(out, old, new, trial):
    refs = []
    for branch, sha in new.items():
        if sha != old[branch]:
            refs.append('refs/ompx/' + branch)
            git('update-ref', refs[-1], sha)
    out.mkdir(exist_ok=True, parents=True)
    # An existing patch can already descend from new main. Excluding its history
    # would omit refs/ompx/main even though the mirror still needs to advance.
    git('bundle', 'create', str(out / 'candidate.bundle'), *refs, '--not', old['main'], old['dist'])
    (out / 'plan.json').write_text(json.dumps({'old': old, 'new': new, 'trial': trial}, indent=2) + '\n')


def load(out):
    data = json.loads((out / 'plan.json').read_text())
    old, new = data['old'], data['new']
    names = {'main', 'dist'} | {'patch/' + p['id'] for p in registry()}
    require(set(new) == names and set(old) == names | {'maintenance'}, 'Unexpected refs')
    require(all(isinstance(s, str) and re.fullmatch('[0-9a-f]{40}', s) and s != '0' * 40
                for s in [*old.values(), *new.values()]), 'Invalid object id')
    git('fetch', '--no-tags', str(out / 'candidate.bundle'), 'refs/ompx/*:refs/ompx/*')
    for branch, sha in new.items():
        if sha != old[branch]:
            require(rev('refs/ompx/' + branch) == sha, 'Candidate changed')
        else:
            rev(sha)
    require(rev(new['dist'] + '^') == old['dist'], 'Nonlinear dist history')
    return old, new


def audit(old, new):
    require(rev('HEAD') == old['maintenance'], 'Untrusted maintenance revision')
    dist = new['dist']
    require(git('diff', '--name-only', old['maintenance'], dist, '--', 'ops').splitlines() == ['ops/patches.lock.json'],
            'Maintenance files changed')
    for name in WORKFLOWS:
        require(git('rev-parse', dist + f':.github/workflows/ompx-{name}.yml') ==
                git('rev-parse', old['maintenance'] + f':ops/{name}.yml'), 'Workflow change')
    for spec in registry():
        branch = 'patch/' + spec['id']
        paths = set(git('diff', '--name-only', new['main'], new[branch]).splitlines())
        require(paths and not any(name.startswith(('ops/', '.github/')) for name in paths), 'Invalid patch scope')
        for test in spec['tests']:
            require(git('ls-tree', dist, '--', test).startswith('100644 blob '), 'Missing test: ' + test)
    require(not git('diff', '--name-only', '--diff-filter=D', new['main'], dist, '--', ':(glob)**/*.test.*'),
            'Deleted upstream tests')


def publish(out):
    require(not json.loads((out / 'plan.json').read_text()).get('trial'), 'Trial candidates cannot be published')
    old, new = load(out)
    require(rev('HEAD') == old['maintenance'], 'Maintenance changed')
    audit(old, new)
    if os.getenv('GITHUB_ACTIONS') == 'true':
        require(os.environ.get('GITHUB_REPOSITORY') == 'KamijoToma/ompx' and
                os.environ.get('GITHUB_REF') == 'refs/heads/dist' and os.environ.get('GITHUB_SHA') == old['dist'],
                'Wrong repository or stale distribution')
        require(new['main'] == rev('upstream/main'), 'Upstream changed during verification')
    for branch, tip in new.items():
        if branch.startswith('patch/'):
            require(tip != new['main'] and git('merge-base', '--is-ancestor', new['main'], tip, check=False) == 0,
                    f'Patch must extend the selected upstream: {branch}')
            require(not git('diff', '--name-only', new['main'], tip, '--', '.github/workflows', 'ops'),
                    f'Patch changed trusted automation: {branch}')
    require(git('merge-base', '--is-ancestor', old['main'], new['main'], check=False) == 0, 'Not a fast-forward')
    for branch, expected in old.items():
        require(rev('refs/remotes/origin/' + branch) == expected, f'Branch changed during verification: {branch}')
    lock = json.loads(git('show', new['dist'] + ':ops/patches.lock.json'))
    require(lock == {'upstream': new['main'], 'maintenance': old['maintenance'],
                     'patches': {b: s for b, s in new.items() if b.startswith('patch/')}}, 'Provenance mismatch')
    workflows = {f'.github/workflows/ompx-{name}.yml': f'ops/{name}.yml' for name in WORKFLOWS}
    require(set(git('ls-tree', '-r', '--name-only', new['dist'], '.github/workflows').splitlines()) == set(workflows),
            'Unexpected workflow set')
    for path, source in workflows.items():
        require(git('rev-parse', new['dist'] + ':' + path) == git('rev-parse', old['maintenance'] + ':' + source),
                f'Workflow mismatch: {path}')
    require(git('rev-parse', new['dist'] + ':ops/integrate.py') == git('rev-parse', old['maintenance'] + ':ops/integrate.py'),
            'Untrusted integration policy')
    args = ['push', '--atomic', '--no-follow-tags']
    refs = []
    for branch, sha in new.items():
        ref = 'refs/heads/' + branch
        refs.append(f'{sha}:{ref}')
        if branch.startswith('patch/') and sha != old[branch]:
            backup = f'refs/heads/snapshot/{new["dist"]}/{branch[6:]}'
            args.extend([f'--force-with-lease={ref}:{old[branch]}', f'--force-with-lease={backup}:'])
            refs.append(f'{old[branch]}:{backup}')
    git(*args, 'origin', *refs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['plan', 'checkout', 'publish', 'audit'])
    parser.add_argument('output', type=Path, nargs='?')
    parser.add_argument('--prefix', default='refs/remotes/origin/')
    parser.add_argument('--trial', action='store_true')
    parser.add_argument('--upstream', default='refs/remotes/upstream/main')
    opts = parser.parse_args()
    require(opts.output, 'Specify the candidate directory')
    output = opts.output.resolve()
    if opts.action == 'plan':
        plan(opts.prefix, opts.upstream, output, opts.trial)
    elif opts.action == 'audit':
        audit(*load(output))
    elif opts.action == 'checkout':
        git('switch', '--detach', load(output)[1]['dist'])
    else:
        publish(output)
