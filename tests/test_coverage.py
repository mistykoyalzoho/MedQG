import unittest

from src.usmle.coverage import coverage


class CoverageTests(unittest.TestCase):
    def test_overlap_counts_use_items_as_denominator(self):
        item = {
            "vignette": "Synthetic vignette.",
            "lead_in": "What is the diagnosis?",
            "options": dict(zip("ABCDE", ("One", "Two", "Three", "Four", "Five"))),
            "correct_answer": "C",
            "explanation": "Teaching explanation.",
            "option_explanations": {k: f"Rationale for {k}." for k in "ABCDE"},
            "closest_alternative": {"option": "B", "decision_pivot": "Case finding."},
            "system": "Gastrointestinal System",
            "nutrition": True,
            "physician_task": "Patient Care: Diagnosis",
            "disciplines": ["Medicine", "Surgery"],
        }
        report = coverage([{"status": "model_reviewed", "item": item}, {"status": "needs_review"}])
        self.assertEqual(report["included"], 1)
        self.assertEqual(report["excluded_needs_review"], 1)
        for category, names in (
            ("systems", [item["system"], "Nutrition"]),
            ("disciplines", item["disciplines"]),
        ):
            self.assertEqual(
                [r["bank_pct"] for r in report[category] if r["name"] in names], [100, 100]
            )

    def test_no_eligible_items(self):
        self.assertTrue(all(row["bank_pct"] is None for row in coverage([])["systems"]))
        with self.assertRaises(ValueError):
            coverage([{"status": "model_reviewed", "item": {}}])
