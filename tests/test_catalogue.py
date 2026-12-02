import copy
import json
import subprocess
import sys
import tempfile
import shutil
import runpy
from unittest.mock import patch
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import catalogue
from catalogue import render, ROOT


class CatalogueTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "standards.json").read_text(encoding='utf-8'))

    def test_generated_overview_matches(self):
        self.assertEqual(render(self.data, playbook=True),
                         (ROOT / "PLAYBOOK.md").read_text(encoding='utf-8'))

    def test_starter_removal_refuses_and_eighth_activation_passes(self):
        for consumer in (False, True):
            with self.subTest(consumer=consumer), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                shutil.copytree(ROOT / 'standards', root / 'standards')
                if consumer:
                    data = json.loads((ROOT / 'template/files/standards.json').read_text(encoding='utf-8'))
                    extra = copy.deepcopy(next(e for e in self.data['standards'] if e['id'] == 'STD-02'))
                    extra['starter_status'] = 'active'
                    data['available'] = [e for e in data['available'] if e['id'] != 'STD-02']
                    data['standards'].append(extra)
                    functions = runpy.run_path(str(ROOT / 'template/files/tools/catalogue.py'))
                    check = functions['render']
                    check.__globals__['ROOT'] = root
                else:
                    data = copy.deepcopy(self.data)
                    extra = next(e for e in data['standards'] if e['id'] == 'STD-02')
                    extra['starter_status'] = 'active'
                    check = lambda value: render(value, playbook=True)
                path = root / extra['path']
                path.write_text(path.read_text(encoding='utf-8').replace('Starter status: **available**.', 'Starter status: **active**.'), encoding='utf-8')
                with patch.object(catalogue, 'ROOT', root):
                    self.assertIn('STD-02', check(data))
                    first = data['standards'][0]
                    first['starter_status'] = 'available'
                    path = root / first['path']
                    path.write_text(path.read_text(encoding='utf-8').replace('Starter status: **active**.', 'Starter status: **available**.'), encoding='utf-8')
                    with self.assertRaisesRegex(ValueError, 'must stay active'):
                        check(data)

    def test_standard_cannot_be_lost_or_duplicated(self):
        lost = copy.deepcopy(self.data)
        lost["standards"].pop(0)
        with self.assertRaises(ValueError):
            render(lost, playbook=True)
        duplicate = copy.deepcopy(self.data)
        duplicate["standards"].append(duplicate["standards"][0])
        with self.assertRaises(ValueError):
            render(duplicate, playbook=True)

    def test_activation_level_drift_and_path_escape_fail(self):
        changed = copy.deepcopy(self.data)
        changed["standards"][0]["level"] = 3
        with self.assertRaisesRegex(ValueError, "activation"):
            render(changed, playbook=True)
        changed = copy.deepcopy(self.data)
        changed["standards"][0]["path"] = "standards/../README.md"
        with self.assertRaisesRegex(ValueError, "document missing"):
            render(changed, playbook=True)

    def test_metadata_cannot_drift_from_standard_or_hide_a_profile(self):
        changed = copy.deepcopy(self.data)
        changed["standards"][0]["evidence"] = "Invented evidence"
        with self.assertRaises(ValueError):
            render(changed, playbook=True)
        changed = copy.deepcopy(self.data)
        changed["standards"][0]["applies_to"].remove("infrastructure")
        with self.assertRaises(ValueError):
            render(changed, playbook=True)

    def test_template_metadata_cannot_become_a_consumer_overview(self):
        # A copy that carries the full catalogue must still render its own overview.
        with self.assertRaisesRegex(ValueError, 'available-standard inventory'):
            render(self.data)
        reduced = json.loads((ROOT / 'template/files/standards.json').read_text(encoding='utf-8'))
        without = {key: value for key, value in reduced.items() if key != 'available'}
        with self.assertRaisesRegex(ValueError, 'available-standard inventory'):
            render(without)
        with self.assertRaisesRegex(ValueError, 'keeps every standard'):
            render(reduced, playbook=True)

    def test_cli_selects_the_mode_change_from_the_entry_point(self):
        command = [sys.executable, 'tools/catalogue.py', '--check']
        consumer = subprocess.run(command, cwd=ROOT, capture_output=True, encoding='utf-8')
        self.assertEqual(consumer.returncode, 1)
        self.assertIn('FAIL: available-standard inventory must be a list', consumer.stdout)
        playbook = subprocess.run(command + ['--playbook'], cwd=ROOT,
                                  capture_output=True, encoding='utf-8')
        self.assertEqual(playbook.returncode, 0, playbook.stdout + playbook.stderr)
        self.assertIn('PASS: standards schema', playbook.stdout)


if __name__ == "__main__":
    unittest.main()
