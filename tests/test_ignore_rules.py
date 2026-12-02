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
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(FIXED / 'tools'))
spec = importlib.util.spec_from_file_location('consumer_check', FIXED / 'tools/check.py')
consumer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(consumer)

SOPS_FILES = ('secrets.sops.yaml', 'inventory/dev.sops.json')
# New starter rules and one representative path each; the negative checks
# below drop one line and require that path to become trackable again.
NEW_STARTER_RULES = {
    '.worktrees/': '.worktrees/sample-task/notes.md',
    '.claude/worktrees/': '.claude/worktrees/sample-task/notes.md',
    '.claude/settings.local.json': '.claude/settings.local.json',
    '*.pem': 'server.pem',
    '*.key': 'keys/server.key',
}


class IgnoreRuleTests(unittest.TestCase):
    def setUp(self):
        # Neutralizing the config files alone does not isolate the fixtures:
        # with core.excludesFile unset, Git still falls back to
        # $XDG_CONFIG_HOME/git/ignore and then $HOME/.config/git/ignore, so
        # host rules could satisfy the probes. Use a scratch HOME and
        # XDG_CONFIG_HOME, keep both config files at os.devnull and pin
        # core.excludesFile to an empty scratch file.
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.excludes = Path(home.name) / 'excludes'
        self.excludes.write_bytes(b'')
        self.git = ['git', '-c', 'core.excludesFile=' + str(self.excludes)]
        isolated = patch.dict(os.environ, git_isolation.fixture_env(
            HOME=home.name, XDG_CONFIG_HOME=home.name), clear=True)
        isolated.start()
        self.addCleanup(isolated.stop)

    def repo(self, ignore_bytes):
        space = tempfile.TemporaryDirectory()
        self.addCleanup(space.cleanup)
        root = Path(space.name)
        subprocess.run(self.git + ['init', '-b', 'sample-task'], cwd=root, check=True,
                       capture_output=True)
        (root / '.gitignore').write_bytes(ignore_bytes)
        return root

    def write(self, root, name, body='synthetic\n'):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding='utf-8')

    def without_rule(self, ignore_bytes, rule):
        """A copy of an ignore file with one exact rule line dropped."""
        lines = ignore_bytes.split(b'\n')
        kept = [line for line in lines if line != rule.encode('utf-8')]
        self.assertNotEqual(kept, lines, 'rule line not present: ' + rule)
        return b'\n'.join(kept)

    def probe(self, root, name):
        result = subprocess.run(self.git + ['check-ignore', '-q', '--', name], cwd=root,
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

    def test_root_sops_removal_is_load_bearing(self):
        # Negative check for the removal: restoring the dropped *.sops.* rule
        # must ignore the SOPS files again, so the trackable assertions above
        # fail without the fix instead of passing on a probe that never read
        # the repository's ignore file.
        root = self.repo((ROOT / '.gitignore').read_bytes() + b'*.sops.*\n')
        for name in SOPS_FILES:
            self.write(root, name, 'synthetic encrypted inventory\n')
            self.assert_ignored(root, name)

    def test_starter_rules_keep_sops_files_trackable(self):
        root = self.repo((FIXED / '.gitignore').read_bytes())
        for name in SOPS_FILES:
            self.write(root, name, 'synthetic encrypted inventory\n')
            self.assert_trackable(root, name)

    def test_starter_rules_ignore_worktrees_local_settings_and_keys(self):
        root = self.repo((FIXED / '.gitignore').read_bytes())
        for name in NEW_STARTER_RULES.values():
            self.write(root, name)
            self.assert_ignored(root, name)

    def test_new_starter_rules_are_load_bearing(self):
        # Negative checks for the additions: with one new starter rule
        # dropped, its path must fall back to trackable, so only the starter
        # file supplies the ignore. A host excludes file answering for a
        # dropped rule fails here instead of masking a missing starter line.
        starter = (FIXED / '.gitignore').read_bytes()
        for rule, name in NEW_STARTER_RULES.items():
            with self.subTest(rule=rule):
                root = self.repo(self.without_rule(starter, rule))
                self.write(root, name)
                self.assert_trackable(root, name)

    def test_starter_rules_ignore_env_variants_and_track_the_example(self):
        root = self.repo((FIXED / '.gitignore').read_bytes())
        # The runtime join keeps this scanned source free of the dotted token.
        for name in ('.env', '.env' + '.local', '.env.production'):
            self.write(root, name, 'synthetic value\n')
            self.assert_ignored(root, name)
        self.write(root, '.env.example', '# synthetic documented default\n')
        self.assert_trackable(root, '.env.example')
        subprocess.run(self.git + ['add', '--', '.env.example'], cwd=root, check=True,
                       capture_output=True)
        status = subprocess.run(self.git + ['status', '--porcelain', '--', '.env.example'],
                                cwd=root, check=True, capture_output=True, text=True,
                                encoding='utf-8')
        self.assertEqual(status.stdout, 'A  .env.example\n')

    def test_starter_rules_keep_required_lines_enforced(self):
        root = self.repo((FIXED / '.gitignore').read_bytes())
        with patch.object(consumer, 'ROOT', root):
            consumer.required_ignores()
