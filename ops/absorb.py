"""Detect upstream adoption, isolate regression tests, and propose registry-only retirements."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

OPS = Path(__file__).resolve().parent
policy = runpy.run_path(str(OPS / 'integrate.py'))
git, require, registry, rev = (policy[k] for k in ('git', 'require', 'registry', 'rev'))
REPO = 'KamijoToma/ompx'
UPSTREAM = 'can1357/oh-my-pi'
TEST = re.compile(r'packages/[\w-]+/tests?/(?:[\w-]+/)*[\w.-]+\.(?:test|spec)\.tsx?', re.ASCII)


def reverse_applies(head, upstream):
    # Use the mirror as the fork point even if upstream has since merged this branch.
    base = git('merge-base', 'origin/main', head)
    paths = git('diff', '--no-renames', '--name-only', '-z', base, head).rstrip('\0').split('\0')
    source = [p for p in paths if '/src/' in '/' + p and not re.search(
        r'(^|/)(tests?|__tests__|fixtures|generated|__generated__)/|\.(test|spec|generated|gen)\.|'
        r'^packages/catalog/src/compat/rules\.json$|\.(md|snap|map)$', p)]
    if not source:
        return False
    delta = subprocess.check_output(['git', '--literal-pathspecs', 'diff', '--no-renames', '--binary',
                                     '--no-ext-diff', '--no-textconv', base, head, '--', *source])
    # Never check out the upstream tree in a privileged job.
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / 'index'))
        subprocess.run(['git', 'read-tree', upstream], env=env, check=True)
        check = subprocess.run(['git', 'apply', '--cached', '--reverse', '--check', '-'], input=delta,
                               env=env, stderr=subprocess.PIPE)
        return check.returncode == 0


def gh(*args):
    return subprocess.check_output(['gh', *args], text=True).strip()


def inspect(patch, upstream):
    name = patch['id']
    head = rev('origin/patch/' + name)
    evidence = []
    if reverse_applies(head, upstream):
        evidence.append('Production source delta applies in reverse to upstream')
    number = patch.get('upstream_pr')
    if number:
        pr = json.loads(gh('api', f'repos/{UPSTREAM}/pulls/{int(number)}'))
        sha = pr.get('merge_commit_sha')
        if (pr['merged'] and sha and re.fullmatch('[a-f0-9]{40}', sha)
                and git('merge-base', '--is-ancestor', sha, upstream, check=False) == 0):
            evidence.append(f'{UPSTREAM}#{number} merged at {sha} in upstream history')
    return dict(id=name, maintenance=rev('HEAD'), upstream=upstream, patch=head,
                status='candidate' if evidence else 'pending', evidence=evidence, tests=patch.get('tests', []))


def scan(out, patches, upstream):
    rows = [inspect(p, upstream) for p in patches if p['id'] != 'distribution']
    out.mkdir(parents=True, exist_ok=True)
    (out / 'absorption.json').write_text(json.dumps(rows, indent=2) + '\n')
    ids = [row['id'] for row in rows if row['status'] == 'candidate']
    outputs = f'candidates={json.dumps(ids, separators=(",", ":"))}\nupstream={upstream}\n'
    if os.getenv('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as stream:
            stream.write(outputs)
    else:
        print(outputs, end='')


def selected(out, patches, upstream, name):
    rows = json.loads((out / 'absorption.json').read_text())
    matches = [r for r in rows if r['id'] == name]
    patch = next((p for p in patches if p['id'] == name), None)
    require(patch and name != 'distribution' and len(matches) == 1, 'Unknown or protected patch')
    row = matches[0]
    require(row['status'] == 'candidate' and row['evidence'] and row['maintenance'] == rev('HEAD')
            and row['patch'] == rev('origin/patch/' + name) and row['upstream'] == upstream
            and row['tests'] == patch.get('tests'), 'Stale or ineligible candidate')
    tests = row['tests']
    require(isinstance(tests, list) and tests and all(TEST.fullmatch(t) for t in tests), 'Missing or unsafe tests')
    for path in tests:
        require(git('ls-tree', row['patch'], '--', path).startswith('100644 blob '), f'Invalid test: {path}')
    return patch, row


def prepare(out, row):
    git('switch', '--detach', row['upstream'])
    for name in row['tests']:
        path = Path(name)
        require(not path.is_symlink() and not any(p.is_symlink() for p in path.parents), f'Unsafe path: {name}')
        data = subprocess.check_output(['git', 'cat-file', 'blob', f'{row["patch"]}:{name}'])
        require(data.strip() and b'\0' not in data, f'Invalid test contents: {name}')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    (out / 'tests.txt').write_text('\n'.join(row['tests']) + '\n')


def remove_entry(name):
    # Preserve formatting and the original order of every other registry entry.
    path = OPS / 'patches.json'
    text = path.read_text()
    decoder = json.JSONDecoder()
    pos = text.index('[') + 1
    while True:
        start = pos + len(text[pos:]) - len(text[pos:].lstrip())
        item, end = decoder.raw_decode(text, start)
        following = text[end:].lstrip().startswith(',')
        if item['id'] == name:
            if following:
                text = text[:pos] + text[text.index(',', end) + 1:]
            else:
                text = text[:pos - 1] + text[end:]
            path.write_text(text)
            registry()
            return
        pos = text.index(',', end) + 1


def propose(patches, patch, row):
    require(os.environ['GITHUB_REPOSITORY'] == REPO and os.environ['GITHUB_REF'] == 'refs/heads/dist'
            and os.getenv('GH_TOKEN'), 'Wrong target or missing token')
    name = patch['id']
    if patch['depends_on'] or any(name in p['depends_on'] for p in patches):
        print('Retirement requires manual dependency review:', name)
        return
    require(inspect(patch, row['upstream']) == row, 'Adoption evidence changed')
    head = f'bot/retire/{name}/{row["patch"][:12]}-{row["upstream"][:12]}'
    existing = gh('pr', 'list', '--repo', REPO, '--state', 'all', '--base', 'maintenance', '--head', head,
                  '--json', 'url', '--jq', '.[0].url // empty')
    if not existing:
        # Daily rebases can change both SHAs while a previous proposal is under review.
        existing = gh('pr', 'list', '--repo', REPO, '--state', 'open', '--base', 'maintenance',
                      '--limit', '1000', '--json', 'url,headRefName,isCrossRepository', '--jq',
                      f'[.[] | select(.isCrossRepository == false and (.headRefName | startswith("bot/retire/{name}/")))][0].url // empty')
    if existing:
        print('Existing retirement:', existing)
        return
    run = int(os.environ['GITHUB_RUN_ID'])
    title = f'chore: retire patch/{name} after upstream regression checks'
    body = (f'Only removes `{name}` from the registry. The patch branch is retained.\n\n'
            f'Upstream `{row["upstream"]}`\n\n' + '\n'.join('- ' + e for e in row['evidence']) +
            f'\n\n[Registered regression tests](https://github.com/{REPO}/actions/runs/{run}) passed on '
            f'upstream with these test files overlaid from `{row["patch"]}`:\n\n' +
            '\n'.join(f'- `{t}`' for t in row['tests']) +
            '\n\nReview coverage and remaining downstream differences before merging. Full integration runs on the next sync.')
    remove_entry(name)
    git('add', '--', 'ops/patches.json')
    require(git('diff', '--cached', '--name-only') == 'ops/patches.json', 'Unexpected retirement diff')
    tips = git('ls-remote', 'origin', 'refs/heads/maintenance', 'refs/heads/patch/' + name).splitlines()
    require(set(tips) == {row['maintenance'] + '\trefs/heads/maintenance', row['patch'] + '\trefs/heads/patch/' + name}
            and gh('api', f'repos/{UPSTREAM}/git/ref/heads/main', '--jq', '.object.sha') == row['upstream'],
            'Branch tips moved during verification')
    if git('show-ref', '--verify', '--quiet', 'refs/remotes/origin/' + head, check=False) == 0:
        require(git('rev-parse', 'origin/' + head + '^{tree}') == git('write-tree')
                and git('show', '-s', '--format=%P', 'origin/' + head) == row['maintenance'], 'Existing proposal differs')
    else:
        git('-c', 'user.name=OMP-X Bot', '-c', 'user.email=41898282+github-actions[bot]@users.noreply.github.com',
            'commit', '-m', title)
        git('push', '--force-with-lease=refs/heads/' + head + ':', 'origin', 'HEAD:refs/heads/' + head)
    print(gh('pr', 'create', '--repo', REPO, '--base', 'maintenance', '--head', head, '--title', title, '--body', body))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['scan', 'prepare', 'propose'])
    parser.add_argument('out', type=Path)
    parser.add_argument('id', nargs='?')
    args = parser.parse_args()
    output = args.out.resolve()
    require(rev('HEAD') == rev('origin/maintenance') and not git('status', '--porcelain', '--untracked-files=no'),
            'Use a clean maintenance checkout')
    entries = registry()
    tip = rev('upstream/main')
    require(git('merge-base', '--is-ancestor', 'origin/main', tip, check=False) == 0, 'Upstream history diverged')
    if args.action == 'scan':
        scan(output, entries, tip)
    else:
        entry, candidate = selected(output, entries, tip, args.id)
        if args.action == 'prepare':
            prepare(output, candidate)
        else:
            propose(entries, entry, candidate)
