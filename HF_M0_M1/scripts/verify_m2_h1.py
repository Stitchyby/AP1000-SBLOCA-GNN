"""Verify M2-H1 output identities, calibration separation, and artifacts."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_PARK = {
    "PARK_RUN_009", "PARK_RUN_010", "PARK_RUN_019", "PARK_RUN_020", "PARK_RUN_021",
    "PARK_RUN_029", "PARK_RUN_030", "PARK_RUN_031", "PARK_RUN_032", "PARK_RUN_042",
    "PARK_RUN_043", "PARK_RUN_044", "PARK_RUN_053", "PARK_RUN_062", "PARK_RUN_063",
    "PARK_RUN_073", "PARK_RUN_080", "PARK_RUN_088", "PARK_RUN_089", "PARK_RUN_090",
    "PARK_RUN_091", "PARK_RUN_092", "PARK_RUN_102", "PARK_RUN_103", "PARK_RUN_116",
    "PARK_RUN_117", "PARK_RUN_126", "PARK_RUN_134", "PARK_RUN_135",
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> None:
    root = PROJECT_ROOT / "results/m2_h1"
    rows = read_csv(root / "M2H1_all_points.csv")
    park_cal = read_csv(root / "PARK_K_calibration.csv")
    stability = read_csv(root / "MARVIKEN_K_stability.csv")
    ok = [row for row in rows if row["M2H1_status"] == "OK"]
    not_applicable = [row for row in rows if row["M2H1_status"] == "NOT_APPLICABLE_THIS_STAGE"]
    checks: dict[str, object] = {}
    checks["row_count"] = len(rows) == 1058
    checks["status_counts"] = len(ok) == 670 and len(not_applicable) == 388
    checks["excluded_park_absent"] = not ({row["run_id"] for row in rows} & EXCLUDED_PARK)
    checks["park_cold_calibration_count"] = len(park_cal) == 19
    checks["park_negative_effective_k_count"] = sum(float(row["K_entry"]) < 0 for row in park_cal) == 3
    checks["all_ok_finite_and_physical"] = all(
        0 < float(row["Pc_M2H1_Pa"]) < float(row["P0_Pa"])
        and float(row["G_M2H1_kgm2s"]) > 0
        and float(row["Re_M2H1"]) > 0
        and float(row["f_D_M2H1"]) > 0
        for row in ok
    )
    checks["zeta_decomposition_identity"] = max(
        abs(float(row["zeta_H1"]) - float(row["K_entry"]) - float(row["f_D_M2H1"]) * float(row["L_over_D"]))
        for row in ok
    ) < 1e-10
    checks["reynolds_identity"] = max(
        abs(float(row["Re_M2H1"]) - float(row["G_M2H1_kgm2s"]) * float(row["D_m"]) / float(row["mu0_Pas"]))
        / float(row["Re_M2H1"])
        for row in ok
    ) < 1e-12
    sozzi = [row for row in ok if row["source"] == "SOZZI_SUTHERLAND"]
    checks["sozzi_fixed_external_parameters"] = len(sozzi) == 6 and all(
        abs(float(row["K_entry"]) - 0.4) < 1e-14
        and abs(float(row["epsilon_m"]) - 10.16e-6) < 1e-14
        and row["validation_class"] == "CLASS_B"
        for row in sozzi
    )
    marviken_cal = [row for row in ok if row["source"] == "MARVIKEN" and row["evaluation_role"] == "CALIBRATION"]
    marviken_pred = [row for row in ok if row["source"] == "MARVIKEN" and row["evaluation_role"] == "PREDICTION"]
    checks["marviken_holdout_separation"] = len(marviken_cal) == 12 and len(marviken_pred) == 546
    checks["marviken_top3_rows"] = len(stability) == 21
    park_rows = [row for row in ok if row["source"] == "PARK"]
    calibration_by_geometry: dict[str, list[dict[str, str]]] = {}
    for row in park_cal:
        calibration_by_geometry.setdefault(row["geometry_id"], []).append(row)
    checks["park_nearest_pressure_matching"] = all(
        abs(float(row["P0_Pa"]) - float(row["K_calibration_P0_Pa"]))
        == min(abs(float(row["P0_Pa"]) - float(cal["P0_cal_Pa"])) for cal in calibration_by_geometry[row["geometry_id"]])
        for row in park_rows
    )
    checks["park_prediction_only"] = len(park_rows) == 106 and all(
        row["evaluation_role"] == "PREDICTION" and row["K_method"] == "INDEPENDENT_COLD_WATER"
        for row in park_rows
    )
    required = [
        "M2H1_metrics_by_scope.csv", "M2H1_summary.md", "geometry_hydraulic_metadata.csv",
        "PARK_high_temperature_holdout.csv", "01_G_M2H1_vs_exp.png", "09_Delta_zeta_vs_xeq.png",
    ]
    checks["required_outputs_present"] = all((root / name).is_file() and (root / name).stat().st_size > 0 for name in required)
    boolean_checks = [value for value in checks.values() if isinstance(value, bool)]
    report = {
        "overall_status": "PASS" if all(boolean_checks) else "FAIL",
        "checks": checks,
        "notes": [
            "Park uses nearest-P0 independent low-temperature calibration within each geometry.",
            "Three Park effective K values are negative and intentionally retained with flags.",
            "Sozzi is a zero-current-data-calibration external prediction test.",
            "Marviken stable geometries use one highest-subcooling point; D300-L290 and D500-L166 use a 1 K high-subcooling-window median, and all twelve contributing rows are excluded from prediction metrics.",
        ],
    }
    (root / "M2H1_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["overall_status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
