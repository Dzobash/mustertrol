"""Bounded push arguments and exact scope coverage, with synthetic IDs only."""
import contextlib
import io
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import history_scan as history
from scanner import history_log_options


class LargePushTests(unittest.TestCase):
    def test_creation_scans_all_5001_distinct_ids_with_bounded_arguments(self):
        ids = [f'{number:064x}' for number in range(1,5002)]
        updates = [(oid,'0'*64) for oid in ids]
        seen = {1:set(),2:set()}; full = []
        def scan(root,target,*,personal_config,history,revisions):
            self.assertLessEqual(len(history_log_options(revisions).encode()),65536)
            tier = 1 if personal_config is None else 2
            seen[tier].update(x for x in revisions if x!='--all')
            full.append('--all' in revisions)
        with patch.object(history,'scan_messages'), patch.object(history,'load_rules',return_value='rules = []\n'), \
                patch.object(history,'commit_exists',return_value=True), \
                patch.object(history.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'false\n','')), \
                patch.object(history,'run_scan',side_effect=scan), contextlib.redirect_stdout(io.StringIO()):
            history.scan_history(updates=updates)
        self.assertEqual(seen,{1:set(ids),2:set(ids)})
        self.assertTrue(any(full))

    def test_duplicate_input_updates_are_scanned_once(self):
        line=f'ref {"a"*40} ref {"b"*40}\n'
        self.assertEqual(history.pushed_updates([line,line]), [('a'*40,'b'*40)])

    def test_same_local_id_keeps_each_distinct_remote_exclusion(self):
        local, first, second = 'a'*40, 'b'*40, 'c'*40
        lines = [f'ref {local} ref {first}\n',f'ref {local} ref {second}\n',f'ref {local} ref {first}\n']
        expected = [(local,first),(local,second)]
        self.assertEqual(history.pushed_updates(lines),expected)
        with patch.object(history,'commit_exists',return_value=True):
            self.assertEqual(history.push_scopes(None,expected+[expected[0]]),
                             [(local,'^'+first),(local,'^'+second)])
