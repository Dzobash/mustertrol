"""Only documented original-line message fingerprints reach the secret scanner."""
import sys
import tempfile
import unittest
from pathlib import Path
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))

import history_messages as messages


class MessageIgnoreTests(unittest.TestCase):
    def test_translation_drops_internal_paths_nonmessage_entries_and_leading_zeros(self):
        oid = 'a'*40
        index = {f'commit-message/{oid}': ('commit', oid, 3),
                 f'tag-message/{oid}': ('tag', oid, 3),
                 f'mergetag-message/{oid}/1': ('mergetag', oid, 3),
                 f'mergetag-message/{oid}/2': ('mergetag', oid, 3)}
        entries = [f'{kind}-message/{oid}:github-pat:2' for kind in ('commit','tag','mergetag')]
        entries += [f'commit-message/{oid}:github-pat:{line}'
                    for line in ('02', '0', '-1', '+2', '2.0', ' 2', '٢')]
        entries += [f'mergetag-message/{oid}/1:github-pat:3',
                    f'./commit-message/{oid}:github-pat:3',
                    f'commit-message/{"b"*40}:github-pat:2',
                    f'{oid}:commit-message/{oid}:github-pat:2',
                    'notes.txt:github-pat:2', '# synthetic comment', '', 'malformed']
        for basename in ('.betterleaksignore', '.gitleaksignore'):
            with self.subTest(basename=basename):
                with tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    source = root/basename
                    source.write_text('\n'.join(entries)+'\n', encoding='utf-8')
                    target = root/'translated.ignore'
                    messages.translated_ignores(root, target, index)
                    expected = [f'{name}:github-pat:3' for name in index]
                    self.assertEqual(target.read_text(encoding='utf-8').splitlines(), expected)
                    self.assertEqual(target.stat().st_mode & 0o777, 0o600)
                    source.unlink(); target.unlink()

    def test_translator_refuses_symlinks_and_invalid_utf8_without_reading_values(self):
        for basename in ('.betterleaksignore', '.gitleaksignore'):
            for kind in ('symlink', 'invalid-utf8'):
                with self.subTest(basename=basename, kind=kind), tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    source = root/basename
                    if kind == 'symlink':
                        target = root/'synthetic.ignore'; target.write_bytes(b'# synthetic\n')
                        source.symlink_to(target)
                    else:
                        source.write_bytes(b'# synthetic\xff\n')
                    with self.assertRaises((ValueError, OSError)):
                        messages.translated_ignores(root, root/'translated.ignore', {})
                    self.assertFalse((root/'translated.ignore').exists())

    def test_directory_is_fstatted_and_closed_before_text_reader_creation(self):
        import os
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'.betterleaksignore').mkdir()
            opened = []; original = os.open
            def opening(*args, **kwargs):
                fd = original(*args, **kwargs); opened.append(fd); return fd
            with patch.object(messages.os, 'open', side_effect=opening), \
                    patch.object(messages.os, 'fstat', wraps=os.fstat) as fstat, \
                    patch.object(messages.os, 'fdopen', wraps=os.fdopen) as fdopen:
                with self.assertRaisesRegex(ValueError, '^history messages NOT RUN: ignore file unavailable or not regular$'):
                    messages.translated_ignores(root, root/'translated.ignore', {})
                fstat.assert_called_once_with(opened[0])
                fdopen.assert_not_called()
            with self.assertRaises(OSError):
                os.fstat(opened[0])

    def test_translator_splits_on_newline_only(self):
        # Upstream splits ignore text on \\n only. A character Python treats as
        # a line break must not lift an entry out of a comment. CRLF still does.
        oid = 'c' * 40
        name = f'commit-message/{oid}'
        index = {name: ('commit', oid, 2)}
        hidden = f'{name}:github-pat:2'
        for separator in ('\r', '\x0b', '\x0c', '\x1c', '\x85', '\u2028'):
            with self.subTest(separator=ascii(separator)):
                with tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    source = root / '.betterleaksignore'
                    source.write_bytes(('# synthetic' + separator + hidden + '\n').encode('utf-8'))
                    target = root / 'translated.ignore'
                    messages.translated_ignores(root, target, index)
                    self.assertEqual(target.read_text(encoding='utf-8'), '\n')
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / '.betterleaksignore'
            source.write_bytes((hidden + '\r\n').encode('utf-8'))
            target = root / 'translated.ignore'
            messages.translated_ignores(root, target, index)
            self.assertEqual(target.read_text(encoding='utf-8'), f'{name}:github-pat:3\n')

    def test_fifo_refusal_has_its_own_timeout(self):
        import os
        import subprocess
        probe = r'''
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import history_messages as messages
root = Path(sys.argv[2])
try:
    messages.translated_ignores(root, root/'translated.ignore', {})
except ValueError as error:
    assert str(error) == 'history messages NOT RUN: ignore file unavailable or not regular'
else:
    raise AssertionError('FIFO was accepted')
'''
        for basename in ('.betterleaksignore', '.gitleaksignore'):
            with self.subTest(basename=basename), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                os.mkfifo(root/basename, 0o600)
                result = subprocess.run([sys.executable, '-B', '-c', probe,
                        str(Path(__file__).resolve().parents[1]/'tools'), str(root)],
                        capture_output=True, encoding='utf-8', timeout=5)
                self.assertEqual(result.returncode, 0, result.stderr)
