"""Compare a bank of model-reviewed drafts with the Step 2 CK exam blueprint."""

import argparse
from collections import Counter
import json
from pathlib import Path

from .blueprint import load_blueprint
from .run import validate_item


def coverage(records):
    blueprint = load_blueprint()
    counts = {key: Counter() for key in ("systems", "physician_tasks", "disciplines")}
    included = excluded = 0
    for index, row in enumerate(records, 1):
        if not isinstance(row, dict) or row.get("status") not in {"model_reviewed", "needs_review"}:
            raise ValueError(f"Record {index} is missing a recognized generation status")
        if row["status"] == "needs_review":
            excluded += 1
            continue
        item = row.get("item")
        if not isinstance(item, dict) or validate_item(item, blueprint):
            raise ValueError(f"Record {index} contains an invalid model-reviewed item")
        included += 1
        counts["systems"][item["system"]] += 1
        if item["nutrition"]:
            counts["systems"]["Nutrition"] += 1
        counts["physician_tasks"][item["physician_task"]] += 1
        counts["disciplines"].update(item["disciplines"])

    report = {"included": included, "excluded_needs_review": excluded}
    for group, counter in counts.items():
        rows = []
        for target in blueprint[group]:
            count = counter[target["name"]]
            percent = 100 * count / included if included else None
            rows.append(
                {**target, "count": count, "bank_pct": round(percent, 2) if included else None}
            )
        report[group] = rows
    return report


def read_bank(path):
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if line.strip():
                try:
                    yield json.loads(line)
                except ValueError as exc:
                    raise ValueError(f"Invalid JSON on line {number}") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bank", type=Path, help="JSONL output from batch-iter")
    args = parser.parse_args()
    try:
        result = coverage(read_bank(args.bank))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
