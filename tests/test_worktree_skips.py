"""Worktree skip routes: the ISO fixed-offset window and name-based skips.

The scanner double in test_worktree_scan models Betterleaks v1.10.1's whole-file
skips (sources/file.go fileFragments through h2non/filetype v1.1.3, the default
configuration's path prefilter, and the mholt/archives name route). The opt-in
class at the end reruns every test against the real pinned binary.
"""
import contextlib
import io
import json
import os
import secrets
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'template/files/tools'))
import scanner
import test_worktree_scan as worktree
from privacy_rules import add_value, render_rules

PADDING = b' ' * 511 + b'\n'
ISO_PADDING = b' ' * 512 + b'\n'
SYNTHETIC_RULES = []
add_value(SYNTHETIC_RULES, 'username', 'example-user')
PERSONAL_CONFIG = render_rules(SYNTHETIC_RULES)  # The template's own minimal rules shape.


class SkipRouteTests(unittest.TestCase):
    """Line- and name-accurate skip-route coverage with the scanner double."""

    PIN_VERSION = '1.10.0'  # The double reports this version.
    TIER1 = b'SYNTHETIC-SECRET-MARKER'  # The double's github-pat needle.
    TIER2 = b'example-user'  # PERSONAL_CONFIG's personal-username-1 value.

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'tools').mkdir()
        digest = '0' * 64
        (self.root / 'tools/scanner-pin.json').write_text(json.dumps(
            dict(version=self.PIN_VERSION, sha256={'x64': digest, 'arm64': digest})))
        worktree.scanner_double(scanner.local_path(self.root))

    def token(self, personal):
        return self.TIER2 if personal else self.TIER1

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def scan(self, files, personal=False):
        output = io.StringIO()
        error = None
        with contextlib.redirect_stdout(output):
            try:
                scanner.scan_files(self.root, files,
                                   personal_config=PERSONAL_CONFIG if personal else None)
            except ValueError as exc:
                error = str(exc)
        return error, output.getvalue()

    def assert_finding(self, files, personal, name, line):
        error, output = self.scan(files, personal)
        self.assertIsNotNone(error, output)
        self.assertIn('finding', error)
        self.assertIn(f'"{name}":{line}', output)
        return output

    def assert_passes(self, files, personal=False):
        error, output = self.scan(files, personal)
        self.assertIsNone(error, output)
        self.assertIn('PASS', output)
        return output

    def iso_file(self, offset, token):
        # 'CD001' starts at the given real byte offset; the token is on line 3.
        first = b'first line\n'
        return first + b'A' * (offset - len(first)) + b'CD001 rest\n' + token + b'\n'

    def iso_edge_file(self, length, token):
        # The file ends exactly with 'CD001'; the token is on line 2.
        first = b'first line\n' + token + b'\n'
        return first + b'A' * (length - len(first) - len(b'CD001')) + b'CD001'

    def test_iso_window_text_is_scanned_in_both_tiers(self):
        # A 512-byte padding line puts real bytes 32257:32262 on the Iso
        # matcher's window 32769:32774; one extra space moves them out.
        for personal in (False, True):
            with self.subTest(personal=personal):
                path = self.write('iso32k.txt', self.iso_file(32257, self.token(personal)))
                self.assert_finding([path], personal, 'iso32k.txt', 3)
                path.unlink()

    def test_iso_window_boundary_lengths(self):
        # Exactly 32262 real bytes is the smallest padded copy the matcher can
        # read (512 + 32262 > 32773); one byte less never reaches the window.
        for personal in (False, True):
            needle = self.token(personal)
            with self.subTest(personal=personal):
                path = self.write('iso-edge.txt', self.iso_edge_file(32262, needle))
                self.assert_finding([path], personal, 'iso-edge.txt', 2)
                path.unlink()
                path = self.write('iso-edge.txt', self.iso_edge_file(32261, needle))
                self.assert_finding([path], personal, 'iso-edge.txt', 2)
                path.unlink()

    def test_iso_neighbour_offsets_stay_scanned(self):
        # Offsets around the window must not trigger the longer padding.
        for personal in (False, True):
            needle = self.token(personal)
            for offset in (32256, 32258):
                with self.subTest(personal=personal, offset=offset):
                    path = self.write('iso32k.txt', self.iso_file(offset, needle))
                    self.assert_finding([path], personal, 'iso32k.txt', 3)
                    path.unlink()

    def test_iso_window_padding_line_is_one_space_longer(self):
        # Only the signature at the exact window offset changes the padding;
        # the repository file itself is never rewritten.
        iso = self.write('iso32k.txt', self.iso_file(32257, self.token(False)))
        plain = self.write('plain32k.txt', self.iso_file(32257, self.token(False))
                           .replace(b'CD001', b'CD002'))
        with tempfile.TemporaryDirectory() as scratch:
            dest = Path(scratch)
            padded = scanner.copy_scan_files(self.root, [iso, plain], dest)
            self.assertEqual(padded, {'iso32k.txt', 'plain32k.txt'})
            data = (dest / 'iso32k.txt').read_bytes()
            self.assertTrue(data.startswith(ISO_PADDING))
            self.assertNotEqual(data[32769:32774], b'CD001')
            self.assertTrue((dest / 'plain32k.txt').read_bytes().startswith(PADDING))
        self.assertEqual(iso.read_bytes(), self.iso_file(32257, self.token(False)))


@unittest.skipUnless(os.environ.get('HISTORY_REAL_SCANNER'), 'real scanner probe is opt-in')
class RealSkipRouteTests(SkipRouteTests):
    """The same fixtures and assertions against the real pinned binary."""

    PIN_VERSION = '1.10.1'  # tools/scanner-pin.json's pinned upstream version.
    TIER1 = ('ghp_' + secrets.token_hex(18)).encode()  # Synthetic, made at run time.

    def setUp(self):
        super().setUp()
        tool = scanner.local_path(self.root)
        tool.unlink()
        shutil.copy2(os.environ['HISTORY_REAL_SCANNER'], tool)


if __name__ == '__main__':
    unittest.main()
