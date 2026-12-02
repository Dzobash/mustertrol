"""Synthetic gate and cleanup checks; no real media or personal rules."""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(ROOT / 'tools'))
import strip_metadata as sm
from files import source_files
from test_metadata_documents import synthetic_png, minimal_pdf_pages
from history_fixtures import HistoryRepository

sm_git = sm.git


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
        (self.root / '.gitignore').write_text('ignored.png\n', encoding='utf-8')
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
            adr.write_text(body, encoding='utf-8')
            self.assertFalse(self.output(config)[1])
        adr.write_text('Status: Accepted (owner)\n`picture.png`\n', encoding='utf-8')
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
        base = json.loads((ROOT / 'examples/integer-total/project.json').read_text(encoding='utf-8'))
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

    def test_published_blobs_refuse_invalid_entries_in_gate_and_policy(self):
        spec = importlib.util.spec_from_file_location('blob_policy', ROOT / 'template/files/tools/policy.py')
        policy = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(policy)
        base = json.loads((ROOT / 'examples/integer-total/project.json').read_text(encoding='utf-8'))
        blob, adr = 'a' * 40, 'docs/adr/0052-published.md'
        good = dict(published_blobs=[dict(path='a.txt', blob=blob)], published_blobs_adr=adr)
        self.assertEqual(policy.published_blobs(good), ([('a.txt', blob)], adr))
        self.assertEqual(policy.published_blobs({}), ([], None))
        policy.validate(dict(base, **good))
        entry = dict(path='a.txt', blob=blob)
        for config in (dict(published_blobs='a.txt'), dict(published_blobs=[blob]),
                       dict(published_blobs=[dict(path='a.txt')]),
                       dict(published_blobs=[dict(entry, note='x')]),
                       dict(published_blobs=[dict(entry, path='../a.txt')]),
                       dict(published_blobs=[dict(entry, path='*.txt')]),
                       dict(published_blobs=[dict(entry, blob='A' * 40)]),
                       dict(published_blobs=[dict(entry, blob='a' * 39)]),
                       dict(published_blobs=[dict(entry, blob='a' * 40 + '\n')]),
                       dict(published_blobs=[entry, entry]),
                       dict(published_blobs=[entry]),
                       dict(published_blobs=[entry], published_blobs_adr='notes/0052.md'),
                       dict(published_blobs=[entry], published_blobs_adr='docs/adr/../x.md'),
                       dict(published_blobs_adr=adr)):
            config.setdefault('published_blobs_adr', adr if config.get('published_blobs') not in (None, [entry]) else None)
            with self.subTest(config=config):
                with self.assertRaises(ValueError):
                    policy.published_blobs(config)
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
        subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=self.root,
                       check=True, capture_output=True)
        for prefix in ('', 'template/files/', 'examples/integer-total/'):
            text = (ROOT / prefix / 'tools/check.py').read_text(encoding='utf-8')
            self.assertIn('metadata_check(ROOT, files, config, index=not pre_push)', text)
        from test_check import consumer
        with patch.object(consumer, 'ROOT', self.root), patch.object(consumer, 'source_files', return_value=[self.image]), \
                patch.object(consumer, 'validate'), patch.object(consumer, 'required_ignores'), \
                patch.object(consumer, 'structure'), patch.object(consumer, 'instruction_check'), \
                patch.object(consumer, 'pattern_path'), patch.object(consumer, 'scan'), \
                patch.object(consumer, 'history') as history:
            (self.root / 'project.json').write_text('{"maturity":1,"visibility":"private"}', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'metadata findings'):
                consumer.main()
            history.assert_not_called()

    def test_gate_parses_each_version_once_and_never_trial_strips(self):
        with patch.object(sm, 'findings', wraps=sm.findings) as parse, \
                patch.object(sm, 'clean_bytes', side_effect=AssertionError('trial cleanup')):
            output, passed = self.output(files=[self.image, self.image])
        self.assertFalse(passed)
        self.assertEqual(parse.call_count, 1)

    def test_pdf_cleanup_prints_fixed_remedy_without_exception_values(self):
        path = self.root / 'example.pdf'
        path.write_bytes(minimal_pdf_pages())
        output = io.StringIO()
        with patch.object(sm, '__file__', str(self.root / 'tools/strip_metadata.py')), \
                patch.object(sys, 'argv', ['strip_metadata.py', 'example.pdf']), \
                contextlib.redirect_stdout(output):
            self.assertEqual(sm.main(), 1)
        self.assertEqual(output.getvalue(), 'export a clean copy from your PDF program\n')
        self.assertEqual(path.read_bytes(), minimal_pdf_pages())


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
        self.assertEqual(output.getvalue(), 'Removed metadata: author\n'
                         'run `git add picture.png` to stage the cleaned file\nRemoved metadata: none\n')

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
            for name in ('strip_metadata.py', 'policy.py'):
                self.assertEqual((ROOT / 'tools' / name).read_bytes(),
                                 (ROOT / prefix / 'tools' / name).read_bytes())
        (self.root / 'tools').mkdir()
        (self.root / 'tools/strip_metadata.py').write_text('import sys\nprint(sys.argv[1:])\n', encoding='utf-8')
        (self.root / 'Makefile').write_bytes((ROOT / 'template/files/Makefile').read_bytes())
        result = subprocess.run(['make', 'strip-metadata', 'FILE=$(shell touch unsafe)'],
                                cwd=self.root, check=True, capture_output=True, encoding='utf-8')
        self.assertIn('$(shell touch unsafe)', result.stdout)
        self.assertFalse((self.root / 'unsafe').exists())


