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
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import git_isolation
git_isolation.isolate_process_git_env()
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
            dict(version=self.PIN_VERSION, sha256={'x64': digest, 'arm64': digest})), encoding='utf-8')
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
            padded, renamed = scanner.copy_scan_files(self.root, [iso, plain], dest)
            self.assertEqual(padded, {'iso32k.txt', 'plain32k.txt'})
            self.assertEqual(renamed, {})
            data = (dest / 'iso32k.txt').read_bytes()
            self.assertTrue(data.startswith(ISO_PADDING))
            self.assertNotEqual(data[32769:32774], b'CD001')
            self.assertTrue((dest / 'plain32k.txt').read_bytes().startswith(PADDING))
        self.assertEqual(iso.read_bytes(), self.iso_file(32257, self.token(False)))

    def test_neutral_names_are_dotless_random_and_collision_free(self):
        data = self.write('data.bin', b'one\n' + self.token(False) + b'\n')
        clash = self.write(scanner.NEUTRAL_PREFIX + '0' * 24, b'safe\n')
        with tempfile.TemporaryDirectory() as scratch:
            dest = Path(scratch)
            # The first generated name collides with a real scanned file; the
            # copy must take the next one instead of overwriting anything.
            with patch.object(scanner.secrets, 'token_hex', side_effect=['0' * 24, '1' * 24]):
                padded, renamed = scanner.copy_scan_files(self.root, [data, clash], dest)
            self.assertEqual(renamed, {scanner.NEUTRAL_PREFIX + '1' * 24: 'data.bin'})
            self.assertEqual((dest / clash.name).read_bytes(), PADDING + b'safe\n')
            scan_name = next(iter(renamed))
            self.assertNotIn('.', scan_name)
            self.assertNotIn('data', scan_name)
            self.assertNotIn('bin', scan_name)
            notes = self.write('notes.zip', b'one\n' + self.token(False) + b'\n')
            with tempfile.TemporaryDirectory() as other:
                padded, renamed = scanner.copy_scan_files(self.root, [data, notes], Path(other))
            self.assertEqual(len(renamed), 2)
            self.assertEqual(len(set(renamed)), 2)
            for scan_name in renamed:
                self.assertTrue(scan_name.startswith(scanner.NEUTRAL_PREFIX))
                self.assertNotIn('.', scan_name)

    def test_git_binary_inputs_keep_real_paths_and_bytes(self):
        # Git-binary inputs keep today's handling: their real names and bytes.
        png = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00' + self.token(False) + b'\n'
        shot = self.write('shot.png', png)
        text = self.write('text.txt', b'one\n' + self.token(False) + b'\n')
        with tempfile.TemporaryDirectory() as scratch:
            dest = Path(scratch)
            padded, renamed = scanner.copy_scan_files(self.root, [shot, text], dest)
            self.assertEqual(padded, {'text.txt'})
            self.assertEqual(renamed, {})
            self.assertEqual((dest / 'shot.png').read_bytes(), png)
            self.assertTrue((dest / 'text.txt').read_bytes().startswith(PADDING))

    # Upstream v1.10.1 skips a Git-text file whose NAME claims a binary, media,
    # document or archive type: the default configuration's path prefilter
    # (config/betterleaks.toml) and the archive route that names archives by
    # base name only (sources/file.go with mholt/archives).

    # DATA.BIN and Photo.PNG pin case-folding. secret.mz and secret.s2 pin
    # those two archive suffixes. Dropping .lower() or either suffix fails this.
    CLASS_A_NAMES = ('data.bin', 'icon.svg', 'notes.zip', 'notes.gz',
                     'notes.tar.md', 'photo.png', 'DATA.BIN', 'Photo.PNG',
                     'secret.mz', 'secret.s2')

    def test_type_names_are_scanned_in_both_tiers_at_real_paths(self):
        for name in self.CLASS_A_NAMES:
            for personal in (False, True):
                with self.subTest(name=name, personal=personal):
                    path = self.write(name, b'one\n' + self.token(personal) + b'\n')
                    self.assert_finding([path], personal, name, 2)
                    path.unlink()

    def test_type_named_directories_do_not_skip_their_text(self):
        # The prefilter prunes a whole directory whose name ends in a type
        # extension, so the scan copy cannot keep that component either.
        for personal in (False, True):
            with self.subTest(personal=personal):
                path = self.write('images.png/notes.md', b'one\n' + self.token(personal) + b'\n')
                self.assert_finding([path], personal, 'images.png/notes.md', 2)
                path.unlink()

    def test_archive_named_directories_were_never_skipped(self):
        # A directory named like an archive matches neither route: the
        # prefilter has no archive extensions and the archive route reads only
        # the base name. Such files keep their real scan-copy names.
        path = self.write('pack.zip/notes.md', b'one\n' + self.token(False) + b'\n')
        listings = []
        real_run = scanner.subprocess.run

        def spy(argv, *args, **kwargs):
            if len(argv) > 1 and argv[1] == 'dir':
                target = Path(argv[2])
                listings.append(sorted(p.relative_to(target).as_posix()
                                       for p in target.rglob('*') if p.is_file()))
            return real_run(argv, *args, **kwargs)

        with patch.object(scanner.subprocess, 'run', side_effect=spy):
            self.assert_finding([path], False, 'pack.zip/notes.md', 2)
        kept = [[name for name in listing if not name.startswith('scan-canary-')]
                for listing in listings]
        self.assertEqual(kept, [['pack.zip/notes.md']])
        self.assertEqual(sum(name.startswith('scan-canary-') for name in listings[0]), 1)

    def test_other_name_rules_keep_upstream_skips(self):
        # Lock files, vendored trees and generated paths are not type claims;
        # upstream's skips stay unchanged for them. The vendored fixture uses
        # a host from upstream's own rule list that the privacy heuristics do
        # not read as an infrastructure name.
        for name in ('package-lock.json', 'go.sum', 'yarn.lock',
                     'node_modules/lib.js', 'vendor/gopkg.in/x/y.js'):
            with self.subTest(name=name):
                path = self.write(name, b'one\n' + self.token(False) + b'\n')
                self.assert_passes([path])
                path.unlink()

    def test_git_binary_inputs_keep_upstream_name_and_content_handling(self):
        # Git-binary files keep today's handling: their real names and bytes,
        # and upstream's skips. A .png name skips even binary content; the
        # same bytes under a neutral name were always scanned.
        png = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00' + self.token(False) + b'\n'
        shot = self.write('shot.png', png)
        self.assert_passes([shot])
        plain = self.write('plain.dat', png)
        self.assert_finding([plain], False, 'plain.dat', 3)
        plain.unlink()
        shot.unlink()

    def test_real_zip_members_keep_upstream_handling(self):
        # A real archive keeps its real name; upstream routes it to the
        # archive path and scans members, never the container bytes.
        import zipfile
        with zipfile.ZipFile(self.root / 'bundle.zip', 'w') as archive:
            archive.comment = self.token(False)
        self.assert_passes([self.root / 'bundle.zip'])

    def test_worktree_entries_dismiss_secret_not_personal_findings(self):
        # Entries keep naming the real path and line; they dismiss only the
        # secret tier finding on the renamed scan copy.
        path = self.write('data.bin', b'one\n' + self.token(False) + b' ' + self.token(True) + b'\n')
        ignore = self.write('.betterleaksignore', b'data.bin:github-pat:2\n')
        self.assert_passes([path, ignore], personal=False)
        self.assert_finding([path, ignore], True, 'data.bin', 2)
        for entry in (b'data.bin:github-pat:3\n', b'data.bin:other-rule:2\n'):
            ignore.write_bytes(entry)
            self.assert_finding([path, ignore], False, 'data.bin', 2)

    def test_worktree_entries_map_onto_neutral_scan_names(self):
        path = self.write('data.bin', b'one\n' + self.token(False) + b'\n')
        ignore = self.write('.betterleaksignore', b'data.bin:github-pat:2\n')
        observed = []
        real_run = scanner.subprocess.run

        def spy(argv, *args, **kwargs):
            if len(argv) > 1 and argv[1] == 'dir' and '--gitleaks-ignore-path' in argv:
                target = Path(argv[2])
                listing = sorted(p.relative_to(target).as_posix()
                                 for p in target.rglob('*') if p.is_file())
                lines = Path(argv[argv.index('--gitleaks-ignore-path') + 1]).read_text(encoding='utf-8').splitlines()
                observed.append((target, listing, lines))
            return real_run(argv, *args, **kwargs)

        with patch.object(scanner.subprocess, 'run', side_effect=spy):
            self.assert_passes([path, ignore])
        target, listing, lines = observed[0]
        scan_names = [name for name in listing
                      if name != '.betterleaksignore' and not name.startswith('scan-canary-')]
        self.assertEqual(len(scan_names), 1)
        self.assertEqual(sum(name.startswith('scan-canary-') for name in listing), 1)
        self.assertNotEqual(scan_names[0], 'data.bin')
        self.assertEqual(lines, [f'{(target / scan_names[0]).as_posix()}:github-pat:3'])

    def test_shared_renamed_directories_scan_every_file(self):
        # Two files under one type-named directory must both be copied without
        # their scan paths colliding.
        first = self.write('images.png/a.txt', b'one\n' + self.token(False) + b'\n')
        second = self.write('images.png/b.txt', b'one\n' + self.token(False) + b'\n')
        for path in (first, second):
            self.assert_finding([path], False, path.relative_to(self.root).as_posix(), 2)
        error, output = self.scan([first, second], False)
        self.assertIn('"images.png/a.txt":2', output)
        self.assertIn('"images.png/b.txt":2', output)

    def test_tier1_canary_is_unpadded_and_left_out_of_the_report(self):
        # Tier 1 plants one runtime ghp_ canary at the scan-copy root. It is not
        # padded, renamed or translated into the ignore file, and its token is
        # removed before any finding is printed. Tier 2 does not plant one.
        self.assertEqual(self.PIN_VERSION, '1.10.0')
        path = self.write('notes.txt', b'plain\n')
        observed = []
        real_run = scanner.subprocess.run

        def spy(argv, *args, **kwargs):
            if len(argv) > 1 and argv[1] == 'dir':
                target = Path(argv[2])
                canaries = sorted(target.glob('scan-canary-*.txt'))
                ignore = None
                if '--gitleaks-ignore-path' in argv:
                    ignore = Path(argv[argv.index('--gitleaks-ignore-path') + 1]).read_text(encoding='utf-8')
                # Read now: the scan copy is removed when scan_files returns.
                observed.append((
                    [p.parent == target for p in canaries],
                    [p.name for p in canaries],
                    [p.read_bytes() for p in canaries],
                    sorted(p.name for p in target.iterdir()),
                    ignore,
                ))
            return real_run(argv, *args, **kwargs)

        with patch.object(scanner.subprocess, 'run', side_effect=spy):
            error, output = self.scan([path], personal=True)
        self.assertIsNone(error, output)
        self.assertEqual(observed[0][1], [])
        observed.clear()
        with patch.object(scanner.subprocess, 'run', side_effect=spy):
            error, output = self.scan([path])
        self.assertIsNone(error, output)
        self.assertIn('PASS', output)
        at_root, names, bodies, listing, ignore = observed[0]
        self.assertEqual(names, [names[0]] if names else [])
        self.assertEqual(len(names), 1)
        self.assertEqual(at_root, [True])
        self.assertRegex(names[0], r'^scan-canary-[0-9a-f]{24}\.txt$')
        self.assertRegex(bodies[0], rb'^ghp_[0-9a-f]{36}\n$')
        self.assertFalse(bodies[0].startswith(b' '))
        self.assertEqual([name for name in listing if name != names[0]], ['notes.txt'])
        self.assertIsNone(ignore)
        self.assertNotIn(bodies[0].decode().strip(), output)
        self.assertNotIn(names[0], output)
        self.assertNotIn('scan-canary-', output)

    def test_canary_match_and_bad_reports_do_not_hide_a_real_result(self):
        # The planted canary is one exact path and one github-pat hit. A
        # look-alike name, a second hit, another rule, an absolute path
        # outside the scan copy, exit 0, a failed process, stderr, a non-list
        # or invalid JSON must not become a pass or hide a real finding.
        self.assertEqual(self.PIN_VERSION, '1.10.0')
        not_run = 'tier 1 NOT RUN: scanner did not read the scan copy (check TMPDIR)'
        report_error = 'tier 1 FAIL: scanner execution or report error (diagnostics withheld)'
        other = 'scan-canary-' + ('ab' * 12) + '.txt'
        lookalike = self.write(other, b'one\n' + self.TIER1 + b'\n')
        error, output = self.scan([lookalike])
        self.assertIsNotNone(error, output)
        self.assertIn('finding', error)
        self.assertIn(f'"{other}":2', output)
        self.assertNotIn(not_run, error or '')
        lookalike.unlink()

        def scripted(make):
            path = self.write('notes.txt', b'plain\n')
            real_run = scanner.subprocess.run

            def spy(argv, *args, **kwargs):
                if argv and '--version' in argv:
                    return real_run(argv, *args, **kwargs)
                if len(argv) > 1 and argv[1] == 'dir':
                    target = Path(argv[2])
                    names = sorted(p.name for p in target.glob('scan-canary-*.txt'))
                    self.assertEqual(names, [names[0]] if names else [])
                    self.assertEqual(len(names), 1)
                    code, stdout, stderr = make(names[0], target)
                    return subprocess.CompletedProcess(argv, code, stdout, stderr)
                return real_run(argv, *args, **kwargs)

            with patch.object(scanner.subprocess, 'run', side_effect=spy):
                result = self.scan([path])
            path.unlink()
            return result

        def finding(canary, target, rule='github-pat', line=1, relative=None):
            path = target / (canary if relative is None else relative)
            return dict(RuleID=rule, File=path.as_posix(), StartLine=line)

        def twice(canary, target):
            hit = finding(canary, target)
            return 1, json.dumps([hit, hit]).encode(), b''

        def other_rule(canary, target):
            return 1, json.dumps([finding(canary, target, rule='generic-api-key')]).encode(), b''

        def exit_zero(canary, target):
            return 0, json.dumps([finding(canary, target)]).encode(), b''

        def exit_two(canary, target):
            return 2, b'[]', b'boom\n'

        def nested(canary, target):
            hits = [finding(canary, target),
                    finding(canary, target, line=2, relative='nest/' + canary)]
            return 1, json.dumps(hits).encode(), b''

        def outside(canary, target):
            alien = (Path('/outside-scan') / canary).as_posix()
            return 1, json.dumps([dict(RuleID='github-pat', File=alien, StartLine=1)]).encode(), b''

        def exit_two_quiet(canary, target):
            return 2, b'[]', b''

        def exit_one_stderr(canary, target):
            return 1, b'[]', b'boom\n'

        def json_object(canary, target):
            return 1, b'{}', b''

        def not_json(canary, target):
            return 1, b'not-json', b''

        with self.subTest(case='twice'):
            error, output = scripted(twice)
            self.assertEqual(error, not_run, output)
        with self.subTest(case='other-rule'):
            error, output = scripted(other_rule)
            self.assertEqual(error, not_run, output)
        with self.subTest(case='exit-zero'):
            error, output = scripted(exit_zero)
            self.assertEqual(error, report_error, output)
            self.assertNotIn('PASS', output)
            self.assertNotIn('did not read the scan copy', error or '')
        with self.subTest(case='exit-two'):
            error, output = scripted(exit_two)
            self.assertEqual(error, report_error, output)
            self.assertNotIn('did not read the scan copy', error or '')
        with self.subTest(case='nested'):
            error, output = scripted(nested)
            self.assertIsNotNone(error, output)
            self.assertIn('finding', error)
            self.assertNotIn(not_run, error or '')
            self.assertRegex(output, r'"nest/scan-canary-[0-9a-f]{24}\.txt":2')
        with self.subTest(case='outside'):
            error, output = scripted(outside)
            self.assertEqual(error, not_run, output)
            self.assertNotIn('PASS', output)
        with self.subTest(case='exit-two-quiet'):
            error, output = scripted(exit_two_quiet)
            self.assertEqual(error, report_error, output)
            self.assertNotIn('PASS', output)
            self.assertNotIn('did not read the scan copy', error or '')
        with self.subTest(case='exit-one-stderr'):
            error, output = scripted(exit_one_stderr)
            self.assertEqual(error, report_error, output)
            self.assertNotIn('PASS', output)
            self.assertNotIn('did not read the scan copy', error or '')
        with self.subTest(case='json-object'):
            error, output = scripted(json_object)
            self.assertEqual(error, report_error, output)
            self.assertNotIn('PASS', output)
            self.assertNotIn('did not read the scan copy', error or '')
        with self.subTest(case='not-json'):
            error, output = scripted(not_json)
            self.assertEqual(error, report_error, output)
            self.assertNotIn('PASS', output)
            self.assertNotIn('did not read the scan copy', error or '')

    def test_scanner_that_reports_nothing_is_not_run_not_pass(self):
        self.assertEqual(self.PIN_VERSION, '1.10.0')
        tool = scanner.local_path(self.root)
        tool.write_text('#!/usr/bin/env python3\nimport sys\n'
                        'if sys.argv[1:] == ["--version"]:\n'
                        '    print("betterleaks version 1.10.0"); sys.exit(0)\n'
                        'print("[]"); sys.exit(0)\n', encoding='utf-8')
        tool.chmod(0o755)
        path = self.write('notes.txt', self.TIER1 + b'\n')
        error, output = self.scan([path])
        self.assertEqual(error, 'tier 1 NOT RUN: scanner did not read the scan copy (check TMPDIR)')
        self.assertNotIn('PASS', output)
        self.assertNotIn(self.TIER1.decode(), output)


