"""CONT-001..006: offline failure-path checks; no real engine invocation."""
import importlib.util
import json
import os
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('container_runner', ROOT / 'tools/container_runner.py')
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


class ContainerTests(unittest.TestCase):
    def setUp(self):
        self.space = tempfile.TemporaryDirectory()
        self.addCleanup(self.space.cleanup)
        self.root = Path(self.space.name) / 'checkout'
        self.root.mkdir()
        for name in ('tools', 'containers'):
            shutil.copytree(ROOT / name, self.root / name,
                            ignore=shutil.ignore_patterns('__pycache__'))
        for folder in ('.tmp', '.audit', '.audit/logs'):
            (self.root / folder).mkdir()
        self.proc = self.root / 'proc'
        (self.proc / '123/net').mkdir(parents=True)
        self.groups = self.root / 'cgroups'
        leaf = self.groups / 'test'
        leaf.mkdir(parents=True)
        for file, value in c.LIMITS.items():
            (leaf / file).write_text(value)
        (self.proc / '123/cgroup').write_text('0::/test\n')
        (self.proc / '123/stat').write_text('123 (entry (waiting)) ' + ' '.join(['S'] + ['0'] * 15 + ['10']))
        (self.proc / '123/net/dev').write_text('header\nheader\n lo: 0\n')
        (self.proc / '123/mountinfo').write_text('1 2 0:1 / /sys/fs/cgroup ro,nosuid - cgroup2 cgroup rw\n')

    def test_CONT001_arguments_and_environment_are_fixed(self):
        work = self.root / '.tmp/run-12345678'
        args = c.create_args(self.root, work, 'check', 'sha256:' + 'a' * 64, 'b' * 64)
        for flag in ('--network=none', '--pull=never', '--read-only', '--cap-drop=ALL',
                     '--memory=512m', '--memory-swap=512m', '--pids-limit=256', '--unsetenv-all'):
            self.assertIn(flag, args)
        self.assertEqual(args.count('--mount'), 2)
        with patch.dict(os.environ, {'SSH_AUTH_SOCK': '/agent', 'FLAGS': '--privileged',
                                     'CONTAINER_HOST': 'ssh://example.com', 'HTTP_PROXY': 'http://example.com'}):
            env = c.environment(self.root)
        self.assertFalse(set(env) & {'SSH_AUTH_SOCK', 'FLAGS', 'CONTAINER_HOST', 'HTTP_PROXY', 'BASH_ENV'})
        self.assertEqual(env['GIT_ALLOW_PROTOCOL'], '')

    def test_CONT001_front_door_discards_extra_arguments_and_python_environment(self):
        hook = self.root / 'tools/container_runner.py'
        hook.write_text('import json, os, sys\nprint(json.dumps([sys.argv[1:], dict(os.environ)]))\n')
        env = dict(os.environ, AGENT='gpt-6.1-sol', FLAGS='--privileged',
                   SSH_AUTH_SOCK='/agent', PYTHONPATH='/host', BASH_ENV='/host')
        result = subprocess.run(['/bin/sh', str(self.root / 'tools/container-run'), 'self-test', '--privileged'],
                                env=env, capture_output=True, text=True, check=True)
        argv, actual = json.loads(result.stdout)
        self.assertEqual(argv, ['self-test', 'gpt-6.1-sol'])
        self.assertFalse(set(actual) & {'FLAGS', 'SSH_AUTH_SOCK', 'PYTHONPATH', 'BASH_ENV', 'AGENT'})

    def test_CONT001_entire_image_id_is_validated(self):
        path = self.root / 'image'
        for text in ('sha256:' + 'a' * 64 + '\nmalicious\n', 'latest', '', 'sha256:' + 'a' * 63):
            path.write_text(text)
            with self.assertRaises(ValueError):
                c.read_image(path)
        path.write_text('sha256:' + 'a' * 64 + '\n')
        self.assertEqual(c.read_image(path), 'sha256:' + 'a' * 64)

    def test_CONT001_hooks_cannot_come_from_writable_workspace(self):
        runner = c.Runner(self.root)
        with patch.object(runner, 'call', return_value='') as call:
            runner.engine(self.root / '.tmp/run-12345678', 'info')
        args = call.call_args.args[0]
        hooks = next(arg for arg in args if str(arg).startswith('--hooks-dir='))
        self.assertEqual(hooks, f'--hooks-dir={self.root}/containers/empty-hooks')
        (self.root / 'containers/empty-hooks/host-hook.json').write_text('{}')
        with self.assertRaises(ValueError):
            c.recipe_hash(self.root, 'self-test')

    def test_CONT001_names_never_become_paths_or_flags(self):
        for name in ('../escape', '--privileged', 'a,b', 'a\nb', '$(touch x)', '@build'):
            with self.assertRaises(ValueError):
                c.main(name, 'test')
        with self.assertRaises(ValueError):
            c.main('self-test', 'bad label')

    def test_CONT002_each_kernel_limit_is_required(self):
        for file, value in c.LIMITS.items():
            path = self.groups / 'test' / file
            path.write_text('max')
            with self.assertRaises(ValueError):
                c.prove_limits('/test', self.groups)
            path.write_text(value)
        c.prove_limits('/test', self.groups)

    def test_CONT002_build_worker_requires_scope_before_engine(self):
        with patch.object(c, 'ROOT', self.root), patch.object(c, 'PROC', self.proc):
            (self.proc / 'self').mkdir()
            (self.proc / 'self/cgroup').write_text('0::/unlimited\n')
            with patch.object(c.Runner, 'engine') as engine:
                with self.assertRaises(ValueError):
                    c.build_worker(self.root / '.tmp/run-12345678', 'a' * 64)
                engine.assert_not_called()

    def test_CONT002_build_flags_probe_twice_and_use_private_recipe_namespace(self):
        # The test executes the build worker with fake cgroup files and an engine
        # recorder. A green test proves argument construction, not real limits.
        work = self.root / '.tmp/run-12345678'
        work.mkdir()
        group = '/mustertrol-build-run-12345678.scope'
        scope = self.groups / group.lstrip('/')
        scope.mkdir()
        for file, value in c.LIMITS.items():
            (scope / file).write_text(value)
        (self.proc / 'self').mkdir()
        (self.proc / 'self/cgroup').write_text('0::' + group + '\n')
        calls = []

        def engine(_runner, _work, *args, **kwargs):
            calls.append((args, kwargs))
            if args[0] == 'build':
                Path(args[args.index('--iidfile') + 1]).write_text('sha256:' + 'a' * 64)

        with patch.object(c, 'ROOT', self.root), patch.object(c, 'PROC', self.proc), \
                patch.object(c, 'prove_limits', return_value=scope), patch.object(c.Runner, 'engine', engine):
            c.build_worker(work, 'b' * 64)
        builds = [args for args, _ in calls if args[0] == 'build']
        self.assertEqual(len(builds), 2)
        self.assertIn('--cgroupns=host', builds[0])
        self.assertIn('--cgroupns=private', builds[1])
        for args in builds:
            for flag in ('--no-cache', '--layers=false', '--jobs=1', '--memory=512m', '--memory-swap=512m'):
                self.assertIn(flag, args)
            self.assertIn('--cgroup-parent=' + group + '/build', args)
        self.assertFalse((work / 'registry-auth.json').exists())
        probe = (ROOT / 'containers/probe.Containerfile').read_text()
        self.assertEqual(probe.count('RUN /bin/sh /probe.sh'), 2)

    def test_CONT003_runtime_proof_rejects_each_mismatch(self):
        c.prove_runtime('123', self.proc, self.groups)
        mutations = [('cgroup', '0::/\n'), ('stat', '123 (entry) S 0'),
                     ('net/dev', 'header\nheader\nlo: 0\neth0: 0\n'),
                     ('mountinfo', '1 2 0:1 / /sys/fs/cgroup rw - cgroup2 cgroup rw\n')]
        for name, content in mutations:
            path = self.proc / '123' / name
            old = path.read_text()
            path.write_text(content)
            with self.assertRaises(ValueError, msg=name):
                c.prove_runtime('123', self.proc, self.groups)
            path.write_text(old)

    def test_CONT003_mount_inventory_refuses_extra_mount(self):
        work = self.root / '.tmp/run-12345678'
        mounts = [{'Source': str(self.root), 'Destination': '/src', 'RW': False, 'Type': 'bind'},
                  {'Source': str(work), 'Destination': '/work', 'RW': True, 'Type': 'bind'}]
        c.prove_mounts(json.dumps([{'Mounts': mounts}]), self.root, work)
        for extra in ({'Source': '/host', 'Destination': '/host', 'RW': False, 'Type': 'bind'}, mounts[0]):
            with self.assertRaises(ValueError):
                c.prove_mounts(json.dumps([{'Mounts': mounts + [extra]}]), self.root, work)

    def test_CONT004_snapshot_rejects_tampering_and_hash_covers_enforcement(self):
        digest = c.recipe_hash(self.root, 'self-test')
        target = c.snapshot(self.root, 'self-test', digest)
        c.snapshot(self.root, 'self-test', digest)
        (target / 'commands.sh').write_text('changed\n')
        with self.assertRaises(ValueError):
            c.snapshot(self.root, 'self-test', digest)
        (self.root / 'tools/container_runner.py').write_text('changed\n')
        self.assertNotEqual(c.recipe_hash(self.root, 'self-test'), digest)

    def test_CONT005_linked_ledger_and_nested_mount_refused(self):
        outside = self.root / 'outside'
        outside.write_text('keep')
        ledger = self.root / '.audit/runs.log'
        ledger.symlink_to(outside)
        with self.assertRaises(ValueError):
            c.audit(self.root, {'result': 'PASS'})
        self.assertEqual(outside.read_text(), 'keep')
        ledger.unlink()
        os.link(outside, ledger)
        with self.assertRaises(ValueError):
            c.audit(self.root, {'result': 'PASS'})
        work = self.root / '.tmp/run-12345678'
        with self.assertRaises(ValueError):
            c.no_mounts_below(work, f'1 2 0:1 / {work}/nested rw - tmpfs tmpfs rw\n')

    def test_CONT006_shared_lock_and_group_cancellation_drain_worker(self):
        # Two fake transactions use different checkouts but one common Git dir.
        # Actual process groups/signals and flock run; no containers run.
        second = self.root.parent / 'second'
        shutil.copytree(self.root, second)
        common = self.root.parent / 'common'
        common.mkdir()
        program = '''
import importlib.util, sys, time
from pathlib import Path
spec = importlib.util.spec_from_file_location('runner', sys.argv[1] + '/tools/container_runner.py')
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)
root, common, name = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
c.ROOT = root
class FakeRunner:
    def __init__(self):
        self.root = root
    def git(self, *args):
        if '--show-toplevel' in args: return str(root)
        if '--git-common-dir' in args: return str(common)
        if args[0] == 'branch': return 'feat/test'
        if args[0] == 'status': return ''
        return 'a' * 40
c.Runner = FakeRunner
def transaction(*args):
    with (common / 'events').open('a') as stream:
        stream.write('begin-' + name + '\\n')
    print('started', flush=True)
    time.sleep(0.4)
    with (common / 'events').open('a') as stream:
        stream.write('end-' + name + '\\n')
    return 0
c.transaction = transaction
sys.exit(c.main('self-test', 'test'))
'''
        processes = []
        try:
            first = subprocess.Popen([sys.executable, '-I', '-c', program, str(self.root), str(common), 'one'],
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
            processes.append(first)
            ready, _, _ = select.select([first.stdout], [], [], 5)
            self.assertTrue(ready, 'fake transaction did not start')
            self.assertEqual(first.stdout.readline(), 'started\n')
            os.killpg(first.pid, signal.SIGTERM)
            other = subprocess.Popen([sys.executable, '-I', '-c', program, str(second), str(common), 'two'],
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
            processes.append(other)
            first.communicate(timeout=5)
            _, errors = other.communicate(timeout=5)
            self.assertEqual(first.returncode, 143)
            self.assertEqual(other.returncode, 0, errors)
            self.assertEqual((common / 'events').read_text().splitlines(),
                             ['begin-one', 'end-one', 'begin-two', 'end-two'])
        finally:
            for process in processes:
                if process.poll() is None:
                    process.kill()
                process.communicate(timeout=5)

    def test_CONT001_make_variables_are_literal_data(self):
        (self.root / 'Makefile').write_text((ROOT / 'Makefile').read_text())
        hook = self.root / 'tools/container_runner.py'
        hook.write_text('import json, sys\nprint(json.dumps(sys.argv[1:]))\n')
        payload = '$(shell touch injected)'
        result = subprocess.run(['/usr/bin/make', '--no-print-directory', 'container-run', 'RECIPE=' + payload, 'AGENT=' + payload,
                                 'FLAGS=--privileged'], cwd=self.root, capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(result.stdout), [payload, payload])
        self.assertFalse((self.root / 'injected').exists())

    def test_CONT003_failed_host_proof_never_starts_and_audits_once(self):
        self.exercise_transaction(fail=True)

    def test_CONT004_success_and_cleanup_failure_are_distinct(self):
        self.exercise_transaction(fail=False, cleanup_fails=True)

    def test_CONT004_success_removes_workspace_and_local_log(self):
        self.exercise_transaction(fail=False)

    def exercise_transaction(self, fail, cleanup_fails=False):
        root = self.root
        work = root / '.tmp/run-12345678'
        work.mkdir()
        digest = c.recipe_hash(root, 'self-test')
        calls = []

        class FakeRunner:
            def __init__(self):
                self.root = root

            def call(self, args):
                calls.append([str(a) for a in args])
                (work / 'recipe.image').write_text('sha256:' + 'a' * 64)

            def engine(self, folder, *args, **kwargs):
                calls.append(list(args))
                if args[:1] == ('info',):
                    return 'true\n'
                if args == ('inspect', 'mustertrol-run-12345678'):
                    mounts = [{'Source': str(root), 'Destination': '/src', 'RW': False, 'Type': 'bind'},
                              {'Source': str(work), 'Destination': '/work', 'RW': True, 'Type': 'bind'}]
                    return json.dumps([{'Mounts': mounts}])
                if '{{.State.Pid}}' in args:
                    return '123\n'
                if '{{.State.ExitCode}}' in args:
                    return '0\n'
                if args[:1] == ('unshare',):
                    if cleanup_fails:
                        raise ValueError('fake cleanup failure')
                    shutil.rmtree(folder)

        (self.proc / 'meminfo').write_text('MemAvailable: 8388608 kB\n')
        (self.proc / 'self').mkdir()
        (self.proc / 'self/mountinfo').write_text('1 2 0:1 / / rw - ext4 disk rw\n')
        source = {'branch': 'feat/test', 'commit': 'a' * 40, 'dirty': 'no'}
        proof = ValueError('fake host proof failure') if fail else None
        with patch.object(c, 'PROC', self.proc), patch.object(c.os, 'getuid', return_value=1000), \
                patch.object(c, 'prove_runtime', side_effect=proof):
            status = c.transaction(FakeRunner(), 'self-test', 'test', digest, work, source)
        self.assertEqual(status, int(fail or cleanup_fails))
        self.assertEqual(any(args[0] == 'start' for args in calls), not fail)
        self.assertTrue(any(args[0] == 'rm' for args in calls))
        lines = (root / '.audit/runs.log').read_text().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn('result=' + ('FAIL' if fail or cleanup_fails else 'PASS'), lines[0])
        self.assertNotIn(str(root), lines[0])
        self.assertEqual(work.exists(), fail or cleanup_fails)
        self.assertEqual((root / '.audit/logs/run-12345678.log').exists(), fail or cleanup_fails)


if __name__ == '__main__':
    unittest.main()
