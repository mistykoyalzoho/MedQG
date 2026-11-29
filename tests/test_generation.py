import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from src.usmle.blueprint import load_blueprint
from src.usmle.run import generate_item, run_iter, validate_item


class GenerationTests(unittest.TestCase):
    def setUp(self):
        patcher = patch(
            "src.usmle.run.load_style_profile",
            return_value={
                "length_targets": {
                    "short": {"min": 1, "max": 100},
                    "typical": {"min": 1, "max": 100},
                    "long": {"min": 101, "max": 200},
                },
                "metrics": {"option_words": {"recommended": {"min": 1, "max": 10}}},
                "band_weights": {"short": 0.29, "typical": 0.42, "long": 0.29},
            },
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        b = load_blueprint()
        self.item = {
            "vignette": "A patient presents with a symptom.",
            "lead_in": "What is the next step?",
            "options": dict(
                zip("ABCDE", ["First", "Second", "Third", "Fourth", "Fifth"])
            ),
            "correct_answer": "A",
            "explanation": "First is indicated.",
            "option_explanations": dict.fromkeys("ABCDE", "Reason for this option."),
            "system": b["systems"][1]["name"],
            "physician_task": b["physician_tasks"][0]["name"],
            "disciplines": [b["disciplines"][0]["name"]],
            "nutrition": False,
            "closest_alternative": {
                "option": "B",
                "decision_pivot": "The finding favors A.",
            },
        }
        self.solved = {
            "chosen_answer": "A",
            "defensible_best_answers": ["A"],
            "clinical_reasoning": "A is best.",
        }
        self.passed = {"pass": True, "issues": [], "clinical_reasoning": "A is best."}

    def test_refinement_and_critique(self):
        answers = iter(
            [
                self.item,
                self.solved,
                {
                    "pass": False,
                    "issues": ["Clarify timing"],
                    "clinical_reasoning": "Timing unclear.",
                },
                self.item,
                self.solved,
                self.passed,
            ]
        )
        prompts = []

        def provider(system, prompt, model):
            prompts.append(prompt)
            return next(answers)

        result = generate_item("note", "topic", "point", provider=provider)
        self.assertEqual(result["status"], "model_reviewed")
        self.assertEqual(result["attempts"], 2)
        self.assertTrue(result["human_review_required"])
        self.assertIn("Clarify timing", prompts[3])

    def test_bad_json_and_unfinished(self):
        result = generate_item(
            "note", "topic", "point", max_attempts=2, provider=lambda *args: "not json"
        )
        self.assertEqual(result["status"], "needs_review")
        self.assertEqual(result["attempts"], 2)
        self.assertIn("not valid JSON", result["validation_errors"][0])

    def test_invalid_structure_and_contradictory_critique(self):
        item = dict(
            self.item, correct_answer=[], options=dict.fromkeys("ABCDE", "same")
        )
        self.assertGreaterEqual(len(validate_item(item, load_blueprint())), 2)
        answers = iter(
            [
                self.item,
                self.solved,
                {
                    "pass": True,
                    "issues": ["ambiguous"],
                    "clinical_reasoning": "unclear",
                },
            ]
        )
        result = generate_item("n", "t", "k", 1, lambda *args: next(answers))
        self.assertEqual(result["status"], "needs_review")

    def test_batch_jsonl_and_existing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "in.jsonl"
            out = Path(directory) / "out.jsonl"
            path.write_text(
                json.dumps({"clinical_note": "n", "topic": "t", "keypoint": "k"}) + "\n"
            )
            answers = iter([self.item, self.solved, self.passed])
            run_iter(path, output_path=out, provider=lambda *args: next(answers))
            self.assertEqual(json.loads(out.read_text())["status"], "model_reviewed")
            with self.assertRaises(FileExistsError):
                run_iter(path, output_path=out, provider=lambda *args: self.item)

    def test_blind_solve_mismatch_and_source_review(self):
        calls = []
        answers = iter(
            [
                self.item,
                {
                    "chosen_answer": "B",
                    "defensible_best_answers": ["B"],
                    "clinical_reasoning": "B is best.",
                },
                self.passed,
            ]
        )

        def provider(system, prompt, model):
            calls.append(prompt)
            return next(answers)

        result = generate_item("distinctive source", "topic", "point", 1, provider)
        self.assertEqual(result["status"], "needs_review")
        self.assertIn("disagrees", result["validation_errors"][0])
        self.assertNotIn("correct_answer", calls[1])
        self.assertNotIn("option_explanations", calls[1])
        self.assertNotIn("distinctive source", calls[1])
        self.assertIn("distinctive source", calls[2])
        self.assertIn("correct_answer", calls[2])
        self.assertIn("closest_alternative", calls[2])

    def test_nutrition_targets_and_exclusions(self):
        for field, value in [
            ("system", "Nutrition"),
            ("physician_task", "Patient Care: History and Physical Exam"),
        ]:
            with self.assertRaises(ValueError):
                generate_item(
                    "n", "t", "k", targets={field: value}, provider=lambda *a: self.item
                )
        answers = iter([self.item, self.solved, self.passed])
        result = generate_item(
            "n",
            "t",
            "k",
            provider=lambda *a: next(answers),
            targets={"nutrition": True},
            max_attempts=1,
        )
        self.assertEqual(result["status"], "needs_review")
        self.assertIn("nutrition", result["validation_errors"][0])

    def test_legacy_input_sample(self):
        path = Path("data/inputs/human_cn_t_kp_1-35.jsonl")
        first = json.loads(path.read_text().splitlines()[0])
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "legacy.jsonl"
            output = Path(directory) / "out.jsonl"
            source.write_text(json.dumps(first) + "\n")
            answers = iter([self.item, self.solved, self.passed])
            run_iter(source, output_path=output, provider=lambda *args: next(answers))
            saved = json.loads(output.read_text())
            self.assertEqual(saved["clinical_note"], first["clinical_note"])
            self.assertEqual(
                saved["content_to_fb"][0]["context"], self.item["vignette"]
            )

    def test_provider_configuration_error_is_not_retried(self):
        calls = []

        def fail(*args):
            calls.append(1)
            raise ValueError("provider configuration")

        with self.assertRaisesRegex(ValueError, "provider configuration"):
            generate_item("n", "t", "k", provider=fail)
        self.assertEqual(len(calls), 1)

    def test_missing_completion_is_recorded_and_later_rows_continue(self):
        from src.usmle.run import _read_rows

        calls = {"n": 0}

        def provider(*args):
            calls["n"] += 1
            if calls["n"] == 1:
                raise ValueError("Provider returned no completion text")
            if calls["n"] == 2:
                return self.item
            if calls["n"] == 3:
                return self.solved
            return self.passed

        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "rows.jsonl"
            output = Path(directory) / "out.jsonl"
            note = "Pain after meals.\u2028No fever."
            row = {
                "clinical_note": note,
                "topic": "Bile duct",
                "keypoint": "Image first.",
            }
            source.write_text(
                '{"clinical_note": "'
                + note
                + '", "topic": "Bile duct", "keypoint": "Image first."}\n'
                + json.dumps(row)
                + "\n",
                encoding="utf-8",
            )
            self.assertEqual(len(_read_rows(source)), 2)
            self.assertIn("\u2028", _read_rows(source)[0]["clinical_note"])
            run_iter(source, max_attempts=1, output_path=output, provider=provider)
            saved = [
                json.loads(line)
                for line in output.read_text().split("\n")
                if line.strip()
            ]
        self.assertEqual(
            [row["status"] for row in saved], ["needs_review", "model_reviewed"]
        )
        self.assertIn("no completion text", saved[0]["validation_errors"][0])

    def test_length_validation_and_retry(self):
        from src.usmle.run import item_word_counts

        short_item = dict(self.item, vignette="Short case.")
        full_item = dict(
            self.item, vignette="A sufficiently detailed case with findings."
        )
        profile = {
            "length_targets": {
                "short": {"min": 1, "max": 4},
                "typical": {"min": 10, "max": 20},
                "long": {"min": 21, "max": 30},
            },
            "metrics": {"option_words": {"recommended": {"min": 1, "max": 10}}},
            "band_weights": {"short": 0.29, "typical": 0.42, "long": 0.29},
        }
        answers = iter([short_item, full_item, self.solved, self.passed])
        calls = []

        def provider(system, prompt, model):
            calls.append(prompt)
            return next(answers)

        with patch("src.usmle.run.load_style_profile", return_value=profile):
            result = generate_item("n", "t", "k", provider=provider, max_attempts=2)
        self.assertEqual(result["status"], "model_reviewed")
        self.assertEqual(
            result["word_counts"]["stem"], item_word_counts(full_item)["stem"]
        )
        self.assertIn("stem must contain", calls[1])
        self.assertIn("near-miss", calls[1])

    def test_closest_distractor_required(self):
        item = dict(
            self.item, closest_alternative={"option": "A", "decision_pivot": "wrong"}
        )
        self.assertTrue(
            any(
                "closest_alternative" in e
                for e in validate_item(item, load_blueprint())
            )
        )

    def test_malformed_item_has_safe_word_counts_and_history(self):
        from src.usmle.run import item_word_counts, _legacy_history

        malformed = dict(self.item, vignette=None, options="invalid")
        counts = item_word_counts(malformed)
        self.assertEqual(counts["vignette"], 0)
        self.assertEqual(counts["options"], {})
        legacy = _legacy_history(
            [{"item": malformed, "solver": None, "critique": None}]
        )
        self.assertEqual(legacy[0]["distractor_options"], "")

    def test_batch_length_uses_profile_weights(self):
        from src.usmle.run import _batch_length
        from src.usmle.style_profile import load_style_profile
        from collections import Counter

        counts = Counter(_batch_length(i, load_style_profile()) for i in range(100))
        self.assertEqual(
            counts,
            {
                band: round(weight * 100)
                for band, weight in load_style_profile()["band_weights"].items()
            },
        )

    def test_two_defensible_answers_require_revision(self):
        answers = iter(
            [self.item, dict(self.solved, defensible_best_answers=["A", "B"])]
        )
        result = generate_item("note", "topic", "point", 1, lambda *args: next(answers))
        self.assertEqual(result["status"], "needs_review")
        self.assertIn("unique best answer", result["validation_errors"][0])

    def test_bound(self):
        with self.assertRaises(ValueError):
            generate_item("n", "t", "k", max_attempts=6)


if __name__ == "__main__":
    unittest.main()
