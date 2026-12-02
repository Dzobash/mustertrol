"""make setup installs the shipped hooks and refuses to shadow any other."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))
import dev_check
import setup_hooks
from test_metadata_documents import synthetic_png


def _clean_git_env(base=None):
    """Fallback isolation for tests even before dev_check.fixture_env exists."""
    if hasattr(dev_check, 'fixture_env'):
        return dev_check.fixture_env(base)
    env = dict(os.environ if base is None else base)
    env['GIT_CONFIG_GLOBAL'] = os.devnull
    env['GIT_CONFIG_NOSYSTEM'] = '1'
    return env


def _snapshot_git_state(git_dir):
    """Capture exact bytes of config, HEAD, packed-refs and all refs."""
    files = {}
    for rel in ('config', 'HEAD', 'packed-refs'):
        path = git_dir / rel
        if path.is_file():
            files[rel] = path.read_bytes()
    for folder in ('refs', 'worktrees'):
        base = git_dir / folder
        if not base.is_dir():
            continue
        for path in sorted(base.rglob('*')):
            if path.is_file() and (folder == 'refs' or path.name in ('HEAD', 'config')):
                files[path.relative_to(git_dir).as_posix()] = path.read_bytes()
    return files


class Repository(unittest.TestCase):
    """A fresh clone with the three shipped hooks in place."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        # Keep the owner's global/system Git configuration and any enclosing
        # repository-routing variables out of the clone under test.
        patcher = mock.patch.dict(os.environ, _clean_git_env(), clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.git('init', '-b', 'main', '.')
        self.write_hooks(self.root)

    def write_hooks(self, root):
        hooks = root / '.githooks'
        hooks.mkdir(exist_ok=True)
        for name in setup_hooks.SHIPPED:
            hook = hooks / name
            hook.write_text('#!/bin/sh\nexit 0\n', encoding='utf-8')
            hook.chmod(0o755)

    def git(self, *args):
        return subprocess.run(['git', *args], cwd=self.root, capture_output=True,
                              check=True, text=True, encoding='utf-8')

    def local_hooks_path(self):
        result = subprocess.run(
            ['git', 'config', '-z', '--local', '--get', 'core.hooksPath'],
            cwd=self.root, capture_output=True)
        if result.returncode:
            return None
        self.assertTrue(result.stdout.endswith(b'\0'))
        return result.stdout[:-1].decode('utf-8')


class InstallTests(Repository):
    def test_a_fresh_clone_installs_the_shipped_hooks(self):
        self.assertEqual(setup_hooks.plan(self.root), 'install')
        setup_hooks.install(self.root)
        self.assertEqual(self.local_hooks_path(), '.githooks')

    def test_a_second_run_is_idempotent(self):
        setup_hooks.install(self.root)
        self.assertEqual(setup_hooks.plan(self.root), 'installed')
        self.assertEqual(setup_hooks.main(self.root), 0)
        self.assertEqual(self.local_hooks_path(), '.githooks')

    def test_an_absolute_path_to_the_shipped_hooks_counts_as_installed(self):
        self.git('config', '--local', 'core.hooksPath', str(self.root / '.githooks'))
        self.assertEqual(setup_hooks.plan(self.root), 'installed')

    def test_the_repository_hooks_are_shipped(self):
        self.assertEqual(setup_hooks.shipped(ROOT), [])


class RefusalTests(Repository):
    def test_a_different_hooks_path_is_refused_before_replacing(self):
        self.git('config', '--local', 'core.hooksPath', '.husky')
        self.assertEqual(
            setup_hooks.plan(self.root),
            ['core.hooksPath is set to .husky; refusing to replace it'])
        self.assertEqual(setup_hooks.main(self.root), 1)
        self.assertEqual(self.local_hooks_path(), '.husky')

    def test_a_trailing_space_hooks_path_is_refused(self):
        self.git('config', '--local', 'core.hooksPath', '.githooks ')
        decision = setup_hooks.plan(self.root)
        self.assertIsInstance(decision, list)
        self.assertIn("'.githooks '", decision[0])
        self.assertEqual(setup_hooks.main(self.root), 1)
        self.assertEqual(self.local_hooks_path(), '.githooks ')

    def test_an_empty_hooks_path_is_refused_and_distinguished_from_unset(self):
        self.git('config', '--local', 'core.hooksPath', '')
        self.assertEqual(
            setup_hooks.plan(self.root),
            ['core.hooksPath is set to an empty value; refusing to replace it'])
        self.assertEqual(setup_hooks.main(self.root), 1)
        self.assertEqual(self.local_hooks_path(), '')

    def test_a_global_hooks_path_is_refused(self):
        config = self.root / 'global-config'
        config.write_text('[core]\n\thooksPath = /home/you/elsewhere\n',
                          encoding='utf-8')
        with mock.patch.dict(os.environ, {'GIT_CONFIG_GLOBAL': str(config)}):
            self.assertEqual(
                setup_hooks.plan(self.root),
                ['core.hooksPath is set to /home/you/elsewhere;'
                 ' refusing to replace it'])
        self.assertIsNone(self.local_hooks_path())

    def test_hooks_in_the_default_directory_are_refused(self):
        directory = setup_hooks.default_directory(self.root)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / 'pre-commit').write_text('#!/bin/sh\nexit 0\n',
                                              encoding='utf-8')
        self.assertIn('the default hooks directory already holds pre-commit;',
                      ' '.join(setup_hooks.plan(self.root)))
        self.assertIsNone(self.local_hooks_path())

    def test_a_missing_hook_is_refused(self):
        (self.root / '.githooks/pre-commit').unlink()
        self.assertIn('.githooks/pre-commit is missing', setup_hooks.plan(self.root))

    def test_a_non_executable_hook_is_refused(self):
        (self.root / '.githooks/pre-commit').chmod(0o644)
        self.assertIn('.githooks/pre-commit is not executable',
                      setup_hooks.plan(self.root))

    def test_a_missing_hooks_directory_is_refused(self):
        for name in setup_hooks.SHIPPED:
            (self.root / '.githooks' / name).unlink()
        (self.root / '.githooks').rmdir()
        self.assertIn('the shipped hooks directory is missing: .githooks',
                      setup_hooks.plan(self.root))

    def test_a_directory_without_a_repository_fails(self):
        with tempfile.TemporaryDirectory() as empty:
            root = Path(empty)
            self.write_hooks(root)
            self.assertEqual(setup_hooks.main(root), 1)


