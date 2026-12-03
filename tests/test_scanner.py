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

_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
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
            dict(version='1.10.0', sha256={'x64': digest, 'arm64': digest})), encoding='utf-8')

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
                path.write_text(content, encoding='utf-8')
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
                    self.assertIn('--log-opts=--all --full-history --diff-merges=first-parent --', command)

    def test_history_scopes_only_allow_validated_object_ids_and_internal_all(self):
        local, remote = 'a'*40, 'b'*64
        options = scanner.history_log_options((local, '^'+remote))
        self.assertEqual(options, f'{local} ^{remote} --full-history --diff-merges=first-parent --')
        for revisions in ((local, '--first-parent'), (), ('--all', '--first-parent'), ('HEAD',), ('--trust-local-git-config',),
                          ('^'+local,), (local+'\n',), (None,), ('a'*39,), ('a'*65,)):
            with self.subTest(revisions=revisions), self.assertRaisesRegex(ValueError, 'NOT RUN'):
                scanner.command('double', 'target', history=True, revisions=revisions)
        self.assertEqual(scanner.history_log_options(('--all',local)),
                         f'--all {local} --full-history --diff-merges=first-parent --')

    def test_message_reports_refuse_unknown_objects_and_out_of_message_lines(self):
        from subprocess import CompletedProcess
        oid='a'*40; name='commit-message/'+oid
        index={name:('commit',oid,2)}
        for path,line in (('tag-message/'+oid,1),(name,3)):
            output=io.StringIO()
            with contextlib.redirect_stdout(output), self.assertRaisesRegex(ValueError,'NOT RUN'):
                scanner.findings(CompletedProcess([],1,json.dumps([dict(RuleID='github-pat',File=path,StartLine=line)]),''),
                                 self.root,1,messages=index)
            self.assertEqual(output.getvalue(),'')
        with patch.dict(os.environ,GIT_CONFIG_GLOBAL='/synthetic/untrusted',GIT_NO_REPLACE_OBJECTS='0'):
            env=scanner.environment()
            self.assertEqual(env['GIT_CONFIG_GLOBAL'],os.devnull)
            self.assertEqual(env['GIT_CONFIG_NOSYSTEM'],'1')
            self.assertEqual(env['GIT_NO_REPLACE_OBJECTS'],'1')

    def test_personal_scans_must_ignore_inline_allow_comments(self):
        for history in (False, True):
            personal = scanner.command('double', 'target', personal_config='synthetic-config', history=history)
            self.assertIn('--ignore-gitleaks-allow', personal)
            upstream = scanner.command('double', 'target', history=history)
            self.assertNotIn('--ignore-gitleaks-allow', upstream)

    def test_history_reports_validated_short_commit_ids_and_fails_closed_on_bad_reports(self):
        from subprocess import CompletedProcess
        item = dict(RuleID='personal-host-1', File='safe.txt', StartLine=3,
                    Commit='abc123def456'+'a'*28, Line='synthetic withheld source')
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaisesRegex(ValueError, 'FAIL: scanner reported'):
            scanner.findings(CompletedProcess([], 1, json.dumps([item]), ''), self.root, 2, history=True)
        self.assertEqual(output.getvalue(), 'FAIL tier 2: personal-host-1 "safe.txt":3 commit abc123def456\n')
        for commit in ('A'*40, None, 123, 'not-hex', 'a'*39, 'a'*40+'\n'):
            with self.subTest(commit=commit), contextlib.redirect_stdout(io.StringIO()), \
                    self.assertRaisesRegex(ValueError, 'NOT RUN: scanner execution or report error'):
                scanner.findings(CompletedProcess([], 1, json.dumps([dict(item, Commit=commit)]), ''),
                                 self.root, 2, history=True)
        with self.assertRaisesRegex(ValueError, 'NOT RUN'):
            scanner.findings(CompletedProcess([], 2, '', 'synthetic unsupported Git option'),
                             self.root, 2, history=True)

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

    def scanner_double(self):
        tool = scanner.local_path(self.root)
        tool.parent.mkdir(parents=True)
        tool.write_text("""#!/usr/bin/env python3
import json, pathlib, re, subprocess, sys
if sys.argv[1:] == ['--version']:
    print('betterleaks version 1.10.0'); sys.exit(0)
mode, target = sys.argv[1], pathlib.Path(sys.argv[2])
# Model exact fingerprint matching, including rule ID, for these synthetic fixtures.
ignored = set()
for name in ('.betterleaksignore', '.gitleaksignore'):
    if (target/name).exists():
        ignored = {line.strip() for line in (target/name).read_text().splitlines() if not line.strip().startswith('#')}
        break
rule = 'personal-username-1' if '--config' in sys.argv else 'github-pat'
reports = []
if mode == 'git':
    data = subprocess.run(['git', '-C', str(target), 'log', '--all', '-p'], capture_output=True, check=True).stdout
    entries = [('sample.txt', block, block.splitlines()[0].decode()) for block in data.split(b'commit ')[1:]]
else:
    entries = [(p.relative_to(target).as_posix(), p.read_bytes(), None) for p in target.rglob('*') if p.is_file()]
for name, data, commit in entries:
    if mode == 'git':
        if b'example-user' in data and f'{name}:{rule}:1' not in ignored:
            reports.append(dict(RuleID=rule, File=name, StartLine=1, Commit=commit,
                                Line='example-user source must be withheld'))
        continue
    if rule == 'github-pat' and re.fullmatch(r'scan-canary-[0-9a-f]{24}\\.txt', name):
        reports.append(dict(RuleID='github-pat', File=name, StartLine=1, Commit=commit))
        continue
    pad = data.startswith(b' ' * 511 + b'\\n')
    for lineno, line in enumerate(data.split(b'\\n'), 1):
        if b'example-user' not in line:
            continue
        real = lineno - 1 if pad else lineno
        if f'{name}:{rule}:{real}' not in ignored:
            reports.append(dict(RuleID=rule, File=name, StartLine=lineno, Commit=commit,
                                Line='example-user source must be withheld'))
        break
print(json.dumps(reports)); sys.exit(bool(reports))
""", encoding='utf-8')
        tool.chmod(0o755)

    def test_personal_scan_ignores_suppressions_but_scans_ignore_file_content(self):
        self.scanner_double()
        sample = self.root / 'sample.txt'
        sample.write_text('example-user\n', encoding='utf-8')
        for name in ('.betterleaksignore', '.gitleaksignore'):
            ignore = self.root / name
            ignore.write_text('sample.txt:github-pat:1\n', encoding='utf-8')
            with contextlib.redirect_stdout(io.StringIO()):
                scanner.scan_files(self.root, [sample, ignore])  # Secret behavior still honors metadata.
            output = io.StringIO()
            with contextlib.redirect_stdout(output), self.assertRaisesRegex(ValueError, '1 finding'):
                scanner.scan_files(self.root, [sample, ignore], personal_config='synthetic config')
            self.assertIn('personal-username-1 "sample.txt":1', output.getvalue())
            self.assertNotIn('example-user', output.getvalue())
            sample.write_text('safe\n', encoding='utf-8')
            with contextlib.redirect_stdout(io.StringIO()):
                scanner.scan_files(self.root, [sample, ignore], personal_config='synthetic config')
            ignore.write_text('example-user\n', encoding='utf-8')
            output = io.StringIO()
            with contextlib.redirect_stdout(output), self.assertRaisesRegex(ValueError, '1 finding'):
                scanner.scan_files(self.root, [sample, ignore], personal_config='synthetic config')
            self.assertIn('"' + name + '":1', output.getvalue())
            self.assertNotIn('personal-content-', output.getvalue())
            ignore.unlink()
            sample.write_text('example-user\n', encoding='utf-8')

    def test_personal_history_reads_hidden_refs_directly(self):
        import subprocess
        self.scanner_double()
        env = git_isolation.fixture_env()
        def git(*args):
            return subprocess.run(['git', '-c', 'user.name=Example Agent', '-c', 'user.email=person@example.com',
                                   *args], cwd=self.root, env=env, check=True, capture_output=True)
        git('init', '-b', 'sample-task')
        sample = self.root / 'sample.txt'; sample.write_text('safe\n', encoding='utf-8')
        git('add', 'sample.txt'); git('commit', '-m', 'test: safe base')
        git('switch', '-c', 'unmerged-task')
        sample.write_text('example-user\n', encoding='utf-8'); git('add', 'sample.txt'); git('commit', '-m', 'test: synthetic branch')
        git('update-ref', 'refs/synthetic/check', 'HEAD')
        git('config', '--local', 'uploadpack.hideRefs', 'refs/synthetic')
        git('switch', 'sample-task'); git('branch', '-D', 'unmerged-task')
        for name in ('.betterleaksignore', '.gitleaksignore'):
            ignore = self.root / name; ignore.write_text('sample.txt:github-pat:1\n', encoding='utf-8')
            before = git('status', '--porcelain').stdout
            output = io.StringIO()
            with contextlib.redirect_stdout(output), self.assertRaisesRegex(ValueError, '1 finding'):
                scanner.run_scan(self.root, self.root, personal_config='synthetic config', history=True)
            self.assertIn('personal-username-1 "sample.txt":1', output.getvalue())
            self.assertEqual(git('status', '--porcelain').stdout, before)
            self.assertEqual(ignore.read_text(encoding='utf-8'), 'sample.txt:github-pat:1\n')
            ignore.unlink()

    def test_personal_history_reads_other_worktree_detached_head(self):
        import subprocess
        self.scanner_double()
        env = git_isolation.fixture_env()
        def git(*args):
            return subprocess.run(['git', '-c', 'user.name=Example Agent', '-c', 'user.email=person@example.com',
                                   *args], cwd=self.root, env=env, check=True, capture_output=True).stdout
        git('init', '-b', 'sample-task')
        sample = self.root/'sample.txt'; sample.write_text('safe\n', encoding='utf-8')
        git('add', 'sample.txt'); git('commit', '-m', 'test: safe base')
        git('switch', '-c', 'temporary-task')
        sample.write_text('example-user\n', encoding='utf-8'); git('add', 'sample.txt'); git('commit', '-m', 'test: detached fixture')
        sha = git('rev-parse', 'HEAD').decode().strip()
        git('worktree', 'add', '--detach', str(self.root/'linked'), sha)
        git('switch', 'sample-task'); git('branch', '-D', 'temporary-task')
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaisesRegex(ValueError, '1 finding'):
            scanner.run_scan(self.root,self.root,personal_config='synthetic config',history=True)
        self.assertIn('personal-username-1 "sample.txt":1',output.getvalue())

    def test_fixed_scanner_and_pin_match_development_copy(self):
        root = Path(__file__).resolve().parents[1]
        for name in ('scanner.py', 'scanner-pin.json'):
            self.assertEqual((root / 'tools' / name).read_bytes(),
                             (root / 'template/files/tools' / name).read_bytes())
