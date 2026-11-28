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
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import history_scan as history


class HistoryTests(unittest.TestCase):
    def test_first_branch_push_distinguishes_existing_tags_deletion_and_sha256(self):
        zero, sha = '0'*40, 'a'*40
        def line(local, remote, ref='refs/heads/task'):
            return f'refs/heads/task {local} {ref} {remote}\n'
        self.assertTrue(history.first_branch_push([line(sha, zero)]))
        self.assertTrue(history.first_branch_push([line('b'*64, '0'*64)]))
        for text in (line(sha, sha), line(zero, sha), line(sha, zero, 'refs/tags/v1')):
            self.assertFalse(history.first_branch_push([text]))
        for text in ('garbage', line('not-an-id', zero)):
            with self.assertRaises(ValueError):
                history.first_branch_push([text])

    def test_hook_fails_closed_and_runs_history_only_for_first_branch_push(self):
        for remote, expected in (('0'*40, 1), ('a'*40, 0)):
            data=f'refs/heads/task {"b"*40} refs/heads/task {remote}\n'
            with patch.object(sys, 'stdin', io.StringIO(data)), patch.object(history.subprocess, 'run') as run:
                self.assertEqual(history.main(['--pre-push']), 0)
                self.assertEqual(run.call_count, expected)
                if expected:
                    self.assertEqual(run.call_args.args[0], ['make', 'history-scan'])
        with patch.object(sys, 'stdin', io.StringIO(data)), patch.object(history, 'first_branch_push', return_value=True), \
                patch.object(history.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, 'make')):
            self.assertEqual(history.main(['--pre-push']), 1)

    def test_pre_push_reports_executed_failure_separately_from_unavailable_command(self):
        for error, expected, forbidden in (
                (subprocess.CalledProcessError(2, 'make'), 'history scan FAIL:', 'NOT RUN'),
                (FileNotFoundError('synthetic-private-value'), 'history scan NOT RUN:', 'FAIL:')):
            output = io.StringIO()
            with patch.object(sys, 'stdin', io.StringIO('')), \
                    patch.object(history, 'first_branch_push', return_value=True), \
                    patch.object(history.subprocess, 'run', side_effect=error), contextlib.redirect_stdout(output):
                self.assertEqual(history.main(['--pre-push']), 1)
            self.assertIn(expected, output.getvalue())
            self.assertNotIn(forbidden, output.getvalue())
            self.assertNotIn('synthetic-private-value', output.getvalue())

    def test_both_runs_execute_even_if_first_reports_a_finding(self):
        completed=subprocess.CompletedProcess([], 0, 'false\n', '')
        with patch.object(history, 'load_rules', return_value='rules = []\n'), \
                patch.object(history, 'pattern_path', return_value=Path('/synthetic/rules')), \
                patch.object(history.subprocess, 'run', return_value=completed), \
                patch.object(history, 'run_scan', side_effect=[ValueError('tier 1 FAIL'), None]) as run:
            with self.assertRaisesRegex(ValueError, 'tier 1 FAIL'):
                history.scan_history()
            self.assertEqual(run.call_count, 2)
            self.assertIsNone(run.call_args_list[0].kwargs['personal_config'])
            self.assertEqual(run.call_args_list[1].kwargs['personal_config'], 'rules = []\n')
            self.assertTrue(all(call.kwargs['history'] for call in run.call_args_list))

    def test_shallow_and_unborn_history_are_not_a_pass(self):
        for result in (subprocess.CompletedProcess([], 1, '', ''), subprocess.CompletedProcess([], 0, 'true\n', '')):
            with patch.object(history, 'load_rules', return_value='rules = []\n'), \
                    patch.object(history, 'pattern_path', return_value=Path('/synthetic/rules')), \
                    patch.object(history.subprocess, 'run', return_value=result), \
                    patch.object(history, 'run_scan') as run:
                with self.assertRaisesRegex(ValueError, 'NOT RUN'):
                    history.scan_history()
                run.assert_not_called()

    def test_installed_hook_blocks_check_when_first_history_scan_fails(self):
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory)
            (base/'Makefile').write_text('history-scan:\n\t@exit 1\ncheck:\n\t@touch check-ran\n')
            (base/'tools').mkdir()
            # Use the real hook/dispatcher with all imported modules in a fixture.
            import shutil
            for source in (root/'template/files/tools').glob('*.py'):
                shutil.copy2(source,base/'tools'/source.name)
            result=subprocess.run(['sh',str(root/'template/files/.githooks/pre-push')],cwd=base,
                input=f'refs/heads/task {"a"*40} refs/heads/task {"0"*40}\n',capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0)
            self.assertFalse((base/'check-ran').exists())
