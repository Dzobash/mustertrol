"""Simulated user interviews only, with synthetic candidates and a temporary home."""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import privacy_init as helper
from privacy_rules import parse_rules, literal_value


class HelperTests(unittest.TestCase):
    def setUp(self):
        self.space=tempfile.TemporaryDirectory()
        self.addCleanup(self.space.cleanup)
        self.base=Path(self.space.name)
        self.root=self.base/'repo';self.root.mkdir();(self.root/'.git').mkdir()
        self.path=self.base/'home'/'personal.toml'
        self.env=patch.dict(os.environ, HOME=str(self.base/'home'), PROJECT_PRIVACY_FILE=str(self.path))
        self.env.start();self.addCleanup(self.env.stop)

    def interview(self, answers, values, candidates=None):
        answers, values=iter(answers),iter(values)
        out=io.StringIO();prompts=[]
        def secret(prompt):
            prompts.append(prompt)
            return next(values)
        with contextlib.redirect_stdout(out):
            helper.interview(self.path,self.root,ask=lambda prompt:next(answers),secret=secret,
                             candidates=candidates or (lambda root:{}))
        return out.getvalue(),prompts

    def test_multiple_values_skipped_categories_local_offers_and_no_value_output(self):
        candidates=lambda root:{'email':[('Git e-mail address','person@example.com')],
                                'host':[('host name','truenas-example')]}
        # fullname skipped; username has two values; e-mail accepts local plus extra.
        values=['','example-user','another-user','','second@example.com','','','','','','']
        output,prompts=self.interview(['y','y','y','y'],values,candidates)
        rules=parse_rules(self.path.read_text())
        self.assertEqual(len(rules),5)
        self.assertEqual(sum(r['id'].startswith('personal-username-') for r in rules),2)
        for value in ('example-user','another-user','person@example.com','truenas-example','second@example.com'):
            self.assertNotIn(value,output)
        self.assertIn('Another username or account name?', '\n'.join(prompts))
        self.assertEqual(self.path.stat().st_mode & 0o777,0o600)
        self.assertEqual(self.path.parent.stat().st_mode & 0o777,0o700)

    def test_skip_every_category_warns_then_append_without_losing_rules(self):
        output,_=self.interview(['n','y'],['']*8)
        self.assertIn('WARNING: no rules',output)
        self.assertEqual(parse_rules(self.path.read_text()),[])
        self.interview(['n','y'],['','example-user','']+['']*6)
        original=parse_rules(self.path.read_text())
        self.interview(['n','y'],['','another-user','']+['']*6)
        rules=parse_rules(self.path.read_text())
        self.assertEqual(rules[0],original[0]);self.assertEqual(len(rules),2)
        self.assertEqual(rules[1]['id'],'personal-username-2')

    def test_legacy_conversion_is_explicit_and_preserves_literal_meaning(self):
        self.path.parent.mkdir();self.path.write_text('# Legacy\nexample-user\ntruenas-example\nperson@example.com\n')
        self.path.chmod(0o600);before=self.path.read_bytes()
        self.interview(['n'],[])
        self.assertEqual(self.path.read_bytes(),before)
        self.interview(['y','n','y'],['']*8)
        rules=parse_rules(self.path.read_text())
        self.assertEqual([literal_value(r['regex']) for r in rules],['example-user','truenas-example','person@example.com'])
        self.assertTrue(all(r['id'].startswith('personal-other-') for r in rules))

    def test_decline_or_invalid_input_never_writes(self):
        self.interview(['n','n'],['']*8)
        self.assertFalse(self.path.exists());self.assertFalse(self.path.parent.exists())
        with self.assertRaises(ValueError):
            self.interview(['n'],['line\nbreak'])
        self.assertFalse(self.path.exists())

    def test_repositories_symlinks_fifo_and_changed_files_refused(self):
        for path in (self.root/'personal.toml',):
            with self.assertRaises(ValueError):
                helper.save(path,self.root,None,[])
        self.path.parent.mkdir();self.path.write_text('rules=[]\n');self.path.chmod(0o600)
        original=self.path.read_bytes();self.path.write_text('# changed\n')
        with self.assertRaisesRegex(ValueError,'changed'):
            helper.save(self.path,self.root,original,[])
        link=self.base/'link';link.symlink_to(self.path)
        with self.assertRaises(ValueError):
            helper.interview(link,self.root)
        fifo=self.base/'fifo';os.mkfifo(fifo,0o600)
        with self.assertRaises(ValueError):
            helper.read_private(fifo)
        self.assertFalse(list(self.path.parent.glob('.personal-rules-*')))

    def test_hidden_input_refuses_echo_fallback(self):
        import warnings
        def fallback(prompt):
            warnings.warn('cannot hide input', helper.getpass.GetPassWarning)
            self.fail('must never reach echo fallback')
        with patch.object(helper.getpass, 'getpass', side_effect=fallback):
            with self.assertRaises(helper.getpass.GetPassWarning):
                helper.hidden_input('Synthetic value? ')

    def test_local_candidates_use_only_synthetic_sources(self):
        from subprocess import CompletedProcess
        with patch.object(helper.subprocess,'run',side_effect=[CompletedProcess([],0,'Example Person\n',''),CompletedProcess([],0,'person@example.com\n','')]), \
                patch.object(helper.getpass,'getuser',return_value='example-user'), \
                patch.object(helper.socket,'gethostname',return_value='truenas-example'):
            data=helper.local_candidates(self.root)
        self.assertEqual(data['home'][0][1],str(self.base/'home'))
        self.assertEqual(data['email'][0][1],'person@example.com')
        self.assertEqual(data['host'][0][1],'truenas-example')
