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
        data = dict(template_version='v1', files=[dict(source='files/tool', target='tool',
                    when=dict(ai_tools_contains='example-tool'))], tailored_files=['project.json'])
        (root / 'template/manifest.json').write_text(json.dumps(data))
        version_lock.update(root)
        return data

    def test_all_content_and_selection_changes_require_new_version(self):
        for kind in ('bytes', 'execute', 'source', 'target', 'condition', 'tailored', 'added', 'removed'):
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
                else:
                    data['files'].clear()
                manifest = root / 'template/manifest.json'
                manifest.write_text(json.dumps(data))
                locked = (root / 'template/version-lock.json').read_bytes()
                for action in (version_lock.check, version_lock.update):
                    with self.assertRaisesRegex(ValueError, 'set a new template_version.*--update'):
                        action(root)
                    self.assertEqual((root / 'template/version-lock.json').read_bytes(), locked)
                data['template_version'] = 'v2'
                manifest.write_text(json.dumps(data))
                version_lock.update(root)
                version_lock.check(root)

    def test_version_mismatch_fails_even_without_content_change(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = self.fixture(root)
            data['template_version'] = 'v2'
            (root / 'template/manifest.json').write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, 'differs from manifest version'):
                version_lock.check(root)
            version_lock.update(root)
            version_lock.check(root)

    def test_digest_is_canonical_and_non_executable_mode_is_not_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = self.fixture(root)
            (root / 'template/manifest.json').write_text(json.dumps(data, indent=4, sort_keys=True))
            source = root / 'template/files/tool'
            source.chmod(0o600)
            version_lock.check(root)

    def test_source_escape_and_symlink_refuse(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = self.fixture(root)
            for value in ('../AGENTS.md', '/synthetic/absent', 'files/link'):
                data['files'][0]['source'] = value
                (root / 'template/manifest.json').write_text(json.dumps(data))
                if value == 'files/link':
                    (root / 'template/files/link').symlink_to('tool')
                with self.assertRaisesRegex(ValueError, 'regular file'):
                    version_lock.snapshot(root)
