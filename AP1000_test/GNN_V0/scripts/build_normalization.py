"""Fit fixed-split and fold-specific V0 scalers from training cases only."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

from normalization_utils import EPSILON, fit_node_zscore


GNN_ROOT = Path(__file__).resolve().parents[1]
WINDOW_ROOT = GNN_ROOT / "data" / "windows"
OUTPUT_ROOT = GNN_ROOT / "data" / "normalization"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scaler_record(
    scaler_id: str,
    train_cases: list[str],
    val_cases: list[str],
    test_cases: list[str],
    node_ids: list[str],
    variables: list[str],
) -> dict:
    fitted = fit_node_zscore(WINDOW_ROOT, train_cases)
    return {
        "scaler_id": scaler_id,
        "version": "V0-normalization-stage-2",
        "method": "per_node_zscore",
        "fit_axes": "all training windows and all 121 time points; one scalar mean/std per node",
        "variance_definition": "population (ddof=0)",
        "formula": "x_scaled = (x_raw - mean[node]) / scale[node]",
        "epsilon": EPSILON,
        "input_layout": "[window,node,time]",
        "output_dtype": "float32",
        "node_ids": node_ids,
        "variables": variables,
        "train_case_ids": train_cases,
        "validation_case_ids": val_cases,
        "test_case_ids": test_cases,
        "fit_case_count": len(train_cases),
        "validation_case_count": len(val_cases),
        "test_case_count": len(test_cases),
        "fit_source_sha256": {
            case_id: sha256(WINDOW_ROOT / "cases" / f"{case_id}.npz") for case_id in train_cases
        },
        **fitted,
    }


def main() -> None:
    window_config = json.loads((WINDOW_ROOT / "window_config.json").read_text(encoding="utf-8"))
    cases = read_csv(GNN_ROOT / "data" / "fixed_split_manifest.csv")
    fold_rows = read_csv(GNN_ROOT / "data" / "group_cv_folds.csv")
    fold_of = {row["parent_case_id"]: int(row["fold_id"]) for row in fold_rows}
    all_cases = sorted(row["parent_case_id"] for row in cases)
    if len(all_cases) != 34 or set(all_cases) != set(fold_of):
        raise ValueError("Expected the same 34 parent cases in fixed and CV manifests")

    definitions: list[tuple[str, list[str], list[str], list[str]]] = []
    definitions.append(
        (
            "fixed_split",
            sorted(row["parent_case_id"] for row in cases if row["split"] == "train"),
            sorted(row["parent_case_id"] for row in cases if row["split"] == "val"),
            sorted(row["parent_case_id"] for row in cases if row["split"] == "test"),
        )
    )
    for test_fold in range(4):
        val_fold = (test_fold + 1) % 4
        definitions.append(
            (
                f"cv_fold_{test_fold}",
                sorted(case_id for case_id in all_cases if fold_of[case_id] not in {test_fold, val_fold}),
                sorted(case_id for case_id in all_cases if fold_of[case_id] == val_fold),
                sorted(case_id for case_id in all_cases if fold_of[case_id] == test_fold),
            )
        )

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    registry_rows: list[dict] = []
    summary_rows: list[dict] = []
    for scaler_id, train_cases, val_cases, test_cases in definitions:
        if set(train_cases) & (set(val_cases) | set(test_cases)):
            raise ValueError(f"{scaler_id}: training provenance overlaps evaluation cases")
        record = scaler_record(
            scaler_id,
            train_cases,
            val_cases,
            test_cases,
            window_config["node_ids"],
            window_config["variables"],
        )
        filename = f"{scaler_id}_scaler.json"
        (OUTPUT_ROOT / filename).write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        registry_rows.append(
            {
                "scaler_id": scaler_id,
                "scaler_file": filename,
                "train_case_count": len(train_cases),
                "validation_case_count": len(val_cases),
                "test_case_count": len(test_cases),
                "observation_count_per_node": record["observation_count_per_node"],
                "constant_node_count": sum(record["constant_node_mask"]),
            }
        )
        for i, (node_id, variable) in enumerate(zip(record["node_ids"], record["variables"])):
            summary_rows.append(
                {
                    "scaler_id": scaler_id,
                    "node_id": node_id,
                    "csv_variable": variable,
                    "mean": f"{record['mean'][i]:.15g}",
                    "population_std": f"{record['population_std'][i]:.15g}",
                    "scale_used": f"{record['scale'][i]:.15g}",
                    "constant_node": "YES" if record["constant_node_mask"][i] else "NO",
                }
            )

    registry = {
        "version": "V0-normalization-stage-2",
        "method": "per_node_zscore",
        "policy": "Every scaler is fitted only from the training parent cases of its own evaluation split.",
        "normalized_arrays_persisted": False,
        "reason_not_persisted": "Avoid five redundant transformed copies; apply scaler on demand during loading.",
        "scalers": registry_rows,
    }
    (OUTPUT_ROOT / "normalization_registry.json").write_text(
        json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_csv(
        OUTPUT_ROOT / "normalization_summary.csv",
        summary_rows,
        ["scaler_id", "node_id", "csv_variable", "mean", "population_std", "scale_used", "constant_node"],
    )
    report = {
        "status": "PASS",
        "scaler_count": len(registry_rows),
        "scaler_ids": [row["scaler_id"] for row in registry_rows],
        "constant_node_counts": {row["scaler_id"]: row["constant_node_count"] for row in registry_rows},
        "normalized_arrays_persisted": False,
    }
    (OUTPUT_ROOT / "normalization_build_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
