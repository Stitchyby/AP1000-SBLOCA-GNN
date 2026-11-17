"""Run M2-H1R with Park total cold-water loss and unchanged other sources."""

from __future__ import annotations

import argparse
from dataclasses import asdict
from pathlib import Path

try:
    from ._common import PROJECT_ROOT, number, read_csv, truthy, write_csv
except ImportError:
    from HF_M0_M1.scripts._common import PROJECT_ROOT, number, read_csv, truthy, write_csv

from HF_M0_M1.m2_h1.geometry_metadata import marviken_metadata, sozzi_nozzle3_metadata
from HF_M0_M1.m2_h1.solver_hf_m2h1 import HF1971M2H1Solver
from HF_M0_M1.m2_h1.solver_hf_total_loss import HF1971TotalLossSolver
from HF_M0_M1.m2_h1.total_cold_loss import (
    calibrate_cold_water_total_loss,
    model_from_summary,
    summarize_park_total_loss,
)
from HF_M0_M1.scripts.run_m2_h1 import (
    PARK_BACKPRESSURE_PA,
    PARK_COLD_RUNS,
    PARK_PRIMARY_COLD_RUNS,
    _calibrate_marviken,
    _input_kwargs,
    _park_geometry,
)


M2H1R_FIELDS = [
    "Pb_M2H1R_Pa", "Pb_basis_M2H1R",
    "hydraulic_loss_basis", "hydraulic_model_kind", "hydraulic_selection_rule",
    "zeta_cold_median", "zeta_model_a", "zeta_model_b_log10_Re",
    "zeta_cold_CV", "zeta_CV_threshold", "cold_Re_min", "cold_Re_max",
    "cold_Re_extrapolation", "hydraulic_calibration_run_ids",
    "epsilon_m", "epsilon_over_D", "epsilon_method",
    "K_fixed", "K_method", "K_calibration_run_id", "K_calibration_P0_Pa",
    "K_selection_method", "K_geometry_flag", "K_count",
    "mu0_Pas", "Re_M2H1R", "f_D_M2H1R",
    "zeta_entry_M2H1R", "zeta_friction_M2H1R", "zeta_H1R",
    "Pc_M2H1R_Pa", "G_M2H1R_kgm2s", "xeq_M2H1R", "N_M2H1R", "eta_M2H1R",
    "residual_M2H1R", "root_count_M2H1R", "iterations_M2H1R",
    "G_error_M2H1R_pct", "Pc_error_M2H1R_pct", "Delta_zeta_M1_minus_H1R",
    "validation_class", "evaluation_role", "M2H1R_status", "M2H1R_warning",
]


def _build_park_total_calibrations(path: Path) -> list[dict[str, object]]:
    output: list[dict[str, object]] = []
    for row in read_csv(path):
        run = int(float(row["run_no"]))
        if run not in PARK_COLD_RUNS:
            continue
        calibration = calibrate_cold_water_total_loss(
            P0=float(row["P0_Pa"]),
            Pb=PARK_BACKPRESSURE_PA,
            T=float(row["T0_K"]),
            G=float(row["G_exp_kg_m2_s"]),
            D=float(row["D_m"]),
        )
        output.append(
            {
                "source": "PARK",
                "geometry_id": _park_geometry(row),
                "run_id": f"PARK_RUN_{run:03d}",
                "calibration_role": "PRIMARY" if run in PARK_PRIMARY_COLD_RUNS else "REPEAT_DIAGNOSTIC",
                "P0_cal_Pa": float(row["P0_Pa"]),
                "Pb_cal_Pa": PARK_BACKPRESSURE_PA,
                "Pb_basis": "STANDARD_ATMOSPHERE_PARK_MODEL_ASSUMPTION",
                "T_cal_K": float(row["T0_K"]),
                "G_cal_kgm2s": float(row["G_exp_kg_m2_s"]),
                "D_m": float(row["D_m"]),
                "L_m": float(row["L_m"]),
                "rho_cal_kgm3": calibration.rho_kgm3,
                "mu_cal_Pas": calibration.mu_Pas,
                "Re_cal": calibration.Re,
                "zeta_total_cal": calibration.zeta_total,
                "loss_definition": "2*rho*(P0-Pb)/G^2-1",
                "loss_basis": "TOTAL_COLD_WATER_LOSS_NOT_DECOMPOSED",
            }
        )
    if len(output) != 19:
        raise ValueError(f"expected 19 Park cold-water rows, found {len(output)}")
    return sorted(output, key=lambda row: (str(row["geometry_id"]), float(row["P0_cal_Pa"]), str(row["run_id"])))


