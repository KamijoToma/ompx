"""The host trusts only the original index, never a Git command in the returned checkout."""
import contextlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import uuid

OPS = Path(__file__).resolve().parent
IMAGE = 'ompx-repair:local'
MODELS = ('kimi-code-cn/k3.2-flash', 'zcode/GLM-5.3-Flash')


class Rejected(Exception):
    pass


def check(condition, reason):
    if not condition:
        raise Rejected(reason)


def isolate(work):
    return ['docker', 'run', '--rm', '--init', '--cap-drop=ALL', '--security-opt=no-new-privileges',
            '--memory=4g', '--memory-swap=4g', '--cpus=2', '--pids-limit=512', '--user', f'{os.getuid()}:{os.getgid()}',
            '--read-only', '--tmpfs', '/tmp:rw,exec,nosuid,nodev,size=2g', '-v', f'{work}:/work']


@contextlib.contextmanager
def relay(control, model):
    config = {'api': 'openai-completions', 'baseUrl': 'http://127.0.0.1:9147/v1', 'authHeader': True,
              'apiKey': 'MAGPIE_API_KEY', 'models': [{'id': model, 'name': model}]}
    (control / 'models.yml').write_text(json.dumps({'providers': {'magpie': config}}))
    env = {k: os.environ[k] for k in ('PATH', 'OMPX_MAGPIE_URL', 'OMPX_MAGPIE_KEY')}
    with subprocess.Popen(['bun', str(OPS / 'model-relay.ts'), str(control / 'gateway.sock'), model],
                          cwd=control, env=env, stdout=subprocess.PIPE) as server:
        try:
            check(server.stdout.readline() == b'ready\n', 'Model relay did not start')
            yield
        finally:
            server.terminate()


def run_agent(work, control, model, task):
    control.mkdir()
    shutil.copyfile(OPS / 'rebase.md', control / 'task.md')
    shutil.copyfile(OPS / 'agent-entry.sh', control / 'entry.sh')
    (control / 'input.json').write_text(json.dumps(task))
    name = 'ompx-' + uuid.uuid4().hex
    cmd = isolate(work) + ['--name', name, '--network=none', '-v', f'{control}:/control:ro',
                           IMAGE, 'bash', '/control/entry.sh', model]
    # No runner variables, Docker socket, credentials or workflow command files are mounted.
    with relay(control, model), tempfile.TemporaryFile() as log:
        try:
            result = subprocess.run(cmd, stdout=log, stderr=log, timeout=360 if task['operation'] == 'manifest' else 1800)
        except subprocess.TimeoutExpired:
            subprocess.run(['docker', 'rm', '-f', name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            raise Rejected('Agent timeout') from None
        log.seek(0)
        tools = set()
        retries = 0
        stop = 'unknown'
        for line in log:
            try:
                event = json.loads(line)
            except (ValueError, UnicodeError):
                continue
            if not isinstance(event, dict):
                continue
            if event.get('type') == 'auto_retry_start':
                retries += 1
            if event.get('type') == 'message_end' and event.get('message', {}).get('role') == 'assistant':
                reason = event['message'].get('stopReason')
                if reason in ('stop', 'length', 'error', 'aborted', 'toolUse'):
                    stop = reason
            if event.get('type') == 'tool_execution_start':
                tool = str(event.get('toolName', ''))
                if re.fullmatch('[a-z_]{1,40}', tool):
                    tools.add(tool)
        print(f'OMP {model} exit={result.returncode}, stop={stop}, retries={retries}, tools={sorted(tools)}', flush=True)
        check(result.returncode == 0, f'Agent process failed ({result.returncode})')


def collect(work, required, *, metadata_only=False):
    # Git uses the trusted checkout's index/config. Never use the agent's .git directory.
    def paths(*args):
        output = subprocess.check_output(['git', '--work-tree=' + str(work), *args], stderr=subprocess.DEVNULL)
        return set(output.decode().split('\0')) - {''}
    changed = set(required)
    # Metadata has an exact field-level contract. Never promote collateral edits from that workspace.
    if not metadata_only:
        changed |= paths('diff', '--no-ext-diff', '--no-textconv', '--name-only', '-z', '--')
    check(0 < len(changed) <= 32, 'No repair or too many changed files')
    files = {}
    for name in sorted(changed):
        path = work / name
        check(re.fullmatch(r'[\w./-]+', name) and not name.startswith(('/', '-')) and
              all(not p.startswith('.') for p in Path(name).parts), 'Unsafe candidate path')
        check(path.resolve() == path and path.is_file() and path.stat().st_size <= 2_000_000,
              'Deletion, link or oversized file rejected: ' + name)
        text = path.read_text()
        check('\0' not in text and not re.search(r'^(<<<<<<<|\|{7}|=======|>>>>>>>)', text, re.M),
              'Binary or unresolved conflict: ' + name)
        files[name] = text
    return files


def attempt(task, model, validate):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        work = root / 'checkout'
        # The runner checkout has persist-credentials:false. Strip local Git config even there.
        check(Path('.git').is_dir() and not Path('.git/objects/info/alternates').exists(), 'Expected disposable clone')
        shutil.copytree('.', work, symlinks=True, ignore=shutil.ignore_patterns('node_modules'))
        (work / '.git/config').write_text('[core]\n\trepositoryformatversion = 0\n\tbare = false\n')
        # The fetcher gets only upstream manifests. Neither agent output nor secrets enter this container.
        deps = root / 'deps'
        deps.mkdir()
        for name in subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', 'HEAD', '--',
                                             'bun.lock', 'package.json', 'packages', 'crates', 'patches'], text=True).splitlines():
            if Path(name).name not in ('package.json', 'bun.lock') and not name.startswith('patches/'):
                continue
            target = deps / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(subprocess.check_output(['git', 'show', 'HEAD:' + name]))
        install = isolate(deps) + [IMAGE, 'bun', 'install', '--ignore-scripts', '--frozen-lockfile']
        result = subprocess.run(install, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=240)
        if result.returncode:
            print('Dependency preload unavailable, proceeding with built-in toolchain', flush=True)
        else:
            for folder in [deps, *(deps / 'packages').glob('*')]:
                modules = folder / 'node_modules'
                if modules.is_dir() and (work / folder.relative_to(deps)).is_dir():
                    modules.rename(work / modules.relative_to(deps))
        run_agent(work, root / 'control', model, task)
        return validate(collect(work, task.get('conflicts', []), metadata_only=task.get('operation') == 'manifest'))


def repair(task, validate, models=None):
    errors = []
    for model in models or (MODELS[0], MODELS[0], MODELS[1]):
        print(f'Starting isolated OMP {model} attempt {len(errors)+1}', flush=True)
        try:
            return attempt(dict(task, previous_failures=errors), model, validate)
        except (Rejected, subprocess.SubprocessError, OSError, ValueError, SystemExit) as error:
            reason = str(error)[:500] if isinstance(error, (Rejected, SystemExit)) else type(error).__name__
            print('Rejected attempt:', json.dumps(reason), flush=True)
            errors.append(reason)
    raise SystemExit('All isolated OMP attempts failed')
