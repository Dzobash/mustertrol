"""Synthetic gate and cleanup checks; no real media or personal rules."""
import contextlib
import importlib.util
import io
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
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
        subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=self.root,
                       check=True, capture_output=True)
        for prefix in ('', 'template/files/', 'examples/integer-total/'):
            text = (ROOT / prefix / 'tools/check.py').read_text()
            self.assertIn('metadata_check(ROOT, files, config, index=True)', text)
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
        (self.root / 'tools/strip_metadata.py').write_text('import sys\nprint(sys.argv[1:])\n')
        (self.root / 'Makefile').write_bytes((ROOT / 'template/files/Makefile').read_bytes())
        result = subprocess.run(['make', 'strip-metadata', 'FILE=$(shell touch unsafe)'],
                                cwd=self.root, check=True, capture_output=True, text=True)
        self.assertIn('$(shell touch unsafe)', result.stdout)
        self.assertFalse((self.root / 'unsafe').exists())


class MetadataGitTests(HistoryRepository, unittest.TestCase):
    def setUp(self):
        # Clean the process environment before the fixture's first commit.
        # The pre-push hook runs the suite with MUSTERTROL_PRE_PUSH=1; these
        # tests set the variable themselves where they need it.
        environment = patch.dict(os.environ)
        environment.start()
        self.addCleanup(environment.stop)
        os.environ.pop('MUSTERTROL_PRE_PUSH', None)
        for key in ('GIT_PROXY_COMMAND', 'GIT_SSH_COMMAND', 'GIT_SSH', 'GIT_CONFIG_PARAMETERS',
                    'GIT_CONFIG_COUNT', 'GIT_CONFIG', 'GIT_NAMESPACE'):
            os.environ.pop(key, None)
        super().setUp()
        # The proxy check reads global Git config; keep the machine's out.
        os.environ.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1')
        for key in ('GIT_PROXY_COMMAND', 'GIT_SSH_COMMAND', 'GIT_SSH', 'GIT_CONFIG_PARAMETERS',
                    'GIT_CONFIG_COUNT', 'GIT_CONFIG', 'GIT_NAMESPACE'):
            os.environ.pop(key, None)
            self.env.pop(key, None)
        self.env['GIT_CONFIG_COUNT'] = '0'
        self.image = self.repo / 'picture.png'
        self.image.write_bytes(synthetic_png(True))

    def check(self, *, updates=None, target=None):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            if updates is None:
                sm.check(self.repo, [self.image] if self.image.exists() else [], {}, index=True)
            else:
                sm.report(sm.blobs(self.repo, sm.pushed_entries(self.repo, updates, target), 'pushed blob'), [])
        return output.getvalue()

    def test_real_commit_refuses_dirty_index_after_worktree_cleanup(self):
        shutil.copytree(ROOT / 'template/files/tools', self.repo / 'tools')
        hooks = self.repo / '.githooks'
        hooks.mkdir()
        shutil.copy2(ROOT / 'template/files/.githooks/pre-commit', hooks / 'pre-commit')
        self.git('config', '--local', 'core.hooksPath', '.githooks')
        (self.repo / '.gitignore').write_text('.tmp/\n__pycache__/\n')
        (self.repo / 'Makefile').write_text('check:\n\tpython3 -c "from pathlib import Path; '
            'import sys; sys.path.insert(0, \'tools\'); from strip_metadata import check; '
            'from files import source_files; check(Path.cwd(), source_files(Path.cwd()), {}, index=True)"\n')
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
                        'print("betterleaks version 1.10.1" if sys.argv[1:] == ["--version"] else "[]")\n')
        tool.chmod(0o700)
        (self.repo / 'project.json').write_text('{}\n')
        (self.repo / 'Makefile').write_text('check:\n\t@touch check-ran\n')
        result = subprocess.run([str(ROOT / 'template/files/.githooks/pre-push')],
                                cwd=self.repo, env=self.env, text=True, capture_output=True,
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

    def test_new_branch_skips_only_blobs_the_target_advertises(self):
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: synthetic dirty image')
        dirty = self.git('rev-parse', 'HEAD').stdout.strip()
        origin_url, backup_url, public_url = self.bare('origin', dirty), self.bare('backup', dirty), self.bare('public')
        for name, url in (('origin', origin_url), ('backup', backup_url), ('public', public_url)):
            self.git('remote', 'add', name, url)
        self.git('fetch', '-q', 'origin')
        self.git('fetch', '-q', 'backup')
        self.image.write_bytes(synthetic_png())
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: clean synthetic image')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        new = [(pushed, '0' * 40)]
        # The target advertises the dirty commit: an old blob does not block.
        self.assertEqual(self.check(updates=new, target=('origin', origin_url)),
                         'WARN: 2 pushed commit(s) not re-checked: the push target already has them\n')
        # A private backup having it proves nothing about a public target.
        for target in (('public', public_url), None, (public_url, public_url), ('missing', public_url),
                       ('origin',), ('origin', public_url)):
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, 'metadata findings'):
                self.check(updates=new, target=target)
        # Glob and option-like names never widen trust, even when configured.
        for name in ('o*', '-origin'):
            self.git('config', f'remote.{name}.url', origin_url)
            self.git('update-ref', f'refs/remotes/{name}/main', dirty, check=False)  # '*' is no ref name
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'metadata findings'):
                self.check(updates=new, target=(name, origin_url))
        # A separate push URL means the tracking refs say nothing about it.
        self.git('remote', 'set-url', '--push', 'origin', public_url)
        with self.assertRaisesRegex(ValueError, 'metadata findings'):
            self.check(updates=new, target=('origin', public_url))

    def test_only_plain_transports_are_queried(self):
        for url in ('https://example.com/a.git', 'ssh://git@example.com/a.git', 'git@example.com:a.git',
                    'file:///srv/a.git', '/srv/a.git'):
            self.assertTrue(sm.PLAIN_TRANSPORT.match(url), url)
        for url in ('ext::sh -c "git %s /srv/a.git"', 'fd::x', 'gcrypt::https://example.com/a.git',
                    'example::x', 'https://example.com/ext::x', 'relative/path', 'git@example.com::x'):
            self.assertIsNone(sm.PLAIN_TRANSPORT.match(url), url)
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: synthetic dirty image')
        dirty = self.git('rev-parse', 'HEAD').stdout.strip()
        helper = 'ext::git %s ' + self.bare('ext', dirty)
        self.git('config', 'protocol.ext.allow', 'always')
        self.git('remote', 'add', 'origin', helper)
        self.git('update-ref', 'refs/remotes/origin/main', dirty)
        self.assertIsNone(sm.target_tracking(self.repo, ('origin', helper)))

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
            self.check(updates=[(pushed, '0' * 40)], target=('origin', public))

    def test_unanswered_target_query_checks_every_commit(self):
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: synthetic dirty image')
        dirty = self.git('rev-parse', 'HEAD').stdout.strip()
        url = self.bare('origin', dirty)
        self.git('remote', 'add', 'origin', url)
        self.git('fetch', '-q', 'origin')
        self.image.write_bytes(synthetic_png())
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: clean synthetic image')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        real_bounded = sm.bounded
        new = [(pushed, '0' * 40)]

        def scan():
            sm.report(sm.blobs(self.repo, sm.pushed_entries(self.repo, new, ('origin', url)), 'pushed blob'), [])

        for answer in (None, b'not an id\trefs/heads/main\n',
                       b''.join(b'%040x\trefs/heads/b%d\n' % (n, n) for n in range(sm.MAX_TIPS + 1))):
            fake = lambda command, root, **kw: answer if 'ls-remote' in command else real_bounded(command, root, **kw)
            with self.subTest(answer=answer if answer is None else answer[:20]), \
                    patch.object(sm, 'bounded', side_effect=fake), \
                    self.assertRaisesRegex(ValueError, 'metadata findings'):
                output = io.StringIO()
                try:
                    with contextlib.redirect_stdout(output):
                        scan()
                finally:
                    self.assertIn('checking every pushed commit', output.getvalue())
        # No query at all when the tracking refs would exempt nothing.
        with patch.object(sm, 'bounded', wraps=real_bounded) as calls:
            self.git('update-ref', '-d', 'refs/remotes/origin/main')
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
                scan()
        self.assertFalse(calls.call_args_list)

    def test_bounded_kills_the_whole_process_group_on_timeout(self):
        marker = self.base / 'survivor'
        script = f'(sleep 2; touch {shlex.quote(str(marker))}) & wait'
        with patch.object(sm, 'LS_REMOTE_TIMEOUT', 0.3):
            self.assertIsNone(sm.bounded(['sh', '-c', script], self.repo))
        time.sleep(2.5)
        self.assertFalse(marker.exists())

    def test_bounded_does_not_wait_for_a_detached_child(self):
        script = 'setsid sh -c "sleep 3" & sleep 5'
        start = time.monotonic()
        with patch.object(sm, 'LS_REMOTE_TIMEOUT', 0.3):
            self.assertIsNone(sm.bounded(['sh', '-c', script], self.repo))
        self.assertLess(time.monotonic() - start, 2.8)

    def test_remote_transport_settings_skip_the_target_query(self):
        self.assertFalse(sm.routed_elsewhere(self.repo))
        for key in ('uploadpack', 'receivepack', 'proxy', 'vcs'):
            with self.subTest(key=key):
                self.git('config', f'remote.origin.{key}', 'example')
                self.assertTrue(sm.routed_elsewhere(self.repo))
                self.git('config', '--unset', f'remote.origin.{key}')
        with patch.dict(os.environ, GIT_CONFIG_COUNT='1', GIT_CONFIG_KEY_0='remote.origin.proxy',
                        GIT_CONFIG_VALUE_0='socks5h://proxy.example.com:9050'):
            self.assertTrue(sm.routed_elsewhere(self.repo))
        # A namespace limits what the push sees; the isolated query would not.
        with patch.dict(os.environ, GIT_NAMESPACE='b'):
            self.assertTrue(sm.routed_elsewhere(self.repo))
        # An inherited GIT_CONFIG makes `git config` read another file, while
        # the isolated query still reads the repository's own settings.
        self.git('config', 'remote.origin.uploadpack', 'example')
        other = self.base / 'other-config'
        other.write_text('')
        with patch.dict(os.environ, GIT_CONFIG=str(other)):
            self.assertTrue(sm.routed_elsewhere(self.repo))
        # Even if the user's view missed it, the query's own view finds it.
        real_run = subprocess.run
        user_view_blind = lambda command, *a, **k: (subprocess.CompletedProcess(command, 1, b'', b'')
                                                    if k.get('env') is None else real_run(command, *a, **k))
        with patch.object(sm.subprocess, 'run', side_effect=user_view_blind):
            self.assertTrue(sm.routed_elsewhere(self.repo))

    def test_target_query_never_runs_an_askpass_program(self):
        marker = self.base / 'asked'
        askpass = self.base / 'askpass'
        askpass.write_text(f'#!/bin/sh\ntouch {shlex.quote(str(marker))}\necho secret\n')
        askpass.chmod(0o700)
        self.git('config', 'core.askPass', str(askpass))
        subprocess.run(['git', *sm.QUIET_CONFIG, 'credential', 'fill'], cwd=self.repo,
                       env=sm.quiet_environment(), input=b'protocol=https\nhost=example.com\n\n',
                       capture_output=True, timeout=10)
        self.assertFalse(marker.exists())

    def test_target_query_settings_rule_out_prompts(self):
        env = sm.quiet_environment()
        for key, value in (('GIT_TERMINAL_PROMPT', '0'), ('GIT_ASKPASS', 'false'), ('SSH_ASKPASS', 'false'),
                           ('SSH_ASKPASS_REQUIRE', 'never'), ('GIT_NO_LAZY_FETCH', '1')):
            self.assertEqual(env[key], value)
        self.assertIn('BatchMode=yes', env['GIT_SSH_COMMAND'])
        self.assertIn('credential.helper=', sm.QUIET_CONFIG)
        with patch.object(sm.subprocess, 'Popen', wraps=subprocess.Popen) as popen:
            sm.bounded(['true'], self.repo)
        self.assertTrue(popen.call_args.kwargs['start_new_session'])
        self.assertEqual(popen.call_args.kwargs['stdin'], subprocess.DEVNULL)

    def test_proxy_or_own_ssh_command_skips_the_target_query(self):
        with patch.object(sm, 'routed_elsewhere', return_value=False):
            self.assertEqual(sm.advertised_tips(self.repo, 'missing')[0], None)  # unreachable, not routed
        self.git('config', 'http.proxy', 'socks5h://proxy.example.com:9050')
        self.assertTrue(sm.routed_elsewhere(self.repo))
        tips, reason = sm.advertised_tips(self.repo, 'origin')
        self.assertIsNone(tips)
        self.assertIn('routed', reason)

    def test_target_is_queried_by_name_so_urls_are_not_rewritten_twice(self):
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: synthetic dirty image')
        dirty = self.git('rev-parse', 'HEAD').stdout.strip()
        public, other = self.bare('public'), self.bare('other', dirty)
        alias = 'example-alias:origin'
        self.git('remote', 'add', 'origin', alias)
        # alias -> public for this remote; public -> other only if rewritten again.
        self.git('config', f'url.{public}.insteadOf', alias)
        self.git('config', f'url.{other}.insteadOf', public)
        self.git('update-ref', 'refs/remotes/origin/main', dirty)
        self.image.write_bytes(synthetic_png())
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: clean synthetic image')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, 'metadata findings'):
            self.check(updates=[(pushed, '0' * 40)], target=('origin', public))

    def test_nested_remote_name_does_not_trust_another_remote(self):
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: synthetic dirty image')
        dirty = self.git('rev-parse', 'HEAD').stdout.strip()
        self.git('remote', 'add', 'origin', 'https://example.com/origin.git')
        # Git refuses this name in `git remote add`; a hand-edited config can hold it.
        self.git('config', 'remote.origin/backup.url', 'https://example.com/backup.git')
        self.git('update-ref', 'refs/remotes/origin/backup/main', dirty)
        self.image.write_bytes(synthetic_png())
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: clean synthetic image')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        for target in (('origin/backup', 'https://example.com/backup.git'),
                       # origin's namespace also holds origin/backup's refs.
                       ('origin', 'https://example.com/origin.git')):
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, 'metadata findings'):
                self.check(updates=[(pushed, '0' * 40)], target=target)

    def test_control_and_undecodable_names_are_escaped_and_still_checked(self):
        remote = self.git('rev-parse', 'HEAD').stdout.strip()
        tricky = os.fsdecode(b'x\nPASS: fine\xff.txt')
        (self.repo / tricky).write_text('server = 10.' + '23.45.67\n')
        self.git('add', '--', tricky)
        self.git('commit', '-m', 'test: synthetic tricky name')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        output = io.StringIO()
        with contextlib.redirect_stdout(output), self.assertRaisesRegex(ValueError, 'tier-3'):
            sm.tier3_pushed(self.repo, list(sm.pushed_entries(self.repo, [(pushed, remote)])),
                            {'visibility': 'public'})
        self.assertIn('FAIL tier 3: x\\u000aPASS: fine\\xff.txt (value redacted) [pushed blob]', output.getvalue())
        self.assertFalse(any(line.startswith('PASS') for line in output.getvalue().splitlines()))

    def test_url_comparison_is_byte_exact(self):
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: synthetic dirty image')
        dirty = self.git('rev-parse', 'HEAD').stdout.strip()
        url = 'https://example.com/origin.git'
        # A carriage return is part of a configured URL, not a line ending.
        self.git('config', 'remote.origin.url', url + '\r')
        self.git('update-ref', 'refs/remotes/origin/main', dirty)
        self.image.write_bytes(synthetic_png())
        self.git('add', 'picture.png')
        self.git('commit', '-m', 'test: clean synthetic image')
        pushed = self.git('rev-parse', 'HEAD').stdout.strip()
        with self.assertRaisesRegex(ValueError, 'metadata findings'):
            self.check(updates=[(pushed, '0' * 40)], target=('origin', url))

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
            (self.repo / name).write_text('server = 10.' + '23.45.67\n')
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
        (self.repo / 'other.txt').write_text('later\n')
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
        (self.repo / 'inventory.txt').write_text('server = 10.' + '23.45.67\n')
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
        (self.repo / 'decision.md').write_text('Status: Accepted\nAccept `inventory.txt`.\n')
        with contextlib.redirect_stdout(io.StringIO()):
            sm.tier3_pushed(self.repo, entries, {'visibility': 'public', 'tier3_files': ['inventory.txt'],
                                                 'tier3_adr': 'decision.md'})

    def test_pre_push_hook_uses_the_named_target_remote(self):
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
                        'print("betterleaks version 1.10.1" if sys.argv[1:] == ["--version"] else "[]")\n')
        tool.chmod(0o700)
        (self.repo / 'project.json').write_text('{"visibility": "public"}\n')
        (self.repo / 'Makefile').write_text('check:\n\t@touch check-ran\n')
        hook = str(ROOT / 'template/files/.githooks/pre-push')
        line = f'refs/heads/main {pushed} refs/heads/main {"0" * 40}\n'
        result = subprocess.run([hook, 'public', urls['public']], cwd=self.repo,
                                env=self.env, text=True, capture_output=True, input=line)
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('FAIL metadata: picture.png: author (PNG tEXt) [pushed blob]', result.stdout)
        self.assertFalse((self.repo / 'check-ran').exists())
        result = subprocess.run([hook, 'backup', urls['backup']], cwd=self.repo,
                                env=self.env, text=True, capture_output=True, input=line)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((self.repo / 'check-ran').exists())

    def test_pre_push_hook_blocks_tier3_value_removed_in_a_later_commit(self):
        (self.repo / 'inventory.txt').write_text('server = 10.' + '23.45.67\n')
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
                        'print("betterleaks version 1.10.1" if sys.argv[1:] == ["--version"] else "[]")\n')
        tool.chmod(0o700)
        (self.repo / 'project.json').write_text('{"visibility": "public"}\n')
        (self.repo / 'Makefile').write_text('check:\n\t@touch check-ran\n')
        url = 'https://example.com/public.git'
        result = subprocess.run([str(ROOT / 'template/files/.githooks/pre-push'), 'public', url],
                                cwd=self.repo, env=self.env, text=True, capture_output=True,
                                input=f'refs/heads/main {pushed} refs/heads/main {"0" * 40}\n')
        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('FAIL tier 3: inventory.txt (value redacted) [pushed blob]', result.stdout)
        self.assertNotIn('10.23', result.stdout + result.stderr)
        self.assertFalse((self.repo / 'check-ran').exists())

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

    def test_pre_push_make_skips_unrelated_index_blobs(self):
        self.git('add', 'picture.png')
        self.image.write_bytes(synthetic_png())
        with self.assertRaisesRegex(ValueError, 'metadata findings'):
            sm.check(self.repo, [], {}, index=True)
        with patch.dict(os.environ, MUSTERTROL_PRE_PUSH='1'):
            sm.check(self.repo, [], {}, index=True)
        for prefix in ('template/files/', 'examples/integer-total/'):
            hook = (ROOT / prefix / '.githooks/pre-push').read_text()
            self.assertIn('MUSTERTROL_PRE_PUSH=1 make check', hook)

    def test_pre_commit_hook_never_inherits_the_pre_push_setting(self):
        # A pre-push setting left in the user's environment must not reach the
        # pre-commit gate, or a staged dirty file would pass unchecked.
        probe = "sh -c 'test -z \"${MUSTERTROL_PRE_PUSH:-}\"'"
        env = dict(os.environ, MUSTERTROL_PRE_PUSH='1')
        for prefix in ('template/files/', 'examples/integer-total/'):
            text = (ROOT / prefix / '.githooks/pre-commit').read_text()
            self.assertIn('exec env -u MUSTERTROL_PRE_PUSH make check', text)
            hooked = text.replace('make check', probe)
            self.assertEqual(subprocess.run(['sh', '-c', hooked], env=env).returncode, 0)
            bare = text.replace('env -u MUSTERTROL_PRE_PUSH make check', probe)
            self.assertNotEqual(subprocess.run(['sh', '-c', bare], env=env).returncode, 0)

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
