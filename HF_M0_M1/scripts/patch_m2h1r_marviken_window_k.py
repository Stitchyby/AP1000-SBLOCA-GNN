"""Apply the final Marviken unstable-K rule without rerunning unrelated predictions."""

from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path

from HF_M0_M1.m2_h1.geometry_metadata import marviken_metadata
from HF_M0_M1.m2_h1.solver_hf_m2h1 import HF1971M2H1Solver
from HF_M0_M1.scripts._common import PROJECT_ROOT, number, read_csv, write_csv
from HF_M0_M1.scripts.run_m2_h1 import _calibrate_marviken, _input_kwargs


ROOT = PROJECT_ROOT / "results" / "m2_h1r"
POINTS = ROOT / "M2H1R_all_points.csv"
METADATA = ROOT / "geometry_hydraulic_metadata.csv"
STABILITY = ROOT / "MARVIKEN_K_stability.csv"
VALIDATION = ROOT / "MARVIKEN_window_K_patch_validation.json"
TARGETS = {"MARVIKEN_D300_L290", "MARVIKEN_D500_L166"}
NUMERIC_TARGET = "MARVIKEN_D500_L166"
EXPECTED_K = {
    "MARVIKEN_D300_L290": 0.05090066976116985,
    "MARVIKEN_D500_L166": 0.0682583809798672,
}
NUMERIC_FIELDS = (
    "mu0_Pas", "Re_M2H1R", "f_D_M2H1R", "zeta_entry_M2H1R",
    "zeta_friction_M2H1R", "zeta_H1R", "Pc_M2H1R_Pa",
    "G_M2H1R_kgm2s", "xeq_M2H1R", "N_M2H1R", "eta_M2H1R",
    "residual_M2H1R", "root_count_M2H1R", "iterations_M2H1R",
    "G_error_M2H1R_pct", "Pc_error_M2H1R_pct", "Delta_zeta_M1_minus_H1R",
)


def field_union(rows: list[dict[str, object]]) -> list[str]:
    return list(dict.fromkeys(key for row in rows for key in row))


