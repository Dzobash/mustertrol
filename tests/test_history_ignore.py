"""Only documented original-line message fingerprints reach the secret scanner."""
import sys
import tempfile
import unittest
from pathlib import Path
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
