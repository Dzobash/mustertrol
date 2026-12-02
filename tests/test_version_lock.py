"""Development-only guard covers every fixed source and selection decision."""
import json
import stat
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import version_lock


class VersionLockTests(unittest.TestCase):
    def test_repository_lock_matches_manifest(self):
        version_lock.check()

    def fixture(self, root):
        (root / 'template/files').mkdir(parents=True)
        (root / 'template/files/tool').write_bytes(b'synthetic\n')
        (root / 'template/files/.gitignore').write_text('.env\n', encoding='utf-8')
        (root / 'template/files/mise.toml').write_text('[tools]\n', encoding='utf-8')
        data = dict(template_version='v1', files=[dict(source='files/tool', target='tool',
                    when=dict(ai_tools_contains='example-tool'))], tailored_files=['project.json', '.gitignore', 'mise.toml'])
        (root / 'template/manifest.json').write_text(json.dumps(data), encoding='utf-8')
        version_lock.update(root)
        return data

    def test_all_content_and_selection_changes_require_new_version(self):
        for kind in ('bytes', 'execute', 'source', 'target', 'condition', 'tailored', 'added', 'removed', 'ignore-starter', 'pin-starter'):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                data = self.fixture(root)
                source = root / 'template/files/tool'
                if kind == 'bytes':
                    source.write_bytes(b'changed\n')
                elif kind == 'execute':
                    source.chmod(source.stat().st_mode | stat.S_IXUSR)
                elif kind == 'source':
                    replacement = root / 'template/files/renamed'
                    replacement.write_bytes(source.read_bytes())
                    data['files'][0]['source'] = 'files/renamed'
                elif kind == 'target':
                    data['files'][0]['target'] = 'renamed'
                elif kind == 'condition':
                    data['files'][0]['when']['ai_tools_contains'] = 'different-tool'
                elif kind == 'tailored':
                    data['tailored_files'].append('README.md')
                elif kind == 'added':
                    data['files'].append(dict(source='files/tool', target='another'))
                elif kind == 'removed':
                    data['files'].clear()
                else:
                    name = '.gitignore' if kind == 'ignore-starter' else 'mise.toml'
                    (root / 'template/files' / name).write_text('changed\n', encoding='utf-8')
                manifest = root / 'template/manifest.json'
                manifest.write_text(json.dumps(data), encoding='utf-8')
                locked = (root / 'template/version-lock.json').read_bytes()
                for action in (version_lock.check, version_lock.update):
                    with self.assertRaisesRegex(ValueError, 'set a new template_version.*--update'):
                        action(root)
                    self.assertEqual((root / 'template/version-lock.json').read_bytes(), locked)
                data['template_version'] = 'v2'
                manifest.write_text(json.dumps(data), encoding='utf-8')
                version_lock.update(root)
                version_lock.check(root)

    def test_version_mismatch_fails_even_without_content_change(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = self.fixture(root)
            data['template_version'] = 'v2'
            (root / 'template/manifest.json').write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'differs from manifest version'):
                version_lock.check(root)
            version_lock.update(root)
            version_lock.check(root)

    def test_digest_is_canonical_and_non_executable_mode_is_not_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = self.fixture(root)
            (root / 'template/manifest.json').write_text(json.dumps(data, indent=4, sort_keys=True), encoding='utf-8')
            source = root / 'template/files/tool'
            source.chmod(0o600)
            version_lock.check(root)

    def test_source_escape_and_symlink_refuse(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = self.fixture(root)
            for value in ('../AGENTS.md', '/synthetic/absent', 'files/link'):
                data['files'][0]['source'] = value
                (root / 'template/manifest.json').write_text(json.dumps(data), encoding='utf-8')
                if value == 'files/link':
                    (root / 'template/files/link').symlink_to('tool')
                with self.assertRaisesRegex(ValueError, 'regular file'):
                    version_lock.snapshot(root)

    def test_old_version_names_cannot_be_reused(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = self.fixture(root)
            for version in ('v2', 'v3'):
                data['template_version'] = version
                (root / 'template/manifest.json').write_text(json.dumps(data), encoding='utf-8')
                version_lock.update(root)
            locked = (root / 'template/version-lock.json').read_bytes()
            for version in ('v1', 'v2'):
                data['template_version'] = version
                (root / 'template/manifest.json').write_text(json.dumps(data), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'already used'):
                    version_lock.update(root)
                self.assertEqual((root / 'template/version-lock.json').read_bytes(), locked)

    def test_repository_history_includes_earlier_names(self):
        locked = json.loads((version_lock.ROOT / 'template/version-lock.json').read_text(encoding='utf-8'))
        for version in ('round-2r-v1', 'round-2s-v1'):
            self.assertIn(version, locked['history'])

    def test_check_refuses_invalid_history_without_rewriting_lock(self):
        for history in (None, 'v1', [1, 'v1'], ['v1', 'v1'], [], ['v2']):
            with self.subTest(history=history), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.fixture(root)
                path = root / 'template/version-lock.json'
                locked = json.loads(path.read_text(encoding='utf-8'))
                if history is None:
                    del locked['history']
                else:
                    locked['history'] = history
                path.write_text(json.dumps(locked), encoding='utf-8')
                before = path.read_bytes()
                with self.assertRaisesRegex(ValueError, 'template version history missing or invalid'):
                    version_lock.check(root)
                self.assertEqual(path.read_bytes(), before)

    def test_symlinked_checkout_parent_is_allowed(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            root = base / 'real/repo'
            root.mkdir(parents=True)
            self.fixture(root)
            (base / 'linked').symlink_to('real', target_is_directory=True)
            version_lock.check(base / 'linked/repo')

    def test_starter_symlinks_and_template_symlinks_refuse(self):
        for name in ('.gitignore', 'mise.toml'):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.fixture(root)
                source = root / 'template/files' / name
                source.unlink()
                source.symlink_to('tool')
                with self.assertRaisesRegex(ValueError, 'regular file'):
                    version_lock.snapshot(root)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root)
            (root / 'template').rename(root / 'other')
            (root / 'template').symlink_to('other', target_is_directory=True)
            with self.assertRaisesRegex(ValueError, 'regular file'):
                version_lock.snapshot(root)