def main() -> None:
    rows = read_csv(POINTS)
    source_rows = read_csv(PROJECT_ROOT / "results" / "M0_M1_all_points.csv")
    source_by_run = {row["run_id"]: row for row in source_rows}
    solver = HF1971M2H1Solver()
    marviken, stability = _calibrate_marviken(source_rows, solver)
    calibration_ids = {run_id for item in marviken.values() for run_id in item["run_ids"]}

    for geometry, expected in EXPECTED_K.items():
        if abs(float(marviken[geometry]["K"]) - expected) > 1e-14:
            raise RuntimeError(f"{geometry}: unexpected selected K {marviken[geometry]['K']}")
    if len(calibration_ids) != 12:
        raise RuntimeError(f"Expected 12 Marviken calibration IDs, found {len(calibration_ids)}")

    untouched_before = {
        row["run_id"]: tuple(row.get(field, "") for field in NUMERIC_FIELDS)
        for row in rows if row["geometry_id"] != NUMERIC_TARGET
    }
    roles_before = {row["run_id"]: row.get("evaluation_role", "") for row in rows}
    recomputed = 0
    for row in rows:
        if (
            row["source"] != "MARVIKEN"
            or row["geometry_id"] not in TARGETS
            or row["M2H1R_status"] != "OK"
        ):
            continue
        source = source_by_run[row["run_id"]]
        item = marviken[row["geometry_id"]]
        K = float(item["K"])
        row.update(
            {
                "K_fixed": K,
                "K_method": item["method"],
                "K_calibration_run_id": item["run_id"],
                "K_selection_method": item["selection_rule"],
                "K_geometry_flag": item["quality"],
                "K_count": len(item["run_ids"]),
                "evaluation_role": "CALIBRATION" if row["run_id"] in calibration_ids else "PREDICTION",
            }
        )
        if row["geometry_id"] != NUMERIC_TARGET:
            continue
        result = solver.solve(
            float(source["P0_Pa"]),
            D=float(source["D_m"]),
            L=float(source["L_m"]),
            epsilon=25e-6,
            K_entry=K,
            eta_hint=number(source, "eta_M0"),
            **_input_kwargs(source),
        )
        experimental = number(source, "G_exp_kgm2s")
        pc_exp = number(source, "Pc_exp_Pa")
        fitted_zeta = number(source, "fitted_zeta_h")
        row.update(
            {
                "mu0_Pas": result.mu0_Pas,
                "Re_M2H1R": result.Re,
                "f_D_M2H1R": result.f_D,
                "zeta_entry_M2H1R": result.zeta_entry,
                "zeta_friction_M2H1R": result.zeta_friction,
                "zeta_H1R": result.zeta_H1,
                "Pc_M2H1R_Pa": result.Pt,
                "G_M2H1R_kgm2s": result.Gc,
                "xeq_M2H1R": result.x_eq_t,
                "N_M2H1R": result.N,
                "eta_M2H1R": result.eta_c,
                "residual_M2H1R": result.residual,
                "root_count_M2H1R": result.root_count,
                "iterations_M2H1R": result.iterations,
                "G_error_M2H1R_pct": "" if not experimental else 100.0 * (result.Gc - experimental) / experimental,
                "Pc_error_M2H1R_pct": "" if not pc_exp else 100.0 * (result.Pt - pc_exp) / pc_exp,
                "Delta_zeta_M1_minus_H1R": "" if fitted_zeta is None else fitted_zeta - result.zeta_H1,
                "M2H1R_status": "OK",
                "M2H1R_warning": "; ".join(result.warnings),
            }
        )
        recomputed += 1

    untouched_after = {
        row["run_id"]: tuple(row.get(field, "") for field in NUMERIC_FIELDS)
        for row in rows if row["geometry_id"] != NUMERIC_TARGET
    }
    role_changes = sum(roles_before[row["run_id"]] != row.get("evaluation_role", "") for row in rows)
    if untouched_before != untouched_after:
        raise RuntimeError("A non-D500-L166 numerical prediction changed")
    if recomputed != 27:
        raise RuntimeError(f"Expected 27 recomputed D500-L166 rows, found {recomputed}")

    write_csv(POINTS, list(rows[0]), rows)
    write_csv(STABILITY, list(stability[0]), stability)

    metadata_rows: list[dict[str, object]] = [dict(row) for row in read_csv(METADATA)]
    metadata_rows = [row for row in metadata_rows if row.get("geometry_id") not in TARGETS]
    for geometry in sorted(TARGETS):
        item = marviken[geometry]
        source = next(row for row in source_rows if row["geometry_id"] == geometry)
        metadata_rows.append(
            asdict(
                marviken_metadata(
                    geometry_id=geometry,
                    D=float(source["D_m"]),
                    L=float(source["L_m"]),
                    K=float(item["K"]),
                    run_id=str(item["run_id"]),
                    quality=str(item["quality"]),
                    K_method=str(item["method"]),
                    K_source=str(item["source"]),
                    K_selection_method=str(item["selection_rule"]),
                )
            )
        )
    write_csv(METADATA, field_union(metadata_rows), metadata_rows)

    report = {
        "rule": "ONE_KELVIN_BELOW_MAX_SUBCOOLING_WINDOW_MEDIAN_IF_TOP3_UNSTABLE",
        "selected_K": EXPECTED_K,
        "selection_counts": {geometry: len(marviken[geometry]["run_ids"]) for geometry in TARGETS},
        "marviken_calibration_rows": len(calibration_ids),
        "marviken_prediction_rows": 558 - len(calibration_ids),
        "numerically_recomputed_geometry": NUMERIC_TARGET,
        "numerically_recomputed_rows": recomputed,
        "evaluation_role_changes_from_input_table": role_changes,
        "non_D500_L166_numerical_values_unchanged": untouched_before == untouched_after,
    }
    VALIDATION.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
