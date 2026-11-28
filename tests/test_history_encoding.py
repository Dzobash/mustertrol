"""Encoding headers are refused before message bytes reach either scanner tier."""
import os
import subprocess
import unittest
import sys
from pathlib import Path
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
