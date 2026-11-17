"""Independently validate the raw V0 window stage and its split inheritance."""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


GNN_ROOT = Path(__file__).resolve().parents[1]
WINDOW_ROOT = GNN_ROOT / "data" / "windows"
ATOL = 1e-6


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def load_source(path: Path, variables: list[str]) -> tuple[np.ndarray, np.ndarray]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        header = next(csv.reader(handle))
    usecols = [header.index("time"), *(header.index(name) for name in variables)]
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        data = np.loadtxt(handle, delimiter=",", skiprows=1, usecols=usecols, dtype=np.float64)
    return data[:, 0], data[:, 1:]


def main() -> None:
    config = json.loads((WINDOW_ROOT / "window_config.json").read_text(encoding="utf-8"))
    if config["normalization_applied"] or config["normalization_parameters_fitted"]:
        raise AssertionError("This stage must remain raw and unnormalized")
    if config["tensor_layout"] != "[window,node,time]":
        raise AssertionError("Unexpected tensor layout")
    if len(config["variables"]) != 12 or config["window_points"] != 121:
        raise AssertionError("Unexpected variable count or window length")

    manifest = {row["parent_case_id"]: row for row in read_csv(GNN_ROOT / "data" / "fixed_split_manifest.csv")}
    folds = {row["parent_case_id"]: int(row["fold_id"]) for row in read_csv(GNN_ROOT / "data" / "group_cv_folds.csv")}
    index_rows = read_csv(WINDOW_ROOT / "window_index.csv")
    summary_rows = read_csv(WINDOW_ROOT / "window_summary.csv")
    if len(manifest) != 34 or len(summary_rows) != 34:
        raise AssertionError("Expected 34 parent cases")
    if len(index_rows) != config["total_window_count"]:
        raise AssertionError("Index row count does not match config")

    rows_by_case: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in index_rows:
        rows_by_case[row["parent_case_id"]].append(row)
    if set(rows_by_case) != set(manifest):
        raise AssertionError("Window index and case manifest differ")

    split_counts: Counter[str] = Counter()
    class_counts: Counter[str] = Counter()
    checked_windows = 0
    for case_id, rows in rows_by_case.items():
        rows.sort(key=lambda row: int(row["case_window_index"]))
        case = manifest[case_id]
        if {row["fixed_split"] for row in rows} != {case["split"]}:
            raise AssertionError(f"{case_id}: fixed split was not inherited consistently")
        if {int(row["cv_fold_id"]) for row in rows} != {folds[case_id]}:
            raise AssertionError(f"{case_id}: CV fold was not inherited consistently")
        if {int(row["label_id"]) for row in rows} != {int(case["label_id"])}:
            raise AssertionError(f"{case_id}: label was not inherited consistently")

        archive = np.load(WINDOW_ROOT / rows[0]["array_file"], allow_pickle=False)
        x_raw = archive["x_raw"]
        starts = archive["source_start_indices"]
        ends = archive["source_end_indices"]
        if x_raw.shape != (len(rows), 12, 121) or x_raw.dtype != np.float32:
            raise AssertionError(f"{case_id}: unexpected raw tensor shape or dtype")
        if not np.isfinite(x_raw).all():
            raise AssertionError(f"{case_id}: raw tensor contains NaN/Inf")
        if not np.array_equal(np.diff(starts), np.full(len(starts) - 1, 20)):
            raise AssertionError(f"{case_id}: starts do not use a 10 s stride")
        if not np.array_equal(ends - starts, np.full(len(starts), 120)):
            raise AssertionError(f"{case_id}: windows do not contain 121 inclusive samples")

        source_time, source_values = load_source(Path(case["source_csv"]), config["variables"])
        expected = np.stack([source_values[start : end + 1].T for start, end in zip(starts, ends)])
        if not np.allclose(x_raw, expected.astype(np.float32), atol=0, rtol=0):
            raise AssertionError(f"{case_id}: output is not an exact float32 copy of raw source values")
        exact_event = float(rows[0]["event_time_exact_s"])
        aligned = float(rows[0]["aligned_sample_time_s"])
        if aligned + ATOL < exact_event or aligned - exact_event >= 0.5 + ATOL:
            raise AssertionError(f"{case_id}: event alignment policy violated")
        if not np.allclose(np.diff(source_time), 0.5, atol=ATOL, rtol=0):
            raise AssertionError(f"{case_id}: source time step is not 0.5 s")

        split_counts[case["split"]] += len(rows)
        class_counts[case["class_name"]] += len(rows)
        checked_windows += len(rows)

    expected_split_counts = {
        split: sum(1 for case in manifest.values() if case["split"] == split) * len(next(iter(rows_by_case.values())))
        for split in ("train", "val", "test")
    }
    if dict(split_counts) != expected_split_counts:
        raise AssertionError(f"Unexpected split counts: {dict(split_counts)}")

    report = {
        "status": "PASS",
        "case_count": len(rows_by_case),
        "checked_window_count": checked_windows,
        "shape": "[window,12,121]",
        "dtype": "float32",
        "split_window_counts": dict(sorted(split_counts.items())),
        "class_window_counts": dict(sorted(class_counts.items())),
        "raw_source_equality": "PASS",
        "event_alignment": "PASS",
        "finite_values": "PASS",
        "case_level_split_inheritance": "PASS",
        "normalization": "NOT_APPLIED",
    }
    (WINDOW_ROOT / "window_validation_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
