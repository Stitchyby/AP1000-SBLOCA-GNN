"""Pool completed A2-family four-fold outputs without rerunning training."""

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


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--experiment", choices=("A2_SAGE", "A2_SAGE_CORRECTED"), default="A2_SAGE")
    args = parser.parse_args()
    root = args.run_dir.resolve()
    fold_rows: list[dict] = []
    pooled_cases: list[dict] = []
    pooled_attention: list[dict] = []
    for fold in range(4):
        fold_dir = root / f"fold_{fold}"
        summary = json.loads((fold_dir / "run_summary.json").read_text(encoding="utf-8"))
        metrics = json.loads((fold_dir / "test_metrics.json").read_text(encoding="utf-8"))
        cases = read_csv(fold_dir / "test_case_predictions.csv")
        attention = read_csv(fold_dir / "test_time_attention.csv")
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

    case_ids = [row["parent_case_id"] for row in pooled_cases]
    if len(case_ids) != 34 or len(set(case_ids)) != 34:
        raise AssertionError("A2 grouped CV must test all 34 parent cases exactly once")
    if len(pooled_attention) != 6596:
        raise AssertionError("A2 pooled attention must contain all 6596 windows")
    true = np.asarray([int(row["true_label"]) for row in pooled_cases], dtype=np.int64)
    pred = np.asarray([int(row["predicted_label"]) for row in pooled_cases], dtype=np.int64)
    metrics = metric_block(true, pred)

    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in pooled_attention:
        grouped[row["parent_case_id"]].append(row)
    attention_stats = []
    for case_id in sorted(grouped):
        rows = grouped[case_id]
        weights = np.asarray([float(row["attention"]) for row in rows], dtype=np.float64)
        tau = np.asarray([float(row["tau_end_s"]) for row in rows], dtype=np.float64)
        normalized_entropy = float(-(weights * np.log(weights + 1e-30)).sum() / np.log(len(weights)))
        top = int(weights.argmax())
        attention_stats.append({
            "parent_case_id": case_id,
            "true_class": rows[0]["true_class"],
            "predicted_class": rows[0]["predicted_class"],
            "attention_sum": float(weights.sum()),
            "attention_max": float(weights.max()),
            "normalized_entropy": normalized_entropy,
            "attention_weighted_tau_end_s": float((weights * tau).sum()),
            "top_attention_tau_end_s": float(tau[top]),
        })

    write_rows(root / "cv_fold_summary.csv", fold_rows)
    write_rows(root / "cv_pooled_test_case_predictions.csv", pooled_cases)
    write_rows(root / "cv_pooled_test_time_attention.csv", pooled_attention)
    write_rows(root / "cv_case_attention_statistics.csv", attention_stats)
    save_confusion(
        root / "cv_pooled_case_confusion_matrix.png", metrics["confusion_matrix"],
        "A2-SAGE four-fold pooled parent-case confusion matrix",
    )
    fold_f1 = [float(row["test_case_macro_f1"]) for row in fold_rows]
    fold_balanced = [float(row["test_case_balanced_accuracy"]) for row in fold_rows]
    report = {
        "status": "COMPLETE",
        "experiment": args.experiment,
        "controlled_change_from_a1": (
            "window-logit mean replaced by parent-case GRU plus temporal attention"
            if args.experiment == "A2_SAGE" else
            "A2 temporal model with fold-matched A1 pretraining and corrected small-case training protocol"
        ),
        "fold_count": 4,
        "parent_cases_tested_exactly_once": True,
        "pooled_parent_case_count": len(pooled_cases),
        "pooled_attention_window_count": len(pooled_attention),
        "pooled_parent_case_metrics": metrics,
        "pooled_predicted_class_counts": dict(Counter(row["predicted_class"] for row in pooled_cases)),
        "attention_statistics": {
            "mean_max_attention": statistics.mean(float(row["attention_max"]) for row in attention_stats),
            "mean_normalized_entropy": statistics.mean(float(row["normalized_entropy"]) for row in attention_stats),
            "minimum_normalized_entropy": min(float(row["normalized_entropy"]) for row in attention_stats),
            "maximum_normalized_entropy": max(float(row["normalized_entropy"]) for row in attention_stats),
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
        "trainable_parameter_count": 55971,
    }
    (root / "cv_summary.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "status": "COMPLETE",
        "pooled_parent_case_macro_f1": metrics["macro_f1"],
        "pooled_parent_case_balanced_accuracy": metrics["balanced_accuracy"],
        "pooled_parent_case_accuracy": metrics["accuracy"],
        "predicted_class_counts": report["pooled_predicted_class_counts"],
        "mean_normalized_attention_entropy": report["attention_statistics"]["mean_normalized_entropy"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
