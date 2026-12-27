"""Render the OMP-X maintenance dashboard from fetched refs and read-only GitHub data."""
import argparse
import html
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys


ops = runpy.run_path(str(Path(__file__).with_name('integrate.py')))
git, registry, require = ops['git'], ops['registry'], ops['require']
REPO = 'KamijoToma/ompx'
UPSTREAM = 'can1357/oh-my-pi'
HOME = f'https://github.com/{REPO}'
SOURCE = f'https://github.com/{UPSTREAM}'
SYNC = f'{HOME}/actions/workflows/ompx-sync.yml'


def api(path, *, pages=False):
    args = ['gh', 'api', 'repos/' + path]
    if pages:
        args.extend(['--paginate', '--slurp'])
    try:
        return json.loads(subprocess.check_output(args, text=True, timeout=45))
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        print(f'GitHub 查询失败 {path} ({type(exc).__name__})', file=sys.stderr)
        return None


def cell(value):
    if isinstance(value, list):
        return '、'.join(map(cell, value)) or '—'
    if isinstance(value, dict):
        return '，'.join(f'{cell(k)} = {cell(v)}' for k, v in value.items()) or '—'
    text = html.escape(' '.join(str(value).split()), quote=False)
    return re.sub(r'([\\|`*_\[\]~])', r'\\\1', text) or '—'


def commit(sha, repo=HOME):
    if not sha:
        return '—'
    require(re.fullmatch('[0-9a-f]{40}', sha), 'Invalid commit SHA')
    return f'[{sha[:10]}]({repo}/commit/{sha})'


def upstream_pr(patch):
    number = patch.get('upstream_pr')
    if not number:
        return '未登记'
    require(type(number) is int and number > 0, 'Invalid upstream PR number')
    pr = api(f'{UPSTREAM}/pulls/{number}')
    state = '状态未知'
    if pr:
        if pr['merged_at']:
            state = '已合并'
        elif pr['state'] == 'closed':
            state = '已关闭'
        else:
            state = '草稿' if pr['draft'] else '开放'
    return f'[#{number}]({SOURCE}/pull/{number}) {state}'


def pending():
    pages = api(f'{REPO}/pulls?state=open&per_page=100', pages=True)
    if pages is None:
        return ['查询失败，请查看[开放的 PR](' + HOME + '/pulls)。']
    lines = []
    for page in pages:
        for pr in page:
            number = int(pr['number'])
            draft = '（草稿）' if pr['draft'] else ''
            lines.append(f"- [#{number}]({HOME}/pull/{number}){draft} {cell(pr['title'])} "
                         f"· {cell(pr['head']['label'])} → {cell(pr['base']['ref'])}")
    return lines or ['暂无开放的 PR。']


def result(item):
    state = item['conclusion'] or item['status']
    return {'success': '成功', 'failure': '失败', 'cancelled': '已取消', 'skipped': '跳过',
            'in_progress': '运行中', 'queued': '排队中', 'waiting': '等待中', 'timed_out': '超时',
            'action_required': '需人工处理'}.get(state, cell(state))


def recent_ci():
    data = api(f'{REPO}/actions/workflows/ompx-sync.yml/runs?per_page=5')
    if data is None:
        return [f'查询失败，请查看[集成记录]({SYNC})。']
    if not data['workflow_runs']:
        return ['暂无集成记录。']
    rows = ['| 启动时间（UTC） | 集成运行 | 工作流结果 | 修复尝试及后续操作 |', '|---|---|---|---|']
    for run in data['workflow_runs']:
        run_id, attempt = int(run['id']), int(run['run_attempt'])
        link = f'{HOME}/actions/runs/{run_id}'
        jobs = api(f'{REPO}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100')
        steps = []
        if jobs is None:
            steps.append('任务详情不可用')
        else:
            for job in jobs['jobs']:
                name = job['name'].split(' / ')[0]
                label = {'diagnose1': '诊断 1', 'retry1': '复测 1', 'diagnose2': '诊断 2',
                         'retry2': '复测 2', 'propose': '提单', 'publish': '发布'}.get(name)
                if label and job['conclusion'] != 'skipped':
                    steps.append(f"[{label} {result(job)}]({link}/job/{int(job['id'])})")
        started = run['created_at'][:16].replace('T', ' ')
        rows.append(f"| {started} | [#{int(run['run_number'])} · 第 {attempt} 次]({link}/attempts/{attempt}) "
                    f"| {result(run)} | {' · '.join(steps) or '暂无记录'} |")
    rows += ['', '上表列出最近五次集成运行（含演练）的最新尝试。任务成功仍可能包含允许失败的测试步骤。'
             '点击任务查看日志，在运行页面下载修复提案和失败日志。实际集成版本以 `dist` 锁文件为准。']
    return rows


