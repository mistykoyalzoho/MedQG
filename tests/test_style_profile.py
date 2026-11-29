import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from usmle.style_profile import load_style_profile


class StyleProfileTests(unittest.TestCase):
    def test_profile_contains_measured_ranges_and_sample_provenance(self):
        profile = load_style_profile()

        self.assertEqual(profile["metrics"]["stem_words"]["n"], 115)
        self.assertEqual(profile["metrics"]["stem_words"]["recommended"], {"min": 79, "max": 209})
        self.assertEqual(profile["metrics"]["option_words"]["n"], 590)
        self.assertEqual(profile["metrics"]["option_words"]["recommended"], {"min": 1, "max": 9})
        self.assertIn("Step2_CK_Sample_Questions.pdf", profile["source_url"])
        self.assertEqual(profile["sample"]["pdf_sha256"], "52af2c02c6d1bab8635470ea6200678957c7c30c6f21609c9dcc5cc521e3dda8")

    def test_length_bands_and_weights_match_observed_truncated_sample(self):
        profile = load_style_profile()

        self.assertEqual(profile["length_targets"]["short"], {"min": 79, "max": 125})
        self.assertEqual(profile["length_targets"]["typical"], {"min": 126, "max": 168})
        self.assertEqual(profile["length_targets"]["long"], {"min": 169, "max": 209})
        self.assertAlmostEqual(sum(profile["band_weights"].values()), 1.0)
        self.assertEqual(profile["band_weights"], {"short": 0.31, "typical": 0.40, "long": 0.29})

    def test_profile_is_independent_per_call(self):
        first = load_style_profile()
        first["length_targets"]["typical"]["min"] = 0

        self.assertEqual(load_style_profile()["length_targets"]["typical"]["min"], 126)


if __name__ == "__main__":
    unittest.main()
