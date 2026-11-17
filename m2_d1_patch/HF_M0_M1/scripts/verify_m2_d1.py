"""Verify M2-D1 inversion identities, scope separation, and deliverables."""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

from HF_M0_M1.scripts._common import PROJECT_ROOT


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def finite_values(rows: list[dict[str, str]], field: str) -> list[float]:
    values: list[float] = []
    for row in rows:
        raw = row.get(field, "")
        if not raw:
            continue
        value = float(raw)
        if math.isfinite(value):
            values.append(value)
    return values


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT / "results/m2_d1")
    args = parser.parse_args()
    root = args.root

    rows = read_csv(root / "M2D1_diagnostics_all_points.csv")
    correlations = read_csv(root / "M2D1_correlations.csv")
    collapse = read_csv(root / "M2D1_xeq_bin_collapse.csv")
    prediction = [row for row in rows if row["diagnostic_role"] == "PREDICTION"]
    calibration = [row for row in rows if row["diagnostic_role"] == "CALIBRATION"]
    n_ok = [row for row in prediction if row["N_inversion_status"] == "OK"]
    zeta_ok = [row for row in prediction if row["zeta_inversion_status"] == "OK"]

    checks: dict[str, bool] = {}
    checks["row_count"] = len(rows) == 670
    checks["evaluation_role_counts"] = len(prediction) == 663 and len(calibration) == 7
    checks["diagnostic_scope_only"] = all(row["diagnostic_scope"] == "DIAGNOSTIC_ONLY" for row in rows)
    checks["N_status_counts"] = len(n_ok) == 606 and len(prediction) - len(n_ok) == 57
    checks["zeta_status_counts"] = len(zeta_ok) == 663
    checks["N_reconstruction"] = max(abs(value) for value in finite_values(n_ok, "N_reconstruction_error")) < 1e-10
    checks["zeta_reconstruction"] = max(abs(value) for value in finite_values(zeta_ok, "zeta_reconstruction_error")) < 1e-8
    checks["N_not_clipped"] = sum(float(row["N_required"]) > 1.0 for row in n_ok) == 27
    checks["negative_zeta_not_clipped"] = sum(float(row["zeta_extra"]) < 0.0 for row in zeta_ok) == 111

    park = [row for row in prediction if row["source"] == "PARK"]
    sozzi_marviken = [row for row in prediction if row["source"] in {"SOZZI_SUTHERLAND", "MARVIKEN"}]
    checks["park_uses_atmospheric_backpressure"] = len(park) == 106 and all(
        row["Pb_available"] == "TRUE" and abs(float(row["Pb_Pa"]) - 101325.0) < 1e-9
        and row["Pb_basis"] == "STANDARD_ATMOSPHERE_PARK_MODEL_ASSUMPTION"
        for row in park
    )
    checks["sozzi_marviken_atmospheric_assumption"] = len(sozzi_marviken) == 557 and all(
        row["Pb_available"] == "TRUE"
        and abs(float(row["Pb_Pa"]) - 101325.0) < 1e-9
        and row["Pb_basis"] in {
            "STANDARD_ATMOSPHERE_SOZZI_LITERATURE_SUPPORTED",
            "STANDARD_ATMOSPHERE_MARVIKEN_UNIFICATION_ASSUMPTION",
        }
        and abs(float(row["Pc_zeta_lower_bound"]) - 101325.0) < 1e-9
        and float(row["Pc_zeta_required"]) > 101325.0
        and float(row["Pc_N_required"]) > 101325.0
        and "BACKPRESSURE_UNAVAILABLE_USED_MODEL_PRESSURE_FLOOR" not in (row["N_inversion_flag"] + row["zeta_inversion_flag"])
        for row in sozzi_marviken
    )

    expected_sources = {"ALL", "PARK", "SOZZI_SUTHERLAND", "MARVIKEN"}
    expected_targets = {"N_required", "zeta_extra"}
    checks["correlation_coverage"] = expected_sources <= {row["scope"] for row in correlations} and expected_targets <= {
        row["target"] for row in correlations
    }
    cross = [row for row in collapse if row["record_type"] == "CROSS_SOURCE"]
    checks["collapse_bin_width"] = len(cross) == 10 and all(
        abs(float(row["xeq_bin_right"]) - float(row["xeq_bin_left"]) - 0.005) < 1e-12 for row in cross
    )
    checks["collapse_decision"] = (
        sum(row["collapse_flag"] == "N_COLLAPSE_GOOD" for row in cross) == 0
        and sum(row["collapse_flag"] == "N_COLLAPSE_POOR" for row in cross) == 3
        and sum(row["collapse_flag"] == "INSUFFICIENT_SOURCE_OVERLAP" for row in cross) == 7
    )

    required = [
        "M2D1_diagnostics_all_points.csv",
        "M2D1_correlations.csv",
        "M2D1_xeq_bin_collapse.csv",
        "M2D1_descriptive_by_source.csv",
        "M2D1_summary.md",
        "BACKPRESSURE_migration_validation.json",
    ]
    plot_names = [
        "Nreq_vs_xeq.png", "Nratio_vs_xeq.png", "Nreq_vs_subcooling.png", "Nreq_vs_P0.png",
        "Nreq_vs_D.png", "Nreq_vs_LD.png", "zeta_extra_vs_xeq.png",
        "zeta_extra_vs_subcooling.png", "zeta_extra_vs_LD.png", "zeta_extra_vs_D.png",
    ]
    checks["required_tables_and_summary"] = all((root / name).is_file() and (root / name).stat().st_size > 0 for name in required)
    checks["ten_required_plots"] = all((root / "plots" / name).is_file() and (root / "plots" / name).stat().st_size > 0 for name in plot_names)
    summary = (root / "M2D1_summary.md").read_text(encoding="utf-8")
    checks["summary_stops_at_diagnosis"] = "优先建议研究 M2-H2" in summary and "没有实现两相摩擦" in summary

    report = {
        "overall_status": "PASS" if all(checks.values()) else "FAIL",
        "checks": checks,
        "counts": {
            "all_rows": len(rows),
            "prediction_rows": len(prediction),
            "calibration_rows": len(calibration),
            "N_inversion_ok_prediction": len(n_ok),
            "zeta_inversion_ok_prediction": len(zeta_ok),
            "N_required_above_one": sum(float(row["N_required"]) > 1.0 for row in n_ok),
            "negative_zeta_extra": sum(float(row["zeta_extra"]) < 0.0 for row in zeta_ok),
        },
        "notes": [
            "G_exp is used only for post-hoc inversion and all rows are DIAGNOSTIC_ONLY.",
            "No N_required or negative zeta_extra value is clipped.",
            "Sozzi and Marviken use Pb=101325 Pa. Sozzi is literature-supported; Marviken is explicitly labeled as a unification assumption because actual containment pressure varied with time.",
            "No L_sat/L plot is produced because no flashing-location field exists in the database.",
            "The formal M2-H1R/HF solver is not modified by M2-D1.",
        ],
    }
    (root / "M2D1_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["overall_status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
