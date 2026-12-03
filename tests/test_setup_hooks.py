"""make setup installs the shipped hooks and refuses to shadow any other."""
import ast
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
import git_isolation
git_isolation.isolate_process_git_env()
import dev_check
import setup_hooks
from test_metadata_documents import synthetic_png


def _clean_git_env(base=None):
    """Git-isolated fixture environment via the shared test helper."""
    return git_isolation.fixture_env(base)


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


def _snapshot_git_objects(git_dir):
    """Capture the exact set of object files and sizes under .git/objects."""
    objects_dir = git_dir / 'objects'
    if not objects_dir.is_dir():
        return {}
    return {
        path.relative_to(objects_dir).as_posix(): path.stat().st_size
        for path in sorted(objects_dir.rglob('*'))
        if path.is_file()
    }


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

    def test_git_config_env_mismatch_does_not_report_false_success(self):
        fake = self.root / 'fake-config'
        fake.write_text('[core]\n\thooksPath = .githooks\n', encoding='utf-8')
        with mock.patch.dict(os.environ, {'GIT_CONFIG': str(fake)}):
            self.assertEqual(setup_hooks.plan(self.root), 'install')
            self.assertEqual(setup_hooks.main(self.root), 0)
        self.assertEqual(self.local_hooks_path(), '.githooks')

    def test_transient_git_config_overrides_do_not_report_false_success(self):
        with tempfile.TemporaryDirectory() as other_dir:
            other = Path(other_dir)
            subprocess.run(['git', 'init', '-b', 'main', '.'], cwd=other,
                           check=True, capture_output=True)
            subprocess.run(['git', 'config', '--local', 'core.hooksPath', '.githooks'],
                           cwd=other, check=True, capture_output=True)
            overrides = [
                {'GIT_CONFIG_COUNT': '1', 'GIT_CONFIG_KEY_0': 'core.hooksPath',
                 'GIT_CONFIG_VALUE_0': '.githooks'},
                {'GIT_CONFIG_PARAMETERS': "'core.hooksPath'='.githooks'"},
                {'GIT_DIR': str(other / '.git')},
                {'GIT_COMMON_DIR': str(other / '.git')},
            ]
            for extra in overrides:
                with self.subTest(extra=extra), mock.patch.dict(os.environ, extra):
                    self.assertEqual(setup_hooks.plan(self.root), 'install')

    def test_setup_enforces_commit_msg_hook_end_to_end(self):
        shutil.copy2(ROOT / '.githooks/commit-msg', self.root / '.githooks/commit-msg')
        (self.root / '.githooks/commit-msg').chmod(0o755)
        tools_dir = self.root / 'tools'
        tools_dir.mkdir()
        shutil.copy2(ROOT / 'tools/commitlint.py', tools_dir / 'commitlint.py')
        self.git('config', '--local', 'user.name', 'Example Agent')
        self.git('config', '--local', 'user.email', 'person@example.com')

        # Even when GIT_CONFIG points to a fake file claiming .githooks is set,
        # setup must install into local config so normal git commits run hooks.
        fake = self.root / 'fake-config'
        fake.write_text('[core]\n\thooksPath = .githooks\n', encoding='utf-8')
        with mock.patch.dict(os.environ, {'GIT_CONFIG': str(fake)}):
            self.assertEqual(setup_hooks.main(self.root), 0)

        rejected = subprocess.run(
            ['git', 'commit', '--allow-empty', '-m', 'not a conventional commit'],
            cwd=self.root, capture_output=True, text=True, encoding='utf-8')
        self.assertNotEqual(rejected.returncode, 0,
                            'non-Conventional commit must be rejected after setup')
        accepted = subprocess.run(
            ['git', 'commit', '--allow-empty', '-m', 'feat: valid subject'],
            cwd=self.root, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(accepted.returncode, 0, accepted.stdout + accepted.stderr)


class RefusalTests(Repository):
    def test_a_different_hooks_path_is_refused_before_replacing(self):
        self.git('config', '--local', 'core.hooksPath', '.husky')
        self.assertEqual(
            setup_hooks.plan(self.root),
            ['core.hooksPath is set to .husky; refusing to replace it'])
        self.assertEqual(setup_hooks.main(self.root), 1)
        self.assertEqual(self.local_hooks_path(), '.husky')

    def test_missing_parent_component_hooks_path_is_refused(self):
        self.git('config', '--local', 'core.hooksPath', 'missing/../.githooks')
        self.assertEqual(
            setup_hooks.plan(self.root),
            ['core.hooksPath is set to missing/../.githooks; refusing to replace it'])
        self.assertEqual(setup_hooks.main(self.root), 1)
        self.assertEqual(self.local_hooks_path(), 'missing/../.githooks')

    def test_git_config_env_does_not_mask_existing_different_hooks_path(self):
        self.git('config', '--local', 'core.hooksPath', '.husky')
        fake = self.root / 'fake-config'
        fake.write_text('[core]\n\thooksPath = .githooks\n', encoding='utf-8')
        with mock.patch.dict(os.environ, {'GIT_CONFIG': str(fake)}):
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

    def test_a_hook_not_executable_by_current_user_is_refused_before_writing_config(self):
        hook = self.root / '.githooks/pre-commit'
        before_config = (self.root / '.git/config').read_bytes()

        if os.geteuid() != 0:
            hook.chmod(0o655)
            self.assertTrue(hook.stat().st_mode & 0o111)
            self.assertFalse(os.access(hook, os.X_OK))
            decision = setup_hooks.plan(self.root)
            self.assertEqual(
                decision,
                ['.githooks/pre-commit is not executable by the current user'])
            self.assertEqual(setup_hooks.main(self.root), 1)
            with self.assertRaises(ValueError):
                setup_hooks.install(self.root)
            self.assertIsNone(self.local_hooks_path())
            self.assertEqual((self.root / '.git/config').read_bytes(), before_config)
            hook.chmod(0o755)

        real_access = os.access
        def deny_pre_commit(path, mode, *args, **kwargs):
            if mode == os.X_OK and Path(path) == hook:
                return False
            return real_access(path, mode, *args, **kwargs)

        with mock.patch.object(setup_hooks.os, 'access', side_effect=deny_pre_commit):
            decision = setup_hooks.plan(self.root)
            self.assertEqual(
                decision,
                ['.githooks/pre-commit is not executable by the current user'])
            self.assertEqual(setup_hooks.main(self.root), 1)
            with self.assertRaises(ValueError):
                setup_hooks.install(self.root)
        self.assertIsNone(self.local_hooks_path())
        self.assertEqual((self.root / '.git/config').read_bytes(), before_config)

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


class WorktreeAndEnclosingRepoTests(Repository):
    """make setup never mutates an enclosing repo or sibling worktree hooks."""

    def _commit_initial(self, repo):
        subprocess.run(
            ['git', '-c', 'user.name=Example Agent',
             '-c', 'user.email=person@example.com',
             'commit', '--allow-empty', '-m', 'feat: initial commit'],
            cwd=repo, check=True, capture_output=True)

    def _resolved_hook(self, repo, name):
        result = subprocess.run(
            ['git', 'rev-parse', '--git-path', 'hooks/' + name],
            cwd=repo, check=True, capture_output=True, text=True, encoding='utf-8')
        path = Path(result.stdout.removesuffix('\n'))
        return path if path.is_absolute() else repo / path

    def test_unpacked_files_inside_enclosing_repo_refuse_without_modifying_enclosing_config(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            enclosing = base / 'enclosing'
            enclosing.mkdir()
            subprocess.run(['git', 'init', '-b', 'main', '.'],
                           cwd=enclosing, check=True, capture_output=True)
            self._commit_initial(enclosing)

            unpacked = enclosing / 'unpacked'
            unpacked.mkdir()
            shutil.copy2(ROOT / 'Makefile', unpacked / 'Makefile')
            shutil.copytree(ROOT / '.githooks', unpacked / '.githooks')
            shutil.copytree(
                ROOT / 'tools', unpacked / 'tools',
                ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))

            before_config = (enclosing / '.git/config').read_bytes()
            before_state = _snapshot_git_state(enclosing / '.git')

            decision = setup_hooks.plan(unpacked)
            self.assertIsInstance(decision, list)
            self.assertIn('enclosing repository', ' '.join(decision))
            self.assertEqual(setup_hooks.main(unpacked), 1)
            with self.assertRaises(ValueError):
                setup_hooks.install(unpacked)

            # Running real `make setup` inside the unpacked subdirectory must
            # also refuse without modifying the enclosing repository config.
            proc = subprocess.run(
                ['make', 'setup'], cwd=unpacked,
                capture_output=True, text=True, encoding='utf-8')
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual((enclosing / '.git/config').read_bytes(), before_config)
            self.assertEqual(_snapshot_git_state(enclosing / '.git'), before_state)

            # Even if the enclosing repository already has core.hooksPath=.githooks,
            # the unpacked subdirectory must still refuse rather than claim installed.
            self.write_hooks(enclosing)
            subprocess.run(['git', 'config', '--local', 'core.hooksPath', '.githooks'],
                           cwd=enclosing, check=True, capture_output=True)
            before_installed_config = (enclosing / '.git/config').read_bytes()
            decision2 = setup_hooks.plan(unpacked)
            self.assertIsInstance(decision2, list)
            self.assertIn('enclosing repository', ' '.join(decision2))
            self.assertEqual((enclosing / '.git/config').read_bytes(),
                             before_installed_config)

    def test_linked_worktree_refuses_shared_write_that_would_disable_sibling_branch_hooks(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            main_repo = base / 'main'
            main_repo.mkdir()
            subprocess.run(['git', 'init', '-b', 'main', '.'],
                           cwd=main_repo, check=True, capture_output=True)
            self._commit_initial(main_repo)

            existing_hooks = main_repo / '.existing-hooks'
            existing_hooks.mkdir()
            main_hook = existing_hooks / 'commit-msg'
            main_hook.write_text('#!/bin/sh\nexit 0\n', encoding='utf-8')
            main_hook.chmod(0o755)

            branch_inc = base / 'main-branch.gitconfig'
            branch_inc.write_text('[core]\n\thooksPath = .existing-hooks\n',
                                  encoding='utf-8')
            global_cfg = base / 'global.gitconfig'
            global_cfg.write_text(
                f'[includeIf "onbranch:main"]\n\tpath = {branch_inc}\n',
                encoding='utf-8')

            wt = base / 'linked-wt'
            subprocess.run(
                ['git', 'worktree', 'add', '-b', 'feat-hooks', str(wt)],
                cwd=main_repo, check=True, capture_output=True)
            self.write_hooks(wt)

            for scope in ('global', 'local'):
                with self.subTest(include_scope=scope):
                    if scope == 'global':
                        ctx = mock.patch.dict(os.environ, {'GIT_CONFIG_GLOBAL': str(global_cfg)})
                    else:
                        cfg_path = main_repo / '.git/config'
                        orig_cfg = cfg_path.read_text(encoding='utf-8')
                        cfg_path.write_text(
                            orig_cfg + f'[includeIf "onbranch:main"]\n\tpath = {branch_inc}\n',
                            encoding='utf-8')
                        ctx = mock.patch.dict(os.environ, {})
                    try:
                        with ctx:
                            self.assertTrue(
                                os.path.samefile(self._resolved_hook(main_repo, 'commit-msg'),
                                                 main_hook))
                            before_config = (main_repo / '.git/config').read_bytes()
                            before_state = _snapshot_git_state(main_repo / '.git')

                            decision = setup_hooks.plan(wt)
                            self.assertIsInstance(decision, list)
                            self.assertIn('shared', ' '.join(decision).lower())
                            self.assertEqual(setup_hooks.main(wt), 1)
                            with self.assertRaises(ValueError):
                                setup_hooks.install(wt)

                            self.assertEqual((main_repo / '.git/config').read_bytes(),
                                             before_config)
                            self.assertEqual(_snapshot_git_state(main_repo / '.git'),
                                             before_state)
                            self.assertTrue(
                                os.path.samefile(self._resolved_hook(main_repo, 'commit-msg'),
                                                 main_hook))
                            self.assertFalse(setup_hooks.worktree_config_enabled(wt))
                    finally:
                        if scope == 'local':
                            (main_repo / '.git/config').write_text(orig_cfg, encoding='utf-8')

    def test_linked_worktree_refuses_shared_write_when_sibling_uses_default_hooks(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            main_repo = base / 'main'
            main_repo.mkdir()
            subprocess.run(['git', 'init', '-b', 'main', '.'],
                           cwd=main_repo, check=True, capture_output=True)
            self._commit_initial(main_repo)
            self.write_hooks(main_repo)

            wt = base / 'linked-wt'
            subprocess.run(
                ['git', 'worktree', 'add', '-b', 'feat-hooks', str(wt)],
                cwd=main_repo, check=True, capture_output=True)
            self.write_hooks(wt)

            before_config = (main_repo / '.git/config').read_bytes()
            for checkout in (wt, main_repo):
                with self.subTest(checkout=checkout.name):
                    decision = setup_hooks.plan(checkout)
                    self.assertIsInstance(decision, list)
                    self.assertEqual(setup_hooks.main(checkout), 1)
            self.assertEqual((main_repo / '.git/config').read_bytes(), before_config)

    def test_linked_worktree_refuses_shared_write_when_sibling_uses_different_hook_invocation_path(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            main_repo = base / 'main'
            main_repo.mkdir()
            subprocess.run(['git', 'init', '-b', 'main', '.'],
                           cwd=main_repo, check=True, capture_output=True)
            self._commit_initial(main_repo)
            self.write_hooks(main_repo)

            # Hook locates policy relative to $0 (and rejects absolute invocation
            # paths as a second distinct-path case) while sharing the exact same
            # inode as .githooks/pre-commit.
            pre_commit = main_repo / '.githooks/pre-commit'
            pre_commit.write_text(
                '#!/bin/sh\n'
                'set -eu\n'
                'hook_dir="$(dirname "$0")"\n'
                'policy_dir="$(dirname "$hook_dir")"\n'
                'if [ -f "$hook_dir/reject-commits" ] || [ -f "$policy_dir/reject-commits" ]; then\n'
                '  echo "blocked by $0" >&2\n'
                '  exit 1\n'
                'fi\n'
                'case "$0" in\n'
                '  /*) echo "blocked absolute $0" >&2; exit 1 ;;\n'
                'esac\n'
                'exit 0\n',
                encoding='utf-8')
            pre_commit.chmod(0o755)

            policy_dir = main_repo / '.policy'
            policy_dir.mkdir()
            (policy_dir / 'reject-commits').write_text('deny\n', encoding='utf-8')
            (policy_dir / 'hooks').symlink_to('../.githooks')

            file_hooks = main_repo / '.file-policy/hooks'
            file_hooks.mkdir(parents=True)
            (file_hooks / 'reject-commits').write_text('deny\n', encoding='utf-8')
            for name in setup_hooks.SHIPPED:
                (file_hooks / name).symlink_to('../../.githooks/' + name)

            self.assertTrue(os.path.samefile(policy_dir / 'hooks', main_repo / '.githooks'))
            self.assertTrue(os.path.samefile(policy_dir / 'hooks/pre-commit', pre_commit))
            self.assertTrue(os.path.samefile(file_hooks / 'pre-commit', pre_commit))

            wt = base / 'linked-wt'
            subprocess.run(
                ['git', 'worktree', 'add', '-b', 'feat-hooks', str(wt)],
                cwd=main_repo, check=True, capture_output=True)
            self.write_hooks(wt)

            cases = (
                ('symlink-hooks-dir', '.policy/hooks', '.policy/hooks/pre-commit',
                 'blocked by .policy/hooks/pre-commit'),
                ('symlink-hook-file', '.file-policy/hooks', '.file-policy/hooks/pre-commit',
                 'blocked by .file-policy/hooks/pre-commit'),
                ('absolute-hooks-path', str(main_repo / '.githooks'),
                 str(main_repo / '.githooks/pre-commit'),
                 'blocked absolute ' + str(main_repo / '.githooks/pre-commit')),
            )
            for label, cfg_value, expected_path, expected_msg in cases:
                with self.subTest(case=label):
                    branch_inc = base / f'{label}.gitconfig'
                    branch_inc.write_text(
                        f'[core]\n\thooksPath = {cfg_value}\n', encoding='utf-8')
                    global_cfg = base / f'{label}-global.gitconfig'
                    global_cfg.write_text(
                        f'[includeIf "onbranch:main"]\n\tpath = {branch_inc}\n',
                        encoding='utf-8')

                    with mock.patch.dict(os.environ, {'GIT_CONFIG_GLOBAL': str(global_cfg)}):
                        before_commit = subprocess.run(
                            ['git', '-c', 'user.name=Example Agent',
                             '-c', 'user.email=person@example.com',
                             'commit', '--allow-empty', '-m', 'feat: blocked before setup'],
                            cwd=main_repo, capture_output=True, text=True, encoding='utf-8')
                        self.assertNotEqual(before_commit.returncode, 0)
                        self.assertIn(expected_msg, before_commit.stderr)

                        before_config = (main_repo / '.git/config').read_bytes()
                        before_state = _snapshot_git_state(main_repo / '.git')

                        decision = setup_hooks.plan(wt)
                        self.assertIsInstance(decision, list)
                        self.assertIn('shared', ' '.join(decision).lower())
                        self.assertEqual(setup_hooks.main(wt), 1)
                        with self.assertRaises(ValueError):
                            setup_hooks.install(wt)

                        self.assertEqual((main_repo / '.git/config').read_bytes(), before_config)
                        self.assertEqual(_snapshot_git_state(main_repo / '.git'), before_state)

                        raw_hook = subprocess.run(
                            ['git', 'rev-parse', '--git-path', 'hooks/pre-commit'],
                            cwd=main_repo, check=True, capture_output=True,
                            text=True, encoding='utf-8').stdout.removesuffix('\n')
                        self.assertEqual(raw_hook, expected_path)

                        after_commit = subprocess.run(
                            ['git', '-c', 'user.name=Example Agent',
                             '-c', 'user.email=person@example.com',
                             'commit', '--allow-empty', '-m', 'feat: still blocked after setup'],
                            cwd=main_repo, capture_output=True, text=True, encoding='utf-8')
                        self.assertNotEqual(after_commit.returncode, 0)
                        self.assertIn(expected_msg, after_commit.stderr)

    def test_linked_worktree_uses_worktree_config_when_extension_already_enabled(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            main_repo = base / 'main'
            main_repo.mkdir()
            subprocess.run(['git', 'init', '-b', 'main', '.'],
                           cwd=main_repo, check=True, capture_output=True)
            self._commit_initial(main_repo)

            existing_hooks = main_repo / '.existing-hooks'
            existing_hooks.mkdir()
            main_hook = existing_hooks / 'commit-msg'
            main_hook.write_text('#!/bin/sh\nexit 0\n', encoding='utf-8')
            main_hook.chmod(0o755)

            branch_inc = base / 'main-branch.gitconfig'
            branch_inc.write_text('[core]\n\thooksPath = .existing-hooks\n',
                                  encoding='utf-8')
            global_cfg = base / 'global.gitconfig'
            global_cfg.write_text(
                f'[includeIf "onbranch:main"]\n\tpath = {branch_inc}\n',
                encoding='utf-8')

            wt = base / 'linked-wt'
            subprocess.run(
                ['git', 'worktree', 'add', '-b', 'feat-hooks', str(wt)],
                cwd=main_repo, check=True, capture_output=True)
            self.write_hooks(wt)
            shutil.copy2(ROOT / '.githooks/commit-msg', wt / '.githooks/commit-msg')
            (wt / '.githooks/commit-msg').chmod(0o755)
            tools_dir = wt / 'tools'
            tools_dir.mkdir()
            shutil.copy2(ROOT / 'tools/commitlint.py', tools_dir / 'commitlint.py')

            subprocess.run(
                ['git', 'config', '--local', 'core.repositoryformatversion', '1'],
                cwd=main_repo, check=True, capture_output=True)
            subprocess.run(
                ['git', 'config', '--local', 'extensions.worktreeConfig', 'true'],
                cwd=main_repo, check=True, capture_output=True)

            before_shared = (main_repo / '.git/config').read_bytes()
            with mock.patch.dict(os.environ, {'GIT_CONFIG_GLOBAL': str(global_cfg)}):
                self.assertTrue(setup_hooks.worktree_config_enabled(wt))
                self.assertEqual(setup_hooks.plan(wt), 'install')
                self.assertEqual(setup_hooks.main(wt), 0)
                self.assertEqual(setup_hooks.plan(wt), 'installed')
                self.assertEqual(setup_hooks.main(wt), 0)

                # Shared config and sibling worktree hook path stay unchanged.
                self.assertEqual((main_repo / '.git/config').read_bytes(),
                                 before_shared)
                self.assertTrue(
                    os.path.samefile(self._resolved_hook(main_repo, 'commit-msg'),
                                     main_hook))
                self.assertTrue(
                    os.path.samefile(self._resolved_hook(wt, 'commit-msg'),
                                     wt / '.githooks/commit-msg'))

                # Worktree config enforces commit-msg end-to-end in wt only.
                rejected = subprocess.run(
                    ['git', '-c', 'user.name=Example Agent',
                     '-c', 'user.email=person@example.com',
                     'commit', '--allow-empty', '-m', 'not conventional'],
                    cwd=wt, capture_output=True, text=True, encoding='utf-8')
                self.assertNotEqual(rejected.returncode, 0)
                accepted = subprocess.run(
                    ['git', '-c', 'user.name=Example Agent',
                     '-c', 'user.email=person@example.com',
                     'commit', '--allow-empty', '-m', 'feat: valid subject'],
                    cwd=wt, capture_output=True, text=True, encoding='utf-8')
                self.assertEqual(accepted.returncode, 0,
                                 accepted.stdout + accepted.stderr)

    def test_linked_worktree_with_bare_or_prunable_sibling_refuses_shared_write(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            src = base / 'src'
            src.mkdir()
            subprocess.run(['git', 'init', '-b', 'main', '.'],
                           cwd=src, check=True, capture_output=True)
            self._commit_initial(src)

            # Case 1: bare repo with a linked worktree.
            bare = base / 'bare.git'
            subprocess.run(['git', 'clone', '--bare', str(src), str(bare)],
                           cwd=base, check=True, capture_output=True)
            bwt = base / 'bare-wt'
            subprocess.run(['git', 'worktree', 'add', '-b', 'feat', str(bwt)],
                           cwd=bare, check=True, capture_output=True)
            self.write_hooks(bwt)
            before_bare_cfg = (bare / 'config').read_bytes()
            self.assertIsInstance(setup_hooks.plan(bwt), list)
            self.assertEqual(setup_hooks.main(bwt), 1)
            self.assertEqual((bare / 'config').read_bytes(), before_bare_cfg)

            # Case 2: repo with a deleted (prunable) linked worktree.
            self.write_hooks(src)
            gone = base / 'gone-wt'
            subprocess.run(['git', 'worktree', 'add', '-b', 'gone', str(gone)],
                           cwd=src, check=True, capture_output=True)
            shutil.rmtree(gone)
            before_src_cfg = (src / '.git/config').read_bytes()
            self.assertIsInstance(setup_hooks.plan(src), list)
            self.assertEqual(setup_hooks.main(src), 1)
            self.assertEqual((src / '.git/config').read_bytes(), before_src_cfg)

    def test_global_worktree_config_extension_does_not_enable_worktree_writes(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            main_repo = base / 'main'
            main_repo.mkdir()
            subprocess.run(['git', 'init', '-b', 'main', '.'],
                           cwd=main_repo, check=True, capture_output=True)
            self._commit_initial(main_repo)
            wt = base / 'linked-wt'
            subprocess.run(['git', 'worktree', 'add', '-b', 'feat', str(wt)],
                           cwd=main_repo, check=True, capture_output=True)
            self.write_hooks(wt)

            global_cfg = base / 'global.gitconfig'
            global_cfg.write_text('[extensions]\n\tworktreeConfig = true\n',
                                  encoding='utf-8')
            before_config = (main_repo / '.git/config').read_bytes()
            with mock.patch.dict(os.environ, {'GIT_CONFIG_GLOBAL': str(global_cfg)}):
                self.assertFalse(setup_hooks.worktree_config_enabled(wt))
                self.assertEqual(setup_hooks.main(wt), 1)
            self.assertEqual((main_repo / '.git/config').read_bytes(), before_config)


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

    def test_plain_unittest_with_git_common_dir_leaves_enclosing_repo_unchanged(self):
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

            before_state = _snapshot_git_state(enclosing / '.git')
            before_objects = _snapshot_git_objects(enclosing / '.git')
            before_counts = self._run_git(
                enclosing, 'count-objects', '-v', env=clean_env).stdout

            fake_cfg = base / 'fake-config'
            fake_cfg.write_text('[core]\n\thooksPath = .githooks\n', encoding='utf-8')
            hostile = dict(
                clean_env,
                GIT_COMMON_DIR=str(enclosing / '.git'),
                GIT_DIR=str(enclosing / '.git/worktrees/worktree'),
                GIT_WORK_TREE=str(wt),
                GIT_INDEX_FILE=str(enclosing / '.git/worktrees/worktree/index'),
                GIT_OBJECT_DIRECTORY=str(enclosing / '.git/objects'),
                GIT_ALTERNATE_OBJECT_DIRECTORIES=str(enclosing / '.git/objects'),
                GIT_CONFIG=str(fake_cfg),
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

            common_only = dict(
                clean_env,
                GIT_COMMON_DIR=str(enclosing / '.git'),
            )

            # Plain `python3 -m unittest` (NOT dev_check.py --test): both dotted
            # targets and top-level `discover -s tests` (where tests/__init__.py
            # does not run) must keep the enclosing repo's config, refs and
            # objects untouched under both GIT_COMMON_DIR alone and the full
            # hostile variable set.
            commands = [
                [sys.executable, '-m', 'unittest',
                 'tests.test_history_scan.HistoryTests.'
                 'test_blank_rules_warn_every_history_run_and_missing_rules_stop_before_scanner',
                 'tests.test_tool_parity.ToolParityTests.'
                 'test_a_tracked_file_under_pycache_fails_parity',
                 'tests.test_setup_hooks.InstallTests.'
                 'test_a_fresh_clone_installs_the_shipped_hooks'],
                [sys.executable, '-m', 'unittest',
                 'discover', '-s', 'tests', '-p', 'test_history_scan.py'],
            ]
            for label, run_env in (('git-common-dir-only', common_only),
                                   ('full-hostile', hostile)):
                for argv in commands:
                    with self.subTest(env=label, argv=argv[3]):
                        result = subprocess.run(
                            argv, cwd=ROOT, env=run_env,
                            capture_output=True, text=True, encoding='utf-8')
                        self.assertEqual(result.returncode, 0,
                                         f'{label} {argv} failed:\n{result.stdout}\n{result.stderr}')

            self.assertEqual(_snapshot_git_state(enclosing / '.git'), before_state)
            self.assertEqual(_snapshot_git_objects(enclosing / '.git'), before_objects)
            after_counts = self._run_git(
                enclosing, 'count-objects', '-v', env=clean_env).stdout
            self.assertEqual(after_counts, before_counts)
            self.assertEqual(
                self._run_git(enclosing, 'config', '--local', '--get', 'core.bare',
                              env=clean_env).stdout.strip(),
                'false')
            self.assertEqual(
                self._run_git(enclosing, 'config', '--local', '--get', 'user.name',
                              env=clean_env).stdout.strip(),
                'Example Agent')


GIT_INVOKING_IMPORTS = frozenset({
    'check',
    'container_runner',
    'files',
    'history_fixtures',
    'history_messages',
    'history_scan',
    'pr_title_check',
    'privacy',
    'scanner',
    'setup_hooks',
    'strip_metadata',
    'template_samples',
    'tool_tree',
})

GIT_CONFIG_ENV_KEYS = frozenset({
    'GIT_CONFIG_GLOBAL',
    'GIT_CONFIG_NOSYSTEM',
    'GIT_CONFIG_SYSTEM',
})


def _uses_git(tree):
    """True when an AST imports a Git-invoking module or runs Git/hooks/make."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split('.')[0]
                if top in GIT_INVOKING_IMPORTS or top.startswith('test_history_'):
                    return True
        elif isinstance(node, ast.ImportFrom) and node.module:
            top = node.module.split('.')[0]
            if top in GIT_INVOKING_IMPORTS or top.startswith('test_history_'):
                return True
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            val = node.value
            if val in ('git', 'make') or val.endswith(('/git', '/make')) or '.githooks' in val:
                return True
            if any(val == f'{mod}.py' or val.endswith(f'/{mod}.py')
                   for mod in GIT_INVOKING_IMPORTS):
                return True
    return False


def _has_top_level_git_isolation(tree):
    """True when module top level imports git_isolation and calls isolate_process_git_env()."""
    imported = False
    called = False
    for stmt in tree.body:
        if isinstance(stmt, ast.Import):
            for alias in stmt.names:
                if alias.name == 'git_isolation':
                    imported = True
        elif isinstance(stmt, ast.ImportFrom) and stmt.module == 'git_isolation':
            for alias in stmt.names:
                if alias.name == 'isolate_process_git_env':
                    imported = True
        elif isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
            fn = stmt.value.func
            if (isinstance(fn, ast.Attribute)
                    and isinstance(fn.value, ast.Name)
                    and fn.value.id == 'git_isolation'
                    and fn.attr == 'isolate_process_git_env'):
                called = True
            elif isinstance(fn, ast.Name) and fn.id == 'isolate_process_git_env':
                called = True
    return imported and called


def _raw_os_environ_git_copies(tree):
    """Line numbers of `dict(os.environ, GIT_CONFIG_...)` calls bypassing fixture_env()."""
    bad = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if not (isinstance(node.func, ast.Name) and node.func.id == 'dict'):
            continue
        if not node.args:
            continue
        first = node.args[0]
        if (isinstance(first, ast.Attribute)
                and isinstance(first.value, ast.Name)
                and first.value.id == 'os'
                and first.attr == 'environ'):
            kw_names = {kw.arg for kw in node.keywords if kw.arg}
            if kw_names & GIT_CONFIG_ENV_KEYS:
                bad.append(node.lineno)
    return bad


def _find_unisolated_git_modules(sources):
    """Return problem strings for any test module that invokes Git without isolation."""
    problems = []
    for name, text in sources:
        tree = ast.parse(text, filename=name)
        if not _uses_git(tree):
            continue
        if not _has_top_level_git_isolation(tree):
            problems.append(f'{name}: invokes Git without top-level git_isolation.isolate_process_git_env()')
        for lineno in _raw_os_environ_git_copies(tree):
            problems.append(f'{name}:{lineno}: builds Git env from raw os.environ instead of git_isolation.fixture_env()')
    return problems


class GitIsolationGuardTests(unittest.TestCase):
    """Guard against any test module invoking Git without fixture-boundary isolation."""

    def test_every_git_using_test_module_enforces_git_isolation(self):
        tests_dir = ROOT / 'tests'
        sources = [
            (path.name, path.read_text(encoding='utf-8'))
            for path in sorted(tests_dir.glob('*.py'))
            if path.name != 'git_isolation.py'
        ]
        self.assertEqual(_find_unisolated_git_modules(sources), [])

    def test_guard_rejects_unisolated_git_test_module(self):
        unisolated = (
            'import subprocess\n'
            'subprocess.run(["git", "init", "-b", "main"])\n'
        )
        self.assertEqual(
            _find_unisolated_git_modules([('test_bad.py', unisolated)]),
            ['test_bad.py: invokes Git without top-level git_isolation.isolate_process_git_env()'],
        )
        raw_env = (
            'import os, subprocess\n'
            'import git_isolation\n'
            'git_isolation.isolate_process_git_env()\n'
            'env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull)\n'
            'subprocess.run(["git", "init"], env=env)\n'
        )
        self.assertEqual(
            _find_unisolated_git_modules([('test_raw.py', raw_env)]),
            ['test_raw.py:4: builds Git env from raw os.environ instead of git_isolation.fixture_env()'],
        )


if __name__ == '__main__':
    unittest.main()
