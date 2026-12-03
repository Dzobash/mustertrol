"""Encoding headers are refused before message bytes reach either scanner tier."""
import os
import subprocess
import unittest
import sys
from pathlib import Path
_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from unittest.mock import patch

import history_messages as messages
from history_fixtures import HistoryRepository


class EncodingTests(HistoryRepository, unittest.TestCase):
    def store(self, kind, encoding):
        head = self.git('rev-parse','HEAD').stdout.strip()
        tree = self.git('rev-parse','HEAD^{tree}').stdout.strip()
        if kind == 'commit':
            header = (f'tree {tree}\nauthor Example Agent <person@example.com> 1 +0000\n'
                      'committer Example Agent <person@example.com> 1 +0000\n')
        else:
            header = (f'object {head}\ntype commit\ntag synthetic\n'
                      'tagger Example Agent <person@example.com> 1 +0000\n')
        body = b'[nne Beispiel' if encoding == 'ISO646-DE' else '山田太郎'.encode('ISO-2022-JP')
        raw = header.encode()+b'encoding '+encoding.encode()+b'\n\n'+body
        oid = subprocess.run(['git','hash-object','--literally','-t',kind,'-w','--stdin'],
                cwd=self.repo,env=self.env,input=raw,capture_output=True,check=True).stdout.decode().strip()
        self.git('update-ref', 'refs/'+('heads' if kind == 'commit' else 'tags')+'/encoded', oid)
        return oid

    def test_non_utf8_encoding_headers_stop_before_either_message_tier(self):
        # Both encodings can store byte sequences that also decode as UTF-8.
        for kind in ('commit','tag'):
            for encoding in ('ISO-2022-JP','ISO646-DE'):
                self.store(kind,encoding)
                with patch.dict(os.environ,self.env), patch.object(messages,'executable') as run:
                    with self.assertRaisesRegex(ValueError, '^history messages NOT RUN: unsupported message encoding$'):
                        messages.scan(self.repo,[None],None,'rules = []\n')
                    run.assert_not_called()
                self.git('update-ref','-d','refs/'+('heads' if kind == 'commit' else 'tags')+'/encoded')

    def test_utf8_spelling_and_case_are_accepted_without_echoing_headers(self):
        for encoding in ('UTF-8','utf8','uTf-8','UtF8'):
            oid = self.store('commit',encoding)
            with patch.dict(os.environ,self.env):
                self.assertEqual(messages.message_body(self.repo,'commit',oid), '山田太郎'.encode('ISO-2022-JP'))

    def test_text_file_io_is_explicit_utf8_under_the_c_locale(self):
        probe = r'''
import contextlib, io, locale, os, subprocess, sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, sys.argv[1])
import history_messages as messages
assert sys.flags.utf8_mode == 0
assert locale.getencoding().lower() in ('ascii', 'ansi_x3.4-1968')
root = Path(sys.argv[2])
oid = 'a'*40
name = 'commit-message/'+oid
index = {name: ('commit', oid, 1)}
source = root/'.betterleaksignore'
mode = sys.argv[3]
if mode in ('read', 'write'):
    comment = '# caf\u00e9\n' if mode == 'read' else '# synthetic\n'
    source.write_bytes((comment+name+':github-pat:1\n').encode('utf-8'))
    fdopen = os.fdopen
    def opened(*args, **kwargs):
        stream = fdopen(*args, **kwargs)
        if mode == 'write' and len(args) > 1 and args[1] == 'w':
            assert stream.encoding.lower().replace('_', '-') == 'utf-8'
        return stream
    with patch.object(messages.os, 'fdopen', side_effect=opened):
        target = messages.translated_ignores(root, root/'translated.ignore', index)
    assert target.read_bytes() == (name+':github-pat:2\n').encode('utf-8')
else:
    rules = '# caf\u00e9\nrules = []\n'
    seen = []
    def execute(args, **kwargs):
        if '--config' in args:
            seen.append(Path(args[args.index('--config')+1]).read_bytes())
        return subprocess.CompletedProcess(args, 0, b'[]', b'')
    with patch.object(messages, 'GitObjects'), patch.object(messages, 'message_objects', return_value=[]), \
            patch.object(messages, 'executable', return_value='synthetic-scanner'), \
            patch.object(messages.subprocess, 'run', side_effect=execute), contextlib.redirect_stdout(io.StringIO()):
        messages.scan(root, [None], None, rules)
    assert seen == [rules.encode('utf-8')]
'''
        for mode in ('read', 'write', 'config'):
            with self.subTest(mode=mode):
                root = self.base/mode; root.mkdir()
                env = dict(self.env, LC_ALL='C', PYTHONUTF8='0', PYTHONCOERCECLOCALE='0')
                result = subprocess.run([sys.executable, '-B', '-c', probe,
                        str(Path(__file__).resolve().parents[1]/'tools'), str(root), mode],
                        env=env, capture_output=True, encoding='utf-8', timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
