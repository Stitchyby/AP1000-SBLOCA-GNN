"""Compare the completed A3 experiment with frozen A0/A1/A2-corrected results."""

from __future__ import annotations

import csv
import json
from pathlib import Path


V1_ROOT = Path(__file__).resolve().parents[1]
ROOTS = {
    "A0": V1_ROOT.parent / "GNN_V0" / "runs" / "model_v0" / "group_cv_4fold_20260828",
    "A1_SAGE": V1_ROOT / "runs" / "A1_SAGE" / "group_cv_4fold_20260907",
    "A2_SAGE_CORRECTED": V1_ROOT / "runs" / "A2_SAGE_CORRECTED" / "group_cv_4fold_20260907",
    "A3_SAGE": V1_ROOT / "runs" / "A3_SAGE" / "group_cv_4fold_20260907",
}
REPORT_PATH = V1_ROOT / "reports" / "a0_a1_a2_a3_comparison.json"
CLASS_ORDER = ["HEALTHY", "F1", "F2", "F3", "F4", "F5", "F6"]


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> None:
    summaries = {name: read_json(root / "cv_summary.json") for name, root in ROOTS.items()}
    predictions = {
        name: {
            row["parent_case_id"]: row
            for row in read_csv(root / "cv_pooled_test_case_predictions.csv")
        }
        for name, root in ROOTS.items()
    }
    case_sets = [set(rows) for rows in predictions.values()]
    if len(case_sets[0]) != 34 or not all(case_set == case_sets[0] for case_set in case_sets[1:]):
        raise AssertionError("All experiments must contain the same 34 held-out parent cases")

    overall = {
        name: {
            key: summary["pooled_parent_case_metrics"][key]
            for key in ("accuracy", "balanced_accuracy", "macro_f1")
        }
        for name, summary in summaries.items()
    }
    per_class = []
    for class_name in CLASS_ORDER:
        row = {"class_name": class_name}
        for name, summary in summaries.items():
            values = summary["pooled_parent_case_metrics"]["per_class"][class_name]
            row[name] = {key: values[key] for key in ("support", "precision", "recall", "f1")}
        per_class.append(row)

    case_outcomes = []
    for case_id in sorted(case_sets[0]):
        true_class = predictions["A3_SAGE"][case_id]["true_class"]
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

    a2_key = "A2_SAGE_CORRECTED"
    gained = [
        row["parent_case_id"] for row in case_outcomes
        if not row[a2_key]["correct"] and row["A3_SAGE"]["correct"]
    ]
    lost = [
        row["parent_case_id"] for row in case_outcomes
        if row[a2_key]["correct"] and not row["A3_SAGE"]["correct"]
    ]
    report = {
        "status": "COMPLETE",
        "same_34_held_out_parent_cases": True,
        "overall": overall,
        "a3_delta_from_a2_corrected": {
            key: overall["A3_SAGE"][key] - overall[a2_key][key]
            for key in overall["A3_SAGE"]
        },
        "a3_delta_from_a1": {
            key: overall["A3_SAGE"][key] - overall["A1_SAGE"][key]
            for key in overall["A3_SAGE"]
        },
        "per_class": per_class,
        "fold_test_macro_f1": {
            name: [float(row["test_case_macro_f1"]) for row in summary["folds"]]
            for name, summary in summaries.items()
        },
        "a3_attention_statistics": summaries["A3_SAGE"]["attention_statistics"],
        "a3_scale_statistics": summaries["A3_SAGE"]["scale_statistics"],
        "a3_correct_parent_cases": [row["parent_case_id"] for row in case_outcomes if row["A3_SAGE"]["correct"]],
        "a3_incorrect_parent_cases": [row["parent_case_id"] for row in case_outcomes if not row["A3_SAGE"]["correct"]],
        "a3_gained_vs_a2_corrected": gained,
        "a3_lost_vs_a2_corrected": lost,
        "case_outcomes": case_outcomes,
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "COMPLETE",
        "overall": overall,
        "a3_delta_from_a2_corrected": report["a3_delta_from_a2_corrected"],
        "a3_gained_vs_a2_corrected": gained,
        "a3_lost_vs_a2_corrected": lost,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
