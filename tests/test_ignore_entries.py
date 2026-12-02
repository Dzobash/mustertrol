"""Synthetic ignore metadata only; no external personal-pattern file is read."""
import contextlib
import io
import os
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import scanner
from files import source_files


@contextlib.contextmanager
def fifo_probe_timeout(seconds):
    # The FIFO ignore-file probe gets its own deadline: a removed guard must
    # fail the suite, never hang it. The signal raises a private exception
    # type, because an OSError (such as TimeoutError) would be absorbed by the
    # scanner's own fail-closed handlers and hide the hang.
    class FifoProbeTimeout(Exception):
        pass

    def expired(signum, frame):
        raise FifoProbeTimeout('FIFO ignore-file probe timed out')

    previous = signal.signal(signal.SIGALRM, expired)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)


class IgnoreEntryTests(unittest.TestCase):
    def setUp(self):
        self.space = tempfile.TemporaryDirectory()
        self.addCleanup(self.space.cleanup)
        self.root = Path(self.space.name)
        env = patch.dict(os.environ, git_isolation.fixture_env(
            PROJECT_PRIVACY_FILE=str(self.root/'synthetic.toml')), clear=True)
        env.start(); self.addCleanup(env.stop)

    def test_personal_entries_fail_both_modes_with_file_and_physical_line_only(self):
        for name in ('.betterleaksignore', '.gitleaksignore'):
            path = self.root/name
            for entry in ('file.txt:personal-username-1:3',
                          'a'*40 + ':file.txt:personal-host-2:3',
                          'drive:extra:part:personal-future-kind-12:3',
                          ' file.txt : personal-username-1 : 3 '):
                path.write_text('# comment\n\n'+entry+'\n', encoding='utf-8')
                for history in (False, True):
                    with patch.object(scanner, 'executable', side_effect=AssertionError('must refuse before scanner')):
                        with self.assertRaisesRegex(ValueError, f'ignore file \\({name}:3\\)') as raised:
                            if history:
                                scanner.run_scan(self.root,self.root,personal_config='synthetic',history=True)
                            else:
                                scanner.scan_files(self.root,[path],personal_config='synthetic')
                    message=str(raised.exception)
                    self.assertIn('tier 2 FAIL:',message)
                    self.assertNotIn(entry.strip(),message)
                    self.assertNotIn(str(self.root),message)
                path.unlink()

    def test_each_literal_ignore_filename_rejects_a_personal_entry(self):
        # Do not derive expectations from scanner.IGNORE_FILES: either name can regress.
        for name in ('.betterleaksignore', '.gitleaksignore'):
            with self.subTest(name=name):
                path = self.root/name
                path.write_text('sample.txt:personal-username-1:1\n', encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'personal findings cannot be dismissed'):
                    scanner.check_personal_ignores(self.root)
                path.unlink()

    def test_worktree_preflight_checks_git_ignored_root_ignore_files(self):
        root = self.root/'repo'; root.mkdir()
        subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root,
                       check=True, capture_output=True)
        (root/'.gitignore').write_text('.betterleaksignore\n.gitleaksignore\n', encoding='utf-8')
        (root/'sample.txt').write_text('safe synthetic text\n', encoding='utf-8')
        for name in ('.betterleaksignore', '.gitleaksignore'):
            with self.subTest(name=name):
                path = root/name
                path.write_text('sample.txt:personal-username-1:1\n', encoding='utf-8')
                files = source_files(root)
                self.assertIn(root/'sample.txt', files)
                self.assertNotIn(path, files)
                result = subprocess.CompletedProcess([], 0, b'[]', b'')
                with patch.object(scanner, 'executable', return_value='/synthetic/scanner'), \
                        patch.object(scanner.subprocess, 'run', return_value=result) as run, \
                        contextlib.redirect_stdout(io.StringIO()):
                    with self.assertRaisesRegex(ValueError, 'personal findings cannot be dismissed'):
                        scanner.scan_files(root, files, personal_config='rules = []\n')
                    run.assert_not_called()
                path.unlink()

    def test_personal_preflight_also_checks_the_scanner_working_directory(self):
        target = self.root/'repo'; target.mkdir()
        for name in ('.betterleaksignore', '.gitleaksignore'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                cwd = Path(directory)
                (cwd/name).write_text('sample.txt:personal-username-1:1\n', encoding='utf-8')
                result = subprocess.CompletedProcess([], 0, b'[]', b'')
                with patch.object(scanner.tempfile, 'TemporaryDirectory') as temporary, \
                        patch.object(scanner, 'executable', return_value='/synthetic/scanner'), \
                        patch.object(scanner.subprocess, 'run', return_value=result) as run, \
                        contextlib.redirect_stdout(io.StringIO()):
                    temporary.return_value.__enter__.return_value = directory
                    with self.assertRaisesRegex(ValueError, 'personal findings cannot be dismissed'):
                        scanner.run_scan(target, target, personal_config='rules = []\n', history=True)
                    run.assert_not_called()

    def test_secret_entries_comments_and_both_filenames_are_read(self):
        (self.root/'.betterleaksignore').write_text('file.txt:github-pat:1\n'
            'personal-username-1:github-pat:1\n' + 'a'*40 + ':personal-host-1:other-rule:2\n', encoding='utf-8')
        secondary=self.root/'.gitleaksignore'
        secondary.write_text('\u2003# file.txt:personal-username-1:1\n\nfile.txt:other-rule:3\n', encoding='utf-8')
        scanner.check_personal_ignores(self.root)
        secondary.write_text('file.txt:personal-username-1:3\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'gitleaksignore:1'):
            scanner.check_personal_ignores(self.root)

    def test_nonregular_unreadable_and_invalid_utf8_fail_closed(self):
        path=self.root/'.gitleaksignore'
        for kind in ('directory','fifo','symlink','broken-symlink'):
            if kind=='directory': path.mkdir()
            elif kind=='fifo': os.mkfifo(path)
            else: path.symlink_to(self.root/('absent' if kind=='broken-symlink' else 'safe'))
            if kind=='symlink': (self.root/'safe').write_text('file.txt:other-rule:3\n', encoding='utf-8')
            # The FIFO iteration needs the probe's own deadline: a removed
            # guard must fail the suite, never hang it.
            with fifo_probe_timeout(10):
                with self.assertRaisesRegex(ValueError,'NOT RUN: ignore file unavailable or not regular'):
                    scanner.check_personal_ignores(self.root)
            if kind=='directory': path.rmdir()
            else: path.unlink()
        path.write_bytes(b'\xffpersonal-username-1\n')
        with self.assertRaisesRegex(ValueError,'cannot be parsed safely'):
            scanner.check_personal_ignores(self.root)
        with patch.object(scanner.os,'open',side_effect=PermissionError('synthetic value')):
            with self.assertRaisesRegex(ValueError,'ignore file unavailable') as raised:
                scanner.check_personal_ignores(self.root)
        self.assertNotIn('synthetic value',str(raised.exception))
