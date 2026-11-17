"""Compare frozen A0/A1 results with the completed A2 case-level experiment."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path


V1_ROOT = Path(__file__).resolve().parents[1]
A0_ROOT = V1_ROOT.parent / "GNN_V0" / "runs" / "model_v0" / "group_cv_4fold_20260828"
A1_ROOT = V1_ROOT / "runs" / "A1_SAGE" / "group_cv_4fold_20260907"
A2_ROOT = V1_ROOT / "runs" / "A2_SAGE" / "group_cv_4fold_20260907"
A2_CORRECTED_ROOT = V1_ROOT / "runs" / "A2_SAGE_CORRECTED" / "group_cv_4fold_20260907"
REPORT_PATH = V1_ROOT / "reports" / "a0_a1_a2_corrected_comparison.json"
CLASS_ORDER = ["HEALTHY", "F1", "F2", "F3", "F4", "F5", "F6"]


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> None:
    summaries = {
        "A0": read_json(A0_ROOT / "cv_summary.json"),
        "A1_SAGE": read_json(A1_ROOT / "cv_summary.json"),
        "A2_SAGE": read_json(A2_ROOT / "cv_summary.json"),
        "A2_SAGE_CORRECTED": read_json(A2_CORRECTED_ROOT / "cv_summary.json"),
    }
    predictions = {
        "A0": {row["parent_case_id"]: row for row in read_csv(A0_ROOT / "cv_pooled_test_case_predictions.csv")},
        "A1_SAGE": {row["parent_case_id"]: row for row in read_csv(A1_ROOT / "cv_pooled_test_case_predictions.csv")},
        "A2_SAGE": {row["parent_case_id"]: row for row in read_csv(A2_ROOT / "cv_pooled_test_case_predictions.csv")},
        "A2_SAGE_CORRECTED": {row["parent_case_id"]: row for row in read_csv(A2_CORRECTED_ROOT / "cv_pooled_test_case_predictions.csv")},
    }
    case_sets = [set(rows) for rows in predictions.values()]
    if len(case_sets[0]) != 34 or not all(values == case_sets[0] for values in case_sets[1:]):
        raise AssertionError("A0, A1, and A2 must contain the same 34 held-out parent cases")

    overall = {}
    for name, summary in summaries.items():
        metric = summary["pooled_parent_case_metrics"]
        overall[name] = {
            "accuracy": metric["accuracy"],
            "balanced_accuracy": metric["balanced_accuracy"],
            "macro_f1": metric["macro_f1"],
        }
    per_class = []
    for class_name in CLASS_ORDER:
        row = {"class_name": class_name}
        for name, summary in summaries.items():
            values = summary["pooled_parent_case_metrics"]["per_class"][class_name]
            row[name] = {key: values[key] for key in ("support", "precision", "recall", "f1")}
        per_class.append(row)

    fold_diagnostics = []
    for fold in range(4):
        history = read_csv(A2_ROOT / f"fold_{fold}" / "training_history.csv")
        fold_predictions = read_csv(A2_ROOT / f"fold_{fold}" / "test_case_predictions.csv")
        minimum_loss_row = min(history, key=lambda row: float(row["val_loss"]))
        fold_diagnostics.append({
            "fold": fold,
            "epochs_executed": len(history),
            "first_train_loss": float(history[0]["train_loss"]),
            "last_train_loss": float(history[-1]["train_loss"]),
            "validation_macro_f1_values": sorted({float(row["val_case_macro_f1"]) for row in history}),
            "minimum_validation_loss": float(minimum_loss_row["val_loss"]),
            "minimum_validation_loss_epoch": int(minimum_loss_row["epoch"]),
            "selected_best_epoch": int(summaries["A2_SAGE"]["folds"][fold]["best_epoch"]),
            "test_prediction_counts": dict(Counter(row["predicted_class"] for row in fold_predictions)),
        })

    corrected_fold_diagnostics = []
    for fold in range(4):
        history = read_csv(A2_CORRECTED_ROOT / f"fold_{fold}" / "training_history.csv")
        fold_predictions = read_csv(A2_CORRECTED_ROOT / f"fold_{fold}" / "test_case_predictions.csv")
        summary_row = summaries["A2_SAGE_CORRECTED"]["folds"][fold]
        corrected_fold_diagnostics.append({
            "fold": fold,
            "epochs_executed": len(history),
            "selected_best_epoch": int(summary_row["best_epoch"]),
            "best_validation_case_macro_f1": float(summary_row["best_validation_case_macro_f1"]),
            "test_case_macro_f1": float(summary_row["test_case_macro_f1"]),
            "test_prediction_counts": dict(Counter(row["predicted_class"] for row in fold_predictions)),
        })

    case_outcomes = []
    for case_id in sorted(case_sets[0]):
        true_class = predictions["A2_SAGE"][case_id]["true_class"]
        case_outcomes.append({
            "parent_case_id": case_id,
            "true_class": true_class,
            **{
                name: {
                    "predicted_class": rows[case_id]["predicted_class"],
                    "correct": rows[case_id]["predicted_class"] == true_class,
                }
                for name, rows in predictions.items()
            },
        })

    report = {
        "status": "COMPLETE",
        "same_34_held_out_parent_cases": True,
        "overall": overall,
        "a2_delta_from_a1": {
            key: overall["A2_SAGE"][key] - overall["A1_SAGE"][key]
            for key in overall["A2_SAGE"]
        },
        "a2_corrected_delta_from_a1": {
            key: overall["A2_SAGE_CORRECTED"][key] - overall["A1_SAGE"][key]
            for key in overall["A2_SAGE_CORRECTED"]
        },
        "a2_corrected_delta_from_original_a2": {
            key: overall["A2_SAGE_CORRECTED"][key] - overall["A2_SAGE"][key]
            for key in overall["A2_SAGE_CORRECTED"]
        },
        "per_class": per_class,
        "a2_fold_diagnostics": fold_diagnostics,
        "a2_corrected_fold_diagnostics": corrected_fold_diagnostics,
        "a2_attention_statistics": summaries["A2_SAGE"]["attention_statistics"],
        "a2_corrected_attention_statistics": summaries["A2_SAGE_CORRECTED"]["attention_statistics"],
        "a2_correct_parent_cases": [row["parent_case_id"] for row in case_outcomes if row["A2_SAGE"]["correct"]],
        "a2_incorrect_parent_cases": [row["parent_case_id"] for row in case_outcomes if not row["A2_SAGE"]["correct"]],
        "a2_corrected_correct_parent_cases": [row["parent_case_id"] for row in case_outcomes if row["A2_SAGE_CORRECTED"]["correct"]],
        "a2_corrected_incorrect_parent_cases": [row["parent_case_id"] for row in case_outcomes if not row["A2_SAGE_CORRECTED"]["correct"]],
        "case_outcomes": case_outcomes,
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "COMPLETE",
        "overall": overall,
        "a2_delta_from_a1": report["a2_delta_from_a1"],
        "a2_corrected_delta_from_a1": report["a2_corrected_delta_from_a1"],
        "a2_corrected_delta_from_original_a2": report["a2_corrected_delta_from_original_a2"],
        "a2_correct_parent_cases": report["a2_correct_parent_cases"],
        "a2_corrected_correct_parent_cases": report["a2_corrected_correct_parent_cases"],
        "a2_fold_diagnostics": fold_diagnostics,
        "a2_corrected_fold_diagnostics": corrected_fold_diagnostics,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
