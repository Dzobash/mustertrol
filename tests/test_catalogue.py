import copy
import json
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
        self.assertEqual(render(self.data), (ROOT / "PLAYBOOK.md").read_text(encoding='utf-8'))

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
                    check = render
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
            render(lost)
        duplicate = copy.deepcopy(self.data)
        duplicate["standards"].append(duplicate["standards"][0])
        with self.assertRaises(ValueError):
            render(duplicate)

    def test_activation_level_drift_and_path_escape_fail(self):
        changed = copy.deepcopy(self.data)
        changed["standards"][0]["level"] = 3
        with self.assertRaisesRegex(ValueError, "activation"):
            render(changed)
        changed = copy.deepcopy(self.data)
        changed["standards"][0]["path"] = "standards/../README.md"
        with self.assertRaisesRegex(ValueError, "document missing"):
            render(changed)

    def test_metadata_cannot_drift_from_standard_or_hide_a_profile(self):
        changed = copy.deepcopy(self.data)
        changed["standards"][0]["evidence"] = "Invented evidence"
        with self.assertRaises(ValueError):
            render(changed)
        changed = copy.deepcopy(self.data)
        changed["standards"][0]["applies_to"].remove("infrastructure")
        with self.assertRaises(ValueError):
            render(changed)


if __name__ == "__main__":
    unittest.main()
