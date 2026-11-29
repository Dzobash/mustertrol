"""Exercise the fixed check users receive, with synthetic files only."""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

FIXED = Path(__file__).resolve().parents[1] / 'template/files'
sys.path.insert(0, str(FIXED / 'tools'))
spec = importlib.util.spec_from_file_location('consumer_check', FIXED / 'tools/check.py')
consumer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(consumer)


class CheckTests(unittest.TestCase):
    def test_structure_blocks_faults_in_copied_tool(self):
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            root = Path(scratch)
            target = root / 'README.md'
            for body in ('# Title\n\n[missing](absent.md)\n', '# Title\ntrailing \n', '# Title\n<<<<<<< ours\n', '# Title'):
                target.write_text(body)
                with self.assertRaises(ValueError):
                    consumer.structure([target])
            target.write_text('# Title\n')
            consumer.structure([target])

    def test_gate_stops_before_secret_scanner_when_patterns_missing(self):
        # An assembled gate also runs this path in the sample suite. Here prove
        # that a refused privacy stage cannot reach a scanner or downstream tool.
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            (Path(scratch) / 'project.json').write_text('{"maturity": 1, "visibility": "private"}')
            with patch.object(consumer, 'source_files', return_value=[]), patch.object(consumer, 'validate'), patch.object(consumer, 'required_ignores'), patch.object(consumer, 'structure'), patch.object(consumer, 'instruction_check'), patch.object(consumer, 'pattern_path', return_value=Path('/synthetic/missing')), patch.object(consumer, 'scan', side_effect=ValueError('tier 2 NOT RUN')), patch.object(consumer, 'secrets') as secrets:
                with self.assertRaisesRegex(ValueError, 'NOT RUN'):
                    consumer.main()
                secrets.assert_not_called()


