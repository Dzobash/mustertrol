"""Worktree scan padding tests with a line-accurate scanner double."""
import contextlib
import io
import json
import os
import signal
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'template/files/tools'))
import scanner

SECRET = b'SYNTHETIC-SECRET-MARKER'
PERSONAL = b'example-user'
PADDING = b' ' * 511 + b'\n'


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

OPENINGS = {
    'SQLite': b'SQLite header ',
    'MZ': b'MZ header ',
    'PDF': b'%PDF-1.7 header ',
    'PS': b'%!PS-Adobe header ',
    'BZh': b'BZh9 header ',
    'arch': b'!<arch>\n',
    'MSCF': b'MSCF header ',
    'Cr24': b'Cr24 header ',
    'PK': b'PK\x03\x04 header ',
}


def scanner_double(tool):
    tool.parent.mkdir(parents=True)
    tool.write_text("""#!/usr/bin/env python3
import json, pathlib, re, sys
if sys.argv[1:] == ['--version']:
    print('betterleaks version 1.10.0'); sys.exit(0)
mode, target = sys.argv[1], pathlib.Path(sys.argv[2])
SIGS = [b'SQLite', b'MZ', b'%PDF-', b'%!PS', b'BZh', b'!<arch>', b'MSCF', b'Cr24', b'PK\\x03\\x04']
def skipped(data):
    if any(data.startswith(s) for s in SIGS):
        return True
    if len(data) >= 262 and data[257:262] == b'ustar':
        return True
    # h2non/filetype v1.1.3 Iso: buf[32769:32774] == b'CD001' with len(buf) > 32773;
    # Betterleaks v1.10.1 skips the whole file for the application/x-iso9660-image type.
    return len(data) > 32773 and data[32769:32774] == b'CD001'
# Betterleaks v1.10.1 name routes: the default configuration's path prefilter
# (config/betterleaks.toml) applies to every walked path and directory prefix,
# and the mholt/archives name route (sources/file.go) to the base name only.
PREFILTER = [
    r'gitleaks\\.toml',
    r'(?i)\\.(?:bmp|gif|jpe?g|png|svg|tiff?)$',
    r'(?i)\\.(?:eot|[ot]tf|woff2?)$',
    r'(?i)\\.(?:docx?|xlsx?|pdf|bin|socket|vsidx|v2|suo|wsuo|dll|pdb|exe|gltf)$',
    r'go\\.(?:mod|sum|work(?:\\.sum)?)$',
    r'(?:^|/)vendor/modules\\.txt$',
    r'(?:^|/)vendor/(?:github\\.com|golang\\.org/x|google\\.golang\\.org|gopkg\\.in|istio\\.io|k8s\\.io|sigs\\.k8s\\.io)(?:/.*)?$',
    r'(?:^|/)gradlew(?:\\.bat)?$',
    r'(?:^|/)gradle\\.lockfile$',
    r'(?:^|/)mvnw(?:\\.cmd)?$',
    r'(?:^|/)\\.mvn/wrapper/MavenWrapperDownloader\\.java$',
    r'(?:^|/)node_modules(?:/.*)?$',
    r'(?:^|/)(?:bun\\.lockb?|deno\\.lock|npm-shrinkwrap\\.json|package-lock\\.json|pnpm-lock\\.yaml|yarn\\.lock)$',
    r'(?:^|/)bower_components(?:/.*)?$',
    r'(?:^|/)(?:angular|bootstrap|jquery(?:-?ui)?|plotly|swagger-?ui)[a-zA-Z0-9.-]*(?:\\.min)?\\.js(?:\\.map)?$',
    r'(?:^|/)javascript\\.json$',
    r'(?:^|/)(?:Pipfile|poetry)\\.lock$',
    r'(?i)(?:^|/)(?:v?env|virtualenv)/lib(?:64)?(?:/.*)?$',
    r'(?i)(?:^|/)lib(?:64)?/python[23](?:\\.\\d{1,2})+(?:/.*)?$',
    r'(?i)(?:^|/)python/[23](?:\\.\\d{1,2})+/lib(?:64)?(?:/.*)?$',
    r'(?i)(?:^|/)[a-z0-9_.]+-[0-9.]+\\.dist-info(?:/.+)?$',
    r'(?:^|/)vendor/(?:bundle|ruby)(?:/.*?)?$',
    r'\\.gem$',
    r'verification-metadata\\.xml',
    r'Database.refactorlog',
    r'(?:^|/)\\.git$',
]
ARCHIVE_EXT = ('zip', 'gz', 'tgz', 'bz2', 'xz', 'zst', 'lz4', 'lz', 'rar', '7z', 'br', 'sz', 's2', 'zz', 'mz')
def name_skipped(rel):
    parts = rel.split('/')
    for depth in range(1, len(parts) + 1):
        if any(re.search(rule, '/'.join(parts[:depth])) for rule in PREFILTER):
            return True
    base = parts[-1].lower()
    return any(base.endswith('.' + ext) for ext in ARCHIVE_EXT) or 'tar' in base.split('.')[1:]
def load_file(p):
    out = set()
    for raw in p.read_text(errors='surrogateescape').split('\\n'):
        ln = raw.rstrip('\\r').strip()
        if not ln or ln.startswith('#'):
            continue
        parts = ln.split(':')
        if len(parts) == 3:
            parts[0] = parts[0].replace('\\\\', '/')
        elif len(parts) == 4:
            parts[1] = parts[1].replace('\\\\', '/')
        out.add(':'.join(parts))
    return out
def load_dir(d):
    for name in ('.betterleaksignore', '.gitleaksignore'):
        p = d / name
        if p.is_file():
            return load_file(p)
    return set()
ignored = set()
if '--gitleaks-ignore-path' in sys.argv:
    flag = pathlib.Path(sys.argv[sys.argv.index('--gitleaks-ignore-path') + 1])
    ignored |= load_file(flag) if flag.is_file() else load_dir(flag)
else:
    ignored |= load_dir(pathlib.Path.cwd())
if target.is_dir():
    ignored |= load_dir(target)
personal = '--config' in sys.argv
rule = 'personal-username-1' if personal else 'github-pat'
needle = b'example-user' if personal else b'SYNTHETIC-SECRET-MARKER'
reports = []
files = [p for p in target.rglob('*') if p.is_file()] if target.is_dir() else []
for p in sorted(files):
    rel = p.relative_to(target).as_posix()
    data = p.read_bytes()
    if skipped(data) or name_skipped(rel):
        continue
    fpath = (target / rel).as_posix()
    if (not personal and re.fullmatch(r'scan-canary-[0-9a-f]{24}\\.txt', rel)
            and re.fullmatch(rb'ghp_[0-9a-f]{36}\\n', data)):
        reports.append(dict(RuleID='github-pat', File=fpath, StartLine=1))
        continue
    for lineno, line in enumerate(data.split(b'\\n'), 1):
        if needle in line and f'{fpath}:{rule}:{lineno}' not in ignored:
            reports.append(dict(RuleID=rule, File=fpath, StartLine=lineno))
print(json.dumps(reports)); sys.exit(bool(reports))
""", encoding='utf-8')
    tool.chmod(0o755)


class WorktreeScanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'tools').mkdir()
        digest = '0' * 64
        (self.root / 'tools/scanner-pin.json').write_text(json.dumps(
            dict(version='1.10.0', sha256={'x64': digest, 'arm64': digest})), encoding='utf-8')
        scanner_double(scanner.local_path(self.root))

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode())
        return path

    def scan(self, files, personal=False):
        output = io.StringIO()
        error = None
        with contextlib.redirect_stdout(output):
            try:
                scanner.scan_files(self.root, files,
                                   personal_config='synthetic config' if personal else None)
            except ValueError as exc:
                error = str(exc)
        return error, output.getvalue()

    def assert_finding(self, files, personal, name, line, count=1):
        error, output = self.scan(files, personal)
        self.assertIsNotNone(error, output)
        self.assertIn('finding', error)
        self.assertIn(f'"{name}":{line}', output)
        return output

    def test_openings_found_both_tiers_at_real_lines(self):
        cases = dict(OPENINGS)
        for label, prefix in cases.items():
            for personal in (False, True):
                with self.subTest(label=label, personal=personal):
                    needle = PERSONAL if personal else SECRET
                    # arch prefix ends with newline: needle is on real lines 2,3.
                    # All other prefixes share line 1 with the needle.
                    first = 2 if label == 'arch' else 1
                    data = prefix + needle + b'\nsecond ' + needle + b'\n'
                    path = self.write('a.txt', data)
                    self.assert_finding([path], personal, 'a.txt', first)
                    path.unlink()

    def test_ustar_at_byte_257_found_both_tiers(self):
        for personal in (False, True):
            with self.subTest(personal=personal):
                needle = PERSONAL if personal else SECRET
                data = b'A' * 257 + b'ustar rest ' + needle + b'\nsecond ' + needle + b'\n'
                path = self.write('a.txt', data)
                self.assert_finding([path], personal, 'a.txt', 1)
                path.unlink()

    def test_plain_text_and_crlf_keep_real_lines(self):
        for personal in (False, True):
            needle = PERSONAL if personal else SECRET
            path = self.write('a.txt', b'one\ntwo\n' + needle + b'\n')
            self.assert_finding([path], personal, 'a.txt', 3)
            path.write_bytes(b'one\r\n' + needle + b'\r\nthree\r\n')
            self.assert_finding([path], personal, 'a.txt', 2)
            path.unlink()

    def test_empty_and_no_final_newline(self):
        empty = self.write('empty.txt', b'')
        error, output = self.scan([empty])
        self.assertIsNone(error, output)
        for personal in (False, True):
            needle = PERSONAL if personal else SECRET
            path = self.write('a.txt', b'hello ' + needle)
            self.assert_finding([path], personal, 'a.txt', 1)
            path.unlink()

    def test_copy_pads_text_only_by_first_8000_bytes(self):
        text = self.write('text.txt', b'hello\n')
        binary = self.write('bin.dat', b'A\x00B hello\n')
        edge_text = self.write('edge-text.txt', b'A' * 8000 + b'\x00tail\n')
        edge_binary = self.write('edge-bin.dat', b'A' * 7999 + b'\x00tail\n')
        with tempfile.TemporaryDirectory() as scratch:
            dest = Path(scratch)
            padded, renamed = scanner.copy_scan_files(
                self.root, [text, binary, edge_text, edge_binary], dest)
            self.assertEqual(padded, {'text.txt', 'edge-text.txt'})
            self.assertEqual(renamed, {})
            self.assertEqual((dest / 'text.txt').read_bytes(), PADDING + b'hello\n')
            self.assertEqual((dest / 'bin.dat').read_bytes(), b'A\x00B hello\n')
            self.assertTrue((dest / 'edge-text.txt').read_bytes().startswith(PADDING))
            self.assertFalse((dest / 'edge-bin.dat').read_bytes().startswith(PADDING))

    def test_binary_file_reports_unshifted_line(self):
        for personal in (False, True):
            needle = PERSONAL if personal else SECRET
            path = self.write('bin.dat', b'A\x00B ' + needle + b'\n')
            self.assert_finding([path], personal, 'bin.dat', 1)
            path.unlink()

    def test_findings_corrects_padded_lines_only(self):
        item = dict(RuleID='github-pat', File='a.txt', StartLine=2)
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaisesRegex(ValueError, '1 finding'):
            scanner.findings(CompletedProcess([], 1, json.dumps([item]), ''),
                             self.root, 1, padded={'a.txt'})
        self.assertEqual(output.getvalue(), 'FAIL tier 1: github-pat "a.txt":1\n')
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaisesRegex(ValueError, '1 finding'):
            scanner.findings(CompletedProcess([], 1, json.dumps([item]), ''),
                             self.root, 1, padded=set())
        self.assertEqual(output.getvalue(), 'FAIL tier 1: github-pat "a.txt":2\n')

    def assert_dismissed(self, files, personal=False):
        error, output = self.scan(files, personal)
        self.assertIsNone(error, output)
        self.assertIn('PASS', output)

    def test_ignore_entry_dismisses_padded_secret_at_real_line(self):
        for name in ('.betterleaksignore', '.gitleaksignore'):
            with self.subTest(name=name):
                path = self.write('a.txt', b'one\n' + SECRET + b'\n')
                ignore = self.write(name, b'a.txt:github-pat:2\n')
                self.assert_dismissed([path, ignore])
                ignore.unlink()
                path.unlink()

    def test_ignore_wrong_line_rule_or_file_does_not_dismiss(self):
        path = self.write('a.txt', b'one\n' + SECRET + b'\n')
        for entry in (b'a.txt:github-pat:1\n', b'a.txt:github-pat:3\n',
                      b'a.txt:other-rule:2\n', b'other.txt:github-pat:2\n'):
            with self.subTest(entry=entry):
                ignore = self.write('.betterleaksignore', entry)
                self.assert_finding([path, ignore], False, 'a.txt', 2)
                ignore.unlink()
        path.unlink()

    def test_ignore_subdirectory_and_binary_lines(self):
        sub = self.write('sub/a.txt', SECRET + b'\n')
        ignore = self.write('.betterleaksignore', b'sub/a.txt:github-pat:1\n')
        self.assert_dismissed([sub, ignore])
        ignore.write_bytes(b'bin.dat:github-pat:1\n')
        binary = self.write('bin.dat', b'A\x00B ' + SECRET + b'\n')
        self.assert_dismissed([binary, ignore])
        # A binary entry naming the padded line must not dismiss.
        ignore.write_bytes(b'bin.dat:github-pat:2\n')
        self.assert_finding([binary, ignore], False, 'bin.dat', 1)

    def test_ignore_preference_between_filenames_stays_upstream(self):
        path = self.write('a.txt', SECRET + b'\n')
        better = self.write('.betterleaksignore', b'a.txt:github-pat:99\n')
        gitleaks = self.write('.gitleaksignore', b'a.txt:github-pat:1\n')
        self.assert_finding([path, better, gitleaks], False, 'a.txt', 1)
        better.write_bytes(b'a.txt:github-pat:1\n')
        gitleaks.write_bytes(b'a.txt:github-pat:99\n')
        self.assert_dismissed([path, better, gitleaks])

    def test_personal_entry_still_fails_and_secret_entry_does_not_dismiss_personal(self):
        path = self.write('a.txt', b'one\n' + PERSONAL + b'\n')
        ignore = self.write('.betterleaksignore', b'a.txt:personal-username-1:2\n')
        error, output = self.scan([path, ignore], True)
        self.assertIsNotNone(error)
        self.assertIn('personal findings cannot be dismissed', error)
        ignore.write_bytes(b'a.txt:github-pat:2\n')
        self.assert_finding([path, ignore], True, 'a.txt', 2)
        self.assertEqual(ignore.read_bytes(), b'a.txt:github-pat:2\n')
        self.assertEqual(sorted(p.name for p in self.root.iterdir()),
                         ['.betterleaksignore', '.tools', 'a.txt', 'tools'])

    def test_padding_line_finding_is_scanner_error(self):
        for tier in (1, 2):
            with self.subTest(tier=tier):
                item = dict(RuleID='github-pat' if tier == 1 else 'personal-username-1',
                            File='a.txt', StartLine=1)
                output = io.StringIO()
                with contextlib.redirect_stdout(output), \
                        self.assertRaisesRegex(ValueError, f'tier {tier} FAIL: .*diagnostics withheld'):
                    scanner.findings(CompletedProcess([], 1, json.dumps([item]), ''),
                                     self.root, tier, padded={'a.txt'})
                self.assertEqual(output.getvalue(), '')

    def test_ustar_exact_262_byte_file_found_both_tiers(self):
        for personal in (False, True):
            with self.subTest(personal=personal):
                needle = PERSONAL if personal else SECRET
                data = needle + b' ' + b'A' * (257 - len(needle) - 1) + b'ustar'
                self.assertEqual(len(data), 262)
                path = self.write('exact262.txt', data)
                self.assert_finding([path], personal, 'exact262.txt', 1)
                path.unlink()

    def test_command_preserves_default_and_adds_ignore_path(self):
        base = scanner.command('double', 'target')
        self.assertNotIn('--gitleaks-ignore-path', base)
        with_ignore = scanner.command('double', 'target', ignore_path=Path('/synthetic/ig'))
        self.assertEqual(with_ignore, base + ['--gitleaks-ignore-path', '/synthetic/ig'])

    def test_tier2_never_passes_ignore_path_and_run_scan_refuses_it(self):
        path = self.write('a.txt', b'one\n' + SECRET + b'\n' + PERSONAL + b'\n')
        ignore = self.write('.betterleaksignore', b'a.txt:github-pat:2\n')
        seen = []
        real_run = scanner.subprocess.run

        def spy(argv, *args, **kwargs):
            if len(argv) > 1 and argv[1] == 'dir':
                seen.append(list(argv))
            return real_run(argv, *args, **kwargs)

        with patch.object(scanner.subprocess, 'run', side_effect=spy):
            self.assert_dismissed([path, ignore], personal=False)
            self.assert_finding([path, ignore], personal=True, name='a.txt', line=3)
        self.assertEqual(len(seen), 2)
        self.assertIn('--gitleaks-ignore-path', seen[0])
        self.assertNotIn('--gitleaks-ignore-path', seen[1])
        with patch.object(scanner, 'executable', side_effect=AssertionError('must refuse before scanner')):
            with self.assertRaisesRegex(ValueError, 'tier 2 FAIL: .*ignore'):
                scanner.run_scan(self.root, self.root, personal_config='synthetic config',
                                 ignore_path=ignore)

    def test_generated_ignore_file_is_private_filtered_and_cleaned_up(self):
        path = self.write('a.txt', b'one\n' + SECRET + b'\n')
        ignore = self.write(
            '.betterleaksignore',
            b'# synthetic comment\n'
            + b'a' * 40 + b':a.txt:github-pat:2\n'
            + b'commit-message/' + b'b' * 40 + b':github-pat:2\n'
            + b'a.txt:personal-username-1:2\n'
            + b'a.txt:github-pat:2\n',
        )
        observed = []
        real_run = scanner.subprocess.run

        def spy(argv, *args, **kwargs):
            if len(argv) > 1 and argv[1] == 'dir' and '--gitleaks-ignore-path' in argv:
                target = Path(argv[2])
                ig = Path(argv[argv.index('--gitleaks-ignore-path') + 1])
                observed.append((
                    target, ig,
                    stat.S_IMODE(ig.parent.stat().st_mode),
                    stat.S_IMODE(ig.stat().st_mode),
                    ig.read_text(encoding='utf-8').splitlines(),
                ))
            return real_run(argv, *args, **kwargs)

        with patch.object(scanner.subprocess, 'run', side_effect=spy):
            self.assert_dismissed([path, ignore])
        self.assertEqual(len(observed), 1)
        target, ig, dir_mode, file_mode, lines = observed[0]
        self.assertFalse(ig.resolve().is_relative_to(self.root.resolve()))
        self.assertEqual(dir_mode, 0o700)
        self.assertEqual(file_mode, 0o600)
        self.assertEqual(lines, [f'{(target / "a.txt").as_posix()}:github-pat:3'])
        self.assertFalse(ig.exists())
        self.assertFalse(ig.parent.exists())
        # Cleanup must also run when the scan fails with another finding.
        path.write_bytes(b'one\n' + SECRET + b'\n' + SECRET + b'\n')
        observed.clear()
        with patch.object(scanner.subprocess, 'run', side_effect=spy):
            self.assert_finding([path, ignore], False, 'a.txt', 3)
        self.assertEqual(len(observed), 1)
        self.assertFalse(observed[0][1].exists())
        self.assertFalse(observed[0][1].parent.exists())

    def test_ignore_rejects_leading_zero_and_malformed_lines_but_accepts_backslash_and_trim(self):
        path = self.write('a.txt', b'one\n' + SECRET + b'\n')
        for entry in (b'a.txt:github-pat:02\n', b'a.txt:github-pat:0\n',
                      b'a.txt: github-pat:2\n', b'a.txt:github-pat: 2\n',
                      b'a.txt :github-pat:2\n', b'./a.txt:github-pat:2\n'):
            with self.subTest(entry=entry):
                ignore = self.write('.betterleaksignore', entry)
                self.assert_finding([path, ignore], False, 'a.txt', 2)
                ignore.unlink()
        ignore = self.write('.betterleaksignore', b'  a.txt:github-pat:2  \r\n')
        self.assert_dismissed([path, ignore])
        sub = self.write('sub/a.txt', SECRET + b'\n')
        ignore.write_bytes(b'sub\\a.txt:github-pat:1\n')
        self.assert_dismissed([sub, ignore])

    def test_ignore_gitignored_file_and_nonmatching_ignore_omit_flag(self):
        path = self.write('a.txt', SECRET + b'\n')
        ignore = self.write('.betterleaksignore', b'a.txt:github-pat:1\n')
        # Gitignored ignore file is omitted from `files`, still read from root.
        self.assert_dismissed([path])
        ignore.write_bytes(b'# only comment\nother.txt:github-pat:1\n')
        seen = []
        real_run = scanner.subprocess.run

        def spy(argv, *args, **kwargs):
            if len(argv) > 1 and argv[1] == 'dir':
                seen.append(list(argv))
            return real_run(argv, *args, **kwargs)

        with patch.object(scanner.subprocess, 'run', side_effect=spy):
            self.assert_finding([path], False, 'a.txt', 1)
        self.assertEqual(len(seen), 1)
        self.assertNotIn('--gitleaks-ignore-path', seen[0])

    def test_tier1_ignore_file_refuses_symlink_unreadable_and_skips_dir(self):
        path = self.write('a.txt', SECRET + b'\n')
        better = self.root / '.betterleaksignore'
        gitleaks = self.write('.gitleaksignore', b'a.txt:github-pat:1\n')
        better.mkdir()
        self.assert_dismissed([path])
        better.rmdir()
        gitleaks.unlink()

        target_file = self.write('target.txt', b'a.txt:github-pat:1\n')
        for kind in ('symlink', 'broken-symlink'):
            with self.subTest(kind=kind):
                if kind == 'symlink':
                    better.symlink_to(target_file)
                else:
                    better.symlink_to(self.root / 'absent')
                error, _ = self.scan([path], personal=False)
                self.assertIsNotNone(error)
                self.assertIn('tier 1 NOT RUN: ignore file unavailable or not regular (.betterleaksignore)', error)
                better.unlink()

        better.write_bytes(b'a.txt:github-pat:1\n')
        real_open = scanner.os.open

        def deny_ignore(file_path, *args, **kwargs):
            if Path(file_path) == better:
                raise PermissionError('synthetic-private-detail')
            return real_open(file_path, *args, **kwargs)

        with patch.object(scanner.os, 'open', side_effect=deny_ignore):
            error, _ = self.scan([path], personal=False)
        self.assertIsNotNone(error)
        self.assertIn('tier 1 NOT RUN: ignore file unavailable or not regular (.betterleaksignore)', error)

    def test_tier1_fifo_ignore_file_fails_closed_within_its_own_timeout(self):
        # A removed nonblocking or regular-file guard would otherwise block the
        # whole suite on the FIFO open; the probe's own alarm makes that hang a
        # normal failure while the guard in place stays fast.
        path = self.write('a.txt', SECRET + b'\n')
        better = self.root / '.betterleaksignore'
        os.mkfifo(better)
        try:
            with fifo_probe_timeout(10):
                error, _ = self.scan([path], personal=False)
        finally:
            better.unlink()
        self.assertIsNotNone(error)
        self.assertIn('tier 1 NOT RUN: ignore file unavailable or not regular (.betterleaksignore)', error)
        self.assertNotIn('synthetic-private-detail', error)


if __name__ == '__main__':
    unittest.main()
