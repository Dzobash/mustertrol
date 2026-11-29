"""Synthetic gate and cleanup checks; no real media or personal rules."""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import strip_metadata as sm
from files import source_files
from test_metadata_documents import synthetic_png, minimal_pdf_pages


class MetadataGateTests(unittest.TestCase):
    def setUp(self):
        self.space = tempfile.TemporaryDirectory()
        self.addCleanup(self.space.cleanup)
        self.root = Path(self.space.name)
        self.image = self.root / 'picture.png'
        self.image.write_bytes(synthetic_png(True))

    def output(self, config=None, files=None):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            try:
                sm.check(self.root, files or [self.image], config or {})
            except ValueError:
                return stream.getvalue(), False
        return stream.getvalue(), True

    def test_reports_places_and_cleanup_without_values(self):
        output, passed = self.output()
        self.assertFalse(passed)
        self.assertIn('FAIL metadata: picture.png: author (PNG tEXt)', output)
        self.assertIn('make strip-metadata FILE=picture.png', output)
        self.assertNotIn('Example User', output)

    def test_real_inventory_includes_tracked_untracked_and_git_binary(self):
        subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=self.root, check=True, capture_output=True)
        (self.root / '.gitignore').write_text('ignored.png\n')
        subprocess.run(['git', 'add', 'picture.png'], cwd=self.root, check=True, capture_output=True)
        (self.root / 'untracked.png').write_bytes(synthetic_png(True))
        (self.root / 'ignored.png').write_bytes(synthetic_png(True))
        self.assertIn(b'\0', self.image.read_bytes()[:8000])
        output, passed = self.output(files=source_files(self.root))
        self.assertFalse(passed)
        self.assertIn('FAIL metadata: picture.png:', output)
        self.assertIn('FAIL metadata: untracked.png:', output)
        self.assertNotIn('ignored.png', output)

    def test_exact_accepted_adr_is_required_and_warns_each_run(self):
        adr = self.root / 'docs/adr/0001-media.md'
        adr.parent.mkdir(parents=True)
        config = dict(metadata_files=['picture.png'], metadata_adr='docs/adr/0001-media.md')
        for body in ('Status: Proposed\n`picture.png`\n', 'Status: Accepted\n`other.png`\n'):
            adr.write_text(body)
            self.assertFalse(self.output(config)[1])
        adr.write_text('Status: Accepted (owner)\n`picture.png`\n')
        for _ in range(2):
            output, passed = self.output(config)
            self.assertTrue(passed)
            self.assertIn('WARN metadata: picture.png: exempt', output)
        other = self.root / 'other.png'
        other.write_bytes(self.image.read_bytes())
        self.assertFalse(self.output(config, files=[other])[1])
        adr.unlink()
        adr.symlink_to(self.image)
        with self.assertRaisesRegex(ValueError, 'symlinks'):
            sm.check(self.root, [self.image], config)

    def test_fields_refuse_invalid_types_and_paths_in_gate_and_policy(self):
        spec = importlib.util.spec_from_file_location('metadata_policy', ROOT / 'template/files/tools/policy.py')
        policy = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(policy)
        base = json.loads((ROOT / 'examples/integer-total/project.json').read_text())
        for config in (dict(metadata_files='picture.png'), dict(metadata_files=[None]),
                       dict(metadata_files=['../picture.png']), dict(metadata_files=['./picture.png']),
                       dict(metadata_files=['*.png']), dict(metadata_files=['/picture.png']),
                       dict(metadata_files=['a', 'a']), dict(metadata_files=['a']),
                       dict(metadata_files=['a'], metadata_adr=42), dict(metadata_adr='docs/adr/a.md')):
            with self.subTest(config=config):
                with self.assertRaises(ValueError):
                    sm.metadata_paths(config)
                with self.assertRaises(ValueError):
                    policy.validate(dict(base, **config))

    def test_document_content_wins_over_image_extension(self):
        from test_metadata_documents import full_docx
        data = full_docx()
        rows = sm.findings('renamed.png', data)
        self.assertTrue(rows)
        self.assertFalse(any(kind == 'unreadable' for _, kind, _ in rows))
        self.assertFalse(any(kind not in {'comment', 'tracked-change'}
                             for _, kind, _ in sm.findings('renamed.png', sm.clean_bytes('renamed.png', data))))

    def test_pdf_warns_and_gives_export_remedy(self):
        path = self.root / 'example.pdf'
        path.write_bytes(minimal_pdf_pages(trailer=b'/Info 4 0 R ', extra_objects=[
            (4, b'<< /CreationDate (D:20261129000000Z) >>')]))
        output, passed = self.output(files=[path])
        self.assertTrue(passed)
        self.assertIn('WARN metadata:', output)
        self.assertIn('export a clean copy', output)
        self.assertNotIn('strip-metadata FILE=', output)
        self.assertNotIn('20261129', output)

    def test_document_comments_need_manual_resolution(self):
        from test_metadata_documents import full_docx
        path = self.root / 'example.docx'
        path.write_bytes(full_docx())
        output, passed = self.output(files=[path])
        self.assertFalse(passed)
        self.assertIn('make strip-metadata FILE=example.docx', output)
        self.assertIn('resolve the comments or changes in the program', output)

    def test_fixed_and_development_gates_call_metadata_with_full_inventory(self):
        for prefix in ('', 'template/files/', 'examples/integer-total/'):
            text = (ROOT / prefix / 'tools/check.py').read_text()
            self.assertIn('metadata_check(ROOT, files, config)', text)
        from test_check import consumer
        with patch.object(consumer, 'ROOT', self.root), patch.object(consumer, 'source_files', return_value=[self.image]), \
                patch.object(consumer, 'validate'), patch.object(consumer, 'required_ignores'), \
                patch.object(consumer, 'structure'), patch.object(consumer, 'instruction_check'), \
                patch.object(consumer, 'pattern_path'), patch.object(consumer, 'scan'), \
                patch.object(consumer, 'history') as history:
            (self.root / 'project.json').write_text('{"maturity":1,"visibility":"private"}')
            with self.assertRaisesRegex(ValueError, 'metadata findings'):
                consumer.main()
            history.assert_not_called()


