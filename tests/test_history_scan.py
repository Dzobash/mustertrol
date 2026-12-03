"""History and first-push policy with offline doubles and synthetic input."""
import contextlib
import io
import os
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
import history_scan as history


class HistoryTests(unittest.TestCase):
    def test_pushed_updates_accept_every_ref_kind_and_skip_deletions(self):
        for ref in ('refs/heads/task', 'refs/tags/v1', 'refs/custom/item', '--untrusted-ref'):
            for width in (40,64):
                local, remote = 'a'*width, 'b'*width
                self.assertEqual(history.pushed_updates([f'{ref} {local} {ref} {remote}\n']), [(local,remote)])
                self.assertEqual(history.pushed_updates([f'(delete) {"0"*width} {ref} {remote}\n']), [])
        for text in ('garbage', f'ref not-an-id ref {"0"*40}', f'ref {"a"*40} ref --all'):
            with self.assertRaises(ValueError):
                history.pushed_updates([text])

    def test_hook_scans_new_and_existing_ref_updates_but_not_deletions(self):
        for local, remote, expected in (('a'*40,'0'*40,1), ('a'*40,'b'*40,1), ('0'*40,'a'*40,0)):
            data=f'refs/tags/item {local} refs/custom/item {remote}\n'
            with patch.object(sys, 'stdin', io.StringIO(data)), patch.object(history, 'scan_history') as scan:
                self.assertEqual(history.main(['--pre-push']), 0)
                self.assertEqual(scan.call_count, expected)
                if expected:
                    self.assertEqual(scan.call_args.kwargs['updates'], [(local,remote)])

    def test_pre_push_preserves_the_shared_scan_result(self):
        for error, expected, forbidden in (
                (ValueError('tier 2 FAIL: scanner reported findings'), 'tier 2 FAIL:', 'NOT RUN'),
                (ValueError('tier 2 NOT RUN: Betterleaks unavailable'), 'tier 2 NOT RUN:', 'FAIL:'),
                (FileNotFoundError('synthetic-private-value'), 'history scan NOT RUN:', 'FAIL:')):
            output = io.StringIO()
            with patch.object(sys, 'stdin', io.StringIO(f'ref {"a"*40} ref {"0"*40}\n')), \
                    patch.object(history, 'scan_history', side_effect=error), contextlib.redirect_stdout(output):
                self.assertEqual(history.main(['--pre-push']), 1)
            self.assertIn(expected, output.getvalue())
            self.assertNotIn(forbidden, output.getvalue())
            self.assertNotIn('synthetic-private-value', output.getvalue())

    def test_both_runs_execute_even_if_first_reports_a_finding(self):
        completed=subprocess.CompletedProcess([], 0, 'false\n', '')
        root = Path('/synthetic/repo')
        with patch.object(history, 'scan_messages'), patch.object(history, 'load_rules', return_value='rules = []\n'), \
                patch.object(history, 'pattern_path', return_value=Path('/synthetic/rules')) as resolve_path, \
                patch.object(history.subprocess, 'run', return_value=completed), \
                patch.object(history, 'run_scan', side_effect=[ValueError('tier 1 FAIL'), None]) as run:
            with self.assertRaisesRegex(ValueError, 'tier 1 FAIL'):
                history.scan_history(root)
            resolve_path.assert_called_once_with(root)
            self.assertEqual(run.call_count, 2)
            self.assertIsNone(run.call_args_list[0].kwargs['personal_config'])
            self.assertEqual(run.call_args_list[1].kwargs['personal_config'], 'rules = []\n')
            self.assertTrue(all(call.kwargs['history'] for call in run.call_args_list))

    def test_shallow_and_unborn_history_are_not_a_pass(self):
        for result in (subprocess.CompletedProcess([], 1, '', ''), subprocess.CompletedProcess([], 0, 'true\n', '')):
            with patch.object(history, 'scan_messages'), patch.object(history, 'load_rules', return_value='rules = []\n'), \
                    patch.object(history, 'pattern_path', return_value=Path('/synthetic/rules')), \
                    patch.object(history.subprocess, 'run', return_value=result), \
                    patch.object(history, 'run_scan') as run:
                with self.assertRaisesRegex(ValueError, 'NOT RUN'):
                    history.scan_history()
                run.assert_not_called()

    def test_blank_rules_warn_every_history_run_and_missing_rules_stop_before_scanner(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory); root = base/'repo'; root.mkdir()
            patterns = base/'synthetic.toml'
            env = git_isolation.fixture_env(PROJECT_PRIVACY_FILE=str(patterns))
            subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root, env=env,
                           check=True, capture_output=True)
            subprocess.run(['git', '-c', 'user.name=Example Agent',
                            '-c', 'user.email=person@example.com', 'commit', '--allow-empty',
                            '-m', 'test: synthetic history'], cwd=root, env=env, check=True, capture_output=True)
            with patch.dict(os.environ, env, clear=True), patch.object(history, 'scan_messages'), patch.object(history, 'run_scan') as run:
                with self.assertRaises(ValueError) as raised:
                    history.scan_history(root)
                self.assertEqual(str(raised.exception),
                                 'tier 2 NOT RUN: external pattern file missing; run make privacy-init')
                run.assert_not_called()
                for content in ('', '# synthetic blank rules\n', 'rules = []\n'):
                    patterns.write_text(content, encoding='utf-8'); patterns.chmod(0o600)
                    for _ in range(2):
                        output = io.StringIO()
                        with contextlib.redirect_stdout(output):
                            history.scan_history(root)
                        self.assertIn('WARNING: Personal data is not checked: the rules file is blank. '
                                      'Run make privacy-init to add values.', output.getvalue())
                        self.assertIn('PASS: history secrets and personal identifiers', output.getvalue())
                        self.assertNotIn('FAIL', output.getvalue())
                self.assertEqual(run.call_count, 12)

    def test_real_hook_path_distinguishes_missing_scanner_from_findings(self):
        import json
        import shutil
        from privacy_rules import add_value, render_rules
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory); repo=base/'repo'; repo.mkdir()
            (repo/'Makefile').write_text('check:\n\t@python3 -c \"from pathlib import Path; Path(\'check-ran\').touch()\"\n', encoding='utf-8')
            (repo/'tools').mkdir()
            for source in (root/'template/files/tools').glob('*.py'):
                shutil.copy2(source,repo/'tools'/source.name)
            shutil.copy2(root/'template/files/tools/scanner-pin.json',repo/'tools/scanner-pin.json')
            toolbox=base/'bin';toolbox.mkdir()
            for name in ('git','make','python3'):
                (toolbox/name).symlink_to(shutil.which(name))
            rules=[];add_value(rules,'username','example-user')
            patterns=base/'synthetic.toml';patterns.write_text(render_rules(rules), encoding='utf-8');patterns.chmod(0o600)
            env=git_isolation.fixture_env(PATH=str(toolbox),PROJECT_PRIVACY_FILE=str(patterns))
            def git(*args):
                return subprocess.run(['git','-c','user.name=Example Agent','-c','user.email=person@example.com',*args],
                               cwd=repo,env=env,check=True,capture_output=True).stdout
            git('init','-b','sample-task');(repo/'sample.txt').write_text('example-user\n', encoding='utf-8')
            git('add','sample.txt');git('commit','-m','test: synthetic history')
            pushed = git('rev-parse','HEAD').decode().strip()
            subprocess.run(['make','check'],cwd=repo,env=env,check=True,capture_output=True)
            self.assertTrue((repo/'check-ran').exists())
            (repo/'check-ran').unlink()
            for present in (False,True):
                if present:
                    tool=toolbox/'betterleaks'
                    item=json.dumps([dict(RuleID='personal-username-1',File='sample.txt',StartLine=1,Commit='a'*40,Line='example-user')])
                    tool.write_text('#!/usr/bin/env python3\nimport sys\n'
                        'if sys.argv[1:] == ["--version"]: print("betterleaks version 1.10.1")\n'
                        'elif "--config" in sys.argv and sys.argv[1] == "git":\n    print('+repr(item)+'); sys.exit(1)\n'
                        'else: print("[]")\n', encoding='utf-8')
                    tool.chmod(0o755)
                result=subprocess.run([str(root/'template/files/.githooks/pre-push')],cwd=repo,env=env,
                    input=f'refs/heads/task {pushed} refs/heads/task {"0"*40}\n',capture_output=True,encoding='utf-8')
                self.assertNotEqual(result.returncode,0)
                self.assertFalse((repo/'check-ran').exists())
                self.assertNotIn('example-user',result.stdout+result.stderr)
                if present:
                    self.assertIn('FAIL tier 2: personal-username-1 "sample.txt":1',result.stdout)
                    self.assertIn('FAIL:',result.stdout.splitlines()[-1])
                    self.assertNotIn('NOT RUN',result.stdout)
                else:
                    self.assertIn('NOT RUN',result.stdout.splitlines()[-1])
                    self.assertNotIn('FAIL',result.stdout)
