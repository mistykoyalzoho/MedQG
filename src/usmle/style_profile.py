"""Empirical length profile from public USMLE Step 2 CK sample items.

Offline-only data: loading this module makes no network or filesystem calls.
Word counts use ``[A-Za-z0-9]+(?:['’/-][A-Za-z0-9]+)*``; a hyphenated age or
unit such as ``18-year-old`` or ``mg/dL`` counts as one token. Stem counts run
from the first case text through the complete lead-in, before option A.
"""

from copy import deepcopy


_PROFILE = {
    "source_url": "https://www.usmle.org/sites/default/files/2021-10/Step2_CK_Sample_Questions.pdf",
    "source_page_url": "https://www.usmle.org/exam-resources/step-2-ck-materials/step-2-ck-sample-test-questions",
    "sample": {
        "description": "USMLE Step 2 CK official sample booklet, Blocks 1–3, numbered items 1–120.",
        "pdf_sha256": "52af2c02c6d1bab8635470ea6200678957c7c30c6f21609c9dcc5cc521e3dda8",
        "numbered_items": 120,
        "included_items": 115,
        "excluded_items": {
            "17–19": "items tied to the shared research abstract set",
            "56–57": "sequential item set",
        },
        "selection": "All other numbered, single-best-answer items in the three sample blocks; includes clinical vignettes and chart/table cases.",
        "limitations": "Public sample material is illustrative, not a random or necessarily exam-representative sample. The booklet is dated and question lengths may vary by format.",
    },
    "word_count_method": "Count regex tokens [A-Za-z0-9]+(?:['’/-][A-Za-z0-9]+)*. Stem includes its lead-in and ends before option A. Option lengths count each response choice separately. Lead-in length is approximate: use the final Question: clause when labeled; otherwise start at the last interrogative cue. Percentiles use the nearest observed order statistic at round((n-1)*p).",
    "metrics": {
        "stem_words": {
            "n": 115,
            "min": 50,
            "p10": 79,
            "p25": 113,
            "p33": 125,
            "median": 143,
            "p67": 168,
            "p75": 180,
            "p90": 209,
            "max": 298,
            "recommended": {"min": 79, "max": 209},
        },
        "lead_in_words": {
            "n": 115,
            "min": 4,
            "p10": 9,
            "p25": 10,
            "p33": 12,
            "median": 12,
            "p67": 12,
            "p75": 13,
            "p90": 17,
            "max": 23,
        },
        "option_words": {
            "n": 590,
            "min": 1,
            "p10": 1,
            "p25": 2,
            "median": 3,
            "p75": 5,
            "p90": 9,
            "max": 28,
            "recommended": {"min": 1, "max": 9},
        },
    },
    "length_targets": {
        "short": {"min": 79, "max": 125},
        "typical": {"min": 126, "max": 168},
        "long": {"min": 169, "max": 209},
    },
    # Observed frequencies among 93 stems between P10 and P90: 29/93,
    # 37/93, and 27/93, rounded to two decimal places.
    "band_weights": {"short": 0.31, "typical": 0.40, "long": 0.29},
}


def load_style_profile():
    """Return an independent style profile for prompt construction."""
    return deepcopy(_PROFILE)
