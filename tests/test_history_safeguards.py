"""Run message safeguards alone so patch preflights cannot hide regressions."""
import contextlib
import io
import os
import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from unittest.mock import patch

import history_messages as messages
import test_history_padding as padding


class SafeguardTests(padding.PaddingTests):
    # Inherit fixture methods, but avoid rerunning the padding cases here.
    test_every_binary_looking_opening_in_commit_and_tag_is_scanned = None
    test_real_lines_and_secret_ignores_for_both_message_kinds = None
    test_padding_line_finding_is_not_run_without_printing_text = None

    def test_message_run_enforces_ignoring_inline_allow_comments_itself(self):
        self.commit('safe\n','test: message\n\ntruenas-example gitleaks:allow')
        command = messages.command
        def without_shared_flag(*args,**kwargs):
            return [arg for arg in command(*args,**kwargs) if arg != '--ignore-gitleaks-allow']
        output = io.StringIO()
        with patch.dict(os.environ,self.env), patch.object(messages,'command',side_effect=without_shared_flag), contextlib.redirect_stdout(output):
            with self.assertRaisesRegex(ValueError,'tier 2 FAIL'):
                messages.scan(self.repo,[None],None,self.patterns.read_text())
        self.assertIn('personal-host-1 commit message',output.getvalue())
        self.assertNotIn('truenas-example',output.getvalue())

    def test_message_run_alone_refuses_personal_entries_in_either_ignore_file(self):
        for name in ('.betterleaksignore','.gitleaksignore'):
            (self.repo/name).write_text('commit-message/'+('a'*40)+':personal-host-1:3\n')
            with patch.dict(os.environ,self.env), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(ValueError,'personal findings cannot be dismissed'):
                    messages.scan(self.repo,[None],None,self.patterns.read_text())
            (self.repo/name).unlink()

    def test_private_scratch_modes_are_exact_during_both_tiers_and_removed(self):
        self.commit('safe\n','test: harmless message')
        self.git('tag','-a','item','-m','Harmless tag')
        run = messages.subprocess.run
        scratches = []
        def execute(args,**kwargs):
            if len(args)>1 and args[1]=='dir':
                target = kwargs['cwd']; scratch = target.parent; scratches.append(scratch)
                for path in (scratch,*scratch.rglob('*')):
                    self.assertEqual(path.stat().st_mode & 0o777,0o700 if path.is_dir() else 0o600)
                if '--config' in args:
                    self.assertTrue((scratch/'personal.toml').is_file())
            return run(args,**kwargs)
        with patch.dict(os.environ,self.env), patch.object(messages.subprocess,'run',side_effect=execute), contextlib.redirect_stdout(io.StringIO()):
            messages.scan(self.repo,[None],None,self.patterns.read_text())
        self.assertEqual(len(scratches),2)
        self.assertTrue(all(not p.exists() for p in scratches))