class HookEnvironmentTests(unittest.TestCase):
    """Gate hooks and the fixture launcher clear Git's repository-local env.

    pre-commit preserves GIT_INDEX_FILE so tools/strip_metadata.py checks the
    candidate index (for example during `git commit --only`), while fixtures
    launched through tools/dev_check.py clear every repository-routing variable
    including GIT_COMMON_DIR and GIT_INDEX_FILE.
    """

    def _run_git(self, cwd, *args, env=None):
        return subprocess.run(
            ['git', *args], cwd=cwd, env=env,
            capture_output=True, text=True, encoding='utf-8', check=True)

    def test_pre_push_scans_before_it_scrubs(self):
        lines = (ROOT / '.githooks/pre-push').read_text(encoding='utf-8').splitlines()
        scan = next(i for i, line in enumerate(lines) if 'strip_metadata' in line)
        scrub = next(i for i, line in enumerate(lines) if '--local-env-vars' in line)
        self.assertLess(scan, scrub)

    def test_linked_worktree_with_git_common_dir_leaves_enclosing_repo_byte_identical(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            enclosing = base / 'enclosing'
            enclosing.mkdir()
            clean_env = {
                'PATH': os.environ.get('PATH', ''),
                'HOME': str(base),
                'GIT_CONFIG_GLOBAL': os.devnull,
                'GIT_CONFIG_NOSYSTEM': '1',
            }
            self._run_git(enclosing, 'init', '-b', 'main', env=clean_env)
            self._run_git(enclosing, 'config', '--local', 'user.name', 'Example Agent',
                          env=clean_env)
            self._run_git(enclosing, 'config', '--local', 'user.email', 'person@example.com',
                          env=clean_env)
            (enclosing / 'README.md').write_text('# Enclosing\n', encoding='utf-8')
            self._run_git(enclosing, 'add', 'README.md', env=clean_env)
            self._run_git(enclosing, 'commit', '-m', 'feat: initial commit', env=clean_env)

            wt = base / 'worktree'
            self._run_git(enclosing, 'worktree', 'add', '-b', 'task-branch', str(wt),
                          env=clean_env)

            # Prepare throwaway hooks and Makefile in the linked worktree that
            # spawn bare and non-bare fixture repos and write local Git config.
            hooks_dir = wt / '.githooks'
            hooks_dir.mkdir()
            for name in ('pre-commit', 'pre-push'):
                dest = hooks_dir / name
                shutil.copy2(ROOT / '.githooks' / name, dest)
                dest.chmod(0o755)
            tools_dir = wt / 'tools'
            tools_dir.mkdir()
            (tools_dir / 'strip_metadata.py').write_text(
                'import sys\nsys.exit(0)\n', encoding='utf-8')
            fixture_probe = wt / 'probe_fixture.py'
            fixture_probe.write_text(
                'import os, subprocess, sys, tempfile\n'
                'from pathlib import Path\n'
                f'sys.path.insert(0, {str(ROOT / "tools")!r})\n'
                'import dev_check\n'
                'mode = sys.argv[1]\n'
                'for blocked in ("GIT_COMMON_DIR", "GIT_DIR", "GIT_WORK_TREE",\n'
                '                "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",\n'
                '                "GIT_CONFIG", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT",\n'
                '                "GIT_PREFIX", "GIT_NAMESPACE", "GIT_SHALLOW_FILE",\n'
                '                "GIT_GRAFT_FILE", "GIT_REPLACE_REF_BASE",\n'
                '                "GIT_INTERNAL_SUPER_PREFIX"):\n'
                '    assert blocked not in os.environ, blocked\n'
                'if mode == "pre-commit":\n'
                '    assert "GIT_INDEX_FILE" in os.environ\n'
                'else:\n'
                '    assert "GIT_INDEX_FILE" not in os.environ\n'
                'env = dev_check.fixture_env()\n'
                'assert "GIT_INDEX_FILE" not in env\n'
                'assert "GIT_CONFIG_KEY_0" not in env\n'
                'assert "GIT_CONFIG_VALUE_0" not in env\n'
                'with tempfile.TemporaryDirectory() as d:\n'
                '    p = Path(d)\n'
                '    bare = p / "bare"\n'
                '    bare.mkdir()\n'
                '    subprocess.run(["git", "init", "--bare", str(bare)],\n'
                '                   cwd=p, env=env, check=True, capture_output=True)\n'
                '    repo = p / "repo"\n'
                '    repo.mkdir()\n'
                '    subprocess.run(["git", "init", "-b", "main", "."],\n'
                '                   cwd=repo, env=env, check=True, capture_output=True)\n'
                '    subprocess.run(["git", "config", "--local", "user.name", "POLLUTED"],\n'
                '                   cwd=repo, env=env, check=True, capture_output=True)\n'
                '    subprocess.run(["git", "config", "--local", "user.email", "polluted@example.com"],\n'
                '                   cwd=repo, env=env, check=True, capture_output=True)\n'
                '    subprocess.run(["git", "commit", "--allow-empty", "-m", "feat: fixture"],\n'
                '                   cwd=repo, env=env, check=True, capture_output=True)\n',
                encoding='utf-8')
            (wt / 'Makefile').write_text(
                'check:\n\t' + sys.executable + ' probe_fixture.py "$$PROBE_MODE"\n',
                encoding='utf-8')

            before = _snapshot_git_state(enclosing / '.git')
            hostile = dict(
                clean_env,
                GIT_COMMON_DIR=str(enclosing / '.git'),
                GIT_DIR=str(enclosing / '.git/worktrees/worktree'),
                GIT_WORK_TREE=str(wt),
                GIT_INDEX_FILE=str(enclosing / '.git/worktrees/worktree/index'),
                GIT_OBJECT_DIRECTORY=str(enclosing / '.git/objects'),
                GIT_ALTERNATE_OBJECT_DIRECTORIES=str(enclosing / '.git/objects'),
                GIT_CONFIG_PARAMETERS="'user.name'='Leak'",
                GIT_CONFIG_COUNT='1',
                GIT_CONFIG_KEY_0='core.bare',
                GIT_CONFIG_VALUE_0='true',
                GIT_PREFIX='sub/',
                GIT_NAMESPACE='leak',
                GIT_SHALLOW_FILE=str(base / 'shallow'),
                GIT_GRAFT_FILE=str(base / 'graft'),
                GIT_REPLACE_REF_BASE='refs/leak/',
                GIT_INTERNAL_SUPER_PREFIX='leak/',
            )

            # 1. Both hooks scrub the full repository-local routing set.
            for hook in ('pre-commit', 'pre-push'):
                result = subprocess.run(
                    ['sh', str(hooks_dir / hook)],
                    cwd=wt, env=dict(hostile, PROBE_MODE=hook),
                    capture_output=True, text=True, encoding='utf-8')
                self.assertEqual(result.returncode, 0,
                                 f'{hook} failed: {result.stdout}\n{result.stderr}')

            # 2. The test fixture launcher isolates fixtures regardless of hooks,
            # including tests that invoke git directly without their own scrub.
            launcher = subprocess.run(
                [sys.executable, str(ROOT / 'tools/dev_check.py'), '--test',
                 'tests.test_setup_hooks.InstallTests.test_a_fresh_clone_installs_the_shipped_hooks',
                 'tests.test_tool_parity.ToolParityTests.test_a_tracked_file_under_pycache_fails_parity'],
                cwd=ROOT, env=hostile, capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(launcher.returncode, 0,
                             f'dev_check --test failed: {launcher.stdout}\n{launcher.stderr}')

            # Enclosing repository config and refs must stay byte-identical.
            after = _snapshot_git_state(enclosing / '.git')
            self.assertEqual(before, after)
            self.assertEqual(
                self._run_git(enclosing, 'config', '--local', '--get', 'core.bare',
                              env=clean_env).stdout.strip(),
                'false')
            self.assertEqual(
                self._run_git(enclosing, 'config', '--local', '--get', 'user.name',
                              env=clean_env).stdout.strip(),
                'Example Agent')

    def test_pre_commit_preserves_git_index_file_for_commit_only(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            repo = base / 'repo'
            repo.mkdir()
            clean_env = {
                'PATH': os.environ.get('PATH', ''),
                'HOME': str(base),
                'GIT_CONFIG_GLOBAL': os.devnull,
                'GIT_CONFIG_NOSYSTEM': '1',
            }
            self._run_git(repo, 'init', '-b', 'main', env=clean_env)
            self._run_git(repo, 'config', '--local', 'user.name', 'Example Agent',
                          env=clean_env)
            self._run_git(repo, 'config', '--local', 'user.email', 'person@example.com',
                          env=clean_env)

            # Commit clean PNG and text file as HEAD.
            (repo / 'photo.png').write_bytes(synthetic_png(False))
            (repo / 'note.txt').write_text('v1\n', encoding='utf-8')
            self._run_git(repo, 'add', 'photo.png', 'note.txt', env=clean_env)
            self._run_git(repo, 'commit', '-m', 'feat: clean base', env=clean_env)

            # Install the real .githooks/pre-commit and a Makefile gate that runs
            # tools/strip_metadata.py's candidate-index check (index=True).
            hooks_dir = repo / '.githooks'
            hooks_dir.mkdir()
            hook = hooks_dir / 'pre-commit'
            shutil.copy2(ROOT / '.githooks/pre-commit', hook)
            hook.chmod(0o755)
            self._run_git(repo, 'config', '--local', 'core.hooksPath', '.githooks',
                          env=clean_env)

            gate_script = repo / 'index_gate.py'
            gate_script.write_text(
                'import os, sys\n'
                'from pathlib import Path\n'
                f'sys.path.insert(0, {str(ROOT / "tools")!r})\n'
                'import strip_metadata\n'
                'assert "GIT_INDEX_FILE" in os.environ, "GIT_INDEX_FILE was dropped"\n'
                'root = Path.cwd()\n'
                'strip_metadata.check(root, [], {"metadata_files": [], "metadata_adr": None}, index=True)\n',
                encoding='utf-8')
            (repo / 'Makefile').write_text(
                'check:\n\t' + sys.executable + ' index_gate.py\n',
                encoding='utf-8')

            # Case 1: Real .git/index holds a dirty PNG, worktree is clean, and
            # user commits --only note.txt. Candidate index has clean photo.png,
            # so commit --only MUST pass (dropping GIT_INDEX_FILE reads dirty
            # .git/index and fails).
            (repo / 'photo.png').write_bytes(synthetic_png(True))
            self._run_git(repo, 'add', 'photo.png', env=clean_env)
            (repo / 'photo.png').write_bytes(synthetic_png(False))
            (repo / 'note.txt').write_text('v2\n', encoding='utf-8')
            only_clean = subprocess.run(
                ['git', 'commit', '--only', 'note.txt', '-m', 'feat: update note only'],
                cwd=repo, env=clean_env, capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(only_clean.returncode, 0,
                             f'commit --only note.txt failed: {only_clean.stdout}\n{only_clean.stderr}')

            # Case 2: Real .git/index holds a clean PNG, worktree has a dirty PNG,
            # and user commits --only photo.png. Candidate index holds the dirty
            # PNG, so commit --only MUST fail on metadata in [index].
            self._run_git(repo, 'add', 'photo.png', env=clean_env)
            (repo / 'photo.png').write_bytes(synthetic_png(True))
            only_dirty = subprocess.run(
                ['git', 'commit', '--only', 'photo.png', '-m', 'feat: dirty photo only'],
                cwd=repo, env=clean_env, capture_output=True, text=True, encoding='utf-8')
            self.assertNotEqual(only_dirty.returncode, 0,
                                'commit --only photo.png must fail on dirty candidate index')
            self.assertIn('FAIL metadata: photo.png:', only_dirty.stdout + only_dirty.stderr)


if __name__ == '__main__':
    unittest.main()
