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
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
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
            (leaf / file).write_text(value, encoding='utf-8')
        (self.proc / '123/cgroup').write_text('0::/test\n', encoding='utf-8')
        (self.proc / '123/stat').write_text('123 (entry (waiting)) ' + ' '.join(['S'] + ['0'] * 15 + ['10']), encoding='utf-8')
        (self.proc / '123/net/dev').write_text('header\nheader\n lo: 0\n', encoding='utf-8')
        (self.proc / '123/mountinfo').write_text('1 2 0:1 / /sys/fs/cgroup ro,nosuid - cgroup2 cgroup rw\n', encoding='utf-8')

    def test_CONT001_arguments_and_environment_are_fixed(self):
        work = self.root / '.tmp/run-12345678'
        args = c.create_args(self.root, work, 'check', 'sha256:' + 'a' * 64, 'b' * 64)
        self.assertEqual(args, [
            'create', '--name', 'check', '--pull=never', '--network=none',
            '--memory=512m', '--memory-swap=512m', '--pids-limit=256',
            '--http-proxy=false', '--unsetenv-all', '--image-volume=ignore',
            '--systemd=false', '--cgroupns=private', '--read-only', '--cap-drop=ALL',
            '--security-opt=no-new-privileges', '--user=0:0', '--workdir=/work',
            '--env', 'PATH=/usr/bin:/bin', '--env', 'HOME=/work/home',
            '--mount', f'type=bind,src={self.root},dst=/src,ro=true',
            '--mount', f'type=bind,src={work},dst=/work,rw=true',
            '--entrypoint', '/bin/sh', 'sha256:' + 'a' * 64,
            '/src/.audit/recipes/' + 'b' * 64 + '/commands.sh'])
        with patch.dict(os.environ, {'SSH_AUTH_SOCK': '/agent', 'FLAGS': '--privileged',
                                     'CONTAINER_HOST': 'ssh://example.com', 'HTTP_PROXY': 'http://example.com'}):
            env = c.environment(self.root)
        self.assertFalse(set(env) & {'SSH_AUTH_SOCK', 'FLAGS', 'CONTAINER_HOST', 'HTTP_PROXY', 'BASH_ENV'})
        self.assertEqual(env['GIT_ALLOW_PROTOCOL'], '')

    def test_CONT001_front_door_discards_extra_arguments_and_python_environment(self):
        hook = self.root / 'tools/container_runner.py'
        hook.write_text('import json, os, sys\nprint(json.dumps([sys.argv[1:], dict(os.environ)]))\n', encoding='utf-8')
        env = dict(os.environ, AGENT='gpt-6.1-sol', FLAGS='--privileged',
                   SSH_AUTH_SOCK='/agent', PYTHONPATH='/host', BASH_ENV='/host')
        result = subprocess.run(['/bin/sh', str(self.root / 'tools/container-run'), 'self-test', '--privileged'],
                                env=env, capture_output=True, encoding='utf-8', check=True)
        argv, actual = json.loads(result.stdout)
        self.assertEqual(argv, ['self-test', 'gpt-6.1-sol'])
        self.assertFalse(set(actual) & {'FLAGS', 'SSH_AUTH_SOCK', 'PYTHONPATH', 'BASH_ENV', 'AGENT'})

    def test_CONT001_entire_image_id_is_validated(self):
        path = self.root / 'image'
        for text in ('sha256:' + 'a' * 64 + '\nmalicious\n', 'latest', '', 'sha256:' + 'a' * 63):
            path.write_text(text, encoding='utf-8')
            with self.assertRaises(ValueError):
                c.read_image(path)
        path.write_text('sha256:' + 'a' * 64 + '\n', encoding='utf-8')
        self.assertEqual(c.read_image(path), 'sha256:' + 'a' * 64)

    def test_CONT001_hooks_cannot_come_from_writable_workspace(self):
        runner = c.Runner(self.root)
        with patch.object(runner, 'call', return_value='') as call:
            runner.engine(self.root / '.tmp/run-12345678', 'info')
        args = call.call_args.args[0]
        hooks = next(arg for arg in args if str(arg).startswith('--hooks-dir='))
        self.assertEqual(hooks, f'--hooks-dir={self.root}/containers/empty-hooks')
        (self.root / 'containers/empty-hooks/host-hook.json').write_text('{}', encoding='utf-8')
        with self.assertRaises(ValueError):
            c.recipe_hash(self.root, 'self-test')

    def test_CONT001_engine_prefix_is_complete(self):
        runner = c.Runner(self.root)
        prefix = ['/usr/bin/podman', '--remote=false',
                  '--default-mounts-file=/dev/null',
                  f'--hooks-dir={self.root}/containers/empty-hooks']
        for build in (False, True):
            for nice in (False, True):
                with self.subTest(build=build, nice=nice), patch.object(runner, 'call') as call:
                    runner.engine(self.root, 'info', capture=True, build=build, nice=nice)
                    expected = prefix + (['--cgroup-manager=cgroupfs'] if build else [])
                    if nice:
                        expected = ['/usr/bin/nice', '-n', '10', *expected]
                    call.assert_called_once_with([*expected, 'info'], capture=True)

    def test_CONT001_main_and_wrong_checkout_refused_before_engine(self):
        for branch, checkout, message in (('main', str(self.root), 'task branch'),
                                           ('feat/test', '/wrong-checkout', 'another checkout')):
            with self.subTest(branch=branch, checkout=checkout):
                def git(*args):
                    return checkout if '--show-toplevel' in args else branch
                with patch.object(c, 'ROOT', self.root), patch.object(c.Runner, 'git', side_effect=git), \
                        patch.object(c, 'recipe_hash', side_effect=AssertionError('passed refusal')), \
                        patch.object(c.Runner, 'engine') as engine:
                    with self.assertRaisesRegex(ValueError, message):
                        c.main('self-test', 'test')
                    engine.assert_not_called()

    def test_CONT001_names_never_become_paths_or_flags(self):
        for name in ('../escape', '--privileged', 'a,b', 'a\nb', '$(touch x)', '@build'):
            with self.assertRaises(ValueError):
                c.main(name, 'test')
        with self.assertRaises(ValueError):
            c.main('self-test', 'bad label')

    def test_CONT002_all_from_bases_require_digest_or_earlier_stage(self):
        path = self.root / 'Containerfile'
        pin = 'example.com/base@sha256:' + 'a' * 64
        for content in (f'FROM {pin}\n', f'from {pin} as build\nFROM BUILD AS final\n',
                        f'FROM {pin} AS build\nFROM \\\n build\n'):
            path.write_text(content, encoding='utf-8')
            c.pinned_bases(path)
        for content in ('FROM debian:latest\n', 'FROM debian:stable\n', 'FROM scratch\n',
                        'FROM $BASE\n', 'ARG BASE=debian:latest\nFROM ${BASE}\n',
                        f'FROM later\nFROM {pin} AS later\n',
                        'FROM example.com/base@sha256:' + 'a' * 63 + '\n',
                        f'FROM {pin} AS build\nFROM debian:latest\n',
                        f'FROM --platform=linux/amd64 {pin}\n',
                        '# escape=`\nFROM debian:latest\n',
                        '# syntax=example.com/parser\nFROM ' + pin + '\n',
                        f'FROM {pin}\nFROM \\\n debian:latest\n',
                        f'FROM {pin}\nRUN incomplete \\\n', '', '# FROM ignored\n'):
            with self.subTest(content=content):
                path.write_text(content, encoding='utf-8')
                with self.assertRaises(ValueError):
                    c.pinned_bases(path)

    def test_CONT002_unpinned_probe_or_recipe_refused_before_engine(self):
        for name in ('containers/probe.Containerfile', 'containers/recipes/self-test/Containerfile'):
            path = self.root / name
            original = path.read_text(encoding='utf-8')
            path.write_text('FROM debian:latest\n', encoding='utf-8')
            with self.subTest(name=name), patch.object(c.Runner, 'engine') as engine:
                with self.assertRaises(ValueError):
                    c.recipe_hash(self.root, 'self-test')
                engine.assert_not_called()
            path.write_text(original, encoding='utf-8')

    def test_CONT002_build_worker_checks_archived_bases_before_engine(self):
        digest = 'b' * 64
        target = c.snapshot(self.root, 'self-test', digest)
        for path in (target / 'Containerfile', self.root / 'containers/probe.Containerfile'):
            original = path.read_text(encoding='utf-8')
            path.write_text('FROM debian:latest\n', encoding='utf-8')
            with self.subTest(path=path.name), patch.object(c, 'ROOT', self.root), \
                    patch.object(c.Runner, 'engine') as engine:
                with self.assertRaisesRegex(ValueError, 'FROM must use'):
                    c.build_worker(self.root / '.tmp/run-12345678', digest)
                engine.assert_not_called()
            path.write_text(original, encoding='utf-8')

    def test_CONT002_each_kernel_limit_is_required(self):
        for file, value in c.LIMITS.items():
            path = self.groups / 'test' / file
            path.write_text('max', encoding='utf-8')
            with self.assertRaises(ValueError):
                c.prove_limits('/test', self.groups)
            path.write_text(value, encoding='utf-8')
        c.prove_limits('/test', self.groups)

    def test_CONT002_build_worker_requires_scope_before_engine(self):
        c.snapshot(self.root, 'self-test', 'a' * 64)
        with patch.object(c, 'ROOT', self.root), patch.object(c, 'PROC', self.proc):
            (self.proc / 'self').mkdir()
            (self.proc / 'self/cgroup').write_text('0::/unlimited\n', encoding='utf-8')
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
            (scope / file).write_text(value, encoding='utf-8')
        (self.proc / 'self').mkdir()
        (self.proc / 'self/cgroup').write_text('0::' + group + '\n', encoding='utf-8')
        c.snapshot(self.root, 'self-test', 'b' * 64)
        calls = []

        def engine(_runner, _work, *args, **kwargs):
            calls.append((args, kwargs))
            self.assertEqual(json.loads((work / 'registry-auth.json').read_text(encoding='utf-8')), {'auths': {}})
            self.assertEqual(list((work / 'registry-certs').iterdir()), [])
            if args[0] == 'build':
                Path(args[args.index('--iidfile') + 1]).write_text('sha256:' + 'a' * 64, encoding='utf-8')

        with patch.object(c, 'ROOT', self.root), patch.object(c, 'PROC', self.proc), \
                patch.object(c, 'prove_limits', return_value=scope), patch.object(c.Runner, 'engine', engine):
            c.build_worker(work, 'b' * 64)
        args = [f'--cgroup-parent={group}/build', '--memory=512m', '--memory-swap=512m',
                '--http-proxy=false', '--jobs=1', f'--authfile={work}/registry-auth.json',
                f'--cert-dir={work}/registry-certs', '--pull=missing', '--no-cache', '--layers=false']
        self.assertEqual(calls, [
            (('build', *args, '--cgroupns=host', '--build-arg', f'EXPECTED_SCOPE={group}',
              '--iidfile', work / 'probe.image', '--file', self.root / 'containers/probe.Containerfile',
              self.root / 'containers'), {'build': True, 'nice': True}),
            (('image', 'rm', 'sha256:' + 'a' * 64), {'build': True}),
            (('build', *args, '--cgroupns=private', '--iidfile', work / 'recipe.image',
              '--tag', 'localhost/mustertrol:' + 'b' * 64, '--file',
              self.root / '.audit/recipes' / ('b' * 64) / 'Containerfile',
              self.root / '.audit/recipes' / ('b' * 64)), {'build': True, 'nice': True})])
        self.assertFalse((work / 'registry-auth.json').exists())
        probe = (ROOT / 'containers/probe.Containerfile').read_text(encoding='utf-8')
        self.assertEqual(probe.count('RUN /bin/sh /probe.sh'), 2)

    def test_CONT003_runtime_proof_rejects_each_mismatch(self):
        c.prove_runtime('123', self.proc, self.groups)
        mutations = [('cgroup', '0::/\n'), ('stat', '123 (entry) S 0'),
                     ('net/dev', 'header\nheader\nlo: 0\neth0: 0\n'),
                     ('mountinfo', '1 2 0:1 / /sys/fs/cgroup rw - cgroup2 cgroup rw\n')]
        for name, content in mutations:
            path = self.proc / '123' / name
            old = path.read_text(encoding='utf-8')
            path.write_text(content, encoding='utf-8')
            with self.assertRaises(ValueError, msg=name):
                c.prove_runtime('123', self.proc, self.groups)
            path.write_text(old, encoding='utf-8')

    def test_CONT003_mount_inventory_refuses_extra_mount(self):
        work = self.root / '.tmp/run-12345678'
        mounts = [{'Source': str(self.root), 'Destination': '/src', 'RW': False, 'Type': 'bind'},
                  {'Source': str(work), 'Destination': '/work', 'RW': True, 'Type': 'bind'}]
        c.prove_mounts(json.dumps([{'Mounts': mounts}]), self.root, work)
        for extra in ({'Source': '/host', 'Destination': '/host', 'RW': False, 'Type': 'bind'}, mounts[0]):
            with self.assertRaises(ValueError):
                c.prove_mounts(json.dumps([{'Mounts': mounts + [extra]}]), self.root, work)

    def test_CONT004_detached_checkout_records_empty_branch(self):
        common = self.root / 'common'
        common.mkdir()
        runner = c.Runner(self.root)

        def git(*args):
            if '--show-toplevel' in args:
                return str(self.root)
            if '--git-common-dir' in args:
                return str(common)
            if args[0] in ('branch', 'status'):
                return ''
            return 'a' * 40

        def transaction(_runner, _recipe, _label, _digest, _work, source):
            c.audit(self.root, source)
            return 0

        # A real fork and ledger write, but no engine/build/recipe execution.
        with patch.object(c, 'ROOT', self.root), patch.object(c, 'Runner', return_value=runner), \
                patch.object(runner, 'git', side_effect=git), patch.object(c, 'transaction', transaction):
            self.assertEqual(c.main('self-test', 'test'), 0)
        line = (self.root / '.audit/runs.log').read_text(encoding='utf-8')
        self.assertIn(' branch= commit=' + 'a' * 40 + ' dirty=no\n', line)

    def test_CONT004_recipe_runner_namespace_refused_before_hash_or_snapshot(self):
        folder = self.root / 'containers/recipes/self-test'
        digest = 'a' * 64
        for name in ('_runner/tools/container_runner.py', '_runner/other.txt', '_runner'):
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('not enforcement\n', encoding='utf-8')
            with self.subTest(name=name):
                with self.assertRaisesRegex(ValueError, 'reserved _runner'):
                    c.recipe_hash(self.root, 'self-test')
                with self.assertRaisesRegex(ValueError, 'reserved _runner'):
                    c.snapshot(self.root, 'self-test', digest)
                self.assertFalse((self.root / '.audit/recipes' / digest).exists())
            if (folder / '_runner').is_dir():
                shutil.rmtree(folder / '_runner')
            else:
                path.unlink()

    def test_CONT004_snapshot_rejects_tampering_and_hash_covers_enforcement(self):
        digest = c.recipe_hash(self.root, 'self-test')
        target = c.snapshot(self.root, 'self-test', digest)
        c.snapshot(self.root, 'self-test', digest)
        (target / 'commands.sh').write_text('changed\n', encoding='utf-8')
        with self.assertRaises(ValueError):
            c.snapshot(self.root, 'self-test', digest)
        (self.root / 'tools/container_runner.py').write_text('changed\n', encoding='utf-8')
        self.assertNotEqual(c.recipe_hash(self.root, 'self-test'), digest)

    def test_CONT005_linked_ledger_and_nested_mount_refused(self):
        outside = self.root / 'outside'
        outside.write_text('keep', encoding='utf-8')
        ledger = self.root / '.audit/runs.log'
        ledger.symlink_to(outside)
        with self.assertRaises(ValueError):
            c.audit(self.root, {'result': 'PASS'})
        self.assertEqual(outside.read_text(encoding='utf-8'), 'keep')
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
import importlib.util, json, sys, time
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
        if args[0] == 'status': return ' M tracked' if name == 'two' else ''
        return 'a' * 40
