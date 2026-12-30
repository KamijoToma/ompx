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
    return {p for p in patch['repair_paths']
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


def apply_diff(ref, diff):
    git('switch', '--discard-changes', '--detach', ref)
    git('apply', '--index', '--whitespace=error', '-', text=diff)
    changed = git('diff', '--cached', '--name-only').splitlines()
    require(changed and all(policy['source_allowed'](p) for p in changed), 'Protected repair path')
    require(not git('diff', '--cached', '--summary'), 'Only regular file edits allowed')
    return changed


def diagnose(work, old, new, rounds):
    log = (work / 'failure.log').read_bytes()[-48000:].decode(errors='replace')
    require(log.strip(), 'Empty failure log')
    current = rounds[-1]['diff'] if rounds else None
    if current:
        apply_diff(new['dist'], current)
    else:
        git('switch', '--detach', new['dist'])
    specs = registry()
    owners = {p['id']: set(git('diff', '--name-only', new['main'], new['patch/'+p['id']]).splitlines()) for p in specs}
    task = dict(operation='build failure', failure=log, patches=[dict(id=p['id'], intent=p['intent'], tests=p['tests']) for p in specs],
                previous_diff=current, owners={k: sorted(v) for k,v in owners.items()})

    def validate(files):
        matches = [p for p in specs if set(files) <= owners[p['id']]]
        require(len(matches) == 1, 'Repair must belong to a single patch')
        patch = matches[0]
        require(not rounds or patch['id'] == rounds[0]['patch'], 'Repair changed patch owner')
        return patch, policy['verify_changes'](files, [], patch)

    patch, files = policy['sandbox']['repair'](task, validate,
        models=policy['MODELS'] if not rounds else (policy['MODELS'][1],))
    for name, text in files.items():
        Path(name).write_text(text)
    git('add', '--', *files)
    git('diff', '--cached', '--check')
    diff = subprocess.check_output(['git', 'diff', '--cached', '--no-ext-diff', 'HEAD'], text=True)
    apply_diff(old['patch/' + patch['id']], diff)
    rounds.append({'patch': patch['id'], 'diff': diff})
    result = work / 'proposal'
    result.mkdir()
    (result / 'rounds.json').write_text(json.dumps(rounds, indent=2) + '\n')
    (result / 'candidate.diff').write_text(diff)
    print(f"Prepared {patch['id']}, round {len(rounds)}")


def submit(old, new, rounds):
    require(os.environ['GITHUB_REPOSITORY'] == REPO and os.environ['GITHUB_REF'] == 'refs/heads/dist', 'Wrong target')
    branch, outputs = apply(rounds, old, new)
    for name, sha in old.items():
        require(policy['rev']('origin/' + name) == sha, f'Stale repair: {name}')
    apply_diff(old[branch], rounds[-1]['diff'])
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
        apply_diff(new['dist'], rounds[-1]['diff'])
    else:
        submit(old, new, rounds)