def _field_union(rows: list[dict[str, object]]) -> list[str]:
    return list(dict.fromkeys(key for row in rows for key in row))


def main() -> None:
    default_park = PROJECT_ROOT.parents[1] / "TRANSFORM/AP1000_test/HF_validation/Park_nozzle_validation/results/park_nozzle_predictions.csv"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "results/M0_M1_all_points.csv")
    parser.add_argument("--park-source", type=Path, default=default_park)
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "results/m2_h1r")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    rows = read_csv(args.input)
    park_calibrations = _build_park_total_calibrations(args.park_source)
    park_summary_rows = summarize_park_total_loss(park_calibrations)
    park_summaries = {str(row["geometry_id"]): row for row in park_summary_rows}
    park_models = {geometry: model_from_summary(row) for geometry, row in park_summaries.items()}
    solver = HF1971M2H1Solver()
    park_solver = HF1971TotalLossSolver()
    marviken, stability = _calibrate_marviken(rows, solver)
    marviken_calibration_ids = {
        run_id for item in marviken.values() for run_id in item["run_ids"]
    }

    output: list[dict[str, object]] = []
    metadata_rows: list[dict[str, object]] = []
    metadata_keys: set[tuple[str, str]] = set()
    for source_row in rows:
        row: dict[str, object] = dict(source_row)
        for field in M2H1R_FIELDS:
            row[field] = ""
        if not truthy(source_row.get("m1_applicable")):
            row["M2H1R_status"] = "NOT_APPLICABLE_THIS_STAGE"
            row["M2H1R_warning"] = "M2-H1R is restricted to the HF liquid branch"
            output.append(row)
            continue

        source = source_row["source"]
        geometry_id = source_row["geometry_id"]
        D = float(source_row["D_m"])
        L = float(source_row["L_m"])
        P0 = float(source_row["P0_Pa"])
        park_model = None
        metadata = None
        if source == "PARK":
            summary = park_summaries.get(geometry_id)
            park_model = park_models.get(geometry_id)
            if summary is None or park_model is None:
                row["M2H1R_status"] = "NO_PARK_TOTAL_LOSS_MODEL"
                output.append(row)
                continue
            Pb_used: float | str = PARK_BACKPRESSURE_PA
            Pb_basis = "STANDARD_ATMOSPHERE_PARK_MODEL_ASSUMPTION"
            role = "PREDICTION"
            row.update(
                {
                    "hydraulic_loss_basis": "PARK_COLD_WATER_TOTAL_LOSS_NOT_DECOMPOSED",
                    "hydraulic_model_kind": summary["model_kind"],
                    "hydraulic_selection_rule": summary["selection_rule"],
                    "zeta_cold_median": summary["zeta_median"],
                    "zeta_model_a": summary["model_intercept_a"],
                    "zeta_model_b_log10_Re": summary["model_slope_b_log10_Re"],
                    "zeta_cold_CV": summary["zeta_CV_population"],
                    "zeta_CV_threshold": summary["CV_threshold"],
                    "cold_Re_min": summary["cold_Re_min"],
                    "cold_Re_max": summary["cold_Re_max"],
                    "hydraulic_calibration_run_ids": summary["calibration_run_ids"],
                    "validation_class": "INDEPENDENT_COLD_WATER_TOTAL_LOSS",
                    "evaluation_role": role,
                }
            )
            meta_key = (geometry_id, str(summary["model_kind"]))
            if meta_key not in metadata_keys:
                metadata_rows.append(dict(summary))
                metadata_keys.add(meta_key)
        elif source == "SOZZI_SUTHERLAND" and geometry_id == "SOZZI_NOZZLE3_D12.7_L512.7":
            metadata = sozzi_nozzle3_metadata(D, L)
            Pb_used = number(source_row, "Pb_Pa") or PARK_BACKPRESSURE_PA
            Pb_basis = "STANDARD_ATMOSPHERE_SOZZI_LITERATURE_SUPPORTED"
            role = "PREDICTION"
        elif source == "MARVIKEN" and geometry_id in marviken:
            item = marviken[geometry_id]
            metadata = marviken_metadata(
                geometry_id=geometry_id,
                D=D,
                L=L,
                K=float(item["K"]),
                run_id=str(item["run_id"]),
                quality=str(item["quality"]),
                K_method=str(item["method"]),
                K_source=str(item["source"]),
                K_selection_method=str(item["selection_rule"]),
            )
            Pb_used = number(source_row, "Pb_Pa") or PARK_BACKPRESSURE_PA
            Pb_basis = "STANDARD_ATMOSPHERE_MARVIKEN_UNIFICATION_ASSUMPTION"
            role = "CALIBRATION" if source_row["run_id"] in marviken_calibration_ids else "PREDICTION"
        else:
            row["M2H1R_status"] = "NO_HYDRAULIC_METADATA"
            output.append(row)
            continue

        if metadata is not None:
            meta_dict = asdict(metadata)
            meta_key = (metadata.geometry_id, f"{metadata.K_entry:.16g}")
            if meta_key not in metadata_keys:
                metadata_rows.append(meta_dict)
                metadata_keys.add(meta_key)
            row.update(
                {
                    "hydraulic_loss_basis": "K_PLUS_TRIAL_DARCY_FRICTION",
                    "hydraulic_model_kind": "K_PLUS_FD_L_OVER_D",
                    "epsilon_m": metadata.epsilon_m,
                    "epsilon_over_D": metadata.epsilon_m / D,
                    "epsilon_method": metadata.epsilon_method,
                    "K_fixed": metadata.K_entry,
                    "K_method": metadata.K_method,
                    "K_calibration_run_id": metadata.K_calibration_run_id,
                    "K_calibration_P0_Pa": "",
                    "K_selection_method": metadata.K_selection_method,
                    "validation_class": metadata.validation_class,
                    "evaluation_role": role,
                }
            )
        row["Pb_M2H1R_Pa"] = Pb_used
        row["Pb_basis_M2H1R"] = Pb_basis

        try:
            if park_model is not None:
                result = park_solver.solve(
                    P0,
                    D=D,
                    model=park_model,
                    eta_hint=number(source_row, "eta_M0"),
                    **_input_kwargs(source_row),
                )
                f_d = zeta_entry = zeta_friction = ""
                extrapolation = park_model.is_extrapolation(result.Re)
            else:
                assert metadata is not None
                result = solver.solve(
                    P0,
                    D=D,
                    L=L,
                    epsilon=metadata.epsilon_m,
                    K_entry=metadata.K_entry,
                    eta_hint=number(source_row, "eta_M0"),
                    **_input_kwargs(source_row),
                )
                f_d = result.f_D
                zeta_entry = result.zeta_entry
                zeta_friction = result.zeta_friction
                extrapolation = False
            experimental = number(source_row, "G_exp_kgm2s")
            pc_exp = number(source_row, "Pc_exp_Pa")
            fitted_zeta = number(source_row, "fitted_zeta_h")
            warnings = list(result.warnings)
            if isinstance(Pb_used, float) and result.Pt <= Pb_used:
                warnings.append("CRITICAL_ROOT_BELOW_BACKPRESSURE")
            row.update(
                {
                    "cold_Re_extrapolation": "TRUE" if extrapolation else ("FALSE" if park_model is not None else ""),
                    "mu0_Pas": result.mu0_Pas,
                    "Re_M2H1R": result.Re,
                    "f_D_M2H1R": f_d,
                    "zeta_entry_M2H1R": zeta_entry,
                    "zeta_friction_M2H1R": zeta_friction,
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
                    "M2H1R_warning": "; ".join(dict.fromkeys(warnings)),
                }
            )
        except Exception as exc:
            row["M2H1R_status"] = "FAILED"
            row["M2H1R_warning"] = f"{type(exc).__name__}: {exc}"
        output.append(row)

    fields = list(dict.fromkeys(list(rows[0].keys()) + M2H1R_FIELDS))
    write_csv(args.output_dir / "M2H1R_all_points.csv", fields, output)
    write_csv(args.output_dir / "PARK_total_loss_calibration.csv", list(park_calibrations[0].keys()), park_calibrations)
    write_csv(args.output_dir / "PARK_total_loss_by_geometry.csv", list(park_summary_rows[0].keys()), park_summary_rows)
    write_csv(args.output_dir / "PARK_high_temperature_holdout.csv", fields, [row for row in output if row["source"] == "PARK"])
    write_csv(args.output_dir / "geometry_hydraulic_metadata.csv", _field_union(metadata_rows), metadata_rows)
    write_csv(args.output_dir / "MARVIKEN_K_stability.csv", list(stability[0].keys()), stability)
    status_counts: dict[str, int] = {}
    for row in output:
        status = str(row["M2H1R_status"])
        status_counts[status] = status_counts.get(status, 0) + 1
    print(
        {
            "rows": len(output),
            "status_counts": status_counts,
            "park_calibrations": len(park_calibrations),
            "park_total_loss_geometries": len(park_summary_rows),
            "park_constant_geometries": sum(row["model_kind"] == "CONSTANT_MEDIAN" for row in park_summary_rows),
            "park_log_re_geometries": sum(row["model_kind"] == "LINEAR_LOG10_RE" for row in park_summary_rows),
        }
    )


if __name__ == "__main__":
    main()
