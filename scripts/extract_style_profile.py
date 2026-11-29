#!/usr/bin/env python3
"""Extract aggregate lengths from the official Step 2 CK sample PDF.

Requires the system ``pdftotext`` executable. The script prints aggregate
counts only; it does not save or print question or option text.
"""

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path


WORD = re.compile(r"[A-Za-z0-9]+(?:['’/-][A-Za-z0-9]+)*")
ITEM_START = re.compile(r"(?m)^[\f \t]*(\d{1,3})\.[ \t]+(?=\S)")
OPTION_START = re.compile(r"(?m)^[ \t]*\(([A-J])\)[ \t]+")
LEAD_CUE = re.compile(
    r"\b(?:which|what|how|why|when|where|in addition to|without treatment|"
    r"based on|considering|an adverse effect)\b",
    re.IGNORECASE,
)
EXCLUDED = {17, 18, 19, 56, 57}


def word_count(text):
    return len(WORD.findall(text))


def percentile(values, p):
    """Nearest observed order statistic at round((n - 1) * p)."""
    ordered = sorted(values)
    return ordered[round((len(ordered) - 1) * p)]


def summarize(values):
    return {
        "n": len(values),
        "min": min(values),
        "p10": percentile(values, 0.10),
        "p25": percentile(values, 0.25),
        "p33": percentile(values, 0.33),
        "median": percentile(values, 0.50),
        "p67": percentile(values, 0.67),
        "p75": percentile(values, 0.75),
        "p90": percentile(values, 0.90),
        "max": max(values),
    }


def _lead_in(stem):
    flat = " ".join(stem.split())
    question_end = flat.rfind("?")
    if question_end < 0:
        return ""
    prefix = flat[:question_end]
    marker = prefix.rfind("Question:")
    if marker >= 0:
        return flat[marker + len("Question:") : question_end + 1].strip()
    cues = list(LEAD_CUE.finditer(prefix))
    if not cues:
        return ""
    return flat[cues[-1].start() : question_end + 1].strip()


def extract(pdf_path):
    pdf_path = Path(pdf_path)
    text = subprocess.check_output(["pdftotext", "-layout", str(pdf_path), "-"], text=True)
    try:
        start = text.index("BLOCK 1, ITEMS 1")
        stop = text.index("ANSWER FORM FOR USMLE STEP 2 CK SAMPLE TEST QUESTIONS", start)
    except ValueError as exc:
        raise ValueError("PDF does not contain the expected Step 2 CK sample booklet blocks") from exc
    text = text[start:stop]
    items = list(ITEM_START.finditer(text))
    if len(items) != 120 or [int(m.group(1)) for m in items] != list(range(1, 121)):
        raise ValueError(f"Expected numbered sample items 1–120; found {len(items)}")

    stems, leads, options = [], [], []
    for index, match in enumerate(items):
        item_number = int(match.group(1))
        if item_number in EXCLUDED:
            continue
        end = items[index + 1].start() if index + 1 < len(items) else len(text)
        chunk = text[match.end() : end]
        chunk = re.split(r"(?mi)^[ \t]*Items\s+#\d+", chunk)[0]
        chunk = re.split(r"(?mi)^[ \t]*END OF SET\s*$", chunk)[0]
        chunk = re.split(r"(?m)^[ \t]*\d{1,2}[ \t]*\n\f", chunk)[0]
        first_option = OPTION_START.search(chunk)
        if first_option is None or first_option.group(1) != "A":
            raise ValueError(f"Could not locate option A for item {item_number}")
        stem = chunk[: first_option.start()].strip()
        stems.append(word_count(stem))
        leads.append(word_count(_lead_in(stem)))

        option_text = chunk[first_option.start() :]
        markers = list(OPTION_START.finditer(option_text))
        if len(markers) < 4:
            raise ValueError(f"Expected four or more options for item {item_number}")
        for option_index, marker in enumerate(markers):
            option_end = markers[option_index + 1].start() if option_index + 1 < len(markers) else len(option_text)
            options.append(word_count(option_text[marker.end() : option_end].strip()))

    return {
        "pdf_sha256": hashlib.sha256(pdf_path.read_bytes()).hexdigest(),
        "numbered_items": len(items),
        "included_items": len(stems),
        "excluded_items": sorted(EXCLUDED),
        "stem_words": summarize(stems),
        "lead_in_words": summarize(leads),
        "option_words": summarize(options),
        "stem_band_counts_p10_p90": {
            "short": sum(79 <= value <= 125 for value in stems),
            "typical": sum(126 <= value <= 168 for value in stems),
            "long": sum(169 <= value <= 209 for value in stems),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", help="local official Step 2 CK sample questions PDF")
    args = parser.parse_args()
    print(json.dumps(extract(args.pdf), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
