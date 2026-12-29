"""Build OMP-X candidates in a disposable clone. No branch is published during planning."""
import argparse
import difflib
import fnmatch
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


MODELS = ('kimi-code-cn/k3.2-flash', 'zcode/GLM-5.3-Flash')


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


CONFLICT = re.compile(r'^<<<<<<< [^\n]*\n(.*?)^=======\n(.*?)^>>>>>>> [^\n]*\n', re.M | re.S)


def resolve_hunk(name, intent, conflict, models=MODELS):
    answer = ask_omp(name, {'intent': intent, 'conflict': conflict[0]}, 'repair.md', models)
    expected = {line.strip() for side in conflict.groups() for line in side.splitlines() if line.strip()}
    lines = [line.strip() for line in answer.splitlines() if line.strip()]
    require(len(answer) < 2 * len(conflict[0]) and len(lines) == len(expected) and set(lines) == expected,
            'Changelog entries changed')
    return answer


THREE_WAY = re.compile(r'^<<<<<<< [^\n]*\n(.*?)^\|{7} [^\n]*\n(.*?)^=======\n(.*?)^>>>>>>> [^\n]*\n', re.M | re.S)


def replay(base, upstream, downstream, rules):
    # A rule may only carry over an edit actually present in this patch hunk.
    for old, new in rules:
        count = base.count(old)
        if not count or downstream.count(new) - base.count(new) != count:
            continue
        if upstream.count(old) != count:
            return None
        base = base.replace(old, new)
        upstream = upstream.replace(old, new)
    return upstream if base == downstream else None


MANIFEST = 'packages/coding-agent/package.json'
CATALOG = 'packages/catalog/src/compat/rules.json'
RULES = CATALOG.removesuffix('.json')
BRAND = {'description', 'homepage', 'bugs', 'repository', 'bin'}


def observe(action):
    # Only Git blobs, never the runner filesystem, index credentials or working-tree links.
    if 'read' in action:
        path, start = action['read'], action.get('start', 1)
        require(isinstance(path, str) and re.fullmatch(r'packages/[\w-]+/(src|test)/[\w/-]+(?:\.test)?\.tsx?', path)
                and type(start) is int and start > 0, 'Invalid context request')
        if not git('ls-tree', 'HEAD', '--', path).startswith('100644 blob '):
            return 'Not found'
        return '\n'.join(git('show', 'HEAD:' + path).splitlines()[start-1:start+99])[:6000]
    term = action.get('search')
    require(isinstance(term, str) and re.fullmatch(r'[\w.$/-]{3,100}', term), 'Invalid search term')
    result = subprocess.run(['git', 'grep', '-n', '-F', '-I', '-e', term, 'HEAD', '--',
                             'packages/*/src/*.ts', 'packages/*/test/*.ts'], text=True, stdout=subprocess.PIPE)
    require(result.returncode in (0, 1), 'Search failed')
    return result.stdout[:6000]


def agent(name, patch, **context):
    observations = []
    for turn in range(6):
        answer = ask_omp(name, dict(intent=patch['intent'], observations=observations, **context), 'rebase.md')
        try:
            action = json.loads(answer)
        except ValueError:
            action = None
        if not isinstance(action, dict):
            observations.append({'error': 'Expected a single JSON object'})
        elif 'read' in action or 'search' in action:
            observations.append({'request': action, 'result': observe(action)})
        else:
            return action
    raise SystemExit('OMP context budget exhausted')


def resolve_manifest(patch):
    base, upstream, downstream = [json.loads(git('show', f':{n}:{MANIFEST}')) for n in (1, 2, 3)]
    changed = {k for k in base.keys() | downstream.keys() if base.get(k) != downstream.get(k) or
               (k in base) != (k in downstream)}
    require(changed and changed <= BRAND and all(k in downstream and upstream.get(k) in (base.get(k), downstream[k])
            for k in changed), 'Unexpected manifest changes or competing edits')
    fields = changed | {k for k in base.keys() | upstream.keys() if base.get(k) != upstream.get(k)}
    sides = {k: dict(base=base.get(k), upstream=upstream.get(k), downstream=downstream.get(k)) for k in sorted(fields)}
    choice = agent(MANIFEST, patch, fields=sides)
    owners = {k: 'downstream' if k in changed else 'upstream' for k in fields}
    require(choice == {'fields': owners}, 'OMP field decision violates package ownership')
    for key, owner in choice['fields'].items():
        if owner == 'downstream':
            upstream[key] = downstream[key]
    require(upstream.get('bin') == {'ompx': 'src/cli.ts'}, 'Unexpected CLI entry')
    Path(MANIFEST).write_text(json.dumps(upstream, indent='\t', ensure_ascii=False) + '\n')