c.Runner = FakeRunner
def transaction(*args):
    (common / ('source-' + name)).write_text(json.dumps(args[-1]))
    with (common / 'events').open('a') as stream:
        stream.write('begin-' + name + '\\n')
    print('started', flush=True)
    if name == 'one':
        while not (common / 'release-one').exists():
            time.sleep(0.01)
    with (common / 'events').open('a') as stream:
        stream.write('end-' + name + '\\n')
    return 0
c.transaction = transaction
sys.exit(c.main('self-test', 'test'))
'''
        processes = []
        try:
            first = subprocess.Popen([sys.executable, '-I', '-c', program, str(self.root), str(common), 'one'],
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding='utf-8', start_new_session=True)
            processes.append(first)
            ready, _, _ = select.select([first.stdout], [], [], 5)
            self.assertTrue(ready, 'fake transaction did not start')
            self.assertEqual(first.stdout.readline(), 'started\n')
            os.killpg(first.pid, signal.SIGTERM)
            other = subprocess.Popen([sys.executable, '-I', '-c', program, str(second), str(common), 'two'],
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding='utf-8', start_new_session=True)
            processes.append(other)
            ready, _, _ = select.select([other.stdout], [], [], 5)
            self.assertTrue(ready, 'waiting runner did not report contention')
            self.assertEqual(other.stdout.readline(), 'Waiting for the shared container slot...\n')
            (common / 'release-one').touch()
            first_output, _ = first.communicate(timeout=5)
            other_output, errors = other.communicate(timeout=5)
            self.assertNotIn('Waiting for', first_output)
            self.assertNotIn('Waiting for', other_output)
            self.assertEqual(json.loads((common / 'source-one').read_text(encoding='utf-8')),
                             {'branch': 'feat/test', 'commit': 'a' * 40, 'dirty': 'no'})
            self.assertEqual(json.loads((common / 'source-two').read_text(encoding='utf-8')),
                             {'branch': 'feat/test', 'commit': 'a' * 40, 'dirty': 'yes'})
            self.assertEqual(first.returncode, 143)
            self.assertEqual(other.returncode, 0, errors)
            self.assertEqual((common / 'events').read_text(encoding='utf-8').splitlines(),
                             ['begin-one', 'end-one', 'begin-two', 'end-two'])
        finally:
            (common / 'release-one').touch()
            for process in processes:
                if process.poll() is None:
                    process.kill()
                process.communicate(timeout=5)

    def test_CONT001_make_variables_are_literal_data(self):
        (self.root / 'Makefile').write_text((ROOT / 'Makefile').read_text(encoding='utf-8'), encoding='utf-8')
        hook = self.root / 'tools/container_runner.py'
        hook.write_text('import json, sys\nprint(json.dumps(sys.argv[1:]))\n', encoding='utf-8')
        payload = '$(shell touch injected)'
        result = subprocess.run(['/usr/bin/make', '--no-print-directory', 'container-run', 'RECIPE=' + payload, 'AGENT=' + payload,
                                 'FLAGS=--privileged'], cwd=self.root, capture_output=True, encoding='utf-8', check=True)
        self.assertEqual(json.loads(result.stdout), [payload, payload])
        self.assertFalse((self.root / 'injected').exists())

    def test_CONT003_failed_host_proof_never_starts_and_audits_once(self):
        self.exercise_transaction(fail=True)

    def test_CONT004_success_and_cleanup_failure_are_distinct(self):
        self.exercise_transaction(fail=False, cleanup_fails=True)

    def test_CONT004_success_removes_workspace_and_local_log(self):
        self.exercise_transaction(fail=False)

    def test_CONT001_rootless_and_not_root_refusals(self):
        self.exercise_transaction(False, rootless='false', stopped_at='rootless')

    def test_CONT001_host_root_refused_before_engine(self):
        self.exercise_transaction(False, uid=0, stopped_at='root')

    def test_CONT006_memory_reserve_refused_before_engine(self):
        self.exercise_transaction(False, memory=4718591, stopped_at='memory')

    def test_CONT003_nonzero_exit_status_retains_failure(self):
        self.exercise_transaction(False, exit_code='7', stopped_at='exit')

    def test_CONT003_mount_refusal_precedes_init_and_proof(self):
        self.exercise_transaction(False, extra_mount=True, stopped_at='mounts')

    def test_CONT005_mounted_workspace_retained_before_cleanup(self):
        self.exercise_transaction(False, mounted=True, stopped_at='cleanup')

    def test_CONT005_recipe_image_removal_failure_changes_pass_to_fail(self):
        self.exercise_transaction(False, image_removal_fails=True, stopped_at='image')

    def test_CONT005_built_image_removed_after_scope_failure(self):
        self.exercise_transaction(False, scope_fails=True, stopped_at='scope')

    def test_CONT005_image_cleanup_uses_id_saved_before_recipe(self):
        self.exercise_transaction(False, tamper_image=True)

    def exercise_transaction(self, fail, cleanup_fails=False, *, rootless='true', uid=1000,
                             memory=8388608, exit_code='0', extra_mount=False, mounted=False,
                             stopped_at=None, image_removal_fails=False, scope_fails=False,
                             tamper_image=False):
        root = self.root
        work = root / '.tmp/run-12345678'
        work.mkdir()
        digest = c.recipe_hash(root, 'self-test')
        calls = []
        events = []
        container = 'mustertrol-run-12345678'

        def call(args, capture=False):
            calls.append([str(a) for a in args])
            # Runner.engine itself runs: the only replacement is the subprocess boundary.
            if args[0] == '/usr/bin/systemd-run':
                events.append('build')
                self.assertEqual(args, [
                    '/usr/bin/systemd-run', '--user', '--scope',
                    '--unit=mustertrol-build-run-12345678', '-p', 'Delegate=yes',
                    '-p', 'TasksMax=256', '-p', 'MemoryMax=512M', '-p', 'MemorySwapMax=0',
                    '/usr/bin/env', '-i', 'PATH=/usr/bin:/bin', '/usr/bin/python3', '-I',
                    root / 'tools/container_runner.py', '@build', work, digest])
                (work / 'recipe.image').write_text('sha256:' + 'a' * 64, encoding='utf-8')
                if scope_fails:
                    raise ValueError('fake scope failed after image build')
                return
            index = args.index('/usr/bin/podman') + 4
            command = args[index:]
            events.append(command[0])
            if command[0] in ('create', 'init', 'start'):
                self.assertEqual(args[:3], ['/usr/bin/nice', '-n', '10'])
            if command[:1] == ['info']:
                return rootless + '\n'
            if command == ['inspect', container]:
                mounts = [{'Source': str(root), 'Destination': '/src', 'RW': False, 'Type': 'bind'},
                          {'Source': str(work), 'Destination': '/work', 'RW': True, 'Type': 'bind'}]
                if extra_mount:
                    mounts.append({'Source': '/host', 'Destination': '/host', 'RW': True, 'Type': 'bind'})
                return json.dumps([{'Mounts': mounts}])
            if '{{.State.Pid}}' in command:
                return '123\n'
            if '{{.State.ExitCode}}' in command:
                return exit_code + '\n'
            if command[:1] == ['start'] and tamper_image:
                (work / 'recipe.image').write_text('sha256:' + 'c' * 64, encoding='utf-8')
            if command[:2] == ['image', 'rm']:
                self.assertEqual(command, ['image', 'rm', 'sha256:' + 'a' * 64])
                if image_removal_fails:
                    raise ValueError('fake image removal failure')
            if command[:1] == ['unshare']:
                if cleanup_fails:
                    raise ValueError('fake cleanup failure')
                shutil.rmtree(work)

        def proof(pid):
            events.append('proof')
            self.assertEqual(pid, '123')
            self.assertEqual(events, ['info', 'build', 'create', 'inspect', 'init', 'inspect', 'proof'])
            if fail:
                raise ValueError('fake host proof failure')

        (self.proc / 'meminfo').write_text(f'MemAvailable: {memory} kB\n', encoding='utf-8')
        (self.proc / 'self').mkdir()
        mountpoint = work / 'nested' if mounted else Path('/')
        (self.proc / 'self/mountinfo').write_text(f'1 2 0:1 / {mountpoint} rw - ext4 disk rw\n', encoding='utf-8')
        source = {'branch': 'feat/test', 'commit': 'a' * 40, 'dirty': 'no'}
        runner = c.Runner(root)
        with patch.object(c, 'PROC', self.proc), patch.object(c.os, 'getuid', return_value=uid), \
                patch.object(c, 'prove_runtime', side_effect=proof), patch.object(runner, 'call', side_effect=call):
            status = c.transaction(runner, 'self-test', 'test', digest, work, source)
        failed = fail or cleanup_fails or stopped_at is not None
        self.assertEqual(status, int(failed))
        expected = {
            'memory': [], 'root': [], 'rootless': ['info'],
            'mounts': ['info', 'build', 'create', 'inspect', 'rm', 'image'],
            'scope': ['info', 'build', 'image'],
        }.get(stopped_at)
        if expected is None:
            expected = ['info', 'build', 'create', 'inspect', 'init', 'inspect', 'proof']
            if not fail:
                expected += ['start', 'inspect']
            expected += ['rm', 'image']
            if not fail and stopped_at not in ('exit', 'cleanup', 'image'):
                expected += ['unshare']
        self.assertEqual(events, expected)
        lines = (root / '.audit/runs.log').read_text(encoding='utf-8').splitlines()
        self.assertEqual(len(lines), 1)
        self.assertIn('result=' + ('FAIL' if failed else 'PASS'), lines[0])
        self.assertNotIn(str(root), lines[0])
        self.assertEqual(work.exists(), bool(failed))
        log = root / '.audit/logs/run-12345678.log'
        self.assertEqual(log.exists(), bool(failed))
        if stopped_at:
            message = {'rootless': 'Podman rootless proof failed', 'root': 'rootless user required',
                       'memory': 'cannot reserve 4 GiB', 'exit': 'recipe exit status failed',
                       'mounts': 'unexpected container mounts', 'cleanup': 'workspace contains a mount',
                       'image': 'fake image removal failure', 'scope': 'fake scope failed after image build'}
            self.assertIn(message[stopped_at], log.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