class RequiredIgnoreTests(unittest.TestCase):
    def check(self, body, nested=None):
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            if body is not None:
                (Path(scratch) / '.gitignore').write_text(body)
            files = [Path(scratch) / '.gitignore'] if body is not None else []
            for name, content in (nested or {}).items():
                path = Path(scratch) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
                files.append(path)
            consumer.required_ignores(files)

    def test_each_missing_rule_is_named(self):
        for required in consumer.REQUIRED_IGNORES:
            body = '\n'.join(line for line in consumer.REQUIRED_IGNORES if line != required) + '\n'
            with self.subTest(required=required), self.assertRaises(ValueError) as caught:
                self.check(body)
            self.assertIn('missing required line: ' + required, str(caught.exception))
        with self.assertRaises(ValueError) as caught:
            self.check(None)
        for required in consumer.REQUIRED_IGNORES:
            self.assertIn('missing required line: ' + required, str(caught.exception))

    def test_tailored_rules_and_unrelated_exceptions_pass(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for extra in ('', '.venv/\nnode_modules/\ntarget/\ndist/\n', '!README.md\n!docs/*.md\n![[:digit:]].md\n',
                      '#!.tools/\n\\!.tools/\n'):
            self.check(starter + extra)

    def test_negations_cannot_reopen_protected_names(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for pattern, required in (('!.tools/', '.tools/'), ('!nested/.cache/', '.cache/'),
                                  ('!.env', '.env'), ('![^x]env', '.env'),
                                  ('![[:punct:]]env', '.env'), ('![a[:punct:]]env', '.env'), ('!__pycache__/', '__pycache__/'),
                                  ('!*.pyc', '*.pyc'), ('!specific.pyc', '*.pyc'),
                                  ('!*.py[c]', '*.pyc'), ('!?.pyc/', '*.pyc'),
                                  ('!.t?p/', '.tmp/'), ('!.tmp/', '.tmp/'), ('!*', '.env'),
                                  ('!**/*', '.env')):
            with self.subTest(pattern=pattern):
                with self.assertRaises(ValueError) as caught:
                    self.check(starter + pattern + '\n')
                self.assertIn('negation can re-include required line: ' + required, str(caught.exception))

    def test_earlier_negation_is_overridden_by_required_rule(self):
        self.check('!*\n' + '\n'.join(consumer.REQUIRED_IGNORES) + '\n')

    def test_gate_refuses_missing_ignores_before_scanning(self):
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            (Path(scratch) / 'project.json').write_text('{"maturity": 1, "visibility": "private"}')
            with patch.object(consumer, 'validate'), patch.object(consumer, 'source_files', return_value=[]), patch.object(consumer, 'scan') as scan:
                with self.assertRaisesRegex(ValueError, 'missing required line'):
                    consumer.main()
                scan.assert_not_called()

    def test_tool_copies_share_ignore_logic(self):
        root = FIXED.parents[1]
        fixed = (FIXED / 'tools/check.py').read_text()
        start = fixed.index('# These six starter rules')
        end = fixed.index('def structure(files):')
        for name in ('tools/check.py', 'examples/integer-total/tools/check.py'):
            text = (root / name).read_text()
            self.assertIn(fixed[start:end], text)

    def test_nested_negations_name_the_file_and_line(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for name in ('sub/.gitignore', 'sub/deeper/.gitignore'):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name + ':2:.*negation'):
                self.check(starter, {name: '# local exception\n!.env\n'})

    def test_git_line_endings_bom_and_trailing_spaces(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for body in ('\ufeff' + starter, starter.replace('\n', '\r\n'),
                     starter.replace('\n', '   \n')):
            with self.subTest(body=repr(body)):
                self.check(body)
        with self.assertRaisesRegex(ValueError, 'missing required line: .env'):
            self.check(starter.replace('.env\n', '#\x0c.env\n'))
        with self.assertRaisesRegex(ValueError, 'missing required line: .env'):
            self.check(starter.replace('.env\n', '.env\\ \n'))

    def test_double_star_required_lines_and_safe_env_example(self):
        self.check('\n'.join('**/' + rule for rule in consumer.REQUIRED_IGNORES) +
                   '\n.env.*\n!.env.example\n')

    def test_invalid_negation_is_a_named_failure(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        with self.assertRaisesRegex(ValueError, r'.gitignore:7: invalid pattern'):
            self.check(starter + '![[:digit:]z-a]env\n')

    def test_parser_matches_real_git_review_inputs(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        cases = [
            (starter, {'sub/.gitignore': '!.env\n'}, 'sub/.env', False),
            (starter + '![' + '\\' + '].]env\n', {}, '.env', False),
            (starter.replace('.env\n', '#\x0c.env\n'), {}, '.env', False),
            ('\ufeff' + starter, {}, '.env', True),
            (starter.replace('\n', '   \n'), {}, '.env', True),
            (starter.replace('.env\n', '**/.env\n'), {}, 'sub/.env', True),
            (starter.replace('.env\n', '.env\\ \n'), {}, '.env', False),
            (starter + '.env.*\n!.env.example\n', {}, '.env.example', False),
        ]
        for body, nested, target, ignored in cases:
            with self.subTest(target=target, body=repr(body)), tempfile.TemporaryDirectory() as scratch:
                root = Path(scratch)
                subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root, check=True,
                               capture_output=True)
                (root / '.gitignore').write_text(body)
                for name, text in nested.items():
                    path = root / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(text)
                path = root / target
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
                result = subprocess.run(['git', 'check-ignore', '-q', '--', target], cwd=root,
                                        capture_output=True, env=dict(os.environ,
                                        GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull))
                self.assertIn(result.returncode, (0, 1), result.stderr)
                self.assertEqual(result.returncode == 0, ignored)
                if ignored or target.endswith('.example'):
                    self.check(body, nested)
                else:
                    with self.assertRaises(ValueError):
                        self.check(body, nested)

    def test_nested_ignored_file_is_outside_scanned_inventory(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            root = Path(scratch)
            subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root, check=True, capture_output=True)
            (root / '.gitignore').write_text(starter + 'ignored/\n')
            for name in ('scanned', 'ignored'):
                (root / name).mkdir()
                (root / name / '.gitignore').write_text('!.env\n')
            files = consumer.source_files(root)
            self.assertNotIn(root / 'ignored/.gitignore', files)
            with self.assertRaisesRegex(ValueError, 'scanned/.gitignore:1:'):
                consumer.required_ignores(files)

    def test_ineffective_parent_exception_remains_conservative(self):
        with self.assertRaisesRegex(ValueError, 'negation'):
            self.check('\n'.join(consumer.REQUIRED_IGNORES) + '\ndocs/\n!docs/.env\n')
