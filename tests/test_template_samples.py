"""Assembly regression checks. A scanner double tests wiring, never real secrets."""
import copy
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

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

    def test_manifest_refuses_escapes_duplicates_and_unknown_conditions_before_writes(self):
        manifest = json.loads((samples.TEMPLATE / 'manifest.json').read_text())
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

    def test_all_samples_with_scanner_double_and_negative_checks(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            fake = base / 'fake-bin'
            fake.mkdir()
            scanner = fake / 'betterleaks'
            scanner.write_text('#!/usr/bin/env python3\nimport sys\n'
                               'if sys.argv[1:] == ["--version"]: print("betterleaks version 1.10.0")\n'
                               'elif sys.argv[1] != "dir": sys.exit(9)\n')
            scanner.chmod(0o755)
            print('TEST DOUBLE ONLY: scanner wiring, not a secret scan')
            for name, answers in samples.samples():
                result = samples.run_sample(base, name, answers, fake)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                root = base / name
                env = dict(os.environ, PATH=str(fake) + os.pathsep + os.environ['PATH'],
                           PROJECT_PRIVACY_FILE=str(base / (name + '-patterns.txt')))
                # Meaningful project checks and scanner failures remain blocking.
                (root / 'docs/requirements.md').write_text('# Requirements\n\nMissing ID.\n')
                self.assertNotEqual(samples.command(root, env, ['make', 'check']).returncode, 0)
                (root / 'docs/requirements.md').write_text('# Requirements\n\nDOC-001: restored.\n')
                scanner.write_text('#!/bin/sh\nexit 7\n')
                self.assertNotEqual(samples.command(root, env, ['make', 'check']).returncode, 0)
                scanner.write_text('#!/usr/bin/env python3\nimport sys\n'
                                   'if sys.argv[1:] == ["--version"]: print("betterleaks version 1.10.0")\n')

    def test_development_catalogue_views_match_fixed_sources(self):
        for relative in ['standards.json', 'PLAYBOOK.md', 'tools/catalogue.py']:
            self.assertEqual((samples.ROOT / relative).read_bytes(),
                             (samples.TEMPLATE / 'files' / relative).read_bytes())
        for source in (samples.TEMPLATE / 'files/standards').glob('*.md'):
            self.assertEqual(source.read_bytes(), (samples.ROOT / 'standards' / source.name).read_bytes())
