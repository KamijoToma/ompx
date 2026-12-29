"""Policy tests run without credentials or a network connection."""
import contextlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

policy = runpy.run_path(str(Path(__file__).with_name('integrate.py')))
controller = policy['plan'].__globals__


class RepairPolicy(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(contextlib.chdir(tmp.name))
        self.out = Path(tmp.name) / 'candidate'
        self.out.mkdir()

    def test_ref_injection_and_deletion(self):
        refs = {'main', 'dist'} | {'patch/' + p['id'] for p in policy['registry']()}
        tips = dict.fromkeys(refs, 'a' * 40)
        for extra, error in [({'main': '0' * 40}, 'Invalid object'), ({'dist': ':refs/heads/main'}, 'Invalid object'),
                             ({'maintenance': 'b' * 40}, 'Unexpected refs'), ({'refs/heads/main': ''}, 'Unexpected refs')]:
            plan = {'old': dict(tips, maintenance='c' * 40), 'new': tips | extra}
            (self.out / 'plan.json').write_text(json.dumps(plan))
            with self.assertRaisesRegex(SystemExit, error):
                policy['publish'](self.out)

    def test_context_never_runs_git_commands_or_reads_runner_files(self):
        for action in [{'read': '/etc/passwd'}, {'read': 'packages/x/src/../../../secret.ts'},
                       {'read': '.git/config'}, {'search': 'x; git push --delete origin main'}]:
            with self.assertRaisesRegex(SystemExit, 'Invalid'):
                policy['observe'](action)

    def test_manifest_preserves_upstream_code_and_rejects_untrusted_edits(self):
        git = policy['git']
        git('init', '-q')
        git('config', 'user.name', 'Policy test')
        git('config', 'user.email', 'test@example.invalid')
        path = Path(policy['MANIFEST'])
        path.parent.mkdir(parents=True)
        base = dict(version='1', description='original', bin={'omp': 'src/cli.ts'}, scripts={'build': 'original'})
        def commit(data, label):
            path.write_text(json.dumps(data, indent='\t') + '\n')
            git('add', '--', str(path))
            git('commit', '-qm', label)
            return policy['rev']('HEAD')
        fork = commit(base, 'base')
        ours = dict(base, description='branded', bin={'ompx': 'src/cli.ts'})
        tip = commit(ours, 'brand')
        git('switch', '-q', '--detach', fork)
        upstream = dict(base, version='2', scripts={'build': 'new'})
        target = commit(upstream, 'upstream')
        self.assertEqual(git('rebase', '--onto', target, fork, tip, check=False), 1)
        spec = next(p for p in policy['registry']() if p['id'] == 'distribution')
        owners = dict(version='upstream', description='downstream', bin='downstream', scripts='upstream')
        before = path.read_bytes()
        for action in [{'fields': dict(owners, scripts='downstream')}, {'fields': owners, 'run': 'git push --delete'},
                       {'replacement': 'malicious'}]:
            with patch.dict(controller, ask_omp=lambda *args: json.dumps(action)):
                with self.assertRaisesRegex(SystemExit, 'ownership'):
                    policy['repair'](spec, self.out)
            self.assertEqual(path.read_bytes(), before)
        with patch.dict(controller, ask_omp=lambda *args: json.dumps({'fields': owners})):
            policy['repair'](spec, self.out)
        self.assertEqual(json.loads(path.read_text()), dict(upstream, description='branded', bin=ours['bin']))
        self.assertEqual(git('ls-files', '-u'), '')


if __name__ == '__main__':
    unittest.main()
