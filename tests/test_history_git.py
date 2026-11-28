"""History regressions use real Git patches and the adapter's own log options."""
import shlex
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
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

    def prepare_history_cli(self):
        root = Path(__file__).resolve().parents[1]
        shutil.copytree(root/'template/files/tools', self.repo/'tools')
        tool = self.repo/'.tools/betterleaks/betterleaks'; tool.parent.mkdir(parents=True)
        tool.write_text("""#!/usr/bin/env python3
import json, shlex, subprocess, sys
if sys.argv[1:] == ['--version']:
    print('betterleaks version 1.10.1'); sys.exit(0)
options = next(arg.split('=',1)[1] for arg in sys.argv if arg.startswith('--log-opts='))
r = subprocess.run(['git', '-C', sys.argv[2], 'log', '-p', '-U0', '--format=commit %H',
                    *shlex.split(options)], capture_output=True, text=True)
if r.returncode:
    print('[]'); sys.exit(2)
rule = 'personal-host-1' if '--config' in sys.argv else 'github-pat'
reports = [dict(RuleID=rule,File='sample.txt',StartLine=1,Commit=block.splitlines()[0])
           for block in r.stdout.split('commit ')[1:] if '\\n+truenas-example' in block]
print(json.dumps(reports)); sys.exit(bool(reports))
""")
        tool.chmod(0o700)

    def pre_push(self, lines):
        return subprocess.run([sys.executable, 'tools/history_scan.py', '--pre-push'],
                              cwd=self.repo, env=self.env, input=lines,
                              capture_output=True, text=True, timeout=15)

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