class MetadataCleanupTests(unittest.TestCase):
    setUp = MetadataGateTests.setUp
    def test_cleanup_backs_up_original_rechecks_and_is_idempotent(self):
        original = self.image.read_bytes()
        self.image.chmod(0o640)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            sm.strip_file(self.root, 'picture.png')
            sm.strip_file(self.root, 'picture.png')
        self.assertEqual(self.image.read_bytes(), synthetic_png())
        self.assertEqual(self.image.stat().st_mode & 0o777, 0o640)
        backups = list((self.root / '.tmp/metadata-backup').glob('*/original'))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_bytes(), original)
        self.assertEqual(backups[0].stat().st_mode & 0o777, 0o600)
        self.assertEqual(output.getvalue(), 'Removed metadata: author\nRemoved metadata: none\n')

    def test_refuses_outside_symlinks_parents_and_nonregular_files(self):
        (self.root / 'linked.png').symlink_to(self.image)
        (self.root / 'linked-dir').symlink_to(self.root, target_is_directory=True)
        os.mkfifo(self.root / 'fifo.png')
        for name in ('../outside.png', '/outside.png', 'linked.png', 'linked-dir/picture.png', '.', 'fifo.png'):
            with self.subTest(name=name), self.assertRaises((ValueError, OSError)):
                sm.strip_file(self.root, name)
        self.assertFalse((self.root / '.tmp').exists())

    def test_invalid_image_and_pdf_never_write(self):
        for data in (b'\x89PNG\r\n\x1a\ninvalid', minimal_pdf_pages()):
            self.image.write_bytes(data)
            with self.assertRaises(ValueError):
                sm.strip_file(self.root, self.image)
            self.assertEqual(self.image.read_bytes(), data)
        self.assertFalse((self.root / '.tmp').exists())

    def test_backup_symlinks_are_refused(self):
        (self.root / '.tmp').symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'symlinks'):
            sm.strip_file(self.root, self.image)
        self.assertEqual(self.image.read_bytes(), synthetic_png(True))

    def test_replace_failure_keeps_original_and_backup_and_removes_temporary(self):
        with patch.object(sm.os, 'replace', side_effect=OSError('synthetic failure')):
            with self.assertRaises(OSError):
                sm.strip_file(self.root, self.image)
        self.assertEqual(self.image.read_bytes(), synthetic_png(True))
        self.assertEqual(len(list((self.root / '.tmp/metadata-backup').glob('*/original'))), 1)
        self.assertFalse(list(self.root.glob('.metadata-*')))

    def test_copies_are_equal_and_make_treats_filename_as_literal(self):
        for prefix in ('template/files/', 'examples/integer-total/'):
            self.assertEqual((ROOT / 'tools/strip_metadata.py').read_bytes(),
                             (ROOT / prefix / 'tools/strip_metadata.py').read_bytes())
        (self.root / 'tools').mkdir()
        (self.root / 'tools/strip_metadata.py').write_text('import sys\nprint(sys.argv[1:])\n')
        (self.root / 'Makefile').write_bytes((ROOT / 'template/files/Makefile').read_bytes())
        result = subprocess.run(['make', 'strip-metadata', 'FILE=$(shell touch unsafe)'],
                                cwd=self.root, check=True, capture_output=True, text=True)
        self.assertIn('$(shell touch unsafe)', result.stdout)
        self.assertFalse((self.root / 'unsafe').exists())
