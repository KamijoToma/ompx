"""Prepare, reproduce and submit one bounded downstream repair. Never run candidate code here."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

OPS = Path(__file__).resolve().parent
policy = runpy.run_path(str(OPS / 'integrate.py'))
git, require, registry = (policy[key] for key in ('git', 'require', 'registry'))
REPO = 'KamijoToma/ompx'


def source(ref, path):
    require(git('ls-tree', ref, '--', path).startswith('100644 blob '), 'Not a regular source file')
    return subprocess.check_output(['git', 'show', f'{ref}:{path}'], text=True)


def paths(patch):
    return {p for p in patch.get('repair_paths', patch.get('source_paths', {}))
            if re.fullmatch(r'packages/[\w-]+/src/[\w/-]+\.tsx?', p)
            and not re.search(r'auth|token|secret|release|update|manifest|credential|permission|\.test\.', p, re.I)}


def apply(rounds, old, new):
    require(1 <= len(rounds) <= 2, 'Invalid round count')
    patch = next((p for p in registry() if p['id'] == rounds[0]['patch']), None)
    require(patch and patch['tests'], 'Unknown patch or missing tests')
    branch = 'patch/' + patch['id']
    outputs = {}
    for proposal in rounds:
        require(proposal['patch'] == patch['id'] and 1 <= len(proposal['edits']) <= 4, 'Invalid edit scope')
        for edit in proposal['edits']:
            path, before, after = (edit[k] for k in ('path', 'old', 'new'))
            require(path in paths(patch) and all(isinstance(x, str) and 0 < len(x) <= 3000 for x in (before, after)),
                    'Unregistered path or oversized edit')
            require(before != after and '\0' not in after and not re.search(r'@ts-|eslint-disable|oxlint-disable|biome-ignore', after),
                    'Unsafe replacement')
            if path not in outputs:
                require(len(outputs) < 3, 'Too many edited files')
                outputs[path] = [source(new['dist'], path), source(old[branch], path)]
            for i, text in enumerate(outputs[path]):
                require(text.count(before) == 1, f'Edit must apply uniquely to both candidate and PR base: {path}')
                outputs[path][i] = text.replace(before, after, 1)
    return branch, outputs


def materialize(outputs, index):
    for name, contents in outputs.items():
        path = Path(name)
        require(path.resolve() == Path.cwd() / name and path.is_file(), 'Unsafe source path')
        path.write_text(contents[index])
    git('add', '--', *outputs)
    git('diff', '--cached', '--check')
    stat = git('diff', '--cached', '--numstat').splitlines()
    require(stat and sum(int(n) for row in stat for n in row.split()[:2]) <= 120, 'Empty or oversized repair')


def excerpts(text, lines):
    rows = text.splitlines(keepends=True)
    anchors = sorted(lines)[:5] or [1]
    return [dict(start=max(1, n - 24), text=''.join(rows[max(0, n - 25):n + 24])[:4500]) for n in anchors]


def diagnose(work, old, new, rounds):
    log = (work / 'failure.log').read_bytes()[-48000:].decode(errors='replace')
    log = re.sub(r'\x1b\[[0-9;]*[a-zA-Z]', '', log)
    require(log.strip(), 'Empty failure log')
    current = apply(rounds, old, new)[1] if rounds else {}
    context = []
    for patch in registry():
        if rounds and patch['id'] != rounds[0]['patch']:
            continue
        for path in sorted(paths(patch)):
            name = Path(path).name
            matches = re.findall(re.escape(name) + r'(?::|\()(\d+)', log)
            related = any(Path(test).name in log for test in patch['tests'])
            if name not in log and not related and path not in current:
                continue
            text = current[path][0] if path in current else source(new['dist'], path)
            lines = {int(n) for n in matches if n.isdecimal() and len(n) < 8}
            if not lines:
                diff = git('diff', '-U0', new['main'], new['patch/' + patch['id']], '--', path)
                lines = {int(n) for n in re.findall(r'^@@ .*?\+(\d+)', diff, re.M)}
            context.append(dict(patch=patch['id'], intent=patch['intent'], path=path, excerpts=excerpts(text, lines)))
    context.sort(key=lambda c: (c['path'] not in log, Path(c['path']).name not in log, c['path'] not in current))
    require(context, 'No matching registered source or test in the diagnostic')
    if any(c['path'] in log for c in context):
        context = [c for c in context if c['path'] in log]
    payload = {'failure': log[:6000] + log[max(6000, len(log)-12000):], 'sources': context[:6], 'previous': rounds}
    answer = policy['ask_omp']('build diagnostics', payload, 'diagnose.md')
    require(len(answer) <= 16000, 'Oversized model response')
    proposal = json.loads(answer)
    require(isinstance(proposal.get('diagnosis'), str) and 0 < len(proposal['diagnosis']) <= 600, 'Missing diagnosis')
    require(all(any(c['path'] == edit['path'] and c['patch'] == proposal['patch'] for c in context[:6])
                for edit in proposal['edits']), 'Edits outside diagnostic evidence')
    rounds.append(proposal)
    branch, outputs = apply(rounds, old, new)
    git('switch', '--detach', new['dist'])
    materialize(outputs, 0)
    result = work / 'proposal'
    result.mkdir()
    (result / 'rounds.json').write_text(json.dumps(rounds, indent=2) + '\n')
    (result / 'candidate.diff').write_bytes(subprocess.check_output(['git', 'diff', '--cached']))
    print(f'Prepared {branch}, round {len(rounds)}')


def submit(old, new, rounds):
    require(os.environ['GITHUB_REPOSITORY'] == REPO and os.environ['GITHUB_REF'] == 'refs/heads/dist', 'Wrong target')
    branch, outputs = apply(rounds, old, new)
    for name, sha in old.items():
        require(policy['rev']('origin/' + name) == sha, f'Stale repair: {name}')
    git('switch', '--detach', old[branch])
    materialize(outputs, 1)
    head = f'bot/repair/{branch[6:]}/{old[branch][:12]}-{new["main"][:12]}'
    def gh(*args):
        return subprocess.check_output(['gh', 'pr', *args, '--repo', REPO], text=True).strip()
    existing = gh('list', '--state', 'all', '--base', branch, '--head', head, '--json', 'url', '--jq', '.[0].url // empty')
    if existing:
        print('Existing repair:', existing)
        return
    git('-c', 'user.name=OMP-X Bot', '-c', 'user.email=41898282+github-actions[bot]@users.noreply.github.com',
        'commit', '-m', f'fix: restore {branch} integration on {new["main"][:12]}')
    if git('show-ref', '--verify', '--quiet', 'refs/remotes/origin/' + head, check=False) == 0:
        require(git('rev-parse', 'origin/' + head + '^{tree}') == git('write-tree'), 'Existing repair differs')
    else:
        git('push', '--force-with-lease=refs/heads/' + head + ':', 'origin', 'HEAD:refs/heads/' + head)
    run = int(os.environ['GITHUB_RUN_ID'])
    body = (f'## What\n\nAutomated repair for `{branch}` against upstream `{new["main"]}`.\n\n'
            f'## Why\n\nThe original candidate failed verification. Review the diagnosis in the proposal artifact '
            f'and the diff before merging.\n\n## Testing\n\n[Build, smoke and registered tests](https://github.com/{REPO}/actions/runs/{run}) '
            f'passed on the integrated candidate after {len(rounds)} repair round(s). The next sync will revalidate the merge.\n\n'
            'Use **Squash and merge** to keep patch history linear.\n\n---\n\n- [ ] `bun check` passes\n- [ ] Tested locally\n- [ ] CHANGELOG updated if required')
    print(gh('create', '--base', branch, '--head', head, '--title', f'fix: restore {branch} integration on {new["main"][:12]}', '--body', body))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['diagnose', 'checkout', 'submit'])
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    old, new = policy['load'](work / 'candidate')
    if json.loads((work / 'candidate/plan.json').read_text()).get('trial'):
        require(args.action != 'submit', 'Trial repairs cannot create PRs')
        old['patch/rex-fork'] = new['dist']
    history = work / 'rounds.json'
    rounds = json.loads(history.read_text()) if history.exists() else []
    if args.action == 'diagnose':
        diagnose(work, old, new, rounds)
    elif args.action == 'checkout':
        _, outputs = apply(rounds, old, new)
        git('switch', '--detach', new['dist'])
        materialize(outputs, 0)
    else:
        submit(old, new, rounds)
