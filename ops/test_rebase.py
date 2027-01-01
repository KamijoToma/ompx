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

    def test_bundle_advances_mirror_when_patch_already_contains_new_main(self):
        git = policy['git']
        git('init', '-q')
        git('config', 'user.name', 'Policy test')
        git('config', 'user.email', 'test@example.invalid')
        tree = git('mktree', text='')
        base = git('commit-tree', tree, '-m', 'mirror')
        upstream = git('commit-tree', tree, '-p', base, '-m', 'upstream')
        tip = git('commit-tree', tree, '-p', upstream, '-m', 'refreshed patch')
        dist = git('commit-tree', tree, '-p', base, '-m', 'candidate')
        patches = {'patch/' + p['id']: tip for p in policy['registry']()}
        old = dict(patches, main=base, dist=base, maintenance=base)
        new = dict(patches, main=upstream, dist=dist)
        policy['write_candidate'](self.out, old, new, False)
        for branch in ('main', 'dist'):
            git('update-ref', '-d', 'refs/ompx/' + branch)
        self.assertEqual(policy['load'](self.out), (old, new))
        self.assertEqual(policy['rev']('refs/ompx/main'), upstream)

    def test_ref_injection_and_deletion(self):
        refs = {'main', 'dist'} | {'patch/' + p['id'] for p in policy['registry']()}
        tips = dict.fromkeys(refs, 'a' * 40)
        for extra, error in [({'main': '0' * 40}, 'Invalid object'), ({'dist': ':refs/heads/main'}, 'Invalid object'),
                             ({'maintenance': 'b' * 40}, 'Unexpected refs'), ({'refs/heads/main': ''}, 'Unexpected refs')]:
            plan = {'old': dict(tips, maintenance='c' * 40), 'new': tips | extra}
            (self.out / 'plan.json').write_text(json.dumps(plan))
            with self.assertRaisesRegex(SystemExit, error):
                policy['publish'](self.out)

    def test_refuses_untrusted_workflow_test_and_script_changes(self):
        for name in ['.github/workflows/publish.yml', 'ops/publish.py', 'packages/app/test/a.ts',
                     'packages/app/src/auth.ts', 'packages/app/src/a.test.ts', 'scripts/build.sh']:
            path = Path(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('original')
            with self.assertRaisesRegex(SystemExit, 'Protected change'):
                policy['verify_changes']({name: 'untrusted'}, [], {})

    def test_registered_table_conflicts_preserve_both_branches(self):
        git = policy['git']
        git('init', '-q')
        git('config', 'user.name', 'Policy test')
        git('config', 'user.email', 'test@example.invalid')
        name = 'packages/app/test/retry.test.ts'
        path = Path(name)
        path.parent.mkdir(parents=True)
        def commit(rows, expected='true'):
            path.write_text('it.each([\n' + rows + '])("retry", e => expect(retry(e)).toBe(' + expected + '));\n')
            git('add', '--', name)
            git('commit', '-qm', 'fixture')
            return policy['rev']('HEAD')
        original = '  "reset",\n'
        base = commit(original)
        tip = commit(original + '  gatewayDrop,\n  "EOF",\n')
        git('switch', '-q', '--detach', base)
        upstream = commit(original + '  "websocket closed (1006)",\n')
        self.assertEqual(git('rebase', '--onto', upstream, base, tip, check=False), 1)
        with self.assertRaisesRegex(SystemExit, 'Unregistered test'):
            policy['repair']({'tests': []}, self.out)
        policy['repair']({'tests': [name]}, self.out)
        self.assertEqual(git('ls-files', '-u'), '')
        self.assertEqual(git('show', ':' + name), 'it.each([\n  "reset",\n  "websocket closed (1006)",\n'
                         '  gatewayDrop,\n  "EOF",\n])("retry", e => expect(retry(e)).toBe(true));')
        git('rebase', '--abort')
        git('switch', '-q', '--detach', base)
        tip = commit('  "removed original",\n', 'false')
        git('switch', '-q', '--detach', base)
        upstream = commit('  "replacement",\n', 'undefined')
        self.assertEqual(git('rebase', '--onto', upstream, base, tip, check=False), 1)
        with self.assertRaisesRegex(SystemExit, 'Manual test conflict'):
            policy['repair']({'tests': [name]}, self.out)
        self.assertIn(name, git('diff', '--name-only', '--diff-filter=U'))

    def test_failed_agent_and_rejected_output_reach_fresh_glm_checkout(self):
        agent = policy['sandbox']
        attempts = []
        def step(task, model, validate):
            attempts.append((model, len(task['previous_failures'])))
            if len(attempts) == 1:
                raise agent['Rejected']('Timeout')
            if len(attempts) == 2:
                raise SystemExit('Protected change')
            return validate({'a.kdl': 'resolved'})
        with patch.dict(agent['repair'].__globals__, attempt=step):
            result = agent['repair']({}, lambda files: files['a.kdl'])
        self.assertEqual(result, 'resolved')
        kimi, glm = policy['MODELS']
        self.assertEqual(attempts, [(kimi, 0), (kimi, 1), (glm, 2)])

    def test_untrusted_git_config_is_ignored_and_links_rejected(self):
        git = policy['git']
        git('init', '-q')
        Path('input.kdl').write_text('before')
        git('add', 'input.kdl')
        proposal = self.out / 'input.kdl'
        proposal.write_text('after')
        (self.out / '.git').write_text('gitdir: /nonexistent')
        collect = policy['sandbox']['collect']
        self.assertEqual(collect(self.out, []), {'input.kdl': 'after'})
        proposal.unlink()
        proposal.symlink_to(Path.cwd() / 'input.kdl')
        with self.assertRaises(policy['sandbox']['Rejected']):
            collect(self.out, [])

    def test_manifest_export_discards_collateral_edits(self):
        name = policy['MANIFEST']
        manifest = self.out / name
        manifest.parent.mkdir(parents=True)
        manifest.write_text('{"version":"19.9.0"}')
        (self.out / 'other.test.ts').write_text('throw Error()')
        files = policy['sandbox']['collect'](self.out, [name], metadata_only=True)
        self.assertEqual(files, {name: '{"version":"19.9.0"}'})
        manifest.write_text('<<<<<<< HEAD\n{}\n=======\n{}\n>>>>>>> theirs\n')
        with self.assertRaises(policy['sandbox']['Rejected']):
            policy['sandbox']['collect'](self.out, [name], metadata_only=True)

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
        with patch.dict(policy['os'].environ, GITHUB_EVENT_NAME='schedule'):
            policy['repair'](spec, self.out)
        self.assertEqual(json.loads(path.read_text()), dict(upstream, description='branded', bin=ours['bin']))
        self.assertEqual(git('ls-files', '-u'), '')


if __name__ == '__main__':
    unittest.main()
