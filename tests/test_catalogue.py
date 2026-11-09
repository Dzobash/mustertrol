import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from catalogue import render, ROOT


class CatalogueTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "standards.json").read_text())

    def test_generated_overview_matches(self):
        self.assertEqual(render(self.data), (ROOT / "PLAYBOOK.md").read_text())

    def test_seven_starters_cannot_be_silently_changed(self):
        for identity, status in (("STD-01", "available"), ("STD-02", "active")):
            changed = copy.deepcopy(self.data)
            next(e for e in changed["standards"] if e["id"] == identity)["starter_status"] = status
            with self.assertRaises(ValueError):
                render(changed)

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