@unittest.skipUnless(os.environ.get('HISTORY_REAL_SCANNER'), 'real scanner probe is opt-in')
class RealSkipRouteTests(SkipRouteTests):
    """The same fixtures and assertions against the real pinned binary."""

    # Scanner-double-only probes stay on SkipRouteTests so real-binary runs skip nothing.
    test_tier1_canary_is_unpadded_and_left_out_of_the_report = None
    test_canary_match_and_bad_reports_do_not_hide_a_real_result = None
    test_scanner_that_reports_nothing_is_not_run_not_pass = None

    PIN_VERSION = '1.10.1'  # tools/scanner-pin.json's pinned upstream version.
    TIER1 = ('ghp_' + secrets.token_hex(18)).encode()  # Synthetic, made at run time.

    def setUp(self):
        super().setUp()
        tool = scanner.local_path(self.root)
        tool.unlink()
        shutil.copy2(os.environ['HISTORY_REAL_SCANNER'], tool)

    def test_filtered_tmpdir_is_not_run_and_plain_tmpdir_finds_the_token(self):
        token = self.TIER1
        self.write('notes.txt', b'one\n' + token + b'\n')
        probe = (
            'import sys\n'
            'from pathlib import Path\n'
            'sys.path.insert(0, sys.argv[1])\n'
            'import scanner\n'
            'root = Path(sys.argv[2])\n'
            'try:\n'
            '    scanner.scan_files(root, [root / "notes.txt"])\n'
            'except ValueError as error:\n'
            '    sys.stdout.write(str(error))\n'
            '    raise SystemExit(1)\n'
            'sys.stdout.write("PASS")\n'
            'raise SystemExit(0)\n'
        )
        tools = str(Path(scanner.__file__).resolve().parent)
        env = git_isolation.fixture_env()
        filtered = self.root / 'node_modules' / 't'
        filtered.mkdir(parents=True)
        refused = subprocess.run(
            [sys.executable, '-B', '-c', probe, tools, str(self.root)],
            env=dict(env, TMPDIR=str(filtered)), capture_output=True, encoding='utf-8', timeout=60)
        self.assertNotEqual(refused.returncode, 0, refused.stdout)
        self.assertEqual(refused.stdout,
                         'tier 1 NOT RUN: scanner did not read the scan copy (check TMPDIR)')
        self.assertNotIn(token.decode(), refused.stdout + refused.stderr)
        self.assertNotIn('ghp_', refused.stdout)
        error, output = self.scan([self.root / 'notes.txt'])
        self.assertIsNotNone(error, output)
        self.assertIn('finding', error)
        self.assertIn('"notes.txt":2', output)
        self.assertNotIn('did not read the scan copy', error)
        self.assertNotIn(token.decode(), output)
        self.assertNotIn('scan-canary-', output)
        self.assertNotIn('ghp_', output)


if __name__ == '__main__':
    unittest.main()
