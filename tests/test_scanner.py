"""Offline scanner setup and command tests; never download or execute upstream code."""
import contextlib
import hashlib
from http.client import IncompleteRead
import io
import json
import os
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'template/files/tools'))
import scanner


def archive(name='betterleaks', kind=tarfile.REGTYPE):
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode='w:gz') as bundle:
        member = tarfile.TarInfo(name)
        member.type = kind
        payload = b'FAKE ARCHIVE CONTENT: NEVER EXECUTE\n'
        member.size = len(payload) if kind == tarfile.REGTYPE else 0
        bundle.addfile(member, io.BytesIO(payload))
    return out.getvalue()


class ScannerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'tools').mkdir()
        self.payload = archive()
        self.set_hash(self.payload)

    def set_hash(self, payload):
        digest = hashlib.sha256(payload).hexdigest()
        (self.root / 'tools/scanner-pin.json').write_text(json.dumps(
            dict(version='1.10.0', sha256={'x64': digest, 'arm64': digest})))

    def install(self, machine='x86_64'):
        def fake_open(url, timeout):
            self.assertEqual(url, 'https://github.com/betterleaks/betterleaks/releases/download/v1.10.0/betterleaks_1.10.0_linux_' + ('arm64' if machine == 'aarch64' else 'x64') + '.tar.gz')
            return io.BytesIO(self.payload)
        scanner.install(self.root, system='Linux', machine=machine, opener=fake_open)

    def setup_message(self, *, system='Linux', machine='x86_64', opener=None):
        # Exercise the CLI's real install/refusal path with local fake bytes.
        # No upstream binary is downloaded, installed or executed.
        install = scanner.install
        if opener is None:
            opener = lambda url, timeout: io.BytesIO(self.payload)
        out, err = io.StringIO(), io.StringIO()
        with patch.object(scanner, 'install', side_effect=lambda: install(
                self.root, system=system, machine=machine, opener=opener)), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = scanner.main([])
        self.assertEqual(status, 1)
        self.assertEqual(err.getvalue(), '')
        self.assertNotIn(str(self.root), out.getvalue())
        self.assertNotIn('synthetic-private-detail', out.getvalue())
        return out.getvalue().strip()

    def test_setup_message_wrong_platform(self):
        for system, machine in (('Darwin', 'arm64'), ('Linux', 'riscv64')):
            with self.subTest(system=system, machine=machine):
                self.assertEqual(self.setup_message(system=system, machine=machine),
                                 'FAIL: scanner setup refused: wrong platform; scanner setup supports Linux x64 and arm64 only')
        self.assertFalse((self.root / '.tools').exists())

    def test_setup_message_invalid_pin(self):
        path = self.root / 'tools/scanner-pin.json'
        for content in ('synthetic-private-detail', '{}', '[]',
                        '{"version":3,"sha256":{}}',
                        '{"version":"2.0.0","sha256":{}}',
                        '{"version":"1.10.0","sha256":[]}',
                        '{"version":"1.10.0","sha256":{"x64":1,"arm64":2}}',
                        '{"version":"1.10.0","sha256":{"x64":"bad","arm64":"bad"}}'):
            with self.subTest(content=content):
                path.write_text(content)
                self.assertEqual(self.setup_message(), 'FAIL: scanner setup refused: invalid scanner pin')
        path.unlink()
        self.assertEqual(self.setup_message(), 'FAIL: scanner setup refused: invalid scanner pin')
        self.assertFalse((self.root / '.tools').exists())

    def test_setup_message_download_failed(self):
        for error in (OSError('synthetic-private-detail'), TimeoutError('synthetic-private-detail'),
                      IncompleteRead(b'synthetic-private-detail')):
            with self.subTest(error=type(error).__name__):
                def failed_open(url, timeout):
                    raise error
                self.assertEqual(self.setup_message(opener=failed_open),
                                 'FAIL: scanner setup refused: download failed')
        self.assertFalse((self.root / '.tools').exists())

    def test_setup_message_hash_mismatch(self):
        self.payload += b'wrong hash'
        self.assertEqual(self.setup_message(), 'FAIL: scanner setup refused: scanner archive SHA-256 mismatch')
        self.assertFalse((self.root / '.tools').exists())

    def test_setup_message_size_limit(self):
        with patch.object(scanner, 'MAX_ARCHIVE', len(self.payload) - 1):
            self.assertEqual(self.setup_message(), 'FAIL: scanner setup refused: scanner archive size limit exceeded')
        self.assertFalse((self.root / '.tools').exists())

    def test_setup_message_unsafe_archive(self):
        for payload, message in (
                (b'synthetic-private-detail', 'unsafe scanner archive'),
                (b'\x1f\x8b\x08\x00\x00\x00\x00\x00\x00\x00' + b'corrupt data', 'unsafe scanner archive'),
                (archive('../synthetic-private-detail'), 'unsafe scanner archive member'),
                (archive('betterleaks', tarfile.SYMTYPE), 'unsafe scanner archive member'),
                (archive('other'), 'unsafe scanner archive; expected one regular betterleaks file')):
            self.payload = payload
            self.set_hash(payload)
            self.assertEqual(self.setup_message(), 'FAIL: scanner setup refused: ' + message)
        self.assertFalse((self.root / '.tools').exists())

    def test_setup_message_existing_different_file(self):
        target = scanner.local_path(self.root)
        target.parent.mkdir(parents=True)
        target.write_bytes(b'synthetic-private-detail')
        self.assertEqual(self.setup_message(), 'FAIL: scanner setup refused: existing scanner differs; refusing replacement')
        self.assertEqual(target.read_bytes(), b'synthetic-private-detail')

    def test_setup_message_racing_file_and_io_error(self):
        target = scanner.local_path(self.root)
        def racing_link(source, destination):
            destination.write_bytes(b'synthetic-private-detail')
            raise FileExistsError('synthetic-private-detail')
        with patch.object(scanner.os, 'link', side_effect=racing_link):
            self.assertEqual(self.setup_message(), 'FAIL: scanner setup refused: existing scanner appeared; refusing replacement')
        self.assertEqual(target.read_bytes(), b'synthetic-private-detail')
        with patch.object(scanner, 'install', side_effect=OSError('synthetic-private-detail')):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(scanner.main([]), 1)
            self.assertEqual(out.getvalue(), 'FAIL: scanner setup refused: file operation failed (details withheld)\n')

    def test_fake_archives_both_arches_and_idempotence(self):
        for machine in ('x86_64', 'aarch64'):
            self.install(machine)
        target = scanner.local_path(self.root)
        self.assertEqual(target.read_bytes(), b'FAKE ARCHIVE CONTENT: NEVER EXECUTE\n')
        self.assertEqual(target.stat().st_mode & 0o777, 0o755)
        target.write_bytes(b'different')
        with self.assertRaisesRegex(ValueError, 'refusing replacement'):
            self.install()
        self.assertEqual(target.read_bytes(), b'different')

    def test_hash_platform_and_unsafe_archive_refusals_before_install(self):
        self.payload += b'wrong hash'
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            self.install()
        with patch.object(scanner, 'urlopen', side_effect=AssertionError('no network')):
            for system, machine in (('Darwin', 'arm64'), ('Linux', 'riscv64')):
                with self.assertRaisesRegex(ValueError, 'Linux'):
                    scanner.install(self.root, system=system, machine=machine)
        for name, kind in (('../escape', tarfile.REGTYPE), ('/absolute', tarfile.REGTYPE),
                           ('betterleaks', tarfile.SYMTYPE), ('other', tarfile.REGTYPE)):
            self.payload = archive(name, kind)
            self.set_hash(self.payload)
            with self.assertRaises(ValueError):
                self.install()
        self.assertFalse((self.root / '.tools').exists())

    def test_symlinks_and_nonregular_destination_refuse(self):
        (self.root / '.tools').symlink_to(self.root / 'tools')
        with self.assertRaisesRegex(ValueError, 'symlink'):
            self.install()
        (self.root / '.tools').unlink()
        target = scanner.local_path(self.root)
        target.mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, 'regular'):
            self.install()

    def test_local_first_path_fallback_exact_version_and_config_isolation(self):
        local = scanner.local_path(self.root)
        local.parent.mkdir(parents=True)
        local.write_bytes(b'NOT EXECUTED')
        from subprocess import CompletedProcess
        with patch.object(scanner.shutil, 'which', return_value='/fake/PATH/betterleaks') as which, patch.object(scanner.subprocess, 'run') as run:
            run.return_value = CompletedProcess([], 0, 'betterleaks version 1.10.0\n')
            self.assertEqual(scanner.executable(self.root), str(local))
            which.assert_not_called()
            run.return_value.stdout = 'betterleaks version 2.0.0\n'
            with self.assertRaisesRegex(ValueError, 'NOT RUN'):
                scanner.executable(self.root)
            which.assert_not_called()
            local.unlink()
            run.return_value.stdout = 'betterleaks version 1.10.0\n'
            self.assertEqual(scanner.executable(self.root), '/fake/PATH/betterleaks')
            which.return_value = None
            with self.assertRaisesRegex(ValueError, 'NOT RUN'):
                scanner.executable(self.root)
        with patch.dict(os.environ, {'BETTERLEAKS_CONFIG': 'untrusted', 'GITLEAKS_CONFIG_TOML': 'untrusted', 'BETTERLEAKS_VALIDATE': 'true'}):
            self.assertFalse(any(k.startswith(('BETTERLEAKS_', 'GITLEAKS_')) for k in scanner.environment()))
        self.assertEqual(scanner.command('double', 'target'),
                         ['double', 'dir', 'target', '--redact=100', '--no-banner', '--log-level', 'error',
                          '--report-format', 'json', '--report-path', '-'])

    def test_scans_never_trust_repository_git_configuration(self):
        for rules in (None, 'synthetic-config'):
            for history in (False, True):
                command = scanner.command('double', 'target', personal_config=rules, history=history)
                self.assertFalse(any(arg.split('=')[0] == '--trust-local-git-config' for arg in command))
                self.assertEqual(command[1], 'git' if history else 'dir')
                if history:
                    self.assertIn('--log-opts=--all --full-history', command)

    def test_reports_only_rule_file_line_and_withholds_diagnostics(self):
        from subprocess import CompletedProcess
        item = dict(RuleID='personal-host-1', File='safe.txt', StartLine=3,
                    Line='surrounding-private-data', Secret='private-value')
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaisesRegex(ValueError, '1 finding'):
            scanner.findings(CompletedProcess([], 1, json.dumps([item]), ''), self.root, 2)
        self.assertEqual(output.getvalue(), 'FAIL tier 2: personal-host-1 "safe.txt":3\n')
        for result in (CompletedProcess([], 0, 'not JSON with private-value', ''),
                       CompletedProcess([], 0, '[]', 'private-value'),
                       CompletedProcess([], 1, '[]', ''),
                       CompletedProcess([], 2, '[]', ''),
                       CompletedProcess([], 0, '{}', '')):
            output = io.StringIO()
            with contextlib.redirect_stdout(output), self.assertRaisesRegex(ValueError, 'diagnostics withheld'):
                scanner.findings(result, self.root, 2)
            self.assertEqual(output.getvalue(), '')

    def test_personal_ignore_metadata_cannot_suppress_a_finding(self):
        for name in ('.betterleaksignore', '.gitleaksignore'):
            path = self.root / name
            # Fingerprint syntax accepted by upstream, independently of --config.
            path.write_text('sample.txt:personal-host-1:1\n')
            with patch.object(scanner, 'executable', side_effect=AssertionError('must refuse before scan')):
                with self.assertRaisesRegex(ValueError, 'tier 2 NOT RUN: target-local'):
                    scanner.run_scan(self.root, self.root, personal_config='rules = []\n')
                with self.assertRaisesRegex(ValueError, 'tier 2 NOT RUN: target-local'):
                    scanner.run_scan(self.root, self.root, personal_config='rules = []\n', history=True)
            path.unlink()

    def test_fixed_scanner_and_pin_match_development_copy(self):
        root = Path(__file__).resolve().parents[1]
        for name in ('scanner.py', 'scanner-pin.json'):
            self.assertEqual((root / 'tools' / name).read_bytes(),
                             (root / 'template/files/tools' / name).read_bytes())
