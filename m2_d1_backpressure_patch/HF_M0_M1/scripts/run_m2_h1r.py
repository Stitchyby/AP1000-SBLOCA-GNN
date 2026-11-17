"""Run M2-H1R with one fixed geometry-level K and trial-wise Darcy friction."""

from __future__ import annotations

import argparse
from dataclasses import asdict, replace
from pathlib import Path
import sys

try:
    from ._common import PROJECT_ROOT, number, read_csv, truthy, write_csv
except ImportError:
    from HF_M0_M1.scripts._common import PROJECT_ROOT, number, read_csv, truthy, write_csv

from HF_M0_M1.m2_h1.geometry_metadata import (
    marviken_metadata,
    park_metadata,
    sozzi_nozzle3_metadata,
)
from HF_M0_M1.m2_h1.solver_hf_m2h1 import HF1971M2H1Solver
from HF_M0_M1.scripts.run_m2_h1 import (
    PARK_BACKPRESSURE_PA,
    _build_park_calibrations,
    _calibrate_marviken,
    _input_kwargs,
)

try:
    from HF_M0_M1.m2_h1.fixed_k import summarize_park_fixed_k
except ImportError:  # Allows validation before the staged module is installed.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "m2_h1"))
    from fixed_k import summarize_park_fixed_k


M2H1R_FIELDS = [
    "Pb_M2H1R_Pa", "Pb_basis_M2H1R", "epsilon_m", "epsilon_over_D", "epsilon_method",
    "K_fixed", "K_method", "K_calibration_run_id", "K_calibration_P0_Pa",
    "K_selection_method", "K_geometry_flag", "K_count",
    "mu0_Pas", "Re_M2H1R", "f_D_M2H1R",
    "zeta_entry_M2H1R", "zeta_friction_M2H1R", "zeta_H1R",
    "Pc_M2H1R_Pa", "G_M2H1R_kgm2s", "xeq_M2H1R", "N_M2H1R", "eta_M2H1R",
    "residual_M2H1R", "root_count_M2H1R", "iterations_M2H1R",
    "G_error_M2H1R_pct", "Pc_error_M2H1R_pct", "Delta_zeta_M1_minus_H1R",
    "validation_class", "evaluation_role", "M2H1R_status", "M2H1R_warning",
]


def _fixed_park_metadata(source_row: dict[str, str], summary: dict[str, object]):
    metadata = park_metadata(
        geometry_id=source_row["geometry_id"],
        D=float(source_row["D_m"]),
        L=float(source_row["L_m"]),
        K=float(summary["K_geom"]),
        run_id="GEOMETRY_MEDIAN_ALL_COLD_POINTS",
    )
    quality = str(summary["K_geometry_flag"] or "INDEPENDENT_COLD_WATER_GEOMETRY_MEDIAN")
    return replace(
        metadata,
        K_method="INDEPENDENT_COLD_WATER_GEOMETRY_MEDIAN",
        K_source="Median of all valid Park cold-water K_i in the same geometry; atmospheric discharge assumed",
        surface_condition_note="epsilon unknown; one fixed median cold-water K is used for every hot point in the geometry",
        calibration_quality=quality,
        K_selection_method="FIXED_GEOMETRY_MEDIAN_ALL_VALID_COLD_WATER",
    )