def resolve_catalog(patch):
    folder = OPS.parent / 'catalog'
    inputs = subprocess.check_output(['git', 'ls-files', '--stage', '-z', '--', RULES])
    require(hashlib.sha256(inputs).hexdigest() == (folder / 'inputs').read_text().strip(),
            'Catalog inputs differ from the isolated build')
    paths = git('diff', '--cached', '--name-only', 'HEAD', '--', RULES).splitlines()
    require(paths and agent(CATALOG, patch, generated_from=paths) == {'regenerate': True}, 'Catalog repair rejected')
    data = (folder / 'rules.json').read_bytes()
    require(len(data) <= 8_000_000 and json.loads(data)['version'] == 1, 'Invalid compiled catalog')
    Path(CATALOG).write_bytes(data)


def resolve_source(name, patch, source, match):
    upstream, base, downstream = match.groups()
    require(all(side.strip() for side in match.groups()) and base != downstream, 'Ambiguous source conflict')
    payload = {'intent': patch['intent'], 'base': base, 'upstream': upstream, 'downstream': downstream,
               'before': source[max(0, match.start() - 800):match.start()],
               'after': source[match.end():match.end() + 800]}
    candidate = replay(base, upstream, downstream, patch.get('source_paths', {}).get(name, []))
    if candidate is not None:
        payload['candidate'] = candidate
        require(ask_omp(name, payload, 'source-repair.md') == 'ACCEPT', 'Source replay rejected')
        return candidate, True
    result = agent(name, patch, **payload)
    require(isinstance(result, dict) and set(result) == {'replacement'} and isinstance(result['replacement'], str),
            'Expected one source replacement')
    replacement = result['replacement'].removesuffix('\n') + '\n'
    require(replacement.strip() and len(replacement) <= 24000 and '\x00' not in replacement, 'Invalid replacement')
    require(len(replacement.splitlines()) <= 120 and not re.search(r'@ts-|eslint-disable|oxlint-disable|biome-ignore', replacement),
            'Unsafe source replacement')
    verdict = ask_omp(name, dict(**payload, replacement=replacement), 'rebase-review.md', (MODELS[1],))
    return replacement, verdict == 'ACCEPT'


def repair_source(name, patch, out):
    stages = git('ls-files', '-u', '--', name).splitlines()
    require(len(stages) == 3 and all(row.startswith('100644 ') for row in stages), 'Expected regular three-way conflict')
    git('checkout', '--conflict=diff3', '--', name)
    path = Path(name)
    source = path.read_text()
    matches = list(THREE_WAY.finditer(source))
    require(0 < len(matches) <= 8 and all(len(m[0]) < 24000 for m in matches), 'Unsupported source conflict')
    approved = True
    for match in reversed(matches):
        replacement, safe = resolve_source(name, patch, source, match)
        approved &= safe
        source = source[:match.start()] + replacement + source[match.end():]
    require(not re.search(r'^(<<<<<<<|\|{7}|=======|>>>>>>>)', source, re.M), 'Unresolved source markers')
    original = subprocess.check_output(['git', 'show', ':2:' + name], text=True)
    diff = ''.join(difflib.unified_diff(original.splitlines(True), source.splitlines(True), 'a/' + name, 'b/' + name))
    require(diff, 'Source patch disappeared')
    review = out / 'repairs'
    review.mkdir(parents=True, exist_ok=True)
    label = 'verified' if approved else 'review'
    (review / f'{label}-{rev("REBASE_HEAD")}-{path.name}.diff').write_text(diff)
    require(approved, f'Manual review required for {name}: changes exceed the registered transformations')
    path.write_text(source)


def probe():
    example = CONFLICT.fullmatch('<<<<<<< HEAD\n- Updated search\n=======\n- Added independent reports\n>>>>>>> patch\n')
    for model in MODELS:
        resolve_hunk('CHANGELOG.md', registry()[0]['intent'], example, (model,))
    patch = next(p for p in registry() if p['id'] == 'distribution')
    sample = ('<<<<<<< ours\nexport const APP_NAME: string = "omp"; // CLI name\n'
              '||||||| base\nexport const APP_NAME: string = "omp";\n=======\n'
              'export const APP_NAME: string = "ompx";\n>>>>>>> theirs\n')
    result, safe = resolve_source('packages/utils/src/dirs.ts', patch, sample, THREE_WAY.fullmatch(sample))
    require(safe and result == 'export const APP_NAME: string = "ompx"; // CLI name\n', 'Source probe failed')


