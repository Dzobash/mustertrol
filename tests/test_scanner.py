"""Offline scanner setup and command tests; never download or execute upstream code."""
import contextlib
import hashlib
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
                         ['double', 'dir', 'target', '--redact=100', '--no-banner', '--log-level', 'error'])

    def test_fixed_scanner_and_pin_match_development_copy(self):
        root = Path(__file__).resolve().parents[1]
        for name in ('scanner.py', 'scanner-pin.json'):
            self.assertEqual((root / 'tools' / name).read_bytes(),
                             (root / 'template/files/tools' / name).read_bytes())
