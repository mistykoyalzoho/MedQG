import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from usmle.blueprint import load_blueprint


class Step2CKBlueprintTests(unittest.TestCase):
    def test_contains_current_content_categories_and_ranges(self):
        blueprint = load_blueprint()

        self.assertEqual(blueprint["systems"][0], {"name": "Nutrition", "min_pct": 15, "max_pct": 20})
        self.assertIn(
            {"name": "Patient Care: Diagnosis", "min_pct": 16, "max_pct": 20},
            blueprint["physician_tasks"],
        )
        self.assertIn({"name": "Medicine", "min_pct": 55, "max_pct": 65}, blueprint["disciplines"])
        self.assertIn("Nutrition", " ".join(blueprint["notes"]))

    def test_all_rows_have_numeric_valid_ranges(self):
        blueprint = load_blueprint()

        for category in ("systems", "physician_tasks", "disciplines"):
            self.assertTrue(blueprint[category])
            for row in blueprint[category]:
                self.assertEqual(set(row), {"name", "min_pct", "max_pct"})
                self.assertIsInstance(row["min_pct"], int)
                self.assertIsInstance(row["max_pct"], int)
                self.assertGreaterEqual(row["min_pct"], 0)
                self.assertLessEqual(row["min_pct"], row["max_pct"])

    def test_each_call_returns_independent_data(self):
        first = load_blueprint()
        first["systems"][0]["min_pct"] = 999

        self.assertEqual(load_blueprint()["systems"][0]["min_pct"], 15)


if __name__ == "__main__":
    unittest.main()