def repair(patch, out):
    paths = git('diff', '--name-only', '--diff-filter=U', '-z').rstrip('\0').split('\0')
    allowed = set(patch['auto_paths']) | set(patch.get('source_paths', {})) | set(patch.get('repair_paths', []))
    if patch['id'] == 'distribution':
        allowed.add(MANIFEST)
    if patch['id'] == 'proxy-models':
        allowed.add(CATALOG)
    require(all(p and p in allowed for p in paths), f'Manual review required: {paths}')
    for name in paths:
        path = Path(name)
        require(path.is_file() and path.resolve() == Path.cwd() / name and '..' not in path.parts, 'Unsafe conflict')
        if name in (MANIFEST, CATALOG):
            stages = git('ls-files', '-u', '--', name).splitlines()
            require(len(stages) == 3 and all(row.startswith('100644 ') for row in stages), 'Unsafe metadata conflict')
            if name == MANIFEST:
                resolve_manifest(patch)
            else:
                resolve_catalog(patch)
            git('add', '--', name)
            review = out / 'repairs'
            review.mkdir(parents=True, exist_ok=True)
            (review / f'verified-{rev("REBASE_HEAD")}-{path.name}.diff').write_text(
                git('diff', '--cached', '--no-ext-diff', 'HEAD', '--', name) + '\n')
            print(f'Validated OMP resolution: {name}', flush=True)
            continue
        require(not any(fnmatch.fnmatch(name.lower(), pattern) for pattern in (
            '.*', 'ops/*', 'scripts/*', '*auth*', '*update*', '*secret*', '*test.*', '*release*', '*manifest*')),
            'Protected conflict')
        if name in patch.get('source_paths', {}) or name in patch.get('repair_paths', []):
            require(name.endswith('.ts') and '/src/' in name and patch['tests'], 'Missing source test policy')
            repair_source(name, patch, out)
            git('add', '--', name)
            continue
        require(name.endswith('/CHANGELOG.md'), 'Unsupported automatic repair')
        source = path.read_text()
        matches = list(CONFLICT.finditer(source))
        require(0 < len(matches) <= 8 and all(len(m[0]) < 24000 for m in matches), 'Unsupported conflict size')
        for m in reversed(matches):
            answer = resolve_hunk(name, patch['intent'], m)
            source = source[:m.start()] + answer + '\n' + source[m.end():]
        require(not re.search(r'^(<<<<<<<|=======|>>>>>>>)', source, re.M), 'Unresolved markers')
        path.write_text(source)
        git('add', '--', name)
    git('diff', '--cached', '--check')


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
        fork = git('merge-base', head, old['main'])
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
    refs = []
    for branch, sha in new.items():
        if sha != old[branch]:
            refs.append('refs/ompx/' + branch)
            git('update-ref', refs[-1], sha)
    out.mkdir(exist_ok=True, parents=True)
    git('bundle', 'create', str(out / 'candidate.bundle'), *refs, '--not', *old.values())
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


def publish(out):
    require(not json.loads((out / 'plan.json').read_text()).get('trial'), 'Trial candidates cannot be published')
    old, new = load(out)
    require(rev('HEAD') == old['maintenance'], 'Maintenance changed')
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
    parser.add_argument('action', choices=['plan', 'checkout', 'publish', 'probe'])
    parser.add_argument('output', type=Path, nargs='?')
    parser.add_argument('--prefix', default='refs/remotes/origin/')
    parser.add_argument('--trial', action='store_true')
    parser.add_argument('--upstream', default='refs/remotes/upstream/main')
    opts = parser.parse_args()
    if opts.action == 'probe':
        probe()
        raise SystemExit(0)
    require(opts.output, 'Specify the candidate directory')
    output = opts.output.resolve()
    if opts.action == 'plan':
        plan(opts.prefix, opts.upstream, output, opts.trial)
    elif opts.action == 'checkout':
        git('switch', '--detach', load(output)[1]['dist'])
    else:
        publish(output)
