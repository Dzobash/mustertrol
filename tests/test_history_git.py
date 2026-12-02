"""History regressions use real Git patches and the adapter's own log options."""
import shlex
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import scanner
from history_fixtures import HistoryRepository


class HistoryGitTests(HistoryRepository, unittest.TestCase):
    def patches(self, personal):
        command = scanner.command('scanner-double', self.repo, history=True,
                                  personal_config='synthetic' if personal else None)
        options = next(arg.split('=', 1)[1] for arg in command if arg.startswith('--log-opts='))
        # Upstream v1.10.1 builds git log -p -U0, then appends these options.
        return self.git('log', '-p', '-U0', *shlex.split(options)).stdout

    def test_merge_resolution_value_reaches_both_scanner_commands(self):
        merge = self.evil_merge()
        for personal in (False, True):
            with self.subTest(personal=personal):
                output = self.patches(personal)
                self.assertIn(merge, output)
                self.assertIn('+truenas-example', output)

    def test_value_removed_on_side_branch_is_still_walked_by_both_tiers(self):
        introduced = self.transient_side_value()
        for personal in (False, True):
            with self.subTest(personal=personal):
                output = self.patches(personal)
                self.assertIn(introduced, output)
                self.assertIn('+truenas-example', output)

    def test_side_fixture_loses_value_under_first_parent_walk(self):
        self.transient_side_value()
        options = scanner.history_log_options().replace('--diff-merges=first-parent','--first-parent')
        output = self.git('log', '-p', '-U0', *shlex.split(options)).stdout
        self.assertNotIn('+truenas-example', output)

    def prepare_history_cli(self):
        root = Path(__file__).resolve().parents[1]
        shutil.copytree(root/'template/files/tools', self.repo/'tools')
        tool = self.repo/'.tools/betterleaks/betterleaks'; tool.parent.mkdir(parents=True)
        tool.write_text("""#!/usr/bin/env python3
import json, pathlib, shlex, subprocess, sys
if sys.argv[1:] == ['--version']:
    print('betterleaks version 1.10.1'); sys.exit(0)
if sys.argv[1] == 'dir':
    personal = '--config' in sys.argv
    rule = 'personal-host-1' if personal else 'github-pat'
    enabled = not personal or '[[rules]]' in pathlib.Path(sys.argv[sys.argv.index('--config')+1]).read_text()
    ignored = set()
    if '--gitleaks-ignore-path' in sys.argv:
        folder = pathlib.Path(sys.argv[sys.argv.index('--gitleaks-ignore-path')+1])
        for name in ('.betterleaksignore','.gitleaksignore'):
            if (folder/name).exists():
                ignored = set((folder/name).read_text().splitlines()); break
        if folder.is_file(): ignored = set(folder.read_text().splitlines())
    reports = []
    for path in pathlib.Path(sys.argv[2]).rglob('*'):
        if not path.is_file(): continue
        if path.stat().st_mode & 0o077: sys.exit(2)
        name = path.as_posix()
        data = path.read_bytes()
        if data.startswith((b'SQLite', b'MZ', b'%PDF-', b'%!PS', b'BZh', b'!<arch>', b'MSCF', b'Cr24', b'PK')) or data[257:262] == b'ustar' or data[32769:32774] == b'CD001': continue
        for number,line in enumerate(path.read_text().splitlines(),1):
            if enabled and 'truenas-example' in line and f'{name}:{rule}:{number}' not in ignored and ('gitleaks:allow' not in line or '--ignore-gitleaks-allow' in sys.argv):
                reports.append(dict(RuleID=rule,File=name,StartLine=number))
    print(json.dumps(reports)); sys.exit(bool(reports))
options = next(arg.split('=',1)[1] for arg in sys.argv if arg.startswith('--log-opts='))
r = subprocess.run(['git', '-C', sys.argv[2], 'log', '-p', '-U0', '--format=commit %H',
                    *shlex.split(options)], capture_output=True, text=True)
if r.returncode:
    print('[]'); sys.exit(2)
rule = 'personal-host-1' if '--config' in sys.argv else 'github-pat'
reports = [dict(RuleID=rule,File='sample.txt',StartLine=1,Commit=block.splitlines()[0])
           for block in r.stdout.split('commit ')[1:] if '\\n+truenas-example' in block]
print(json.dumps(reports)); sys.exit(bool(reports))
""", encoding='utf-8')
        tool.chmod(0o700)

    def pre_push(self, lines):
        return subprocess.run([sys.executable, 'tools/history_scan.py', '--pre-push'],
                              cwd=self.repo, env=self.env, input=lines,
                              capture_output=True, encoding='utf-8', timeout=15)

    def test_pre_push_scans_explicit_object_after_local_ref_was_reset(self):
        base = self.git('rev-parse', 'HEAD').stdout.strip()
        pushed = self.commit('truenas-example\n')
        self.git('reset', '--hard', base)
        self.prepare_history_cli()
        result = self.pre_push(f'{pushed} {pushed} refs/heads/new {"0"*40}\n')
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn('FAIL tier 1:', result.stdout)
        self.assertIn('FAIL tier 2:', result.stdout)
        self.assertIn(pushed[:12], result.stdout)

    def test_pre_push_existing_branch_scans_value_added_then_removed(self):
        remote = self.git('rev-parse', 'HEAD').stdout.strip()
        introduced = self.commit('truenas-example\n')
        pushed = self.commit('safe\n')
        self.prepare_history_cli()
        result = self.pre_push(f'refs/heads/task {pushed} refs/heads/task {remote}\n')
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn('FAIL tier 1:', result.stdout)
        self.assertIn('FAIL tier 2:', result.stdout)
        self.assertIn(introduced[:12], result.stdout)

    def test_existing_ref_excludes_known_remote_ancestry_but_not_unknown_remote(self):
        introduced = self.commit('truenas-example\n')
        pushed = self.commit('safe\n')
        self.prepare_history_cli()
        known = self.pre_push(f'ref {pushed} ref {introduced}\n')
        self.assertEqual(known.returncode, 0, known.stdout)
        unknown = self.pre_push(f'ref {pushed} ref {"f"*40}\n')
        self.assertNotEqual(unknown.returncode, 0)
        self.assertIn(introduced[:12], unknown.stdout)
        self.assertIn('FAIL tier 1:', unknown.stdout)
        self.assertIn('FAIL tier 2:', unknown.stdout)

    def test_creation_in_mixed_push_disables_all_exclusions(self):
        base = self.git('rev-parse', 'HEAD').stdout.strip()
        introduced = self.commit('truenas-example\n')
        pushed = self.commit('safe\n')
        self.prepare_history_cli()
        result = self.pre_push(f'ref {pushed} ref {introduced}\nref {base} refs/tags/new {"0"*40}\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(introduced[:12], result.stdout)
        self.assertIn('FAIL tier 1:', result.stdout)
        self.assertIn('FAIL tier 2:', result.stdout)

    def test_existing_ref_exclusions_are_per_line_not_global(self):
        base = self.git('rev-parse', 'HEAD').stdout.strip()
        introduced = self.commit('truenas-example\n')
        pushed = self.commit('safe\n')
        self.prepare_history_cli()
        result = self.pre_push(f'ref {pushed} ref {introduced}\nref {introduced} ref {base}\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(introduced[:12], result.stdout)
        self.assertIn('FAIL tier 1:', result.stdout)
        self.assertIn('FAIL tier 2:', result.stdout)

    def test_pushed_annotated_tag_is_walked_even_without_a_local_ref(self):
        base = self.git('rev-parse', 'HEAD').stdout.strip()
        introduced = self.commit('truenas-example\n')
        self.git('tag', '-a', 'sample-tag', '-m', 'Synthetic tag')
        tag = self.git('rev-parse', 'refs/tags/sample-tag').stdout.strip()
        self.git('tag', '-d', 'sample-tag'); self.git('reset', '--hard', base)
        self.prepare_history_cli()
        result = self.pre_push(f'{tag} {tag} refs/tags/new {"0"*40}\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(introduced[:12], result.stdout)
        self.assertIn('FAIL tier 1:', result.stdout)
        self.assertIn('FAIL tier 2:', result.stdout)

    def test_unwalkable_pushed_objects_fail_as_not_run_and_ref_text_is_not_executed(self):
        blob = self.git('rev-parse', 'HEAD:sample.txt').stdout.strip()
        head = self.git('rev-parse', 'HEAD').stdout.strip()
        self.prepare_history_cli()
        for oid in (blob, 'f'*40):
            with self.subTest(oid=oid):
                result = self.pre_push(f'--all {oid} --untrusted {"0"*40}\n')
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('NOT RUN: pushed object', result.stdout)
                self.assertNotIn('PASS', result.stdout)
                self.assertNotIn('--untrusted', result.stdout)
        clean = self.pre_push(f'--all {head} --trust-local-git-config {"0"*40}\n')
        self.assertEqual(clean.returncode, 0, clean.stdout)
        self.assertNotIn('--trust-local-git-config', clean.stdout)
        malformed = self.pre_push(f'ref {head} ref {"0"*40}\nref --all ref {"0"*40}\n')
        self.assertNotEqual(malformed.returncode, 0)
        self.assertIn('object ID is malformed', malformed.stdout)
        self.assertNotIn('PASS', malformed.stdout)

    def test_deletion_only_push_needs_no_history_scan(self):
        self.prepare_history_cli()
        result = self.pre_push(f'(delete) {"0"*40} refs/tags/old {"a"*40}\n')
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')

    def test_full_mixed_push_includes_every_explicit_unreferenced_object(self):
        base = self.git('rev-parse', 'HEAD').stdout.strip()
        pushed = self.commit('truenas-example\n')
        self.git('reset', '--hard', base)
        self.prepare_history_cli()
        result = self.pre_push(f'ref {base} ref {"0"*40}\nref {pushed} ref {base}\n')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(pushed[:12], result.stdout)
        self.assertIn('FAIL tier 1:', result.stdout)
        self.assertIn('FAIL tier 2:', result.stdout)

    def test_pre_push_real_shallow_clone_refuses_creation_and_update(self):
        self.commit('second safe commit\n')
        shallow = self.base/'shallow'
        subprocess.run(['git','clone','--depth=1',self.repo.as_uri(),str(shallow)],
                       env=self.env,check=True,capture_output=True)
        self.repo = shallow
        self.prepare_history_cli()
        head = self.git('rev-parse','HEAD').stdout.strip()
        for remote in ('0'*40, 'f'*40):
            result = self.pre_push(f'ref {head} ref {remote}\n')
            self.assertNotEqual(result.returncode,0)
            self.assertIn('NOT RUN: committed, complete local Git history',result.stdout)
            self.assertNotIn('PASS',result.stdout)
