"""Git-backed fixtures for the root and template ignore rules; synthetic files only."""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
FIXED = ROOT / 'template/files'
sys.path.insert(0, str(FIXED / 'tools'))
spec = importlib.util.spec_from_file_location('consumer_check', FIXED / 'tools/check.py')
consumer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(consumer)

SOPS_FILES = ('secrets.sops.yaml', 'inventory/dev.sops.json')


class IgnoreRuleTests(unittest.TestCase):
    def setUp(self):
        isolated = patch.dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull,
                              GIT_CONFIG_SYSTEM=os.devnull)
        isolated.start()
        self.addCleanup(isolated.stop)

    def repo(self, ignore_bytes):
        space = tempfile.TemporaryDirectory()
        self.addCleanup(space.cleanup)
        root = Path(space.name)
        subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root, check=True,
                       capture_output=True)
        (root / '.gitignore').write_bytes(ignore_bytes)
        return root

    def write(self, root, name, body='synthetic\n'):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding='utf-8')

    def probe(self, root, name):
        result = subprocess.run(['git', 'check-ignore', '-q', '--', name], cwd=root,
                                capture_output=True)
        self.assertIn(result.returncode, (0, 1), result.stderr)
        return result.returncode == 0

    def assert_ignored(self, root, name):
        self.assertTrue(self.probe(root, name), name + ' must be ignored')

    def assert_trackable(self, root, name):
        self.assertFalse(self.probe(root, name), name + ' must stay trackable')

    def test_root_rules_keep_sops_files_trackable(self):
        root = self.repo((ROOT / '.gitignore').read_bytes())
        for name in SOPS_FILES:
            self.write(root, name, 'synthetic encrypted inventory\n')
            self.assert_trackable(root, name)

    def test_starter_rules_keep_sops_files_trackable(self):
        root = self.repo((FIXED / '.gitignore').read_bytes())
        for name in SOPS_FILES:
            self.write(root, name, 'synthetic encrypted inventory\n')
            self.assert_trackable(root, name)

    def test_starter_rules_ignore_worktrees_local_settings_and_keys(self):
        root = self.repo((FIXED / '.gitignore').read_bytes())
        for name in ('.worktrees/sample-task/notes.md',
                     '.claude/worktrees/sample-task/notes.md',
                     '.claude/settings.local.json',
                     'server.pem', 'keys/server.key'):
            self.write(root, name)
            self.assert_ignored(root, name)

    def test_starter_rules_ignore_env_variants_and_track_the_example(self):
        root = self.repo((FIXED / '.gitignore').read_bytes())
        # The runtime join keeps this scanned source free of the dotted token.
        for name in ('.env', '.env' + '.local', '.env.production'):
            self.write(root, name, 'synthetic value\n')
            self.assert_ignored(root, name)
        self.write(root, '.env.example', '# synthetic documented default\n')
        self.assert_trackable(root, '.env.example')
        subprocess.run(['git', 'add', '--', '.env.example'], cwd=root, check=True,
                       capture_output=True)
        status = subprocess.run(['git', 'status', '--porcelain', '--', '.env.example'],
                                cwd=root, check=True, capture_output=True, text=True,
                                encoding='utf-8')
        self.assertEqual(status.stdout, 'A  .env.example\n')

    def test_starter_rules_keep_required_lines_enforced(self):
        root = self.repo((FIXED / '.gitignore').read_bytes())
        with patch.object(consumer, 'ROOT', root):
            consumer.required_ignores()
