"""Run all four controlled A1-SAGE folds sequentially and pool held-out predictions."""

from __future__ import annotations

import argparse
import csv
import gc
import json
import statistics
import sys
from pathlib import Path

import numpy as np
import torch


V1_ROOT = Path(__file__).resolve().parents[1]
V0_SCRIPT_ROOT = V1_ROOT.parent / "GNN_V0" / "scripts"
TRAIN_ROOT = V1_ROOT / "train"
for path in (V0_SCRIPT_ROOT, TRAIN_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from train_a1_sage import CLASS_ORDER, CONFIG_PATH, train  # noqa: E402
from train_v0 import metric_block, save_confusion, write_rows  # noqa: E402


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    output_root = args.output_dir.resolve()
    output_root.mkdir(parents=True, exist_ok=False)
    config = json.loads(args.config.read_text(encoding="utf-8"))

    fold_rows: list[dict] = []
    pooled_case_rows: list[dict[str, str]] = []
    pooled_window_rows: list[dict[str, str]] = []
    for fold in range(4):
        scaler_id = f"cv_fold_{fold}"
        fold_dir = output_root / f"fold_{fold}"
        print(json.dumps({"event": "fold_start", "experiment": "A1_SAGE", "fold": fold}), flush=True)
        summary = train(scaler_id, fold_dir, config)
        metrics = json.loads((fold_dir / "test_metrics.json").read_text(encoding="utf-8"))
        case_rows = read_csv(fold_dir / "test_case_predictions.csv")
        window_rows = read_csv(fold_dir / "test_window_predictions.csv")
        wrong_cases = [
            row["parent_case_id"] for row in case_rows
            if row["true_label"] != row["predicted_label"]
        ]
        fold_rows.append({
            "fold": fold,
            "best_epoch": summary["best_epoch"],
            "epochs_executed": summary["epochs_executed"],
            "best_validation_case_macro_f1": summary["best_validation_parent_case_macro_f1"],
            "test_case_count": len(case_rows),
            "test_case_accuracy": metrics["case"]["accuracy"],
            "test_case_balanced_accuracy": metrics["case"]["balanced_accuracy"],
            "test_case_macro_f1": metrics["case"]["macro_f1"],
            "test_window_count": len(window_rows),
            "test_window_accuracy": metrics["window"]["accuracy"],
            "test_window_macro_f1": metrics["window"]["macro_f1"],
            "training_time_seconds": summary["training_time_seconds"],
            "misclassified_parent_cases": ";".join(wrong_cases),
        })
        pooled_case_rows.extend({"cv_fold": str(fold), **row} for row in case_rows)
        pooled_window_rows.extend({"cv_fold": str(fold), **row} for row in window_rows)
        print(json.dumps({
            "event": "fold_complete",
            "experiment": "A1_SAGE",
            "fold": fold,
            "best_epoch": summary["best_epoch"],
            "test_case_macro_f1": metrics["case"]["macro_f1"],
            "misclassified_parent_cases": wrong_cases,
        }, ensure_ascii=False), flush=True)
        gc.collect()
        torch.cuda.empty_cache()

    case_ids = [row["parent_case_id"] for row in pooled_case_rows]
    if len(case_ids) != 34 or len(set(case_ids)) != 34:
        raise AssertionError("A1 grouped CV must test all 34 parent cases exactly once")
    if len(pooled_window_rows) != 6596:
        raise AssertionError("A1 pooled test window count must equal 6596")

    case_true = np.asarray([int(row["true_label"]) for row in pooled_case_rows], dtype=np.int64)
    case_pred = np.asarray([int(row["predicted_label"]) for row in pooled_case_rows], dtype=np.int64)
    window_true = np.asarray([int(row["true_label"]) for row in pooled_window_rows], dtype=np.int64)
    window_pred = np.asarray([int(row["predicted_label"]) for row in pooled_window_rows], dtype=np.int64)
    pooled_case_metrics = metric_block(case_true, case_pred)
    pooled_window_metrics = metric_block(window_true, window_pred)

    write_rows(output_root / "cv_fold_summary.csv", fold_rows)
    write_rows(output_root / "cv_pooled_test_case_predictions.csv", pooled_case_rows)
    write_rows(output_root / "cv_pooled_test_window_predictions.csv", pooled_window_rows)
    save_confusion(
        output_root / "cv_pooled_case_confusion_matrix.png",
        pooled_case_metrics["confusion_matrix"],
        "A1-SAGE four-fold pooled parent-case confusion matrix",
    )
    save_confusion(
        output_root / "cv_pooled_window_confusion_matrix.png",
        pooled_window_metrics["confusion_matrix"],
        "A1-SAGE four-fold pooled window confusion matrix",
    )

    case_f1_values = [float(row["test_case_macro_f1"]) for row in fold_rows]
    case_balanced_values = [float(row["test_case_balanced_accuracy"]) for row in fold_rows]
    window_f1_values = [float(row["test_window_macro_f1"]) for row in fold_rows]
    report = {
        "status": "COMPLETE",
        "experiment": "A1_SAGE",
        "controlled_change_from_a0": "six fault-specific graphs replaced by one unified Master Graph",
        "fold_count": 4,
        "parent_cases_tested_exactly_once": True,
        "pooled_parent_case_count": len(pooled_case_rows),
        "pooled_window_count": len(pooled_window_rows),
        "pooled_parent_case_metrics": pooled_case_metrics,
        "pooled_window_metrics": pooled_window_metrics,
        "fold_statistics": {
            "test_parent_case_macro_f1_mean": statistics.mean(case_f1_values),
            "test_parent_case_macro_f1_population_std": statistics.pstdev(case_f1_values),
            "test_parent_case_balanced_accuracy_mean": statistics.mean(case_balanced_values),
            "test_parent_case_balanced_accuracy_population_std": statistics.pstdev(case_balanced_values),
            "test_window_macro_f1_mean": statistics.mean(window_f1_values),
            "test_window_macro_f1_population_std": statistics.pstdev(window_f1_values),
            "total_training_time_seconds": sum(float(row["training_time_seconds"]) for row in fold_rows),
        },
        "folds": fold_rows,
        "class_order": CLASS_ORDER,
        "trainable_parameter_count": 26594,
    }
    (output_root / "cv_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "status": report["status"],
        "experiment": "A1_SAGE",
        "pooled_parent_case_macro_f1": pooled_case_metrics["macro_f1"],
        "pooled_parent_case_balanced_accuracy": pooled_case_metrics["balanced_accuracy"],
        "fold_macro_f1_mean": report["fold_statistics"]["test_parent_case_macro_f1_mean"],
        "fold_macro_f1_std": report["fold_statistics"]["test_parent_case_macro_f1_population_std"],
    }, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
