from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path


SELECTED_TESTS = (
    "Test12",
    "Test13",
    "Test14",
    "Test19",
    "Test24",
    "Test25",
    "Test26",
    "Test27",
)

REMOVED_RUN_IDS = {
    "Test12_POINT_0043",
    "Test13_POINT_0049",
    "Test13_POINT_0050",
    "Test13_POINT_0051",
    "Test13_POINT_0052",
    "Test13_POINT_0053",
    "Test13_POINT_0054",
    "Test14_POINT_0003",
    "Test14_POINT_0004",
    "Test14_POINT_0005",
    "Test14_POINT_0008",
    "Test19_POINT_0069",
    "Test26_POINT_0064",
    "Test26_POINT_0065",
    "Test26_POINT_0066",
    "Test27_POINT_0034",
    "Test27_POINT_0042",
}


def test_from_run_id(run_id: str) -> str:
    return run_id.split("_POINT_", 1)[0]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    with args.source.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fieldnames = reader.fieldnames
        if not fieldnames:
            raise RuntimeError("Source CSV has no header.")
        source_rows = list(reader)

    marviken_rows = [row for row in source_rows if row["source"] == "MARVIKEN"]
    selected_rows = [
        row
        for row in marviken_rows
        if test_from_run_id(row["run_id"]) in SELECTED_TESTS
    ]

    selected_run_ids = [row["run_id"] for row in selected_rows]
    selected_counts = Counter(selected_run_ids)
    missing_removals = sorted(REMOVED_RUN_IDS - set(selected_run_ids))
    duplicate_removals = sorted(
        run_id for run_id in REMOVED_RUN_IDS if selected_counts[run_id] != 1
    )
    if missing_removals or duplicate_removals:
        raise RuntimeError(
            f"Removal audit failed: missing={missing_removals}, "
            f"non_unique={duplicate_removals}"
        )

    retained_rows = [
        row for row in selected_rows if row["run_id"] not in REMOVED_RUN_IDS
    ]
    retained_ids = [row["run_id"] for row in retained_rows]
    if len(selected_rows) != 458:
        raise RuntimeError(f"Expected 458 selected rows, found {len(selected_rows)}.")
    if len(retained_rows) != 441:
        raise RuntimeError(f"Expected 441 retained rows, found {len(retained_rows)}.")
    if len(retained_ids) != len(set(retained_ids)):
        raise RuntimeError("Retained run_id values are not unique.")
    if set(retained_ids) & REMOVED_RUN_IDS:
        raise RuntimeError("At least one requested removal remains in the output.")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(retained_rows)

    retained_by_test = Counter(test_from_run_id(row["run_id"]) for row in retained_rows)
    removed_by_test = Counter(test_from_run_id(run_id) for run_id in REMOVED_RUN_IDS)
    print(
        json.dumps(
            {
                "source_rows": len(source_rows),
                "marviken_rows": len(marviken_rows),
                "selected_before_removal": len(selected_rows),
                "removed": len(REMOVED_RUN_IDS),
                "retained": len(retained_rows),
                "retained_by_test": dict(sorted(retained_by_test.items())),
                "removed_by_test": dict(sorted(removed_by_test.items())),
                "output": str(args.output),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
