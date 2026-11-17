"""Verify the Park total-cold-loss M2-H1R implementation and outputs."""

from __future__ import annotations

import argparse
import csv
import json
import math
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
    park_cal = read_csv(root / "PARK_total_loss_calibration.csv")
    park_summary = read_csv(root / "PARK_total_loss_by_geometry.csv")
    stability = read_csv(root / "MARVIKEN_K_stability.csv")
    ok = [row for row in rows if row["M2H1R_status"] == "OK"]
    not_applicable = [row for row in rows if row["M2H1R_status"] == "NOT_APPLICABLE_THIS_STAGE"]
    park_rows = [row for row in ok if row["source"] == "PARK"]
    decomposed = [row for row in ok if row["source"] != "PARK"]

    checks: dict[str, object] = {}
    checks["row_count"] = len(rows) == 1058
    checks["status_counts"] = len(ok) == 670 and len(not_applicable) == 388
    checks["excluded_park_absent"] = not ({row["run_id"] for row in rows} & EXCLUDED_PARK)
    checks["park_cold_calibration_count"] = len(park_cal) == 19
    checks["park_geometry_count"] = len(park_summary) == 4
    checks["park_constant_median_policy"] = (
        sum(row["model_kind"] == "CONSTANT_MEDIAN" for row in park_summary) == 4
        and sum(row["model_kind"] == "LINEAR_LOG10_RE" for row in park_summary) == 0
        and all(
            row["selection_rule"] == "CONSTANT_MEDIAN_ALL_PARK_GEOMETRIES_PROJECT_DECISION"
            and abs(float(row["model_intercept_a"]) - float(row["zeta_median"])) < 1e-14
            and float(row["model_slope_b_log10_Re"]) == 0.0
            for row in park_summary
        )
    )
    checks["park_not_decomposed"] = len(park_rows) == 106 and all(
        row["hydraulic_loss_basis"] == "PARK_COLD_WATER_TOTAL_LOSS_NOT_DECOMPOSED"
        and not row["epsilon_m"] and not row["K_fixed"] and not row["f_D_M2H1R"]
        and not row["zeta_entry_M2H1R"] and not row["zeta_friction_M2H1R"]
        for row in park_rows
    )
    checks["park_total_loss_identity"] = max(
        abs(
            float(row["zeta_H1R"])
            - float(row["zeta_model_a"])
            - float(row["zeta_model_b_log10_Re"]) * math.log10(float(row["Re_M2H1R"]))
        )
        for row in park_rows
    ) < 1e-10
    checks["park_constant_models_do_not_extrapolate"] = all(
        row["cold_Re_extrapolation"] == "FALSE" for row in park_rows
    )
    checks["decomposed_sources_identity"] = max(
        abs(float(row["zeta_H1R"]) - float(row["K_fixed"]) - float(row["f_D_M2H1R"]) * float(row["L_over_D"]))
        for row in decomposed
    ) < 1e-10
    checks["all_ok_finite_and_physical"] = all(
        0.0 < float(row["Pc_M2H1R_Pa"]) < float(row["P0_Pa"])
        and float(row["G_M2H1R_kgm2s"]) > 0.0
        and float(row["Re_M2H1R"]) > 0.0
        and float(row["zeta_H1R"]) > -0.99
        for row in ok
    )
    checks["reynolds_identity"] = max(
        abs(float(row["Re_M2H1R"]) - float(row["G_M2H1R_kgm2s"]) * float(row["D_m"]) / float(row["mu0_Pas"]))
        / float(row["Re_M2H1R"])
        for row in ok
    ) < 1e-12

    sozzi = [row for row in ok if row["source"] == "SOZZI_SUTHERLAND"]
    checks["sozzi_unchanged"] = len(sozzi) == 6 and all(
        abs(float(row["K_fixed"]) - 0.4) < 1e-14
        and abs(float(row["epsilon_m"]) - 10.16e-6) < 1e-14
        for row in sozzi
    )
    marviken_cal = [row for row in ok if row["source"] == "MARVIKEN" and row["evaluation_role"] == "CALIBRATION"]
    marviken_pred = [row for row in ok if row["source"] == "MARVIKEN" and row["evaluation_role"] == "PREDICTION"]
    checks["marviken_holdout_separation"] = len(marviken_cal) == 12 and len(marviken_pred) == 546
    checks["marviken_top3_rows"] = len(stability) == 21
    unstable = [row for row in stability if row["stability_flag"] == "K_PROXY_UNSTABLE"]
    stable = [row for row in stability if row["stability_flag"] == "K_PROXY_STABLE_TOP3"]
    checks["marviken_unstable_uses_one_kelvin_window_median"] = (
        {row["geometry_id"] for row in unstable} == {"MARVIKEN_D300_L290", "MARVIKEN_D500_L166"}
        and all(row["K_selection_rule"] == "ONE_KELVIN_BELOW_MAX_SUBCOOLING_WINDOW_MEDIAN_IF_TOP3_UNSTABLE" for row in unstable)
        and {row["geometry_id"]: int(row["K_selection_count"]) for row in unstable}
        == {"MARVIKEN_D300_L290": 5, "MARVIKEN_D500_L166": 2}
        and all(abs(float(row["K_selected"]) - 0.05090066976116985) < 1e-14 for row in unstable if row["geometry_id"] == "MARVIKEN_D300_L290")
        and all(abs(float(row["K_selected"]) - 0.0682583809798672) < 1e-14 for row in unstable if row["geometry_id"] == "MARVIKEN_D500_L166")
    )
    checks["marviken_stable_keeps_single_highest_subcooling"] = (
        len({row["geometry_id"] for row in stable}) == 5
        and all(row["K_selection_rule"] == "HIGHEST_SUBCOOLING_SINGLE_IF_PROXY_STABLE" for row in stable)
        and all(abs(float(row["K_selected"]) - float(row["K_primary"])) < 1e-14 for row in stable)
    )
    required = [
        "PARK_total_loss_calibration.csv", "PARK_total_loss_by_geometry.csv",
        "M2H1R_all_points.csv", "M2H1R_metrics.csv", "M2H1R_Park_total_loss_summary.md",
        "01_G_M2H1R_vs_exp.png", "03_M2H1R_error_vs_subcooling.png",
        "06_hydraulic_loss_by_geometry.png", "09_Delta_zeta_vs_xeq.png",
    ]
    checks["required_outputs_present"] = all((root / name).is_file() and (root / name).stat().st_size > 0 for name in required)
    boolean_checks = [value for value in checks.values() if isinstance(value, bool)]
    report = {
        "overall_status": "PASS" if all(boolean_checks) else "FAIL",
        "checks": checks,
        "counts": {
            "park_prediction_rows": len(park_rows),
            "park_extrapolated_rows": sum(row["cold_Re_extrapolation"] == "TRUE" for row in park_rows),
            "park_constant_geometries": sum(row["model_kind"] == "CONSTANT_MEDIAN" for row in park_summary),
            "park_log_re_geometries": sum(row["model_kind"] == "LINEAR_LOG10_RE" for row in park_summary),
        },
        "notes": [
            "Park uses measured cold-water total loss without a roughness, K, or f_D decomposition.",
            "Every Park geometry uses the median of its valid cold-water total losses; CV is diagnostic only.",
            "D7.1-L100 uses zeta=0.17258029051016632; the former three-point log-Re extrapolation is retired.",
            "Marviken stable geometries retain one highest-subcooling proxy K; D300-L290 and D500-L166 use the median of states within 1 K below their maximum subcooling.",
        ],
    }
    (root / "M2H1R_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["overall_status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