def absorption(path, patches, refs):
    if not path.is_file():
        return ['本次没有吸收检测报告。']
    reports = {item['id']: item for item in json.loads(path.read_text())}
    rows = ['| 补丁 | 检测上游 | 检测补丁 | 判定 | 证据 | 登记的回归测试 |', '|---|---|---|---|---|---|']
    for patch in patches:
        name = patch['id']
        report = reports.get(name)
        if not report:
            rows.append(f'| `{name}` | — | — | 未检测 | — | — |')
            continue
        upstream, head = report['upstream'], report['patch']
        stale = upstream != refs.get('upstream/main') or head != refs.get('origin/patch/' + name)
        verdict = {'pending': '尚无吸收证据', 'candidate': '候选，需验证'}.get(report['status'], report['status'])
        if report['status'] == 'candidate' and os.getenv('GITHUB_RUN_ID'):
            verdict = {'success': '回归通过，待人工核对', 'failure': '回归验证未全部通过'}.get(os.getenv('VALIDATION'), verdict)
            if os.getenv('RETIREMENT') == 'failure':
                verdict += '，提单失败'
        status = ('版本不一致 · ' if stale else '') + cell(verdict)
        rows.append(f"| `{name}` | {commit(upstream, SOURCE)} | {commit(head)} | {status} "
                    f"| {cell(report['evidence'])} | {cell(report['tests'])} |")
    return rows


def render(out):
    patches = registry()
    refs = dict(line.split() for line in git('for-each-ref', '--format=%(refname:strip=2) %(objectname)',
                                            'refs/remotes/origin', 'refs/remotes/upstream/main').splitlines())
    dist = refs['origin/dist']
    lock = json.loads(git('show', dist + ':ops/patches.lock.json'))
    rows = ['# OMP-X 补丁看板', '',
            f"发行分支 `dist` {commit(dist)} · [锁文件]({HOME}/blob/{dist}/ops/patches.lock.json) "
            f"· 集成基线 {commit(lock['upstream'], SOURCE)} · 当前上游 {commit(refs.get('upstream/main'), SOURCE)} "
            f"· 集成时的维护版本 {commit(lock['maintenance'])}", '',
            '## 补丁集成情况', '',
            '| 补丁 | 登记意图 | 上游 PR | 分支最新提交 | dist 锁定提交 | 集成状态 |', '|---|---|---|---|---|---|']
    for patch in patches:
        name = patch['id']
        branch = 'patch/' + name
        head, locked = refs.get('origin/' + branch), lock['patches'].get(branch)
        if not head:
            state = '未找到分支'
        elif not locked:
            state = '未集成'
        else:
            state = '已集成' if locked == head else '提交不一致'
        rows.append(f"| [{name}]({HOME}/tree/{branch}) | {cell(patch['intent'])} | {upstream_pr(patch)} "
                    f"| {commit(head)} | {commit(locked)} | {state} |")
    rows += ['', '## 上游吸收证据', '', '上游 PR 合并不代表补丁行为已全部覆盖。移除补丁前请人工核对证据与回归测试。', '',
             *absorption(out / 'absorption.json', patches, refs), '',
             f'[吸收检测与验证记录]({HOME}/actions/workflows/ompx-status.yml) · [评审跟进记录]({HOME}/actions/workflows/ompx-follow.yml)', '',
             '## 最近集成与修复', '', *recent_ci(), '',
             '## 本仓库待处理 PR', '', *pending(), '', '## 人工操作', '',
             f'[维护说明]({HOME}/blob/dist/README.md#维护) · [补丁登记与测试]({HOME}/blob/maintenance/ops/patches.json) '
             f'· [手动运行集成]({SYNC}) · [审核 PR]({HOME}/pulls) · [提交问题]({HOME}/issues/new) '
             f'· [发布与回滚]({HOME}/actions/workflows/ompx-release.yml)', '']
    return '\n'.join(rows), refs.get('origin/status', '')


def publish(markdown, parent):
    # Use the fetched parent as a lease. Never rebase a stale report over a concurrent update.
    blob = git('hash-object', '-w', '--stdin', text=markdown)
    entries = []
    if parent:
        entries = [line for line in git('ls-tree', '-z', '--full-tree', parent).split('\0')
                   if line and line.partition('\t')[2] != 'PATCHES.md']
    entries.append(f'100644 blob {blob}\tPATCHES.md')
    tree = git('mktree', '-z', text='\0'.join(entries) + '\0')
    if parent and tree == git('rev-parse', parent + '^{tree}'):
        print('status/PATCHES.md 无变化')
        return
    parents = ['-p', parent] if parent else []
    sha = git('commit-tree', tree, *parents, '-m', '更新 OMP-X 补丁看板')
    git('push', '--no-follow-tags', '--force-with-lease=refs/heads/status:' + parent,
        'origin', sha + ':refs/heads/status')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    content, parent = render(args.out)
    output = args.out / 'PATCHES.md'
    output.write_text(content)
    print(output)
    if args.publish:
        publish(content, parent)