class MetadataGitTests(HistoryRepository, unittest.TestCase):
    def setUp(self):
        # Clean the process environment before the fixture's first commit.
        environment = patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        for key in ('GIT_PROXY_COMMAND', 'GIT_SSH_COMMAND', 'GIT_SSH', 'GIT_CONFIG_PARAMETERS',
                    'GIT_CONFIG_COUNT', 'GIT_CONFIG', 'GIT_NAMESPACE'):
            os.environ.pop(key, None)
        super().setUp()
        # Keep the machine's global and system Git config out of the tests.
        os.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')
        for key in ('GIT_PROXY_COMMAND', 'GIT_SSH_COMMAND', 'GIT_SSH', 'GIT_CONFIG_PARAMETERS',
                    'GIT_CONFIG_COUNT', 'GIT_CONFIG', 'GIT_NAMESPACE'):
            os.environ.pop(key, None)
            self.env.pop(key, None)
        self.env['GIT_CONFIG_COUNT'] = '0'
        self.image = self.repo / 'picture.png'
        self.image.write_bytes(synthetic_png(True))

    def check(self, *, updates=None):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            if updates is None:
                sm.check(self.repo, [self.image] if self.image.exists() else [], {}, index=True)
            else:
                sm.report(sm.blobs(self.repo, sm.pushed_entries(self.repo, updates), 'pushed blob'), [])
        return output.getvalue()

    def install_check_probe(self):
        (self.repo / 'tools/check.py').write_text(
            'import sys\nfrom pathlib import Path\n'
            'Path("check-ran").touch()\nassert sys.argv[1:] == ["--pre-push"]\n',
            encoding='utf-8')

    def test_real_commit_refuses_dirty_index_after_worktree_cleanup(self):
        shutil.copytree(ROOT / 'template/files/tools', self.repo / 'tools')
        hooks = self.repo / '.githooks'
        hooks.mkdir()
        shutil.copy2(ROOT / 'template/files/.githooks/pre-commit', hooks / 'pre-commit')
        self.git('config', '--local', 'core.hooksPath', '.githooks')
        (self.repo / '.gitignore').write_text('.tmp/\n__pycache__/\n', encoding='utf-8')
        (self.repo / 'Makefile').write_text('check:\n\tpython3 -c "from pathlib import Path; '
            'import sys; sys.path.insert(0, \'tools\'); from strip_metadata import check; '
            'from files import source_files; check(Path.cwd(), source_files(Path.cwd()), {}, index=True)"\n', encoding='utf-8')
        self.git('add', 'picture.png')
        with contextlib.redirect_stdout(io.StringIO()):
            sm.strip_file(self.repo, 'picture.png')
        result = self.git('commit', '-m', 'test: synthetic staged image', check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('FAIL metadata: picture.png: author (PNG tEXt) [index]', result.stdout + result.stderr)
        self.assertEqual(self.image.read_bytes(), synthetic_png())
        self.git('add', 'picture.png')
        result = self.git('commit', '-m', 'test: synthetic cleaned image', check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_staged_deleted_worktree_file_is_still_checked(self):
        self.git('add', 'picture.png')
        self.image.unlink()
        with self.assertRaisesRegex(ValueError, 'metadata findings'):
            self.check()

    def test_identical_worktree_and_index_are_parsed_once(self):
        self.image.write_bytes(synthetic_png())
        self.git('add', 'picture.png')
        with patch.object(sm, 'findings', wraps=sm.findings) as parse:
            self.check()
        self.assertEqual(sum(call.args[0] == 'picture.png' for call in parse.call_args_list), 1)

    def test_temporary_commit_index_is_honored(self):
        self.git('add', 'picture.png')
        index = self.base / 'temporary-index'
        index.write_bytes((self.repo / '.git/index').read_bytes())
        self.git('reset', '--', 'picture.png')
        with patch.dict(os.environ, GIT_INDEX_FILE=str(index)), \
                self.assertRaisesRegex(ValueError, 'metadata findings'):
            sm.check(self.repo, [], {}, index=True)

    def test_dirty_pushed_blob_survives_cleanup_and_deletion_in_later_commit(self):
        remote = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: synthetic dirty image')
        dirty = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('rm', 'picture.png')
        self.git('commit', '-m', 'test: remove synthetic image')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        with self.assertRaisesRegex(ValueError, 'metadata findings'):
            self.check(updates=[(pushed, remote)])
        self.assertEqual(self.check(updates=[(pushed, dirty)]), '')

    def test_push_ranges_do_not_exclude_another_updates_dirty_blob(self):
        remote = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: synthetic dirty image')
        dirty = self.git('rev-parse', 'HEAD').stdout.strip()
        self.image.write_bytes(synthetic_png())
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: clean synthetic image')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        with self.assertRaisesRegex(ValueError, 'metadata findings'):
            self.check(updates=[(pushed, dirty), (dirty, remote)])

    def test_new_ref_scans_unreferenced_pushed_blob_and_overlapping_ranges_once(self):
        remote = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: synthetic dirty image')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('reset', '--hard', remote)
        with patch.object(sm, 'findings', wraps=sm.findings) as parse, \
                self.assertRaisesRegex(ValueError, 'metadata findings'):
            self.check(updates=[(pushed, '0' * 40), (pushed, remote)])
        self.assertEqual(sum(call.args[0] == 'picture.png' for call in parse.call_args_list), 1)

    def test_pre_push_hook_blocks_dirty_blob_before_make_with_scanner_double(self):
        remote = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: synthetic dirty image')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        self.image.write_bytes(synthetic_png())
        shutil.copytree(ROOT / 'template/files/tools', self.repo / 'tools')
        tool = self.repo / '.tools/betterleaks/betterleaks'
        tool.parent.mkdir(parents=True)
        tool.write_text('#!/usr/bin/env python3\nimport sys\n'
                        'print("betterleaks version 1.10.1" if sys.argv[1:] == ["--version"] else "[]")\n', encoding='utf-8')
        tool.chmod(0o700)
        (self.repo / 'project.json').write_text('{}\n', encoding='utf-8')
        self.install_check_probe()
        result = subprocess.run([str(ROOT / 'template/files/.githooks/pre-push')],
                                cwd=self.repo, env=self.env, encoding='utf-8', capture_output=True,
                                input=f'refs/heads/task {pushed} refs/heads/task {remote}\n')
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('FAIL metadata: picture.png: author (PNG tEXt) [pushed blob]', result.stdout)
        self.assertFalse((self.repo / 'check-ran').exists())

    def bare(self, name, commit=None):
        """A local bare repository as a push target, optionally holding commit."""
        path = self.base / f'{name}.git'
        subprocess.run(['git', 'init', '-q', '--bare', str(path)], env=self.env, check=True)
        if commit:
            self.git('push', '-q', str(path), f'{commit}:refs/heads/main')
        return str(path)

    def test_new_branch_checks_every_commit_even_ones_the_target_advertises(self):
        # A target can advertise a tip whose older history it lacks (a shallow
        # repository), so nothing local or advertised exempts a commit.
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: synthetic dirty image')
        dirty = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('remote', 'add', 'origin', self.bare('origin', dirty))
        self.git('fetch', '-q', 'origin')
        self.image.write_bytes(synthetic_png())
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: clean synthetic image')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        with self.assertRaisesRegex(ValueError, 'metadata findings'):
            self.check(updates=[(pushed, '0' * 40)])
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(ValueError):
            sm.report(sm.blobs(self.repo, sm.pushed_entries(self.repo, [(pushed, '0' * 40)]), 'pushed blob'),
                      [], self.repo)
        self.assertIn('exact-path exemption', output.getvalue())

    def test_set_url_to_a_new_target_does_not_trust_old_tracking_refs(self):
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: synthetic dirty image')
        dirty = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('remote', 'add', 'origin', self.bare('private', dirty))
        self.git('fetch', '-q', 'origin')
        self.image.write_bytes(synthetic_png())
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: clean synthetic image')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        # The usual way to go public: point origin at a new, empty repository.
        public = self.bare('public')
        self.git('remote', 'set-url', 'origin', public)
        with self.assertRaisesRegex(ValueError, 'metadata findings'):
            self.check(updates=[(pushed, '0' * 40)])

    def test_control_and_undecodable_names_are_escaped_and_still_checked(self):
        remote = self.git('rev-parse', 'HEAD').stdout.strip()
        tricky = os.fsdecode(b'x\nPASS: fine\xff.txt')
        (self.repo / tricky).write_text('server = 10.' + '23.45.67\n', encoding='utf-8')
        self.git('add', '--', tricky)
        self.git('commit', '-m', 'test: synthetic tricky name')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaisesRegex(ValueError, 'tier-3'):
            sm.tier3_pushed(self.repo, list(sm.pushed_entries(self.repo, [(pushed, remote)])),
                            {'visibility': 'public'})
        self.assertIn('FAIL tier 3: x\\u000aPASS: fine\\xff.txt (value redacted) [pushed blob]', output.getvalue())
        self.assertFalse(any(line.startswith('PASS') for line in output.getvalue().splitlines()))

    def test_truncated_log_output_fails_closed(self):
        remote = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: synthetic dirty image')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        real = sm.git(self.repo, 'log', '--format=%H', '--reverse', '--raw', '-z', '--no-abbrev',
                      '--no-renames', '--root', pushed, '^' + remote, '--')
        for broken in (real[:-1], real[:real.rindex(b'\0', 0, len(real) - 1) + 1], real[real.index(b'\0') + 1:]):
            with self.subTest(broken=broken[-12:]), \
                    patch.object(sm, 'git', side_effect=lambda *a, **k: broken if 'log' in a else sm_git(*a, **k)), \
                    self.assertRaisesRegex(ValueError, 'NOT RUN'):
                list(sm.pushed_entries(self.repo, [(pushed, remote)]))

    def test_tier3_fix_line_follows_its_own_finding(self):
        remote = self.git('rev-parse', 'HEAD').stdout.strip()
        commits = []
        for name in ('a.txt', 'b.txt'):
            (self.repo / name).write_text('server = 10.' + '23.45.67\n', encoding='utf-8')
            self.git('add', name)
            self.git('commit', '-m', 'test: synthetic inventory')
            commits.append(self.git('rev-parse', 'HEAD').stdout.strip())
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(ValueError):
            sm.tier3_pushed(self.repo, list(sm.pushed_entries(self.repo, [(commits[-1], remote)])),
                            {'visibility': 'public'})
        lines = output.getvalue().splitlines()
        for name, commit in zip(('a.txt', 'b.txt'), commits):
            at = lines.index(f'FAIL tier 3: {name} (value redacted) [pushed blob]')
            self.assertIn(f'{name} gets this version in commit {commit[:12]},', lines[at + 1])

    def test_every_commit_that_reintroduces_a_dirty_version_is_named(self):
        remote = self.git('rev-parse', 'HEAD').stdout.strip()
        added = []
        for _ in range(2):
            self.image.write_bytes(synthetic_png(True))
            self.git('add', 'picture.png')
            self.git('commit', '-m', 'test: synthetic dirty image')
            added.append(self.git('rev-parse', 'HEAD').stdout.strip())
            self.git('rm', '-q', 'picture.png')
            self.git('commit', '-m', 'test: remove synthetic image')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(ValueError):
            sm.report(sm.blobs(self.repo, sm.pushed_entries(self.repo, [(pushed, remote)]), 'pushed blob'), [])
        self.assertIn(f'commit {added[0][:12]}, {added[1][:12]},', output.getvalue())

    def test_fix_line_names_the_commit_that_added_the_dirty_blob(self):
        remote = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: synthetic dirty image')
        dirty = self.git('rev-parse', 'HEAD').stdout.strip()
        (self.repo / 'other.txt').write_text('later\n', encoding='utf-8')
        self.git('add', 'other.txt')
        self.git('commit', '-m', 'test: later change')
        self.image.write_bytes(synthetic_png())
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: clean synthetic image')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaises(ValueError):
            sm.report(sm.blobs(self.repo, sm.pushed_entries(self.repo, [(pushed, remote)]), 'pushed blob'),
                      [], self.repo)
        self.assertIn(f'picture.png gets this version in commit {dirty[:12]},', output.getvalue())
        self.assertIn('later cleanup commit does not help', output.getvalue())
        self.assertNotIn('amend or add a commit', output.getvalue())

    def test_pushed_tier3_value_removed_later_still_blocks_public_push(self):
        remote = self.git('rev-parse', 'HEAD').stdout.strip()
        (self.repo / 'inventory.txt').write_text('server = 10.' + '23.45.67\n', encoding='utf-8')
        self.git('add', 'inventory.txt')
        self.git('commit', '-m', 'test: synthetic inventory')
        bad = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('rm', 'inventory.txt')
        self.git('commit', '-m', 'test: remove synthetic inventory')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        entries = list(sm.pushed_entries(self.repo, [(pushed, remote)]))
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaisesRegex(ValueError, 'tier-3'):
            sm.tier3_pushed(self.repo, entries, {'visibility': 'public'})
        self.assertIn('FAIL tier 3: inventory.txt (value redacted) [pushed blob]', output.getvalue())
        self.assertIn(f'inventory.txt gets this version in commit {bad[:12]},', output.getvalue())
        self.assertNotIn('10.23', output.getvalue())
        # Unknown visibility is treated as public; private warns only.
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
            sm.tier3_pushed(self.repo, entries, {})
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            sm.tier3_pushed(self.repo, entries, {'visibility': 'private'})
        self.assertIn('WARNING tier 3: inventory.txt', output.getvalue())
        # An exact path accepted by an ADR stays exempt in history too.
        (self.repo / 'decision.md').write_text('Status: Accepted\nAccept `inventory.txt`.\n', encoding='utf-8')
        with contextlib.redirect_stdout(io.StringIO()):
            sm.tier3_pushed(self.repo, entries, {'visibility': 'public', 'tier3_files': ['inventory.txt'],
                                                 'tier3_adr': 'decision.md'})

    def test_pre_push_hook_checks_every_commit_of_a_new_branch_for_any_remote(self):
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: synthetic dirty image')
        dirty = self.git('rev-parse', 'HEAD').stdout.strip()
        self.image.write_bytes(synthetic_png())
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: clean synthetic image')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        urls = {'backup': self.bare('backup', dirty), 'public': self.bare('public')}
        for name, url in urls.items():
            self.git('remote', 'add', name, url)
        self.git('fetch', '-q', 'backup')
        shutil.copytree(ROOT / 'template/files/tools', self.repo / 'tools')
        tool = self.repo / '.tools/betterleaks/betterleaks'
        tool.parent.mkdir(parents=True)
        tool.write_text('#!/usr/bin/env python3\nimport sys\n'
                        'print("betterleaks version 1.10.1" if sys.argv[1:] == ["--version"] else "[]")\n', encoding='utf-8')
        tool.chmod(0o700)
        (self.repo / 'project.json').write_text('{"visibility": "public"}\n', encoding='utf-8')
        self.install_check_probe()
        hook = str(ROOT / 'template/files/.githooks/pre-push')
        line = f'refs/heads/main {pushed} refs/heads/main {"0" * 40}\n'
        result = subprocess.run([hook, 'public', urls['public']], cwd=self.repo,
                                env=self.env, encoding='utf-8', capture_output=True, input=line)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('FAIL metadata: picture.png: author (PNG tEXt) [pushed blob]', result.stdout)
        self.assertFalse((self.repo / 'check-ran').exists())
        # Even the remote that already holds the dirty commit gets a full check.
        result = subprocess.run([hook, 'backup', urls['backup']], cwd=self.repo,
                                env=self.env, encoding='utf-8', capture_output=True, input=line)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.repo / 'check-ran').exists())

    def test_pre_push_hook_blocks_tier3_value_removed_in_a_later_commit(self):
        (self.repo / 'inventory.txt').write_text('server = 10.' + '23.45.67\n', encoding='utf-8')
        self.git('add', 'inventory.txt')
        self.git('commit', '-m', 'test: synthetic inventory')
        self.git('rm', 'inventory.txt')
        self.git('commit', '-m', 'test: remove synthetic inventory')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        self.image.unlink()
        shutil.copytree(ROOT / 'template/files/tools', self.repo / 'tools')
        tool = self.repo / '.tools/betterleaks/betterleaks'
        tool.parent.mkdir(parents=True)
        tool.write_text('#!/usr/bin/env python3\nimport sys\n'
                        'print("betterleaks version 1.10.1" if sys.argv[1:] == ["--version"] else "[]")\n', encoding='utf-8')
        tool.chmod(0o700)
        (self.repo / 'project.json').write_text('{"visibility": "public"}\n', encoding='utf-8')
        self.install_check_probe()
        url = 'https://example.com/public.git'
        result = subprocess.run([str(ROOT / 'template/files/.githooks/pre-push'), 'public', url],
                                cwd=self.repo, env=self.env, encoding='utf-8', capture_output=True,
                                input=f'refs/heads/main {pushed} refs/heads/main {"0" * 40}\n')
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('FAIL tier 3: inventory.txt (value redacted) [pushed blob]', result.stdout)
        self.assertNotIn('10.23', result.stdout + result.stderr)
        self.assertFalse((self.repo / 'check-ran').exists())

    ADR = 'docs/adr/0052-published.md'

    def needs_lazy_fetch_off(self):
        if not sm.lazy_fetch_off(self.repo):
            self.skipTest('published_blobs exemptions need Git 2.45 or later')

    def commit_policy(self, pairs, record, message='docs: record published versions'):
        """Commit project.json and the ADR; exemptions come from pushed commits."""
        adr = self.repo / self.ADR
        adr.parent.mkdir(parents=True, exist_ok=True)
        adr.write_text(record, encoding='utf-8')
        config = {'visibility': 'public'}
        if pairs:
            config.update(published_blobs=[{'path': p, 'blob': b} for p, b in pairs], published_blobs_adr=self.ADR)
        (self.repo / 'project.json').write_text(json.dumps(config), encoding='utf-8')
        self.git('add', 'project.json', 'docs')
        self.git('commit', '-m', message)
        return self.git('rev-parse', 'HEAD').stdout.strip()

    def published_fixture(self):
        remote = self.git('rev-parse', 'HEAD').stdout.strip()
        (self.repo / 'inventory.txt').write_text('server = 10.' + '23.45.67\n', encoding='utf-8')
        self.git('add', 'inventory.txt')
        self.git('commit', '-m', 'test: synthetic inventory')
        blob = self.git('rev-parse', 'HEAD:inventory.txt').stdout.strip()
        return remote, blob

    def exempt(self, updates):
        output = io.StringIO()
        entries = list(sm.pushed_entries(self.repo, updates))
        with contextlib.redirect_stdout(output):
            kept = sm.unpublished(self.repo, entries, updates)
        return entries, kept, output.getvalue()

    def test_published_blob_exempts_only_that_exact_version(self):
        self.needs_lazy_fetch_off()
        remote, blob = self.published_fixture()
        tip = self.commit_policy([('inventory.txt', blob)], f'# Published\n\nStatus: Accepted (owner)\n\n`{blob}`\n')
        entries, kept, output = self.exempt([(tip, remote)])
        self.assertIn(blob, [entry[1] for entry in entries])
        self.assertNotIn(blob, [entry[1] for entry in kept])
        self.assertIn(f'WARN pushed: inventory.txt {blob[:12]}: already published, exempt ({self.ADR})', output)
        with contextlib.redirect_stdout(io.StringIO()):
            sm.tier3_pushed(self.repo, kept, {'visibility': 'public'})
        # Without the exemption the same version blocks (the check this relaxes).
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, 'tier-3'):
            sm.tier3_pushed(self.repo, entries, {'visibility': 'public'})
        # Any other version of the same path is still checked.
        (self.repo / 'inventory.txt').write_text('server = 10.' + '23.45.68\n', encoding='utf-8')
        self.git('commit', '-am', 'test: change synthetic inventory')
        second = self.git('rev-parse', 'HEAD').stdout.strip()
        _, kept, _ = self.exempt([(second, remote)])
        self.assertEqual([entry[0] for entry in kept if entry[0] == 'inventory.txt'], ['inventory.txt'])
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, 'tier-3'):
            sm.tier3_pushed(self.repo, kept, {'visibility': 'public'})

    def test_published_blob_needs_the_pushed_commits_accepted_adr_header(self):
        self.needs_lazy_fetch_off()
        remote, blob = self.published_fixture()
        refused = {
            'accepted ADR': [
                f'# Published\n\nStatus: Proposed\n\n`{blob}`\n',
                # Later text, comments and code blocks never override the header.
                f'# Published\n\nStatus: Proposed\n\n## Note\n\nStatus: Accepted\n\n`{blob}`\n',
                f'# Published\n\n<!--\nStatus: Accepted\n-->\nStatus: Proposed\n`{blob}`\n',
                f'# Published\n\n   Status: Accepted\n\n`{blob}`\n',
                f'# Published\n\nStatus: Accepted-ish\n\n`{blob}`\n',
                f'Status: Accepted\n\n`{blob}`\n',
            ],
            'named in its ADR': [f'# Published\n\nStatus: Accepted\n\n`inventory.txt` only.\n'],
        }
        for message, records in refused.items():
            for record in records:
                with self.subTest(record=record):
                    tip = self.commit_policy([('inventory.txt', blob)], record)
                    with self.assertRaisesRegex(ValueError, message):
                        self.exempt([(tip, remote)])
        # Working-tree edits never authorize a push: only committed policy counts.
        tip = self.commit_policy([('inventory.txt', blob)], f'# Published\n\nStatus: Proposed\n\n`{blob}`\n')
        (self.repo / self.ADR).write_text(f'# Published\n\nStatus: Accepted\n\n`{blob}`\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'accepted ADR'):
            self.exempt([(tip, remote)])
        # A blob listed for another path does not exempt this path.
        tip = self.commit_policy([('other.txt', blob)], f'# Published\n\nStatus: Accepted\n\n`{blob}`\n')
        _, kept, _ = self.exempt([(tip, remote)])
        self.assertIn(('inventory.txt', blob), [(entry[0], entry[1]) for entry in kept])

    def test_published_blob_policy_must_be_regular_files_with_a_real_header(self):
        self.needs_lazy_fetch_off()
        remote, blob = self.published_fixture()
        good = f'# Published\n\nStatus: Accepted\n\n`{blob}`\n'
        # U+2028 is not a Markdown line break: this header says Proposed.
        tip = self.commit_policy([('inventory.txt', blob)],
                                 f'# Published\u2028\u2028Status: Accepted\n\nStatus: Proposed\n\n`{blob}`\n')
        with self.assertRaisesRegex(ValueError, 'accepted ADR'):
            self.exempt([(tip, remote)])
        # CRLF line endings are still a valid header.
        tip = self.commit_policy([('inventory.txt', blob)], good.replace('\n', '\r\n'))
        _, kept, _ = self.exempt([(tip, remote)])
        self.assertNotIn(blob, [entry[1] for entry in kept])
        # A symlinked ADR is not a document, whatever its target text says.
        tip = self.commit_policy([('inventory.txt', blob)], good)
        adr = self.repo / self.ADR
        adr.unlink()
        adr.symlink_to(good)
        self.git('add', self.ADR)
        self.git('commit', '-m', 'test: symlinked ADR')
        tip = self.git('rev-parse', 'HEAD').stdout.strip()
        with self.assertRaisesRegex(ValueError, 'accepted ADR'):
            self.exempt([(tip, remote)])
        # A symlinked project.json is not a policy file: no exemption at all.
        self.git('rm', '-q', self.ADR)
        tip = self.commit_policy([('inventory.txt', blob)], good)
        config = (self.repo / 'project.json').read_text(encoding='utf-8')
        (self.repo / 'project.json').unlink()
        (self.repo / 'project.json').symlink_to(config)
        self.git('add', 'project.json')
        self.git('commit', '-m', 'test: symlinked project.json')
        tip = self.git('rev-parse', 'HEAD').stdout.strip()
        _, kept, output = self.exempt([(tip, remote)])
        self.assertIn(blob, [entry[1] for entry in kept])
        self.assertNotIn('WARN pushed', output)
        # A project.json that is not an object is a clear policy error.
        (self.repo / 'project.json').unlink()
        (self.repo / 'project.json').write_text('[]', encoding='utf-8')
        self.git('add', 'project.json')
        self.git('commit', '-m', 'test: list project.json')
        tip = self.git('rev-parse', 'HEAD').stdout.strip()
        with self.assertRaisesRegex(ValueError, 'JSON object'):
            self.exempt([(tip, remote)])

    def test_published_blob_header_refuses_a_lone_carriage_return(self):
        self.needs_lazy_fetch_off()
        remote, blob = self.published_fixture()
        # CommonMark ends a line at a lone CR: this status sits in a code block.
        tip = self.commit_policy([('inventory.txt', blob)],
                                 f'# Published\r```\n\nStatus: Accepted\n```\n\n`{blob}`\n')
        with self.assertRaisesRegex(ValueError, 'accepted ADR'):
            self.exempt([(tip, remote)])

    def test_published_blob_exemptions_fail_closed_on_git_before_2_45(self):
        remote, blob = self.published_fixture()
        tip = self.commit_policy([('inventory.txt', blob)], f'# Published\n\nStatus: Accepted\n\n`{blob}`\n')
        real = subprocess.run

        def old_git(args, **kwargs):
            if args[:2] == ['git', 'version']:
                return subprocess.CompletedProcess(args, 0, 'git version 2.44.0\n', '')
            return real(args, **kwargs)

        with patch.object(sm.subprocess, 'run', old_git):
            entries, kept, output = self.exempt([(tip, remote)])
        self.assertEqual(kept, entries)
        self.assertIn('published_blobs NOT RUN: exemptions need Git 2.45', output)
        self.assertNotIn('WARN pushed', output)
        # A failed version probe also fails closed, even with a version on stdout.

        def failing_git(args, **kwargs):
            if args[:2] == ['git', 'version']:
                return subprocess.CompletedProcess(args, 1, 'git version 2.56.1\n', '')
            return real(args, **kwargs)

        with patch.object(sm.subprocess, 'run', failing_git):
            entries, kept, output = self.exempt([(tip, remote)])
        self.assertEqual(kept, entries)
        self.assertIn('published_blobs NOT RUN', output)

    def test_published_blob_policy_reads_never_fetch_lazily(self):
        self.needs_lazy_fetch_off()
        remote, blob = self.published_fixture()
        tip = self.commit_policy([('inventory.txt', blob)], f'# Published\n\nStatus: Accepted\n\n`{blob}`\n')
        seen = []
        real = subprocess.run

        def record(args, **kwargs):
            if args[:2] in (['git', 'ls-tree'], ['git', 'cat-file']):
                seen.append(kwargs['env'].get('GIT_NO_LAZY_FETCH'))
            return real(args, **kwargs)

        with patch.object(sm.subprocess, 'run', record):
            self.exempt([(tip, remote)])
        self.assertTrue(seen)
        self.assertEqual(set(seen), {'1'})

    def test_published_blob_needs_every_pushed_tip_to_list_it(self):
        self.needs_lazy_fetch_off()
        remote, blob = self.published_fixture()
        record = f'# Published\n\nStatus: Accepted\n\n`{blob}`\n'
        listed = self.commit_policy([('inventory.txt', blob)], record)
        self.git('checkout', '-q', '-b', 'unlisted', remote)
        (self.repo / 'inventory.txt').write_text('server = 10.' + '23.45.67\n', encoding='utf-8')
        self.git('add', 'inventory.txt')
        self.git('commit', '-m', 'test: same version without a policy')
        unlisted = self.git('rev-parse', 'HEAD').stdout.strip()
        _, kept, output = self.exempt([(listed, remote), (unlisted, remote)])
        self.assertIn(('inventory.txt', blob), [(entry[0], entry[1]) for entry in kept])
        self.assertNotIn('WARN pushed', output)

    def test_published_blob_warning_escapes_the_adr_path(self):
        self.needs_lazy_fetch_off()
        remote, blob = self.published_fixture()
        self.ADR = 'docs/adr/0052-\x1b.md'
        tip = self.commit_policy([('inventory.txt', blob)], f'# Published\n\nStatus: Accepted\n\n`{blob}`\n')
        _, _, output = self.exempt([(tip, remote)])
        self.assertIn('\\u001b.md', output)
        self.assertNotIn('\x1b', output)

    def test_pre_push_hook_skips_a_published_blob_of_a_new_branch(self):
        self.needs_lazy_fetch_off()
        remote, blob = self.published_fixture()
        # An old image with failing metadata, removed later, covers the
        # metadata consumer of the filtered entries.
        old = self.repo / 'old.png'
        old.write_bytes(synthetic_png(True))
        self.git('add', 'old.png')
        self.git('commit', '-m', 'test: synthetic image with metadata')
        image = self.git('rev-parse', 'HEAD:old.png').stdout.strip()
        self.git('rm', '-q', 'old.png')
        self.git('commit', '-m', 'test: remove synthetic image')
        record = f'# Published\n\nStatus: Accepted\n\n`{blob}` and `{image}`\n'
        both = self.commit_policy([('inventory.txt', blob), ('old.png', image)], record)
        self.image.unlink()
        shutil.copytree(ROOT / 'template/files/tools', self.repo / 'tools')
        tool = self.repo / '.tools/betterleaks/betterleaks'
        tool.parent.mkdir(parents=True)
        tool.write_text('#!/usr/bin/env python3\nimport sys\n'
                        'print("betterleaks version 1.10.1" if sys.argv[1:] == ["--version"] else "[]")\n', encoding='utf-8')
        tool.chmod(0o700)
        self.install_check_probe()
        hook = [str(ROOT / 'template/files/.githooks/pre-push'), 'public', 'https://example.com/public.git']

        def push(tip):
            line = f'refs/heads/main {tip} refs/heads/main {"0" * 40}\n'
            return subprocess.run(hook, cwd=self.repo, env=self.env, encoding='utf-8', capture_output=True, input=line)

        result = push(both)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn(f'WARN pushed: inventory.txt {blob[:12]}', result.stdout)
        self.assertIn(f'WARN pushed: old.png {image[:12]}', result.stdout)
        self.assertTrue((self.repo / 'check-ran').exists())
        (self.repo / 'check-ran').unlink()
        # Without the image entry, its pushed metadata blocks again.
        result = push(self.commit_policy([('inventory.txt', blob)], record, 'docs: drop the image entry'))
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('FAIL metadata: old.png', result.stdout)
        self.assertNotIn('FAIL tier 3: inventory.txt', result.stdout)
        self.assertFalse((self.repo / 'check-ran').exists())
        # Without any entry, the tier-3 value blocks too.
        result = push(self.commit_policy([], '# None\n\nStatus: Accepted\n', 'docs: drop all entries'))
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('FAIL tier 3: inventory.txt (value redacted) [pushed blob]', result.stdout)
        self.assertNotIn('10.23', result.stdout + result.stderr)

    def test_pushed_blob_fix_lines(self):
        data = synthetic_png(True)
        self.image.write_bytes(synthetic_png())
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(ValueError):
            sm.report([('picture.png', data, 'pushed blob')], [], self.repo)
        self.assertIn('Rewrite every commit that adds this version', out.getvalue())
        self.assertNotIn('strip-metadata', out.getvalue())  # worktree copy is clean
        self.image.write_bytes(data)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(ValueError):
            sm.report([('picture.png', data, 'pushed blob')], [], self.repo)
        self.assertIn('strip-metadata', out.getvalue())

    def test_fix_line_table(self):
        self.assertEqual(sm.fix_line('a.gif', b'GIF89a', [('fail', 'comment', 'GIF comment')]),
                         'Fix: remove the comment in your editor')
        self.assertEqual(sm.fix_line('a.svg', b'<svg/>', [('fail', 'author', 'SVG x')]),
                         'Fix: export as plain SVG')
        for name in ('a.md', 'a.txt'):
            self.assertNotIn('strip', sm.fix_line(name, b'text', [('fail', 'author', 'x')]))

    def test_only_pre_push_hook_skips_unrelated_index_blobs(self):
        fixed = ROOT / 'template/files'
        example = ROOT / 'examples/integer-total'
        shutil.copytree(fixed / 'tools', self.repo / 'tools')
        shutil.copytree(fixed / '.githooks', self.repo / '.githooks')
        shutil.copy2(fixed / 'Makefile', self.repo / 'Makefile')
        for name in ('.gitignore', 'project.json'):
            shutil.copy2(example / name, self.repo / name)
        self.git('add', 'picture.png')
        self.image.write_bytes(synthetic_png())
        env = dict(self.env, PROJECT_PRIVACY_FILE=str(self.base / 'missing-patterns.txt'),
                   MUSTERTROL_PRE_PUSH='1', PROJECT_PRE_PUSH='1',
                   MAKEFLAGS='MUSTERTROL_PRE_PUSH=1 PROJECT_PRE_PUSH=1')
        for command in (['make', 'check'], ['sh', '.githooks/pre-commit']):
            with self.subTest(command=command):
                result = subprocess.run(command, cwd=self.repo, env=env,
                                        capture_output=True, encoding='utf-8')
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('FAIL metadata: picture.png: author (PNG tEXt) [index]',
                              result.stdout + result.stderr)

        # An empty update list isolates the handoff from the history scanner.
        result = subprocess.run(['sh', '.githooks/pre-push', 'origin', 'https://example.com/repo'],
                                cwd=self.repo, env=env, input='', capture_output=True,
                                encoding='utf-8')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('PASS: photo and document metadata (worktree)', result.stdout)
        self.assertIn('tier 2 NOT RUN: external pattern file missing', result.stdout)

    def test_merge_resolution_added_blob_is_checked(self):
        self.image.unlink()
        remote = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('branch', 'side')
        self.commit('main\n')
        self.git('switch', 'side')
        self.commit('side\n')
        self.git('switch', 'sample-task')
        result = self.git('merge', 'side', check=False)
        self.assertEqual(result.returncode, 1)
        self.image.write_bytes(synthetic_png(True))
        pushed = self.commit('resolved\n', 'test: synthetic merge resolution')
        with self.assertRaisesRegex(ValueError, 'metadata findings'):
            self.check(updates=[(pushed, remote)])
