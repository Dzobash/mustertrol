"""Legacy routes must not be accidentally restored or copied to consumers."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WithdrawalTests(unittest.TestCase):
    def test_obsolete_generator_and_hook_framework_files_are_absent(self):
        for name in ('mustertrol', 'Containerfile', '.dockerignore', 'requirements.lock',
                     '.pre-commit-config.yaml', 'copier.yml', 'copier.yaml',
                     'docs/how-to/template-updates.md', 'docs/reference/round-2-status.md'):
            self.assertFalse((ROOT / name).exists(), name)
        pins = (ROOT / 'mise.toml').read_text(encoding='utf-8')
        self.assertNotIn('copier =', pins)
        self.assertNotIn('pre-commit =', pins)
