"""make setup installs the shipped hooks and refuses to shadow any other."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import setup_hooks


class Repository(unittest.TestCase):
    """A fresh clone with the three shipped hooks in place."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        # The owner's global and system Git configuration stay unread, so the
        # tests judge only the clone under test.
        patcher = mock.patch.dict(os.environ,
                                  {'GIT_CONFIG_GLOBAL': os.devnull,
                                   'GIT_CONFIG_NOSYSTEM': '1'})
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
            ['git', 'config', '--local', '--get', 'core.hooksPath'],
            cwd=self.root, capture_output=True, text=True, encoding='utf-8')
        return None if result.returncode else result.stdout.strip()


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
    """The gate hooks drop git's hook plumbing before they run the gate.

    The development gate's Git queries and test fixtures must discover the
    repository like a manual `make check`; inheriting git's hook variables
    breaks them, so a hook without the scrub cannot pass its own gate.
    """

    def test_both_gate_hooks_scrub_the_hook_environment(self):
        for name in ('pre-commit', 'pre-push'):
            with self.subTest(hook=name):
                text = (ROOT / '.githooks' / name).read_text(encoding='utf-8')
                self.assertIn('unset GIT_DIR GIT_INDEX_FILE', text)
                self.assertIn('GIT_AUTHOR_NAME', text)
                self.assertIn('GIT_COMMITTER_NAME', text)

    def test_pre_push_scans_before_it_scrubs(self):
        lines = (ROOT / '.githooks/pre-push').read_text(encoding='utf-8').splitlines()
        scan = next(i for i, line in enumerate(lines) if 'strip_metadata' in line)
        scrub = next(i for i, line in enumerate(lines) if line.startswith('unset'))
        self.assertLess(scan, scrub)


if __name__ == '__main__':
    unittest.main()
