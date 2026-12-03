"""Verify the real example's fixed files and run it without downloading a scanner."""
import json
import contextlib
import io
import os
import runpy
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import template_samples
import tool_tree

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / 'examples/integer-total'


class ExampleTests(unittest.TestCase):
    def test_fixed_bytes_modes_answers_and_program(self):
        manifest = json.loads((ROOT / 'template/manifest.json').read_text(encoding='utf-8'))
        answers = json.loads((EXAMPLE / 'project.json').read_text(encoding='utf-8'))
        self.assertEqual(answers['template_version'], manifest['template_version'])
        self.assertTrue(answers['produces_runtime'])
        self.assertEqual(answers['logging_applicability'], 'required')
        for source, target in template_samples.selection(manifest, answers):
            self.assertEqual(source.read_bytes(), (EXAMPLE / target).read_bytes(), str(target))
            self.assertEqual(stat.S_IMODE(source.stat().st_mode), stat.S_IMODE((EXAMPLE / target).stat().st_mode), str(target))
        result = subprocess.run([sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-v'], cwd=EXAMPLE, capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_regeneration_reproduces_every_fixed_file(self):
        with tempfile.TemporaryDirectory() as scratch:
            repo = Path(scratch) / 'integer-total'
            shutil.copytree(EXAMPLE, repo, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            manifest = json.loads((ROOT / 'template/manifest.json').read_text(encoding='utf-8'))
            answers = json.loads((repo / 'project.json').read_text(encoding='utf-8'))
            selected = template_samples.selection(manifest, answers)
            for _, target in selected:
                (repo / target).write_bytes(b'drifted\n')
                (repo / target).chmod(0o600)
            (repo / 'tools/stray.py').write_text('# unlisted\n', encoding='utf-8')
            with contextlib.redirect_stdout(io.StringIO()):
                tool_tree.sync_example(repo, ROOT / 'template')
            for source, target in selected:
                path = repo / target
                self.assertEqual(path.read_bytes(), source.read_bytes(), target.as_posix())
                self.assertEqual(stat.S_IMODE(path.stat().st_mode),
                                 stat.S_IMODE(source.stat().st_mode), target.as_posix())
            self.assertFalse((repo / 'tools/stray.py').exists())
            self.assertTrue((repo / 'tools/project_checks.py').is_file())
            (repo / 'project.json').write_text(
                json.dumps(dict(answers, template_version='round-2t-v0')), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'template_version'):
                tool_tree.sync_example(repo, ROOT / 'template')

    def test_tailored_pins_and_ignores_are_not_fixed(self):
        manifest = json.loads((ROOT / 'template/manifest.json').read_text(encoding='utf-8'))
        fixed = {entry['target'] for entry in manifest['files']}
        for name in ('.gitignore', 'mise.toml'):
            self.assertNotIn(name, fixed)
            self.assertIn(name, manifest['tailored_files'])
            self.assertTrue((EXAMPLE / name).is_file())
        self.assertIn('python = "3.14"', (EXAMPLE / 'mise.toml').read_text(encoding='utf-8'))
        self.assertNotIn('tools/version_lock.py', fixed)
        self.assertNotIn('template/version-lock.json', fixed)

    def test_copied_example_gate_reaches_unavailable_scanner(self):
        with tempfile.TemporaryDirectory() as scratch:
            base = Path(scratch)
            repo = base / 'repo'
            shutil.copytree(EXAMPLE, repo, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
            # Deliberately expose only the standard tools; never discover or run
            # a real scanner from the host's PATH.
            toolbox = base / 'bin'
            toolbox.mkdir()
            for name in ('git', 'make', 'python3'):
                (toolbox / name).symlink_to(shutil.which(name))
            env = dict(PATH=str(toolbox), LANG='C.UTF-8', PYTHONDONTWRITEBYTECODE='1',
                       TMPDIR=tempfile.gettempdir(),
                       GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1',
                       PROJECT_PRIVACY_FILE=str(base / 'synthetic-patterns.txt'))
            subprocess.run(['git', 'init', '-b', 'example-task'], cwd=repo, env=env, check=True, capture_output=True)
            missing = template_samples.command(repo, env, ['make', 'check'])
            self.assertNotEqual(missing.returncode, 0)
            self.assertIn('tier 2 NOT RUN: external pattern file missing', missing.stdout)
            (base / 'synthetic-patterns.txt').write_text('# Synthetic, deliberately unfilled test fixture\n', encoding='utf-8')
            (base / 'synthetic-patterns.txt').chmod(0o600)
            result = template_samples.command(repo, env, ['make', 'check'])
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('PASS: privacy tier 3', result.stdout)
            self.assertIn('tier 2 NOT RUN: Betterleaks unavailable', result.stdout)
            self.assertIn('tier 1 NOT RUN: Betterleaks unavailable', result.stdout)
            self.assertNotIn('PASS: make check', result.stdout)

    def test_pinned_runtime_mismatch_stays_not_run(self):
        # Probe the script with a deliberately incorrect pin in a disposable copy.
        with tempfile.TemporaryDirectory() as scratch:
            repo = Path(scratch)
            (repo / 'tools').mkdir()
            shutil.copy2(EXAMPLE / 'tools/project_checks.py', repo / 'tools/project_checks.py')
            (repo / 'mise.toml').write_text('[tools]\npython = "0.0.0"\n', encoding='utf-8')
            # A stale duplicate must not override mise.toml.
            (repo / 'project.json').write_text('{"tool_pins":{"python":"3.14"}}', encoding='utf-8')
            result = subprocess.run([sys.executable, 'tools/project_checks.py'], cwd=repo, capture_output=True, encoding='utf-8')
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('NOT RUN', result.stdout)

    def test_runtime_release_line_accepts_patches_and_refuses_other_lines(self):
        pins = tomllib.loads((EXAMPLE / 'mise.toml').read_text(encoding='utf-8'))['tools']
        self.assertEqual(pins['python'], '3.14')
        for implementation, version, accepted in (
                ('CPython', ('3', '14', '0'), True),
                ('CPython', ('3', '14', '4'), True),
                ('CPython', ('3', '14', '10'), True),
                ('CPython', ('3', '13', '10'), False),
                ('CPython', ('3', '15', '0'), False),
                ('PyPy', ('3', '14', '4'), False)):
            with self.subTest(implementation=implementation, version=version):
                out = io.StringIO()
                with patch('platform.python_implementation', return_value=implementation), \
                        patch('platform.python_version_tuple', return_value=version), \
                        patch('subprocess.run') as run, contextlib.redirect_stdout(out):
                    if accepted:
                        runpy.run_path(str(EXAMPLE / 'tools/project_checks.py'), run_name='__main__')
                        run.assert_called_once()
                        self.assertIn('PASS: example Python syntax', out.getvalue())
                    else:
                        with self.assertRaises(SystemExit) as stopped:
                            runpy.run_path(str(EXAMPLE / 'tools/project_checks.py'), run_name='__main__')
                        self.assertEqual(stopped.exception.code, 1)
                        self.assertIn('NOT RUN', out.getvalue())
                        run.assert_not_called()
