"""Verify fixed-K M2-H1R identities, data separation, and deliverables."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from HF_M0_M1.scripts._common import PROJECT_ROOT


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT / "results/m2_h1r")
    args = parser.parse_args()
    root = args.root
    rows = read_csv(root / "M2H1R_all_points.csv")
    park_cal = read_csv(root / "PARK_K_calibration.csv")
    park_fixed = read_csv(root / "PARK_fixed_K_by_geometry.csv")
    stability = read_csv(root / "MARVIKEN_K_stability.csv")
    ok = [row for row in rows if row["M2H1R_status"] == "OK"]
    not_applicable = [row for row in rows if row["M2H1R_status"] == "NOT_APPLICABLE_THIS_STAGE"]
    checks: dict[str, object] = {}
    checks["row_count"] = len(rows) == 1058
    checks["status_counts"] = len(ok) == 670 and len(not_applicable) == 388
    checks["excluded_park_absent"] = not ({row["run_id"] for row in rows} & EXCLUDED_PARK)
    checks["park_cold_calibration_count"] = len(park_cal) == 19
    checks["park_fixed_geometry_count"] = len(park_fixed) == 4
    checks["park_fixed_input_count"] = sum(int(row["K_count"]) for row in park_fixed) == 19
    checks["park_negative_point_count"] = sum(float(row["K_entry"]) < 0.0 for row in park_cal) == 3
    checks["park_negative_geometry_count"] = sum(float(row["K_geom"]) < 0.0 for row in park_fixed) == 1
    checks["park_negative_geometry_flagged"] = all(
        (float(row["K_geom"]) >= 0.0) or row["K_geometry_flag"] == "K_GEOMETRY_UNPHYSICAL"
        for row in park_fixed
    )
    checks["all_ok_finite_and_physical"] = all(
        0.0 < float(row["Pc_M2H1R_Pa"]) < float(row["P0_Pa"])
        and float(row["G_M2H1R_kgm2s"]) > 0.0
        and float(row["Re_M2H1R"]) > 0.0
        and float(row["f_D_M2H1R"]) > 0.0
        for row in ok
    )
    checks["zeta_decomposition_identity"] = max(
        abs(float(row["zeta_H1R"]) - float(row["K_fixed"]) - float(row["f_D_M2H1R"]) * float(row["L_over_D"]))
        for row in ok
    ) < 1e-10
    checks["reynolds_identity"] = max(
        abs(float(row["Re_M2H1R"]) - float(row["G_M2H1R_kgm2s"]) * float(row["D_m"]) / float(row["mu0_Pas"]))
        / float(row["Re_M2H1R"])
        for row in ok
    ) < 1e-12

    fixed_by_geometry = {row["geometry_id"]: float(row["K_geom"]) for row in park_fixed}
    park_rows = [row for row in ok if row["source"] == "PARK"]
    checks["park_one_fixed_k_per_geometry"] = all(
        len({float(row["K_fixed"]) for row in park_rows if row["geometry_id"] == geometry_id}) == 1
        and all(abs(float(row["K_fixed"]) - fixed_k) < 1e-14 for row in park_rows if row["geometry_id"] == geometry_id)
        for geometry_id, fixed_k in fixed_by_geometry.items()
    )
    checks["park_no_pressure_matching"] = all(
        row["K_selection_method"] == "FIXED_GEOMETRY_MEDIAN_ALL_VALID_COLD_WATER"
        and not row["K_calibration_P0_Pa"]
        for row in park_rows
    )
    checks["park_prediction_only"] = len(park_rows) == 106 and all(row["evaluation_role"] == "PREDICTION" for row in park_rows)

    sozzi = [row for row in ok if row["source"] == "SOZZI_SUTHERLAND"]
    checks["sozzi_unchanged"] = len(sozzi) == 6 and all(
        abs(float(row["K_fixed"]) - 0.4) < 1e-14
        and abs(float(row["epsilon_m"]) - 10.16e-6) < 1e-14
        for row in sozzi
    )
    marviken_cal = [row for row in ok if row["source"] == "MARVIKEN" and row["evaluation_role"] == "CALIBRATION"]
    marviken_pred = [row for row in ok if row["source"] == "MARVIKEN" and row["evaluation_role"] == "PREDICTION"]
    checks["marviken_unchanged_holdout"] = len(marviken_cal) == 7 and len(marviken_pred) == 551
    checks["marviken_top3_rows"] = len(stability) == 21
    required = [
        "PARK_fixed_K_by_geometry.csv", "M2H1R_all_points.csv", "M2H1R_metrics.csv",
        "01_G_M2H1R_vs_exp.png", "03_M2H1R_error_vs_subcooling.png", "09_Delta_zeta_vs_xeq.png",
    ]
    checks["required_outputs_present"] = all((root / name).is_file() and (root / name).stat().st_size > 0 for name in required)
    boolean_checks = [value for value in checks.values() if isinstance(value, bool)]
    report = {
        "overall_status": "PASS" if all(boolean_checks) else "FAIL",
        "checks": checks,
        "notes": [
            "Park uses one untrimmed median K per geometry from all 19 valid cold-water points.",
            "Negative K values are retained; one geometry median is negative and flagged K_GEOMETRY_UNPHYSICAL.",
            "Sozzi and Marviken hydraulic-input rules are unchanged from M2-H1.",
            "M2-H1R does not select Park K by hot-point inlet pressure.",
        ],
    }
    (root / "M2H1R_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["overall_status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
