"""Build raw, event-aligned V0 windows without fitting any normalization."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import numpy as np


GNN_ROOT = Path(__file__).resolve().parents[1]
DATASET_ROOT = GNN_ROOT.parent / "CMT_FaultDataset_6inch_Final"
OUTPUT_ROOT = GNN_ROOT / "data" / "windows"
CASE_OUTPUT_ROOT = OUTPUT_ROOT / "cases"

WINDOW_SECONDS = 60.0
SAMPLE_INTERVAL_SECONDS = 0.5
STRIDE_SECONDS = 10.0
WINDOW_POINTS = int(round(WINDOW_SECONDS / SAMPLE_INTERVAL_SECONDS)) + 1
STRIDE_SAMPLES = int(round(STRIDE_SECONDS / SAMPLE_INTERVAL_SECONDS))
ALIGNMENT_EVENT = "t_S"
ALIGNMENT_POLICY = "first_sample_at_or_after_event"
TIME_TOLERANCE_SECONDS = 1e-6


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def event_time(path: Path, event_name: str) -> float:
    events = {row["event"]: row["time_s"] for row in read_csv(path)}
    if event_name not in events:
        raise ValueError(f"{path.name}: missing event {event_name}")
    value = float(events[event_name])
    if not math.isfinite(value):
        raise ValueError(f"{path.name}: event {event_name} is not finite")
    return value


def load_source(path: Path, variables: list[str]) -> tuple[np.ndarray, np.ndarray]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        header = next(csv.reader(handle))
    required = ["time", *variables]
    missing = [name for name in required if name not in header]
    if missing:
        raise ValueError(f"{path.name}: missing columns {missing}")
    usecols = [header.index(name) for name in required]
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        data = np.loadtxt(
            handle,
            delimiter=",",
            skiprows=1,
            usecols=usecols,
            dtype=np.float64,
            ndmin=2,
        )
    time = data[:, 0]
    values = data[:, 1:]
    if not np.isfinite(data).all():
        raise ValueError(f"{path.name}: selected time-series columns contain NaN/Inf")
    if len(time) < WINDOW_POINTS:
        raise ValueError(f"{path.name}: fewer than {WINDOW_POINTS} samples")
    dt = np.diff(time)
    if not np.allclose(dt, SAMPLE_INTERVAL_SECONDS, atol=TIME_TOLERANCE_SECONDS, rtol=0):
        raise ValueError(f"{path.name}: time grid is not uniformly {SAMPLE_INTERVAL_SECONDS} s")
    return time, values


def main() -> None:
    nodes = read_csv(GNN_ROOT / "graph" / "nodes_v0.csv")
    variables = [row["csv_variable"] for row in nodes if row["include_v0_full"] == "1"]
    node_ids = [row["node_id"] for row in nodes if row["include_v0_full"] == "1"]
    if len(variables) != 12:
        raise ValueError(f"Expected 12 V0-full variables, found {len(variables)}")

    cases = read_csv(GNN_ROOT / "data" / "fixed_split_manifest.csv")
    folds = {
        row["parent_case_id"]: int(row["fold_id"])
        for row in read_csv(GNN_ROOT / "data" / "group_cv_folds.csv")
    }
    if len(cases) != 34:
        raise ValueError(f"Expected 34 parent cases, found {len(cases)}")
    if set(folds) != {row["parent_case_id"] for row in cases}:
        raise ValueError("Fixed split and group-CV manifests do not contain the same parent cases")

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    CASE_OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    window_rows: list[dict] = []
    summary_rows: list[dict] = []
    total_windows = 0

    for case in cases:
        case_id = case["parent_case_id"]
        source_csv = Path(case["source_csv"])
        source_event_csv = Path(case["source_event_csv"])
        if not source_csv.is_file() or not source_event_csv.is_file():
            raise FileNotFoundError(f"{case_id}: source CSV or event CSV is missing")

        t_event = event_time(source_event_csv, ALIGNMENT_EVENT)
        time, values = load_source(source_csv, variables)
        aligned_index = int(np.searchsorted(time, t_event, side="left"))
        if aligned_index >= len(time):
            raise ValueError(f"{case_id}: {ALIGNMENT_EVENT} occurs after the available samples")
        aligned_time = float(time[aligned_index])
        alignment_error = aligned_time - t_event
        if alignment_error < -TIME_TOLERANCE_SECONDS:
            raise ValueError(f"{case_id}: aligned sample occurs before {ALIGNMENT_EVENT}")
        if alignment_error >= SAMPLE_INTERVAL_SECONDS + TIME_TOLERANCE_SECONDS:
            raise ValueError(f"{case_id}: alignment error is at least one sample interval")

        last_start = len(time) - WINDOW_POINTS
        start_indices = np.arange(aligned_index, last_start + 1, STRIDE_SAMPLES, dtype=np.int32)
        if len(start_indices) == 0:
            raise ValueError(f"{case_id}: no complete windows after {ALIGNMENT_EVENT}")
        end_indices = start_indices + WINDOW_POINTS - 1
        windows = np.stack(
            [values[start : start + WINDOW_POINTS].T for start in start_indices], axis=0
        ).astype(np.float32, copy=False)
        if not np.isfinite(windows).all():
            raise ValueError(f"{case_id}: generated windows contain NaN/Inf")

        relative_path = Path("cases") / f"{case_id}.npz"
        np.savez_compressed(
            OUTPUT_ROOT / relative_path,
            x_raw=windows,
            source_start_indices=start_indices,
            source_end_indices=end_indices.astype(np.int32),
            source_start_s=time[start_indices],
            source_end_s=time[end_indices],
            label_id=np.int8(int(case["label_id"])),
            case_id=np.array(case_id),
        )

        for local_index, (start_index, end_index) in enumerate(zip(start_indices, end_indices)):
            window_rows.append(
                {
                    "window_id": f"{case_id}_W{local_index:04d}",
                    "parent_case_id": case_id,
                    "class_name": case["class_name"],
                    "label_id": int(case["label_id"]),
                    "fixed_split": case["split"],
                    "cv_fold_id": folds[case_id],
                    "case_window_index": local_index,
                    "source_start_index": int(start_index),
                    "source_end_index": int(end_index),
                    "source_start_s": f"{time[start_index]:.6f}",
                    "source_end_s": f"{time[end_index]:.6f}",
                    "alignment_event": ALIGNMENT_EVENT,
                    "event_time_exact_s": f"{t_event:.12f}",
                    "aligned_sample_time_s": f"{aligned_time:.6f}",
                    "alignment_error_s": f"{alignment_error:.12f}",
                    "array_file": relative_path.as_posix(),
                    "array_row": local_index,
                }
            )

        summary_rows.append(
            {
                "parent_case_id": case_id,
                "class_name": case["class_name"],
                "label_id": int(case["label_id"]),
                "fixed_split": case["split"],
                "cv_fold_id": folds[case_id],
                "window_count": len(start_indices),
                "event_time_exact_s": f"{t_event:.12f}",
                "aligned_sample_time_s": f"{aligned_time:.6f}",
                "alignment_error_s": f"{alignment_error:.12f}",
                "first_window_start_s": f"{time[start_indices[0]]:.6f}",
                "last_window_start_s": f"{time[start_indices[-1]]:.6f}",
                "last_window_end_s": f"{time[end_indices[-1]]:.6f}",
                "array_shape": f"{windows.shape[0]}x{windows.shape[1]}x{windows.shape[2]}",
                "finite_values": "PASS",
                "raw_unscaled": "YES",
            }
        )
        total_windows += len(start_indices)

    index_fields = [
        "window_id", "parent_case_id", "class_name", "label_id", "fixed_split",
        "cv_fold_id", "case_window_index", "source_start_index", "source_end_index",
        "source_start_s", "source_end_s", "alignment_event", "event_time_exact_s",
        "aligned_sample_time_s", "alignment_error_s", "array_file", "array_row",
    ]
    summary_fields = [
        "parent_case_id", "class_name", "label_id", "fixed_split", "cv_fold_id",
        "window_count", "event_time_exact_s", "aligned_sample_time_s", "alignment_error_s",
        "first_window_start_s", "last_window_start_s", "last_window_end_s", "array_shape",
        "finite_values", "raw_unscaled",
    ]
    write_csv(OUTPUT_ROOT / "window_index.csv", window_rows, index_fields)
    write_csv(OUTPUT_ROOT / "window_summary.csv", summary_rows, summary_fields)

    config = {
        "version": "V0-window-stage-1",
        "status": "raw_unscaled",
        "source_dataset": str(DATASET_ROOT),
        "case_count": len(cases),
        "total_window_count": total_windows,
        "alignment_event": ALIGNMENT_EVENT,
        "alignment_policy": ALIGNMENT_POLICY,
        "window_seconds": WINDOW_SECONDS,
        "sample_interval_seconds": SAMPLE_INTERVAL_SECONDS,
        "window_points": WINDOW_POINTS,
        "stride_seconds": STRIDE_SECONDS,
        "stride_samples": STRIDE_SAMPLES,
        "tensor_layout": "[window,node,time]",
        "dtype": "float32",
        "node_ids": node_ids,
        "variables": variables,
        "relative_time_s": [round(i * SAMPLE_INTERVAL_SECONDS, 6) for i in range(WINDOW_POINTS)],
        "normalization_applied": False,
        "normalization_parameters_fitted": False,
        "split_inheritance": "parent-case fixed split and group-CV fold copied to every child window",
    }
    (OUTPUT_ROOT / "window_config.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    report = {
        "status": "PASS",
        "case_count": len(cases),
        "total_window_count": total_windows,
        "windows_per_case": sorted({int(row["window_count"]) for row in summary_rows}),
        "shape_per_case": sorted({row["array_shape"] for row in summary_rows}),
        "alignment_error_s_min": min(float(row["alignment_error_s"]) for row in summary_rows),
        "alignment_error_s_max": max(float(row["alignment_error_s"]) for row in summary_rows),
        "nonfinite_value_count": 0,
        "normalization_applied": False,
    }
    (OUTPUT_ROOT / "window_build_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
