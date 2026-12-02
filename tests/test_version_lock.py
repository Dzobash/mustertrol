"""Development-only guard covers every fixed source, selection decision and SemVer order."""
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
        current = version_lock.check()
        self.assertTrue(version_lock.is_semver(current['template_version']))

    def fixture(self, root, version='0.1.0-dev.1'):
        (root / 'template/files').mkdir(parents=True)
        (root / 'template/files/tool').write_bytes(b'synthetic\n')
        (root / 'template/files/.gitignore').write_text('.env\n', encoding='utf-8')
        (root / 'template/files/mise.toml').write_text('[tools]\n', encoding='utf-8')
        data = dict(template_version=version, files=[dict(source='files/tool', target='tool',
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
                data['template_version'] = '0.1.0-dev.2'
                manifest.write_text(json.dumps(data), encoding='utf-8')
                version_lock.update(root)
                version_lock.check(root)

    def test_version_mismatch_fails_even_without_content_change(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = self.fixture(root)
            data['template_version'] = '0.1.0'
            (root / 'template/manifest.json').write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'differs from manifest version'):
                version_lock.check(root)
            version_lock.update(root)
            version_lock.check(root)

    def test_semver_lifecycle_and_legacy_transition(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = self.fixture(root, version='0.1.0-dev.1')
            # Simulate upgrading from the legacy codename lock on main.
            lock_path = root / 'template/version-lock.json'
            snapshot = version_lock.snapshot(root)
            legacy_lock = dict(
                schema_version=1,
                template_version='round-2t-v31',
                sha256=snapshot['sha256'],
                history=['round-2e-v1', 'round-2s-v1', 'round-2t-v31'],
            )
            lock_path.write_text(json.dumps(legacy_lock), encoding='utf-8')
            sequence = (
                '0.1.0-dev.1',
                '0.1.0-dev.2',
                '0.1.0-dev.9',
                '0.1.0-dev.10',
                '0.1.0',
                '0.1.1-dev.1',
                '0.1.1-dev.2',
                '0.2.0-dev.1',
                '0.2.0',
                '1.0.0-dev.1',
                '1.0.0',
            )
            manifest = root / 'template/manifest.json'
            for version in sequence:
                with self.subTest(version=version):
                    data['template_version'] = version
                    manifest.write_text(json.dumps(data), encoding='utf-8')
                    version_lock.update(root)
                    version_lock.check(root)
            final = json.loads(lock_path.read_text(encoding='utf-8'))
            self.assertEqual(
                final['history'],
                ['round-2e-v1', 'round-2s-v1', 'round-2t-v31', *sequence],
            )
            # Re-running update with unchanged version and unchanged content stays valid.
            version_lock.update(root)
            version_lock.check(root)

    def test_malformed_semver_and_leading_zeros_refuse(self):
        bad_versions = (
            'round-2t-v32',
            'v1',
            'v0.1.0',
            '0.1',
            '0.1.0.999',
            '1',
            '',
            ' 0.1.0',
            '0.1.0 ',
            '0.1.0\n',
            '01.0.0',
            '0.01.0',
            '0.1.00',
            '0.00.0',
            '0.1.0-dev.0',
            '0.1.0-dev.01',
            '0.1.0-dev',
            '0.1.0-dev.',
            '0.1.0-dev.-1',
            '0.1.0-dev.a',
            '0.1.0-dev.1.0',
            '0.1.0-alpha.1',
            '0.1.0-rc.1',
            '0.1.0+build.1',
            '0.1.0-dev.1+meta',
            '0.1.0-dev.\u0661',
            None,
            123,
            True,
            ['0.1.0'],
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = self.fixture(root)
            lock_path = root / 'template/version-lock.json'
            manifest = root / 'template/manifest.json'
            before = lock_path.read_bytes()
            for bad in bad_versions:
                with self.subTest(bad=bad):
                    data['template_version'] = bad
                    manifest.write_text(json.dumps(data), encoding='utf-8')
                    for action in (version_lock.snapshot, version_lock.check, version_lock.update):
                        with self.assertRaisesRegex(ValueError, 'SemVer'):
                            action(root)
                    self.assertEqual(lock_path.read_bytes(), before)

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
            data = self.fixture(root, version='0.1.0-dev.1')
            for version in ('0.1.0-dev.2', '0.1.0-dev.3'):
                data['template_version'] = version
                (root / 'template/manifest.json').write_text(json.dumps(data), encoding='utf-8')
                version_lock.update(root)
            locked = (root / 'template/version-lock.json').read_bytes()
            for version in ('0.1.0-dev.1', '0.1.0-dev.2'):
                data['template_version'] = version
                (root / 'template/manifest.json').write_text(json.dumps(data), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'already used'):
                    version_lock.update(root)
                self.assertEqual((root / 'template/version-lock.json').read_bytes(), locked)

    def test_going_backwards_is_refused(self):
        cases = (
            ('0.1.0-dev.3', '0.1.0-dev.2'),
            ('0.1.0-dev.10', '0.1.0-dev.9'),
            ('0.1.0', '0.1.0-dev.1'),
            ('0.1.0', '0.1.0-dev.99'),
            ('0.2.0-dev.1', '0.1.9'),
            ('0.2.0-dev.1', '0.1.9-dev.5'),
            ('0.2.0', '0.1.9'),
            ('1.0.0', '0.9.9'),
        )
        for current_ver, lower_ver in cases:
            with self.subTest(current=current_ver, target=lower_ver), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                data = self.fixture(root, version=current_ver)
                lock_path = root / 'template/version-lock.json'
                before = lock_path.read_bytes()
                data['template_version'] = lower_ver
                (root / 'template/manifest.json').write_text(json.dumps(data), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'not greater than'):
                    version_lock.update(root)
                self.assertEqual(lock_path.read_bytes(), before)

    def test_repository_history_includes_earlier_names(self):
        locked = json.loads((version_lock.ROOT / 'template/version-lock.json').read_text(encoding='utf-8'))
        for version in ('round-2r-v1', 'round-2s-v1', 'round-2t-v31'):
            self.assertIn(version, locked['history'])
        self.assertEqual(locked['history'][-1], locked['template_version'])
        self.assertTrue(version_lock.is_semver(locked['template_version']))

    def test_check_refuses_invalid_history_without_rewriting_lock(self):
        invalid_histories = (
            None,
            '0.1.0-dev.1',
            [1, '0.1.0-dev.1'],
            ['0.1.0-dev.1', '0.1.0-dev.1'],
            [],
            ['0.1.0-dev.2'],
            ['0.1.0-dev.1', '0.1.0-dev.2'],
            ['0.1.0-dev.2', '0.1.0-dev.1'],
            ['0.1.0', '0.1.0-dev.1'],
            ['0.1.0-dev.1', 'round-2t-v32'],
            ['v1', '0.1.0-dev.1'],
            ['round-2t-v31'],
        )
        for history in invalid_histories:
            with self.subTest(history=history), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                self.fixture(root, version='0.1.0-dev.1')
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

    def test_update_refuses_corrupted_history_without_rewriting_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = self.fixture(root, version='0.1.0-dev.2')
            path = root / 'template/version-lock.json'
            locked = json.loads(path.read_text(encoding='utf-8'))
            locked['history'] = ['0.1.0-dev.2', 'round-2t-v32']
            path.write_text(json.dumps(locked), encoding='utf-8')
            before = path.read_bytes()
            data['template_version'] = '0.1.0-dev.3'
            (root / 'template/manifest.json').write_text(json.dumps(data), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'template version history missing or invalid'):
                version_lock.update(root)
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
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.fixture(root)
            lock_path = root / 'template/version-lock.json'
            real_lock = root / 'real-lock.json'
            lock_path.rename(real_lock)
            lock_path.symlink_to(real_lock)
            with self.assertRaisesRegex(ValueError, 'template version lock missing'):
                version_lock.check(root)
            with self.assertRaisesRegex(ValueError, 'regular file'):
                version_lock.update(root)
