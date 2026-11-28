"""One private Git object reader per scan, with metadata checked before content."""
import contextlib
import io
import os
import subprocess
import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from unittest.mock import patch

import history_messages as messages
import test_history_padding as padding


class BatchTests(padding.PaddingTests):
    test_every_binary_looking_opening_in_commit_and_tag_is_scanned = None
    test_real_lines_and_secret_ignores_for_both_message_kinds = None
    test_padding_line_finding_is_not_run_without_printing_text = None

    def test_commit_and_nested_tag_reads_share_one_git_batch_process(self):
        for n in range(12):
            self.commit(f'safe {n}\n',f'test: synthetic {n}')
        self.git('tag','-a','inner','-m','Safe')
        self.git('tag','-a','outer','inner','-m','Safe outer')
        popen = subprocess.Popen; calls = []
        def start(args,**kwargs):
            if 'cat-file' in args: calls.append(args)
            return popen(args,**kwargs)
        with patch.dict(os.environ,self.env), patch.object(messages.subprocess,'Popen',side_effect=start), contextlib.redirect_stdout(io.StringIO()):
            messages.scan(self.repo,[None],None,self.patterns.read_text())
        self.assertEqual(len(calls),1)
        self.assertTrue('--batch' in calls[0] or '--batch-command' in calls[0])

    def test_size_limit_precedes_content_request_and_reader_is_closed_on_refusal(self):
        oid = self.raw_commit(b'x'*(messages.MAX_OBJECT_BYTES+1))
        self.git('update-ref','refs/heads/large',oid)
        popen = subprocess.Popen; readers = []; requests = []
        class Input:
            def __init__(self, stream): self.stream = stream
            def write(self, value): requests.append(value); return self.stream.write(value)
            def flush(self): return self.stream.flush()
            def close(self): return self.stream.close()
        def start(args,**kwargs):
            process = popen(args,**kwargs)
            if 'cat-file' in args and '--batch-command' in args:
                process.stdin = Input(process.stdin); readers.append(process)
            return process
        with patch.dict(os.environ,self.env), patch.object(messages.subprocess,'Popen',side_effect=start), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(ValueError,'NOT RUN: Git message object exceeds supported size'):
                messages.scan(self.repo,[None],None,self.patterns.read_text())
        self.assertEqual(len(readers),1)
        self.assertNotIn(b'contents '+oid.encode()+b'\n',requests)
        self.assertIsNotNone(readers[0].poll())

    def test_missing_object_and_wrong_expected_type_stop_as_not_run(self):
        with patch.dict(os.environ,self.env):
            for oid,kind in (('f'*40,'commit'),(self.git('rev-parse','HEAD:sample.txt').stdout.strip(),'commit')):
                with self.assertRaisesRegex(ValueError,'NOT RUN'):
                    messages.message_body(self.repo,kind,oid)

    def test_missing_batch_capability_fails_closed_without_leaking_diagnostics(self):
        popen = subprocess.Popen; readers = []
        def start(args,**kwargs):
            if 'cat-file' in args:
                args = [sys.executable,'-c',"import sys; print('synthetic-private-diagnostic',file=sys.stderr); sys.exit(129)"]
                process = popen(args,**kwargs); readers.append(process)
                return process
            return popen(args,**kwargs)
        output = io.StringIO()
        with patch.dict(os.environ,self.env), patch.object(messages.subprocess,'Popen',side_effect=start), contextlib.redirect_stdout(output):
            with self.assertRaisesRegex(ValueError,'NOT RUN'):
                messages.scan(self.repo,[None],None,self.patterns.read_text())
        self.assertEqual(len(readers),1)
        self.assertIsNotNone(readers[0].poll())
        self.assertNotIn('synthetic-private-diagnostic',output.getvalue())
