"""Pool completed A3 four-fold outputs without rerunning training."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


V1_ROOT = Path(__file__).resolve().parents[1]
V0_SCRIPT_ROOT = V1_ROOT.parent / "GNN_V0" / "scripts"
if str(V0_SCRIPT_ROOT) not in sys.path:
    sys.path.insert(0, str(V0_SCRIPT_ROOT))

from train_v0 import metric_block, save_confusion, write_rows  # noqa: E402


CLASS_ORDER = ["HEALTHY", "F1", "F2", "F3", "F4", "F5", "F6"]
SCALE_COLUMNS = ["weight_30s", "weight_120s", "weight_300s"]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def scale_summary(rows: list[dict[str, str]]) -> dict[str, float]:
    weights = np.asarray(
        [[float(row[column]) for column in SCALE_COLUMNS] for row in rows], dtype=np.float64
    )
    entropy = -(weights * np.log(weights + 1e-30)).sum(axis=1) / np.log(weights.shape[1])
    dominant = weights.argmax(axis=1)
    return {
        "mean_weight_30s": float(weights[:, 0].mean()),
        "mean_weight_120s": float(weights[:, 1].mean()),
        "mean_weight_300s": float(weights[:, 2].mean()),
        "mean_normalized_scale_entropy": float(entropy.mean()),
        "dominant_30s_fraction": float((dominant == 0).mean()),
        "dominant_120s_fraction": float((dominant == 1).mean()),
        "dominant_300s_fraction": float((dominant == 2).mean()),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    args = parser.parse_args()
    root = args.run_dir.resolve()
    fold_rows: list[dict] = []
    pooled_cases: list[dict] = []
    pooled_attention: list[dict] = []
    pooled_scales: list[dict] = []

    for fold in range(4):
        fold_dir = root / f"fold_{fold}"
        summary = json.loads((fold_dir / "run_summary.json").read_text(encoding="utf-8"))
        metrics = json.loads((fold_dir / "test_metrics.json").read_text(encoding="utf-8"))
        cases = read_csv(fold_dir / "test_case_predictions.csv")
        attention = read_csv(fold_dir / "test_time_attention.csv")
        scales = read_csv(fold_dir / "test_time_scale_weights.csv")
        wrong = [row["parent_case_id"] for row in cases if row["true_label"] != row["predicted_label"]]
        fold_rows.append({
            "fold": fold,
            "best_epoch": summary["best_epoch"],
            "epochs_executed": summary["epochs_executed"],
            "best_validation_case_macro_f1": summary["best_validation_parent_case_macro_f1"],
            "test_case_count": len(cases),
            "test_case_accuracy": metrics["case"]["accuracy"],
            "test_case_balanced_accuracy": metrics["case"]["balanced_accuracy"],
            "test_case_macro_f1": metrics["case"]["macro_f1"],
            "training_time_seconds": summary["training_time_seconds"],
            "misclassified_parent_cases": ";".join(wrong),
        })
        pooled_cases.extend({"cv_fold": fold, **row} for row in cases)
        pooled_attention.extend({"cv_fold": fold, **row} for row in attention)
        pooled_scales.extend({"cv_fold": fold, **row} for row in scales)

    case_ids = [row["parent_case_id"] for row in pooled_cases]
    if len(case_ids) != 34 or len(set(case_ids)) != 34:
        raise AssertionError("A3 grouped CV must test all 34 parent cases exactly once")
    expected_rows = 34 * 197
    if len(pooled_attention) != expected_rows or len(pooled_scales) != expected_rows:
        raise AssertionError(f"A3 pooled temporal outputs must each contain {expected_rows} rows")

    true = np.asarray([int(row["true_label"]) for row in pooled_cases], dtype=np.int64)
    pred = np.asarray([int(row["predicted_label"]) for row in pooled_cases], dtype=np.int64)
    metrics = metric_block(true, pred)

    attention_by_case: dict[str, list[dict]] = defaultdict(list)
    for row in pooled_attention:
        attention_by_case[row["parent_case_id"]].append(row)
    attention_stats = []
    for case_id in sorted(attention_by_case):
        rows = attention_by_case[case_id]
        weights = np.asarray([float(row["attention"]) for row in rows], dtype=np.float64)
        tau = np.asarray([float(row["tau_end_s"]) for row in rows], dtype=np.float64)
        top = int(weights.argmax())
        attention_stats.append({
            "parent_case_id": case_id,
            "true_class": rows[0]["true_class"],
            "predicted_class": rows[0]["predicted_class"],
            "attention_sum": float(weights.sum()),
            "attention_max": float(weights.max()),
            "normalized_entropy": float(-(weights * np.log(weights + 1e-30)).sum() / np.log(len(weights))),
            "attention_weighted_tau_end_s": float((weights * tau).sum()),
            "top_attention_tau_end_s": float(tau[top]),
        })

    scales_by_case: dict[str, list[dict]] = defaultdict(list)
    scales_by_class: dict[str, list[dict]] = defaultdict(list)
    for row in pooled_scales:
        scales_by_case[row["parent_case_id"]].append(row)
        scales_by_class[row["true_class"]].append(row)
    case_scale_stats = []
    for case_id in sorted(scales_by_case):
        rows = scales_by_case[case_id]
        case_scale_stats.append({
            "parent_case_id": case_id,
            "true_class": rows[0]["true_class"],
            "predicted_class": rows[0]["predicted_class"],
            **scale_summary(rows),
        })
    class_scale_stats = [
        {"true_class": class_name, "row_count": len(scales_by_class[class_name]), **scale_summary(scales_by_class[class_name])}
        for class_name in CLASS_ORDER
    ]

    write_rows(root / "cv_fold_summary.csv", fold_rows)
    write_rows(root / "cv_pooled_test_case_predictions.csv", pooled_cases)
    write_rows(root / "cv_pooled_test_time_attention.csv", pooled_attention)
    write_rows(root / "cv_pooled_test_time_scale_weights.csv", pooled_scales)
    write_rows(root / "cv_case_attention_statistics.csv", attention_stats)
    write_rows(root / "cv_case_scale_statistics.csv", case_scale_stats)
    write_rows(root / "cv_class_scale_statistics.csv", class_scale_stats)
    save_confusion(
        root / "cv_pooled_case_confusion_matrix.png", metrics["confusion_matrix"],
        "A3-SAGE four-fold pooled parent-case confusion matrix",
    )

    fold_f1 = [float(row["test_case_macro_f1"]) for row in fold_rows]
    fold_balanced = [float(row["test_case_balanced_accuracy"]) for row in fold_rows]
    report = {
        "status": "COMPLETE",
        "experiment": "A3_SAGE",
        "controlled_change_from_a2_corrected": "replace the 60 s encoder input by learned 30/120/300 s causal multiscale fusion",
        "fold_count": 4,
        "parent_cases_tested_exactly_once": True,
        "pooled_parent_case_count": len(pooled_cases),
        "pooled_temporal_row_count": len(pooled_attention),
        "pooled_parent_case_metrics": metrics,
        "pooled_predicted_class_counts": dict(Counter(row["predicted_class"] for row in pooled_cases)),
        "attention_statistics": {
            "mean_max_attention": statistics.mean(float(row["attention_max"]) for row in attention_stats),
            "mean_normalized_entropy": statistics.mean(float(row["normalized_entropy"]) for row in attention_stats),
            "minimum_normalized_entropy": min(float(row["normalized_entropy"]) for row in attention_stats),
            "maximum_normalized_entropy": max(float(row["normalized_entropy"]) for row in attention_stats),
        },
        "scale_statistics": {
            "overall": scale_summary(pooled_scales),
            "by_true_class": class_scale_stats,
        },
        "fold_statistics": {
            "test_parent_case_macro_f1_mean": statistics.mean(fold_f1),
            "test_parent_case_macro_f1_population_std": statistics.pstdev(fold_f1),
            "test_parent_case_balanced_accuracy_mean": statistics.mean(fold_balanced),
            "test_parent_case_balanced_accuracy_population_std": statistics.pstdev(fold_balanced),
            "total_training_time_seconds": sum(float(row["training_time_seconds"]) for row in fold_rows),
        },
        "folds": fold_rows,
        "class_order": CLASS_ORDER,
        "trainable_parameter_count": 68836,
    }
    (root / "cv_summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "COMPLETE",
        "pooled_parent_case_macro_f1": metrics["macro_f1"],
        "pooled_parent_case_balanced_accuracy": metrics["balanced_accuracy"],
        "pooled_parent_case_accuracy": metrics["accuracy"],
        "predicted_class_counts": report["pooled_predicted_class_counts"],
        "mean_scale_weights": report["scale_statistics"]["overall"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
