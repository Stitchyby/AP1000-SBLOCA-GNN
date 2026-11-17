"""Validate train-only provenance and numerical behavior of every V0 scaler."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import numpy as np

from normalization_utils import apply_node_zscore, fit_node_zscore, load_scaler


GNN_ROOT = Path(__file__).resolve().parents[1]
WINDOW_ROOT = GNN_ROOT / "data" / "windows"
NORMALIZATION_ROOT = GNN_ROOT / "data" / "normalization"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def transformed_moments(case_ids: list[str], scaler: dict) -> tuple[np.ndarray, np.ndarray, float, float]:
    count = 0
    total = np.zeros(12, dtype=np.float64)
    total_sq = np.zeros(12, dtype=np.float64)
    global_min = np.inf
    global_max = -np.inf
    for case_id in case_ids:
        with np.load(WINDOW_ROOT / "cases" / f"{case_id}.npz", allow_pickle=False) as archive:
            z = apply_node_zscore(archive["x_raw"], scaler)
        if not np.isfinite(z).all():
            raise AssertionError(f"{scaler['scaler_id']}/{case_id}: transformed values contain NaN/Inf")
        count += z.shape[0] * z.shape[2]
        total += z.sum(axis=(0, 2), dtype=np.float64)
        total_sq += np.square(z, dtype=np.float64).sum(axis=(0, 2), dtype=np.float64)
        global_min = min(global_min, float(z.min()))
        global_max = max(global_max, float(z.max()))
    mean = total / count
    std = np.sqrt(np.maximum(total_sq / count - np.square(mean), 0.0))
    return mean, std, global_min, global_max


def main() -> None:
    registry = json.loads((NORMALIZATION_ROOT / "normalization_registry.json").read_text(encoding="utf-8"))
    if registry["normalized_arrays_persisted"]:
        raise AssertionError("Normalized copies should not be persisted in this stage")
    if len(registry["scalers"]) != 5:
        raise AssertionError("Expected one fixed-split scaler and four fold-specific scalers")

    fixed_rows = read_csv(GNN_ROOT / "data" / "fixed_split_manifest.csv")
    fold_rows = read_csv(GNN_ROOT / "data" / "group_cv_folds.csv")
    fixed = {row["parent_case_id"]: row["split"] for row in fixed_rows}
    fold_of = {row["parent_case_id"]: int(row["fold_id"]) for row in fold_rows}
    all_cases = set(fixed)
    scaler_reports: list[dict] = []

    for item in registry["scalers"]:
        scaler = load_scaler(NORMALIZATION_ROOT / item["scaler_file"])
        train = set(scaler["train_case_ids"])
        val = set(scaler["validation_case_ids"])
        test = set(scaler["test_case_ids"])
        if train & val or train & test or val & test or train | val | test != all_cases:
            raise AssertionError(f"{scaler['scaler_id']}: case roles overlap or do not cover all cases")

        if scaler["scaler_id"] == "fixed_split":
            expected_train = {case_id for case_id, split in fixed.items() if split == "train"}
            expected_val = {case_id for case_id, split in fixed.items() if split == "val"}
            expected_test = {case_id for case_id, split in fixed.items() if split == "test"}
        else:
            test_fold = int(scaler["scaler_id"].rsplit("_", 1)[1])
            val_fold = (test_fold + 1) % 4
            expected_train = {case_id for case_id, fold in fold_of.items() if fold not in {test_fold, val_fold}}
            expected_val = {case_id for case_id, fold in fold_of.items() if fold == val_fold}
            expected_test = {case_id for case_id, fold in fold_of.items() if fold == test_fold}
        if (train, val, test) != (expected_train, expected_val, expected_test):
            raise AssertionError(f"{scaler['scaler_id']}: scaler provenance does not match split policy")

        for case_id in train:
            path = WINDOW_ROOT / "cases" / f"{case_id}.npz"
            if scaler["fit_source_sha256"].get(case_id) != sha256(path):
                raise AssertionError(f"{scaler['scaler_id']}: training source hash mismatch for {case_id}")
        if set(scaler["fit_source_sha256"]) != train:
            raise AssertionError(f"{scaler['scaler_id']}: non-training case appears in fit-source hashes")

        independent = fit_node_zscore(WINDOW_ROOT, sorted(train))
        if not np.allclose(scaler["mean"], independent["mean"], atol=1e-12, rtol=1e-12):
            raise AssertionError(f"{scaler['scaler_id']}: stored means fail independent refit")
        if not np.allclose(scaler["scale"], independent["scale"], atol=1e-12, rtol=1e-12):
            raise AssertionError(f"{scaler['scaler_id']}: stored scales fail independent refit")

        train_mean, train_std, train_min, train_max = transformed_moments(sorted(train), scaler)
        eval_mean, eval_std, eval_min, eval_max = transformed_moments(sorted(val | test), scaler)
        constant = np.asarray(scaler["constant_node_mask"], dtype=bool)
        if np.max(np.abs(train_mean)) > 2e-5:
            raise AssertionError(f"{scaler['scaler_id']}: scaled training mean is not approximately zero")
        if np.max(np.abs(train_std[~constant] - 1.0)) > 2e-5:
            raise AssertionError(f"{scaler['scaler_id']}: scaled training std is not approximately one")
        scaler_reports.append(
            {
                "scaler_id": scaler["scaler_id"],
                "train_case_count": len(train),
                "validation_case_count": len(val),
                "test_case_count": len(test),
                "max_abs_train_scaled_mean": float(np.max(np.abs(train_mean))),
                "max_abs_train_scaled_std_error": float(np.max(np.abs(train_std[~constant] - 1.0))),
                "train_scaled_global_range": [train_min, train_max],
                "evaluation_scaled_global_range": [eval_min, eval_max],
                "evaluation_all_finite": True,
                "provenance": "PASS",
                "independent_refit": "PASS",
            }
        )

    report = {
        "status": "PASS",
        "method": "per-node Z-score fitted on training parent cases only",
        "scaler_count": len(scaler_reports),
        "raw_window_files_unchanged": True,
        "normalized_arrays_persisted": False,
        "checks": scaler_reports,
    }
    (NORMALIZATION_ROOT / "normalization_validation_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
