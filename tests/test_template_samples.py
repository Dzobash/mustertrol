"""Assembly regression checks. A scanner double tests wiring, never real secrets."""
import copy
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

_TESTS = str(Path(__file__).resolve().parent)
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)
import git_isolation
git_isolation.isolate_process_git_env()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import template_samples as samples


class AssemblyTests(unittest.TestCase):
    def test_exact_copy_modes_and_conditional_adapters(self):
        with tempfile.TemporaryDirectory() as directory:
            for name, answers in samples.samples():
                root = Path(directory) / name
                samples.assemble(root, answers)
                self.assertEqual((root / 'CLAUDE.md').exists(), 'claude' in answers['ai_tools'])
                self.assertEqual((root / 'GEMINI.md').exists(), 'gemini' in answers['ai_tools'])
                self.assertFalse((root / 'tools/container_runner.py').exists())
                self.assertFalse((root / 'design').exists())
                self.assertFalse((root / 'containers').exists())
                for starter in ('.gitignore', 'mise.toml'):
                    self.assertEqual((root / starter).read_bytes(), (samples.TEMPLATE / 'files' / starter).read_bytes())

    def test_manifest_refuses_escapes_duplicates_and_unknown_conditions_before_writes(self):
        manifest = json.loads((samples.TEMPLATE / 'manifest.json').read_text(encoding='utf-8'))
        answers = samples.samples()[0][1]
        with tempfile.TemporaryDirectory() as directory:
            for change in ({'target': '../outside'}, {'source': '../AGENTS.md'},
                           {'when': {'unknown': True}}, {'target': 'Makefile'}):
                bad = copy.deepcopy(manifest)
                bad['files'][0].update(change)
                dest = Path(directory) / 'absent'
                with self.assertRaises(ValueError):
                    samples.assemble(dest, answers, bad)
                self.assertFalse(dest.exists())

    def test_checks_page_stays_a_short_user_page(self):
        page = (samples.TEMPLATE / 'files/docs/reference/checks.md').read_text(encoding='utf-8')
        self.assertLessEqual(len(page.splitlines()), 120,
                             'checks.md must stay a short user page')

    def test_all_samples_with_scanner_double_and_negative_checks(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            fake = base / 'fake-bin'
            fake.mkdir()
            scanner = fake / 'betterleaks'
            canary_double = (
                '#!/usr/bin/env python3\n'
                'import json, pathlib, re, sys\n'
                'if sys.argv[1:] == ["--version"]:\n'
                '    print("betterleaks version 1.10.1"); sys.exit(0)\n'
                'if len(sys.argv) < 3 or sys.argv[1] != "dir":\n'
                '    sys.exit(9)\n'
                'target = pathlib.Path(sys.argv[2])\n'
                'reports = []\n'
                'if target.is_dir():\n'
                '    for path in target.rglob("*"):\n'
                '        if path.is_file() and re.fullmatch(r"scan-canary-[0-9a-f]{24}\\.txt", path.name):\n'
                '            reports.append({"RuleID": "github-pat", "File": str(path), "StartLine": 1})\n'
                'print(json.dumps(reports))\n'
                'sys.exit(1 if reports else 0)\n'
            )
            scanner.write_text(canary_double, encoding='utf-8')
            scanner.chmod(0o755)
            print('TEST DOUBLE ONLY: scanner wiring, not a secret scan')
            for name, answers in samples.samples():
                result = samples.run_sample(base, name, answers, fake)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                root = base / name
                env = dict(os.environ, PATH=str(fake) + os.pathsep + os.environ['PATH'],
                           PROJECT_PRIVACY_FILE=str(base / (name + '-patterns.txt')))
                # Nested ignore exceptions must block the assembled gate too.
                nested = root / 'sub/.gitignore'
                nested.parent.mkdir()
                for pattern, expected in (('!.env', 'negation'),
                                          ('*\n!.env', 'negation'),
                                          ('.gitignore\n!.env', 'negation'),
                                          ('![/.]env', 'negation'),
                                          ('![.-/]env', 'negation'),
                                          ('![[:.]env', 'negation'),
                                          ('![.[:foo]env', 'negation'),
                                          ('!.env\0x', 'NUL byte'),
                                          ('![[:digit:]z-a]env', 'invalid pattern')):
                    nested.write_text(pattern + '\n', encoding='utf-8')
                    refused = samples.command(root, env, ['make', 'check'])
                    self.assertNotEqual(refused.returncode, 0)
                    self.assertIn('FAIL: sub/.gitignore:', refused.stdout)
                    self.assertIn(expected, refused.stdout)
                    self.assertNotIn('Traceback', refused.stdout + refused.stderr)
                nested.unlink()
                # Meaningful project checks and scanner failures remain blocking.
                (root / 'docs/requirements.md').write_text('# Requirements\n\nMissing ID.\n', encoding='utf-8')
                self.assertNotEqual(samples.command(root, env, ['make', 'check']).returncode, 0)
                (root / 'docs/requirements.md').write_text('# Requirements\n\nDOC-001: restored.\n', encoding='utf-8')
                scanner.write_text('#!/bin/sh\nexit 7\n', encoding='utf-8')
                self.assertNotEqual(samples.command(root, env, ['make', 'check']).returncode, 0)
                scanner.write_text(canary_double, encoding='utf-8')

    def test_sample_plan_rule_is_required_for_every_autonomy(self):
        with tempfile.TemporaryDirectory() as directory:
            for name, answers in samples.samples():
                root = Path(directory) / name
                samples.assemble(root, answers)
                samples.check_plan_rule(root)
                path = root / 'AGENTS.md'
                text = path.read_text(encoding='utf-8')
                path.write_text(text.replace('Choose nothing silently.', ''), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'planning rule'):
                    samples.check_plan_rule(root)

    def test_reduced_catalogue_preserves_exact_active_rules(self):
        full = json.loads((samples.ROOT / 'standards.json').read_text(encoding='utf-8'))
        reduced = json.loads((samples.TEMPLATE / 'files/standards.json').read_text(encoding='utf-8'))
        self.assertEqual(reduced['standards'], [e for e in full['standards'] if e['starter_status'] == 'active'])
        self.assertEqual(reduced['available'], [dict(id=e['id'], title=e['title']) for e in full['standards'] if e['starter_status'] == 'available'])
        self.assertEqual(len(list((samples.TEMPLATE / 'files/standards').glob('*.md'))), 7)
        self.assertFalse((samples.TEMPLATE / 'files/PLAYBOOK.md').exists())
        for source in (samples.TEMPLATE / 'files/standards').glob('*.md'):
            self.assertEqual(source.read_bytes(), (samples.ROOT / 'standards' / source.name).read_bytes())

    def test_reduced_catalogue_refuses_lost_rules_and_metadata_drift(self):
        import runpy
        render = runpy.run_path(str(samples.TEMPLATE / 'files/tools/catalogue.py'))['render']
        reduced = json.loads((samples.TEMPLATE / 'files/standards.json').read_text(encoding='utf-8'))
        for field in ('standards', 'available'):
            changed = copy.deepcopy(reduced)
            changed[field].pop()
            with self.assertRaises(ValueError):
                render(changed)
        changed = copy.deepcopy(reduced)
        changed['standards'][0]['evidence'] = 'Invented evidence'
        with self.assertRaises(ValueError):
            render(changed)

    def test_tailored_starters_are_validated_before_writes(self):
        manifest = json.loads((samples.TEMPLATE / 'manifest.json').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            template = base / 'template'
            shutil.copytree(samples.TEMPLATE, template)
            source = template / 'files/mise.toml'
            source.unlink()
            source.symlink_to('.gitignore')
            with self.assertRaisesRegex(ValueError, 'tailored starter must be a regular file'):
                samples.selection(manifest, samples.samples()[0][1], template)
            source.unlink()
            source.write_text('[tools]\n', encoding='utf-8')
            manifest['tailored_files'].remove('mise.toml')
            with self.assertRaisesRegex(ValueError, 'starter must remain a tailored file'):
                samples.selection(manifest, samples.samples()[0][1], template)

    def test_runtime_sample_log_is_flat_and_fails_on_nesting(self):
        name, answers = samples.samples()[0]
        self.assertTrue(answers['produces_runtime'])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / name
            samples.assemble(root, answers)
            source = (root / 'sample.py').read_text(encoding='utf-8')
            for forbidden in ('Body', 'SeverityText', 'Attributes', 'Resource'):
                self.assertNotIn(forbidden, source)
            result = samples.command(
                root, dict(os.environ, PYTHONDONTWRITEBYTECODE='1'),
                [sys.executable, 'sample.py'])
            self.assertEqual(result.returncode, 0, result.stderr)
            record = json.loads(result.stdout)
            self.assertEqual(record, {
                'time': '2026-09-30T13:45:56.412+02:00',
                'level': 'info',
                'msg': 'skipped',
                'decision': 'skip',
                'reason': 'no-work',
            })
            self.assertTrue(all(not isinstance(value, (dict, list)) for value in record.values()))
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
            check = [sys.executable, 'tools/project_checks.py']
            result = samples.command(root, env, check)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            # Mutate the actual emitted program, then exercise its assembled gate.
            (root / 'sample.py').write_text(
                'import json\nprint(json.dumps(' + repr({
                    'Body': 'Work skipped', 'SeverityText': 'INFO',
                    'Attributes': {'decision': 'skip', 'reason': 'no-work'},
                }) + '))\n', encoding='utf-8')
            result = samples.command(root, env, check)
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_selection_allows_symlinked_checkout_parent(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            template = base / 'real/repo/template'
            shutil.copytree(samples.TEMPLATE, template)
            (base / 'linked').symlink_to('real', target_is_directory=True)
            manifest = json.loads((template / 'manifest.json').read_text(encoding='utf-8'))
            selected = samples.selection(manifest, samples.samples()[0][1], base / 'linked/repo/template')
            self.assertTrue(selected)
