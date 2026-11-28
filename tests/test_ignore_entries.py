"""Synthetic ignore metadata only; no external personal-pattern file is read."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import scanner


class IgnoreEntryTests(unittest.TestCase):
    def setUp(self):
        self.space = tempfile.TemporaryDirectory()
        self.addCleanup(self.space.cleanup)
        self.root = Path(self.space.name)

    def test_personal_entries_fail_both_modes_with_file_and_physical_line_only(self):
        for name in scanner.IGNORE_FILES:
            path = self.root/name
            for entry in ('file.txt:personal-username-1:3',
                          'a'*40 + ':file.txt:personal-host-2:3',
                          'drive:extra:part:personal-future-kind-12:3',
                          ' file.txt : personal-username-1 : 3 '):
                path.write_text('# comment\n\n'+entry+'\n')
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

    def test_secret_entries_comments_and_both_filenames_are_read(self):
        (self.root/'.betterleaksignore').write_text('file.txt:github-pat:1\n'
            'personal-username-1:github-pat:1\n' + 'a'*40 + ':personal-host-1:other-rule:2\n')
        secondary=self.root/'.gitleaksignore'
        secondary.write_text('\u2003# file.txt:personal-username-1:1\n\nfile.txt:other-rule:3\n')
        scanner.check_personal_ignores(self.root)
        secondary.write_text('file.txt:personal-username-1:3\n')
        with self.assertRaisesRegex(ValueError, 'gitleaksignore:1'):
            scanner.check_personal_ignores(self.root)

    def test_nonregular_unreadable_and_invalid_utf8_fail_closed(self):
        path=self.root/'.gitleaksignore'
        for kind in ('directory','fifo','symlink','broken-symlink'):
            if kind=='directory': path.mkdir()
            elif kind=='fifo': os.mkfifo(path)
            else: path.symlink_to(self.root/('absent' if kind=='broken-symlink' else 'safe'))
            if kind=='symlink': (self.root/'safe').write_text('file.txt:other-rule:3\n')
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
