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
        source = patch.object(helper, 'local_candidates', side_effect=AssertionError('real local-value source forbidden in tests'))
        source.start(); self.addCleanup(source.stop)

    def interview(self, answers, values, candidates=None, *, opening=None):
        if opening is None:
            opening = ['a'] if not self.path.exists() else []
        answers, values=iter([*opening, *answers]),iter(values)
        out=io.StringIO();prompts=[]
        def value_input(prompt):
            prompts.append(prompt)
            return next(values)
        def ask(prompt):
            prompts.append(prompt)
            return next(answers)
        with contextlib.redirect_stdout(out):
            helper.interview(self.path,self.root,ask=ask,value_input=value_input,
                             candidates=candidates or (lambda root:{}))
        return out.getvalue(),prompts

    def test_no_file_menu_requires_confirmation_to_save_blank_rules(self):
        output, prompts = self.interview(['b', 'y'], [], opening=[])
        self.assertIn('No personal rules file yet.\n[a] Add personal values now\n'
                      '[b] Go without: save a blank file\n[q] Quit\n', output)
        self.assertIn('Going without means:\n'
                      '- Your name, e-mail address, user name, host names and similar values\n'
                      '  are NOT checked before commits and pushes.\n'
                      '- If one of them ends up in a file, nothing warns you. Once it is pushed\n'
                      '  to a public repository, it cannot be taken back.\n'
                      '- Still checked: passwords and tokens, and addresses of your own systems.\n'
                      'You can add values at any time with: make privacy-init\n', output)
        self.assertEqual(prompts, ['Choice [a/b/q]: ', 'Save a blank file and go without? [y/N] '])
        self.assertEqual(parse_rules(self.path.read_text()), [])
        self.assertTrue(self.path.read_text().startswith('#'))
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.path.parent.stat().st_mode & 0o777, 0o700)
        helper.local_candidates.assert_not_called()

    def test_blank_decline_returns_to_menu_and_quit_or_interruption_never_writes(self):
        for answer in ('', 'n', 'no', 'anything'):
            with self.subTest(answer=answer):
                output, prompts = self.interview(['b', answer, 'q'], [], opening=[])
                self.assertEqual(prompts.count('Choice [a/b/q]: '), 2)
                self.assertEqual(output.count('No personal rules file yet.'), 2)
                self.assertFalse(self.path.exists())
                self.assertFalse(self.path.parent.exists())
        self.interview(['invalid', 'q'], [], opening=[])
        self.assertFalse(self.path.exists())
        for interruption in (EOFError, KeyboardInterrupt):
            for answers in ([], ['b']):
                responses = iter(answers)
                def ask(prompt):
                    try:
                        return next(responses)
                    except StopIteration:
                        raise interruption()
                with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(interruption):
                    helper.interview(self.path, self.root, ask=ask, candidates=lambda root: {})
                self.assertFalse(self.path.exists())
                self.assertFalse(self.path.parent.exists())
        helper.local_candidates.assert_not_called()

    def test_visible_local_offers_multiple_values_and_counts_only_summary(self):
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
        self.assertIn('Use Git e-mail address person@example.com? [y/N] ', prompts)
        self.assertIn('Use host name truenas-example? [y/N] ', prompts)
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
            helper.interview(link,self.root,candidates=lambda root: {})
        fifo=self.base/'fifo';os.mkfifo(fifo,0o600)
        with self.assertRaises(ValueError):
            helper.read_private(fifo)
        self.assertFalse(list(self.path.parent.glob('.personal-rules-*')))

    def test_normal_input_handles_values_and_local_questions(self):
        # Exercise the production input defaults without reading a real terminal.
        answers = ['a', 'n', '', 'example-user', '', '', '', '', '', '', '', 'y']
        with patch('builtins.input', side_effect=answers) as visible, \
                patch.object(helper.getpass, 'getpass', side_effect=AssertionError('hidden input is forbidden')), \
                contextlib.redirect_stdout(io.StringIO()):
            helper.interview(self.path, self.root, candidates=lambda root: {})
        self.assertIn('Username or account name? (Enter to finish) ', [call.args[0] for call in visible.call_args_list])
        self.assertEqual(literal_value(parse_rules(self.path.read_text())[0]['regex']), 'example-user')

    def test_main_requires_terminal_input_and_output_before_any_interview(self):
        for stdin, stdout in ((False, False), (False, True), (True, False)):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), patch.object(sys, 'argv', ['privacy_init.py']), \
                    patch.object(sys.stdin, 'isatty', return_value=stdin), \
                    patch.object(sys.stdout, 'isatty', return_value=stdout), \
                    patch('builtins.input') as ask, patch.object(helper, 'interview') as interview, \
                    patch.object(helper, 'pattern_path') as path:
                self.assertEqual(helper.main(), 1)
                ask.assert_not_called(); interview.assert_not_called(); path.assert_not_called()
            self.assertIn('input and output must both be real terminals', out.getvalue())

    def test_real_entry_point_refuses_redirected_streams_without_touching_file(self):
        import subprocess
        script = Path(helper.__file__).resolve()
        result = subprocess.run([sys.executable, str(script)], env=os.environ,
                                input='', text=True, capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.strip(),
                         'Privacy initialization refused: input and output must both be real terminals.')
        self.assertEqual(result.stderr, '')
        self.assertFalse(self.path.exists())

    def test_main_notice_and_enter_pause_precede_interview(self):
        out = io.StringIO(); events = []
        with contextlib.redirect_stdout(out), patch.object(sys, 'argv', ['privacy_init.py']), \
                patch.object(sys.stdin, 'isatty', return_value=True), \
                patch.object(sys.stdout, 'isatty', return_value=True), \
                patch('builtins.input', side_effect=lambda prompt: events.append('pause')), \
                patch.object(helper, 'pattern_path', return_value=self.path), \
                patch.object(helper, 'interview', side_effect=lambda *args: events.append('interview')):
            self.assertEqual(helper.main(), 0)
        self.assertEqual(events, ['pause', 'interview'])
        for text in ('shows the values', 'private place', 'screen share or recording', 'other people'):
            self.assertIn(text, out.getvalue())

    def test_second_changed_file_check_preserves_late_update_and_removes_temporary(self):
        self.path.parent.mkdir()
        self.path.write_text('rules = []\n'); self.path.chmod(0o600)
        original = self.path.read_bytes()
        late = '# synthetic update after temporary write\n'
        def changed_after_write(fd):
            self.path.write_text(late)
        with patch.object(helper.os, 'fsync', side_effect=changed_after_write) as fsync:
            with self.assertRaisesRegex(ValueError, 'changed during the interview'):
                helper.save(self.path, self.root, original, [])
        fsync.assert_called_once()
        self.assertEqual(self.path.read_text(), late)
        self.assertFalse(list(self.path.parent.glob('.personal-rules-*')))

    def refusal_output(self, action):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(sys, 'argv', ['privacy_init.py']), \
                patch.object(sys.stdin, 'isatty', return_value=True), \
                patch.object(sys.stdout, 'isatty', return_value=True), \
                patch('builtins.input', return_value=''), \
                patch.object(helper, 'pattern_path', return_value=self.path), \
                patch.object(helper, 'interview', side_effect=lambda *args: action()):
            self.assertEqual(helper.main(), 1)
        self.assertNotIn(str(self.path), out.getvalue())
        self.assertNotIn('example-user', out.getvalue())
        return out.getvalue().splitlines()[-1]

    def test_refusals_distinguish_permissions_owner_repository_symlink_rules_and_changes(self):
        self.path.parent.mkdir(); self.path.write_text('rules = []\n'); self.path.chmod(0o644)
        messages = []
        messages.append(self.refusal_output(lambda: helper.read_private(self.path)))
        self.assertIn('permissions must be owner-only', messages[-1])
        self.path.chmod(0o600)
        from types import SimpleNamespace
        wrong_owner = SimpleNamespace(st_mode=0o100600, st_uid=os.getuid()+1)
        with patch.object(helper.os, 'fstat', return_value=wrong_owner):
            messages.append(self.refusal_output(lambda: helper.read_private(self.path)))
        self.assertIn('belong to the current user', messages[-1])
        messages.append(self.refusal_output(lambda: helper.validate_path(self.root/'example-user', self.root)))
        self.assertIn('outside every repository', messages[-1])
        link=self.base/'link';link.symlink_to(self.path)
        messages.append(self.refusal_output(lambda: helper.validate_path(link,self.root)))
        self.assertIn('must not use symlinks', messages[-1])
        messages.append(self.refusal_output(lambda: helper.existing_rules(b'[[rules]]\nid="example-user"\n')))
        self.assertIn('invalid personal rules', messages[-1])
        messages.append(self.refusal_output(lambda: helper.save(self.path,self.root,b'older version',[])))
        self.assertIn('changed during the interview', messages[-1])
        self.assertEqual(len(set(messages)),6)
        self.assertEqual(self.path.read_text(),'rules = []\n')

    def test_other_refusals_never_relay_underlying_paths_or_values(self):
        def denied(): raise PermissionError('example-user ' + str(self.path))
        def failed(): raise OSError('example-user ' + str(self.path))
        self.assertIn('file access denied',self.refusal_output(denied))
        self.assertIn('file operation failed (details withheld)',self.refusal_output(failed))
        self.assertIn('path must be absolute',self.refusal_output(lambda: helper.validate_path(Path('example-user'),self.root)))
        self.assertIn('invalid personal rules',self.refusal_output(lambda: helper.existing_rules(b'\xffexample-user')))
        self.assertIn('valid single-line text',self.refusal_output(lambda: helper.enter_value([], 'username', 'example-user\n')))
        fifo=self.base/'fifo';os.mkfifo(fifo,0o600)
        self.assertIn('must be a regular file',self.refusal_output(lambda: helper.read_private(fifo)))

    def test_racing_new_file_is_reported_as_changed_without_overwriting(self):
        def racing_link(source, destination):
            destination.write_text('# synthetic concurrent creation\n')
            destination.chmod(0o600)
            raise FileExistsError('example-user ' + str(destination))
        with patch.object(helper.os, 'link', side_effect=racing_link):
            message=self.refusal_output(lambda: helper.save(self.path,self.root,None,[]))
        self.assertIn('changed during the interview',message)
        self.assertEqual(self.path.read_text(),'# synthetic concurrent creation\n')
        self.assertFalse(list(self.path.parent.glob('.personal-rules-*')))

    def test_local_candidates_are_injected_without_calling_the_real_source(self):
        from unittest.mock import Mock
        candidates = Mock(return_value={'fullname': [('synthetic name', 'Example Person')]})
        self.interview(['y','y','y'], ['']*8, candidates=candidates)
        candidates.assert_called_once_with(self.root)
        self.assertEqual(literal_value(parse_rules(self.path.read_text())[0]['regex']), 'Example Person')
        helper.local_candidates.assert_not_called()

    def test_offered_and_typed_controls_are_rejected_before_display_or_storage(self):
        from unittest.mock import Mock
        for number in (*range(32), *range(127,160)):
            value = 'example' + chr(number) + 'user'
            for offered in (True,False):
                with self.subTest(number=number,offered=offered):
                    rules = []; out = io.StringIO()
                    ask = Mock(return_value='y')
                    values = Mock(return_value='' if offered else value)
                    candidates = {'fullname': [('synthetic source',value)]} if offered else {}
                    with contextlib.redirect_stdout(out), self.assertRaisesRegex(ValueError,'valid single-line text'):
                        helper.collect(rules,candidates,ask,values)
                    ask.assert_not_called()
                    self.assertNotIn(value,out.getvalue())
                    self.assertEqual(rules,[])
                    helper.local_candidates.assert_not_called()
