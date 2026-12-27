"""Respond from dist only. Never run contributor code in an authenticated job."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

OPS = Path(__file__).resolve().parent
fix = runpy.run_path(str(OPS / 'fix.py'))
policy = fix['policy']
git, rev, require = (policy[k] for k in ('git', 'rev', 'require'))
REPO = fix['REPO']
BOT = 'github-actions[bot]'


def api(path, body=None, pages=False):
    cmd = ['gh', 'api', f'repos/{REPO}/{path}']
    if pages:
        cmd.extend(['--paginate', '--slurp'])
    if body is not None:
        cmd.extend(['--method', 'POST', '--input', '-'])
    result = json.loads(subprocess.check_output(cmd, input=json.dumps(body) if body else None, text=True))
    return [item for page in result for item in page] if pages else result


def emit(key, value):
    with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
        print(key + '=' + json.dumps(value, separators=(',', ':')), file=f)


def human(event):
    return (event.get('user') or {}).get('type') == 'User'


def pending(issue, comments, reviews, inline, since):
    markers = set()
    for row in comments + inline:
        if row['user']['login'] == BOT:
            markers.update(re.findall(r'<!-- ompx:(\w+-\d+) -->', row['body'] or ''))
    items = []
    for kind, rows in [('open', [issue]), ('comment', comments), ('review', reviews), ('line', inline)]:
        for row in rows:
            when = row.get('submitted_at') or row.get('created_at')
            if not human(row) or not when or when < since or row.get('state') in ('PENDING', 'DISMISSED'):
                continue
            if kind == 'review' and not (row.get('body') or '').strip() and row.get('state') == 'COMMENTED':
                continue
            key = f'{kind}-{int(row["id"])}'
            if key not in markers:
                items.append((when, key, row))
    return sorted(items, key=lambda x: (x[0], x[1]))


def thread(number, since):
    issue = api(f'issues/{number}')
    comments = api(f'issues/{number}/comments?per_page=100', pages=True)
    pr, reviews, inline = None, [], []
    if 'pull_request' in issue:
        pr = api(f'pulls/{number}')
        reviews = api(f'pulls/{number}/reviews?per_page=100', pages=True)
        inline = api(f'pulls/{number}/comments?per_page=100', pages=True)
    return issue, pr, comments, pending(issue, comments, reviews, inline, since)


def scan():
    topic = os.getenv('TOPIC')
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=3)).strftime('%Y-%m-%dT%H:%M:%SZ')
    if topic:
        numbers = [int(topic)]
    else:
        recent = api(f'issues?state=all&since={since}&sort=updated&per_page=100', pages=True)
        numbers = [r['number'] for r in recent]
        # Inline comments and reviews need not bump the issue timestamp.
        numbers += [r['number'] for r in api('pulls?state=open&per_page=100', pages=True)]
    queue = []
    for n in dict.fromkeys(numbers):
        if thread(n, since)[3]:
            queue.append(n)
        if len(queue) == 12:
            break
    if topic and queue:
        emit('number', queue[0])
    emit('numbers', queue)
    emit('since', since)


def patch_for(pr):
    if not pr or pr['state'] != 'open' or pr['user']['login'] != BOT or not pr['head'].get('repo'):
        return None
    if pr['head']['repo']['full_name'] != REPO:
        return None
    for p in policy['registry']():
        if (pr['base']['ref'] == 'patch/' + p['id'] and
                re.fullmatch('bot/repair/' + re.escape(p['id']) + '/[0-9a-f]{12}-[0-9a-f]{12}', pr['head']['ref'])):
            return p
    return None


def authorized(row):
    login = row['user']['login']
    return bool(re.fullmatch('[a-zA-Z0-9-]+', login)) and api(f'collaborators/{login}/permission')['permission'] in ('admin', 'write', 'maintain')


def reply_text(text):
    text = re.sub(r'(?i)https?://\S+|www\.\S+', '[link removed]', text[:1200])
    text = text.replace('@', '＠').replace('<', '＜').replace('>', '＞')
    return '\n'.join('> ' + line for line in text.splitlines())


def discuss(work, n, since):
    issue, pr, comments, items = thread(n, since)
    if not items:
        return
    patch = patch_for(pr)
    files = api(f'pulls/{n}/files?per_page=30') if pr else []
    diff = [{'path': f['filename'], 'diff': f.get('patch', '')[:2200]} for f in files[:10]]
    state = {'number': n, 'since': since, 'messages': [], 'maintenance': rev('HEAD')}
    prior = [r for r in comments if human(r) or r['user']['login'] == BOT]
    guidance = (OPS / 'overview.md').read_text().split('## 维护', 1)[-1][:4000]
    for when, key, row in items[:8]:
        line = row.get('path')
        editable = bool(patch and authorized(row) and row.get('state') != 'APPROVED' and
                        (not row.get('commit_id') or row['commit_id'] == pr['head']['sha']))
        sources = {}
        if editable:
            for f in sorted(files, key=lambda x: x['filename'] != line):
                path = f['filename']
                if path not in fix['paths'](patch) or f['status'] == 'removed':
                    continue
                text = fix['source'](pr['head']['sha'], path)
                anchors = {int(x) for x in re.findall(r'^@@ .*?\+(\d+)', f.get('patch', ''), re.M)}
                if path == line and row.get('line'):
                    anchors = {row['line']}
                sources[path] = fix['excerpts'](text, anchors)
                if len(sources) == 3:
                    break
        payload = {'title': issue['title'], 'description': (issue['body'] or '')[:2400], 'diff': diff,
                   'maintenance_policy': guidance, 'inline_context': (row.get('diff_hunk') or '')[-1800:],
                   'history': [(r['body'] or '')[:600] for r in prior if r['created_at'] < when][-5:],
                   'latest': {'kind': key.split('-')[0], 'body': (row.get('body') or '')[:3600],
                              'path': line, 'line': row.get('line'), 'state': row.get('state')},
                   'editable': bool(sources), 'sources': sources, 'intent': patch['intent'] if patch else ''}
        message = {'key': key, 'root': (row.get('in_reply_to_id') or row['id']) if key.startswith('line-') else None}
        state['messages'].append(message)
        try:
            result = json.loads(policy['ask_omp']('discussion', payload, 'followup.md'))
            require(isinstance(result, dict) and isinstance(result.get('reply'), str) and result['reply'].strip(), 'Invalid reply')
            message['text'] = reply_text(result['reply'])
            if sources and result.get('edits'):
                require(all(e['path'] in sources for e in result['edits']), 'Edit outside reviewed diff')
                proposal = {'patch': patch['id'], 'edits': result['edits']}
                state.update(head=pr['head']['sha'], base=pr['base']['sha'], ref=pr['head']['ref'], proposal=proposal)
                validated(state)
                break
        except (ValueError, KeyError, TypeError, SystemExit, subprocess.SubprocessError):
            state.pop('proposal', None)
            message['text'] = '本轮未推送修改。请查看验证记录。'
    work.mkdir(parents=True, exist_ok=True)
    (work / 'response.json').write_text(json.dumps(state))
    emit('edit', 'proposal' in state)
    emit('reply', True)


def validated(state):
    proposal = state['proposal']
    branch = 'patch/' + proposal['patch']
    head = state['head']
    require(rev('origin/' + state['ref']) == head and rev('origin/' + branch) == state['base'], 'Review head or base changed')
    require(git('merge-base', '--is-ancestor', state['base'], head, check=False) == 0, 'Repair needs a fresh base')
    return fix['apply']([proposal], {branch: head}, {'dist': head})


def commit_review(state):
    branch, outputs = validated(state)
    git('switch', '--detach', state['head'])
    fix['materialize'](outputs, 0)
    return branch, git('write-tree')


def verify(state, work):
    branch, tree = commit_review(state)
    head = git('commit-tree', tree, '-p', state['head'], '-m', 'Review candidate')
    git('switch', '--discard-changes', '--detach', state['maintenance'])
    git('update-ref', 'refs/remotes/origin/' + branch, head)
    policy['plan']('refs/remotes/origin/', 'refs/remotes/upstream/main', work / 'candidate')
    require((work / 'candidate/plan.json').is_file(), 'No effective update')
    git('switch', '--discard-changes', '--detach', state['maintenance'])
    git('switch', '--detach', policy['load'](work / 'candidate')[1]['dist'])
    changed = [e['path'] for e in state['proposal']['edits']]
    require(git('diff', '--quiet', head, 'HEAD', '--', *changed, check=False) == 0, 'Reviewed files changed during integration')
    emit('tree', tree)


def finish(state, n):
    require(n == state['number'] and state['maintenance'] == rev('HEAD'), 'Stale policy or thread')
    _, pr, _, pending_items = thread(n, state['since'])
    remaining = {key: row for _, key, row in pending_items}
    run = f'https://github.com/{REPO}/actions/runs/{int(os.environ["GITHUB_RUN_ID"])}'
    for message in state['messages']:
        key = message['key']
        if key not in remaining:
            continue
        text = message['text']
        label = None
        if 'proposal' in state and message == state['messages'][-1]:
            patch = patch_for(pr)
            text = '本轮未推送修改。请查看验证记录。'
            label = 'ompx: needs attention'
            if (os.getenv('VERIFIED') == 'success' and patch and patch['id'] == state['proposal']['patch'] and
                    pr['head']['ref'] == state['ref'] and pr['head']['sha'] == state['head'] and
                    pr['base']['sha'] == state['base'] and authorized(remaining[key])):
                _, tree = commit_review(state)
                require(tree == os.environ['TESTED_TREE'], 'Tested tree differs')
                sha = git('commit-tree', tree, '-p', state['head'], '-m', f'fix: address review on OMP-X PR #{n}')
                git('push', 'origin', sha + ':refs/heads/' + state['ref'])
                text = f'已按评审意见更新此 PR，验证通过。请复核提交 {sha}。\n\n' + text
                label = 'ompx: ready for review'
        body = f'**OMP-X Bot · 自动跟进**\n\n{text}\n\n[验证记录]({run})\n<!-- ompx:{key} -->'
        endpoint = f'pulls/{n}/comments/{message["root"]}/replies' if message['root'] else f'issues/{n}/comments'
        api(endpoint, {'body': body})
        if label:
            if not any(item['name'] == label for item in api('labels?per_page=100', pages=True)):
                subprocess.run(['gh', 'label', 'create', label, '--repo', REPO, '--color',
                                '0E8A16' if label.endswith('review') else 'D93F0B', '--force'], check=True)
            api(f'issues/{n}/labels', {'labels': [label]})
            opposite = 'ompx: needs attention' if label.endswith('review') else 'ompx: ready for review'
            if any(item['name'] == opposite for item in pr['labels']):
                subprocess.run(['gh', 'pr', 'edit', str(n), '--repo', REPO, '--remove-label', opposite], check=True)


if __name__ == '__main__':
    require(os.environ['GITHUB_REPOSITORY'] == REPO and os.environ['GITHUB_REF'] == 'refs/heads/dist', 'Unexpected repository or ref')
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['scan', 'discuss', 'verify', 'finish'])
    args = parser.parse_args()
    work = Path(os.environ['RUNNER_TEMP']) / 'discussion'
    if args.action == 'scan':
        scan()
    elif args.action == 'discuss':
        discuss(work, int(os.environ['NUMBER']), os.environ['SINCE'])
    else:
        state = json.loads((work / 'response.json').read_text())
        if args.action == 'verify':
            verify(state, work)
        else:
            finish(state, int(os.environ['NUMBER']))
