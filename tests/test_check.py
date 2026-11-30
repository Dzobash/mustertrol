"""Exercise the fixed check users receive, with synthetic files only."""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
import warnings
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

    def test_metadata_check_runs_before_privacy_scan(self):
        # A PNG's software note trips both checks; the metadata fix line names
        # the cause, so it must come first.
        calls = []
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            (Path(scratch) / 'project.json').write_text('{"maturity": 1, "visibility": "public"}')
            with patch.object(consumer, 'source_files', return_value=[]), patch.object(consumer, 'validate'), \
                    patch.object(consumer, 'required_ignores'), patch.object(consumer, 'structure'), \
                    patch.object(consumer, 'instruction_check'), patch.object(consumer, 'pattern_path'), \
                    patch.object(consumer, 'metadata_check', side_effect=lambda *a, **k: calls.append('metadata')), \
                    patch.object(consumer, 'scan', side_effect=ValueError('stop')):
                with self.assertRaisesRegex(ValueError, 'stop'):
                    consumer.main()
        self.assertEqual(calls, ['metadata'])


class RequiredIgnoreTests(unittest.TestCase):
    def setUp(self):
        isolated = patch.dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull,
                              GIT_CONFIG_SYSTEM=os.devnull)
        isolated.start()
        self.addCleanup(isolated.stop)

    def check(self, body, nested=None):
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=scratch, check=True,
                           capture_output=True)
            if body is not None:
                (Path(scratch) / '.gitignore').write_text(body)
            for name, content in (nested or {}).items():
                path = Path(scratch) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)
            consumer.required_ignores()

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
            (starter + '![/.]env\n', {}, '.env', False),
            (starter + '![.-/]env\n', {}, '.env', False),
            (starter + '!sub/[.-/]env\n', {}, 'sub/.env', False),
            (starter + '![[:.]env\n', {}, '.env', False),
            (starter + '![.[:foo]env\n', {}, '.env', False),
            (starter + '![[:foo]bar:]baz\n', {}, '.env', True),
            (starter + '![[:.]env:]\n', {}, '.env', True),
            (starter + '![--.]env\n', {}, '.env', False),
            (starter + r'!sub\/.env' + '\n', {}, 'sub/.env', False),
            (starter + r'!sub\/[.-/]env' + '\n', {}, 'sub/.env', False),
            (starter + r'![\/.]env' + '\n', {}, '.env', False),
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

    def test_git_reads_ignored_ignore_files_in_visible_directories(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        cases = (
            ('untracked', '', '!.env\n', False),
            ('tracked', '', '!.env\n', True),
            ('star', '', '*\n!.env\n', False),
            ('root-ignored', 'sub/.gitignore\n', '!.env\n', False),
            ('self-ignored', '', '.gitignore\n!.env\n', False),
        )
        for label, extra, nested, tracked in cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as scratch, \
                    patch.object(consumer, 'ROOT', Path(scratch)):
                root = Path(scratch)
                subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root,
                               check=True, capture_output=True)
                (root / '.gitignore').write_text(starter + extra)
                (root / 'sub').mkdir()
                ignore = root / 'sub/.gitignore'
                ignore.write_text(nested)
                (root / 'sub/.env').touch()
                if tracked:
                    subprocess.run(['git', 'add', '--', 'sub/.gitignore'], cwd=root,
                                   check=True, capture_output=True)
                result = subprocess.run(['git', 'check-ignore', '-q', '--', 'sub/.env'],
                                        cwd=root, capture_output=True)
                self.assertEqual(result.returncode, 1, result.stderr)
                files = consumer.source_files(root)
                if label in ('star', 'root-ignored', 'self-ignored'):
                    self.assertNotIn(ignore, files)
                line = nested.count('\n')
                with self.assertRaisesRegex(ValueError, f'sub/.gitignore:{line}:.*negation'):
                    consumer.required_ignores()

    def test_git_ignored_directories_are_not_descended(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        with tempfile.TemporaryDirectory() as scratch, patch.object(consumer, 'ROOT', Path(scratch)):
            root = Path(scratch)
            subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root,
                           check=True, capture_output=True)
            names = ('.venv', 'node_modules', 'tracked', 'ignored')
            for name in names:
                (root / name / 'deeper').mkdir(parents=True)
                (root / name / '.gitignore').write_text('!.env\n')
                (root / name / 'deeper/.gitignore').write_bytes(b'!.env\0x\n')
                (root / name / '.env').touch()
            subprocess.run(['git', 'add', '--', 'tracked/.gitignore'], cwd=root,
                           check=True, capture_output=True)
            (root / '.gitignore').write_text(starter +
                                           ''.join(name + '/\n' for name in names))
            for name in names:
                result = subprocess.run(['git', 'check-ignore', '-q', '--', name + '/.env'],
                                        cwd=root, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
            iterdir = Path.iterdir

            def visible_only(path):
                self.assertNotIn(path.name, names, 'descended into an ignored directory')
                return iterdir(path)

            with patch.object(Path, 'iterdir', visible_only):
                consumer.required_ignores()

    def test_colon_directory_probes_are_literal(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        cases = ((':x', '/x\n', False), (':x', '/:x\n', True),
                 (':!y', '/y\n', False), (':!y', '/:!y\n', True))
        for name, extra, ignored in cases:
            with self.subTest(name=name, extra=extra), tempfile.TemporaryDirectory() as scratch, \
                    patch.object(consumer, 'ROOT', Path(scratch)):
                root = Path(scratch)
                subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root,
                               check=True, capture_output=True)
                (root / '.gitignore').write_text(starter + extra)
                (root / name).mkdir()
                (root / name / '.gitignore').write_text('!.env\n')
                result = subprocess.run(['git', 'check-ignore', '-q', '--', './' + name],
                                        cwd=root, capture_output=True)
                self.assertEqual(result.returncode, 0 if ignored else 1, result.stderr)
                if ignored:
                    consumer.required_ignores()
                else:
                    with self.assertRaisesRegex(ValueError, name + r'/.gitignore:1:.*negation'):
                        consumer.required_ignores()

    def test_local_excludes_do_not_hide_repository_ignores(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for source in ('info/exclude', 'core.excludesFile'):
            with self.subTest(source=source), tempfile.TemporaryDirectory() as scratch:
                base = Path(scratch)
                root = base / 'repo'
                root.mkdir()
                subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root,
                               check=True, capture_output=True)
                (root / '.gitignore').write_text(starter)
                (root / 'sub').mkdir()
                (root / 'sub/.gitignore').write_text('!.env\n')
                if source == 'info/exclude':
                    (root / '.git/info').mkdir(exist_ok=True)
                    (root / '.git/info/exclude').write_text('sub/\n')
                else:
                    excludes = base / 'excludes'
                    excludes.write_text('sub/\n')
                    subprocess.run(['git', 'config', '--local', 'core.excludesFile', str(excludes)],
                                   cwd=root, check=True, capture_output=True)
                result = subprocess.run(['git', 'check-ignore', '-q', '--', './sub'],
                                        cwd=root, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                with patch.object(consumer, 'ROOT', root), \
                        self.assertRaisesRegex(ValueError, r'sub/.gitignore:1:.*negation'):
                    consumer.required_ignores()

    def test_nested_git_repositories_are_not_descended(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for separate in (False, True):
            with self.subTest(separate_git_dir=separate), tempfile.TemporaryDirectory() as scratch:
                base = Path(scratch)
                root = base / 'repo'
                root.mkdir()
                subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root,
                               check=True, capture_output=True)
                (root / '.gitignore').write_text(starter)
                vendor = root / 'vendor'
                vendor.mkdir()
                args = ['git', 'init', '-b', 'vendor-task']
                if separate:
                    args.append('--separate-git-dir=' + str(base / 'vendor-git'))
                subprocess.run(args, cwd=vendor, check=True, capture_output=True)
                (vendor / '.gitignore').write_text('!.env\n')
                iterdir = Path.iterdir

                def outer_only(path):
                    self.assertNotEqual(path, vendor, 'descended into a nested Git repository')
                    return iterdir(path)

                with patch.object(consumer, 'ROOT', root), patch.object(Path, 'iterdir', outer_only):
                    consumer.required_ignores()

    def test_invalid_git_markers_do_not_hide_repository_ignores(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for directory in (False, True):
            with self.subTest(directory=directory), tempfile.TemporaryDirectory() as scratch, \
                    patch.object(consumer, 'ROOT', Path(scratch)):
                root = Path(scratch)
                subprocess.run(['git', 'init', '-b', 'sample-task'], cwd=root,
                               check=True, capture_output=True)
                (root / '.gitignore').write_text(starter)
                (root / 'sub').mkdir()
                marker = root / 'sub/.git'
                if directory:
                    marker.mkdir()
                else:
                    marker.write_text('not a Git directory\n')
                (root / 'sub/.gitignore').write_text('!.env\n')
                with self.assertRaisesRegex(ValueError, r'sub/.gitignore:1:.*negation'):
                    consumer.required_ignores()

    def test_check_ignore_errors_fail_closed(self):
        run = subprocess.run

        def fail_probe(args, **kwargs):
            if 'check-ignore' in args:
                return subprocess.CompletedProcess(args, 128, b'', b'synthetic Git failure')
            return run(args, **kwargs)

        with patch.object(consumer.subprocess, 'run', side_effect=fail_probe), \
                self.assertRaisesRegex(ValueError, 'cannot determine ignored directories with Git'):
            self.check('\n'.join(consumer.REQUIRED_IGNORES) + '\n', {'sub/.gitignore': ''})

    def test_double_hyphen_brackets_do_not_warn(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        for pattern, error in (('![--.]env', 'negation can re-include required line: .env'),
                               ('![a--z]env', 'invalid pattern in ignore negation')):
            with self.subTest(pattern=pattern), warnings.catch_warnings():
                warnings.simplefilter('error', FutureWarning)
                consumer.re.purge()
                with self.assertRaisesRegex(ValueError, error):
                    self.check(starter + pattern + '\n')

    def test_nul_in_any_checked_ignore_file_is_named(self):
        starter = '\n'.join(consumer.REQUIRED_IGNORES) + '\n'
        cases = (
            (starter + '!.env\0x\n', {}, '.gitignore'),
            (starter + '# comment\0\n', {}, '.gitignore'),
            (starter, {'sub/.gitignore': '.gitignore\n!.env\0x\n'}, 'sub/.gitignore'),
        )
        for body, nested, name in cases:
            with self.subTest(name=name):
                with self.assertRaises(ValueError) as caught:
                    self.check(body, nested)
                self.assertIn(name, str(caught.exception))
                self.assertIn('NUL byte', str(caught.exception))
                self.assertEqual(str(caught.exception).splitlines(), [name + ': NUL byte in ignore file'])

    def test_ineffective_parent_exception_remains_conservative(self):
        with self.assertRaisesRegex(ValueError, 'negation'):
            self.check('\n'.join(consumer.REQUIRED_IGNORES) + '\ndocs/\n!docs/.env\n')
