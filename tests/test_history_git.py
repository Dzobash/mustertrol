"""History regressions use real Git patches and the adapter's own log options."""
import shlex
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