def main() -> None:
    default_park = PROJECT_ROOT.parents[1] / "TRANSFORM/AP1000_test/HF_validation/Park_nozzle_validation/results/park_nozzle_predictions.csv"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "results/M0_M1_all_points.csv")
    parser.add_argument("--park-source", type=Path, default=default_park)
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "results/m2_h1r")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    rows = read_csv(args.input)
    park_calibrations = _build_park_calibrations(args.park_source)
    park_fixed_rows = summarize_park_fixed_k(park_calibrations)
    park_fixed = {str(row["geometry_id"]): row for row in park_fixed_rows}
    solver = HF1971M2H1Solver()
    marviken, stability = _calibrate_marviken(rows, solver)
    marviken_calibration_ids = {item["run_id"] for item in marviken.values()}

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
        K_geometry_flag = ""
        K_count: int | str = ""
        if source == "PARK":
            summary = park_fixed.get(geometry_id)
            if summary is None:
                row["M2H1R_status"] = "NO_FIXED_GEOMETRY_K"
                output.append(row)
                continue
            metadata = _fixed_park_metadata(source_row, summary)
            K_geometry_flag = str(summary["K_geometry_flag"])
            K_count = int(summary["K_count"])
            Pb_used: float | str = PARK_BACKPRESSURE_PA
            Pb_basis = "STANDARD_ATMOSPHERE_PARK_MODEL_ASSUMPTION"
            role = "PREDICTION"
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
            )
            Pb_used = number(source_row, "Pb_Pa") or PARK_BACKPRESSURE_PA
            Pb_basis = "STANDARD_ATMOSPHERE_MARVIKEN_UNIFICATION_ASSUMPTION"
            role = "CALIBRATION" if source_row["run_id"] in marviken_calibration_ids else "PREDICTION"
        else:
            row["M2H1R_status"] = "NO_HYDRAULIC_METADATA"
            output.append(row)
            continue

        meta_dict = asdict(metadata)
        meta_key = (metadata.geometry_id, f"{metadata.K_entry:.16g}")
        if meta_key not in metadata_keys:
            metadata_rows.append(meta_dict)
            metadata_keys.add(meta_key)
        row.update(
            {
                "Pb_M2H1R_Pa": Pb_used,
                "Pb_basis_M2H1R": Pb_basis,
                "epsilon_m": metadata.epsilon_m,
                "epsilon_over_D": metadata.epsilon_m / D,
                "epsilon_method": metadata.epsilon_method,
                "K_fixed": metadata.K_entry,
                "K_method": metadata.K_method,
                "K_calibration_run_id": metadata.K_calibration_run_id,
                "K_calibration_P0_Pa": "",
                "K_selection_method": metadata.K_selection_method,
                "K_geometry_flag": K_geometry_flag,
                "K_count": K_count,
                "validation_class": metadata.validation_class,
                "evaluation_role": role,
            }
        )
        try:
            result = solver.solve(
                P0,
                D=D,
                L=L,
                epsilon=metadata.epsilon_m,
                K_entry=metadata.K_entry,
                eta_hint=number(source_row, "eta_M0"),
                **_input_kwargs(source_row),
            )
            experimental = number(source_row, "G_exp_kgm2s")
            pc_exp = number(source_row, "Pc_exp_Pa")
            fitted_zeta = number(source_row, "fitted_zeta_h")
            warnings = list(result.warnings)
            if K_geometry_flag:
                warnings.append(K_geometry_flag)
            if isinstance(Pb_used, float) and result.Pt <= Pb_used:
                warnings.append("CRITICAL_ROOT_BELOW_BACKPRESSURE")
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
                    "M2H1R_warning": "; ".join(warnings),
                }
            )
        except Exception as exc:
            row["M2H1R_status"] = "FAILED"
            row["M2H1R_warning"] = f"{type(exc).__name__}: {exc}"
        output.append(row)

    fields = list(dict.fromkeys(list(rows[0].keys()) + M2H1R_FIELDS))
    write_csv(args.output_dir / "M2H1R_all_points.csv", fields, output)
    write_csv(args.output_dir / "PARK_K_calibration.csv", list(park_calibrations[0].keys()), park_calibrations)
    write_csv(args.output_dir / "PARK_fixed_K_by_geometry.csv", list(park_fixed_rows[0].keys()), park_fixed_rows)
    write_csv(args.output_dir / "PARK_high_temperature_holdout.csv", fields, [row for row in output if row["source"] == "PARK"])
    write_csv(args.output_dir / "geometry_hydraulic_metadata.csv", list(metadata_rows[0].keys()), metadata_rows)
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
            "park_fixed_geometries": len(park_fixed_rows),
        }
    )


if __name__ == "__main__":
    main()
