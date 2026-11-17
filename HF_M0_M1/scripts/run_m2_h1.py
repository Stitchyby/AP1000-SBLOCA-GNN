"""Calibrate independent M2-H1 hydraulics and predict all liquid-applicable rows."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import math
from pathlib import Path
import statistics

try:
    from ._common import PROJECT_ROOT, number, read_csv, truthy, write_csv
except ImportError:
    from _common import PROJECT_ROOT, number, read_csv, truthy, write_csv

from HF_M0_M1.m2_h1.geometry_metadata import (
    marviken_metadata,
    park_metadata,
    sozzi_nozzle3_metadata,
)
from HF_M0_M1.m2_h1.k_calibration import (
    calibrate_k_cold_water,
    calibrate_k_high_subcooling_proxy,
)
from HF_M0_M1.m2_h1.solver_hf_m2h1 import HF1971M2H1Solver


PARK_COLD_RUNS = {
    10, 21, 32, 44, 53, 63, 73, 80, 88, 89, 90, 91, 92, 102, 103,
    116, 117, 126, 135,
}
PARK_PRIMARY_COLD_RUNS = {10, 21, 32, 44, 53, 63, 73, 80, 88, 102, 116, 126, 135}
PARK_BACKPRESSURE_PA = 101325.0

M2_FIELDS = [
    "Pb_M2H1_Pa", "epsilon_m", "epsilon_over_D", "epsilon_method",
    "K_entry", "K_method", "K_calibration_run_id", "K_calibration_P0_Pa",
    "K_selection_method", "mu0_Pas", "Re_M2H1", "f_D_M2H1",
    "zeta_entry_M2H1", "zeta_friction_M2H1", "zeta_H1",
    "Pc_M2H1_Pa", "G_M2H1_kgm2s", "xeq_M2H1", "N_M2H1", "eta_M2H1",
    "residual_M2H1", "root_count_M2H1", "iterations_M2H1",
    "G_error_M2H1_pct", "Pc_error_M2H1_pct", "Delta_zeta_M1_minus_H1",
    "validation_class", "evaluation_role", "M2H1_status", "M2H1_warning",
]


def _input_kwargs(row: dict[str, str]) -> dict[str, float]:
    mode = row.get("input_mode", "").upper()
    T0 = number(row, "T0_K")
    h0 = number(row, "h0_Jkg")
    if "T0" in mode and T0 is not None:
        return {"T0": T0}
    if h0 is not None:
        return {"h0": h0}
    if T0 is not None:
        return {"T0": T0}
    return {}


def _park_geometry(row: dict[str, str]) -> str:
    return f"PARK_D{row['D_mm']}_L{row['L_mm'].rstrip('0').rstrip('.')}"


def _build_park_calibrations(path: Path) -> list[dict[str, object]]:
    rows = read_csv(path)
    output: list[dict[str, object]] = []
    for row in rows:
        run = int(float(row["run_no"]))
        if run not in PARK_COLD_RUNS:
            continue
        calibration = calibrate_k_cold_water(
            P0=float(row["P0_Pa"]),
            Pb=PARK_BACKPRESSURE_PA,
            T=float(row["T0_K"]),
            G=float(row["G_exp_kg_m2_s"]),
            D=float(row["D_m"]),
            L=float(row["L_m"]),
            epsilon=0.0,
        )
        output.append({
            "source": "PARK",
            "geometry_id": _park_geometry(row),
            "run_id": f"PARK_RUN_{run:03d}",
            "calibration_role": "PRIMARY" if run in PARK_PRIMARY_COLD_RUNS else "REPEAT_DIAGNOSTIC",
            "P0_cal_Pa": float(row["P0_Pa"]),
            "Pb_cal_Pa": PARK_BACKPRESSURE_PA,
            "T_cal_K": float(row["T0_K"]),
            "G_cal_kgm2s": float(row["G_exp_kg_m2_s"]),
            "D_m": float(row["D_m"]),
            "L_m": float(row["L_m"]),
            "epsilon_m": 0.0,
            "rho_cal_kgm3": calibration.rho_kgm3,
            "mu_cal_Pas": calibration.mu_Pas,
            "Re_cal": calibration.Re,
            "f_D_cal": calibration.f_D,
            "zeta_total_cal": calibration.zeta_total,
            "K_entry": calibration.K_entry,
            "calibration_flag": "NEGATIVE_EFFECTIVE_K" if calibration.K_entry < 0 else "",
        })
    if len(output) != 19:
        raise ValueError(f"expected 19 Park cold-water rows, found {len(output)}")
    return sorted(output, key=lambda row: (str(row["geometry_id"]), float(row["P0_cal_Pa"]), str(row["run_id"])))


def _nearest_park_calibration(
    row: dict[str, str], calibrations: list[dict[str, object]]
) -> dict[str, object]:
    P0 = float(row["P0_Pa"])
    candidates = [cal for cal in calibrations if cal["geometry_id"] == row["geometry_id"]]
    if not candidates:
        raise KeyError(f"no Park cold-water calibration for {row['geometry_id']}")
    return min(
        candidates,
        key=lambda cal: (
            abs(float(cal["P0_cal_Pa"]) - P0),
            0 if cal["calibration_role"] == "PRIMARY" else 1,
            str(cal["run_id"]),
        ),
    )


def _calibrate_marviken(
    rows: list[dict[str, str]], solver: HF1971M2H1Solver
) -> tuple[dict[str, dict[str, object]], list[dict[str, object]]]:
    groups: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        if row["source"] == "MARVIKEN" and truthy(row.get("m1_applicable")) and truthy(row.get("m1_fit_default")):
            groups.setdefault(row["geometry_id"], []).append(row)
    primary: dict[str, dict[str, object]] = {}
    stability: list[dict[str, object]] = []
    for geometry_id, group in sorted(groups.items()):
        ordered = sorted(
            group,
            key=lambda row: (-float(row.get("subcooling_K") or "-inf"), row["run_id"]),
        )
        top = ordered[:3]
        k_values: list[float] = []
        for rank, row in enumerate(top, start=1):
            K = calibrate_k_high_subcooling_proxy(
                solver,
                P0=float(row["P0_Pa"]),
                G_exp=float(row["G_exp_kgm2s"]),
                D=float(row["D_m"]),
                L=float(row["L_m"]),
                epsilon=25e-6,
                eta_hint=number(row, "eta_M0"),
                **_input_kwargs(row),
            )
            k_values.append(K)
            stability.append({
                "geometry_id": geometry_id,
                "rank_by_subcooling": rank,
                "run_id": row["run_id"],
                "subcooling_K": row["subcooling_K"],
                "P0_Pa": row["P0_Pa"],
                "K_proxy": K,
            })
        mean = sum(k_values) / len(k_values)
        std = math.sqrt(sum((value - mean) ** 2 for value in k_values) / len(k_values))
        spread = (max(k_values) - min(k_values)) / abs(mean) if mean else math.inf
        quality = "K_PROXY_UNSTABLE" if spread > 0.5 else "K_PROXY_STABLE_TOP3"
        use_window_median = quality == "K_PROXY_UNSTABLE"
        if use_window_median:
            max_subcooling = float(ordered[0]["subcooling_K"])
            selected_rows = [
                row for row in ordered
                if float(row["subcooling_K"]) >= max_subcooling - 1.0
            ]
            k_by_run = {str(row["run_id"]): K for row, K in zip(top, k_values)}
            selection_values: list[float] = []
            for row in selected_rows:
                run_id = str(row["run_id"])
                if run_id not in k_by_run:
                    k_by_run[run_id] = calibrate_k_high_subcooling_proxy(
                        solver,
                        P0=float(row["P0_Pa"]),
                        G_exp=float(row["G_exp_kgm2s"]),
                        D=float(row["D_m"]),
                        L=float(row["L_m"]),
                        epsilon=25e-6,
                        eta_hint=number(row, "eta_M0"),
                        **_input_kwargs(row),
                    )
                selection_values.append(k_by_run[run_id])
            selected_k = statistics.median(selection_values)
        else:
            selected_rows = top[:1]
            selection_values = [k_values[0]]
            selected_k = k_values[0]
        selected_run_ids = [str(row["run_id"]) for row in selected_rows]
        selection_rule = (
            "ONE_KELVIN_BELOW_MAX_SUBCOOLING_WINDOW_MEDIAN_IF_TOP3_UNSTABLE"
            if use_window_median
            else "HIGHEST_SUBCOOLING_SINGLE_IF_PROXY_STABLE"
        )
        method = (
            "HIGH_SUBCOOLING_1K_WINDOW_MEDIAN_PROXY"
            if use_window_median
            else "HIGH_SUBCOOLING_SINGLE_PROXY"
        )
        source = (
            f"Median of {len(selected_rows)} inverse-K states within 1 K of maximum subcooling"
            if use_window_median
            else "Single highest-subcooling critical-flow state"
        )
        for item in stability[-len(top):]:
            item.update({
                "K_primary": k_values[0],
                "K_top3_mean": mean,
                "K_top3_median": statistics.median(k_values),
                "K_top3_std": std,
                "K_top3_min": min(k_values),
                "K_top3_max": max(k_values),
                "relative_spread": spread,
                "stability_flag": quality,
                "K_selected": selected_k,
                "K_selection_rule": selection_rule,
                "K_calibration_run_ids": ";".join(selected_run_ids),
                "K_selection_count": len(selected_rows),
                "K_selection_subcooling_window_K": 1.0 if use_window_median else 0.0,
                "K_selection_min": min(selection_values),
                "K_selection_max": max(selection_values),
            })
        primary[geometry_id] = {
            "K": selected_k,
            "run_id": ";".join(selected_run_ids),
            "run_ids": selected_run_ids,
            "quality": quality,
            "method": method,
            "source": source,
            "selection_rule": selection_rule,
            "D": float(top[0]["D_m"]),
            "L": float(top[0]["L_m"]),
        }
    return primary, stability


def main() -> None:
    default_park = PROJECT_ROOT.parents[1] / "TRANSFORM/AP1000_test/HF_validation/Park_nozzle_validation/results/park_nozzle_predictions.csv"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "results/M0_M1_all_points.csv")
    parser.add_argument("--park-source", type=Path, default=default_park)
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "results/m2_h1")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    rows = read_csv(args.input)
    park_calibrations = _build_park_calibrations(args.park_source)
    solver = HF1971M2H1Solver()
    marviken, stability = _calibrate_marviken(rows, solver)
    marviken_calibration_ids = {
        run_id for item in marviken.values() for run_id in item["run_ids"]
    }

    output: list[dict[str, object]] = []
    metadata_rows: list[dict[str, object]] = []
    metadata_keys: set[tuple[str, str, str]] = set()
    for source_row in rows:
        row: dict[str, object] = dict(source_row)
        for field in M2_FIELDS:
            row[field] = ""
        if not truthy(source_row.get("m1_applicable")):
            row["M2H1_status"] = "NOT_APPLICABLE_THIS_STAGE"
            row["M2H1_warning"] = "M2-H1 is restricted to the HF liquid branch"
            output.append(row)
            continue

        source = source_row["source"]
        D = float(source_row["D_m"])
        L = float(source_row["L_m"])
        P0 = float(source_row["P0_Pa"])
        if source == "PARK":
            calibration = _nearest_park_calibration(source_row, park_calibrations)
            metadata = park_metadata(
                geometry_id=source_row["geometry_id"], D=D, L=L,
                K=float(calibration["K_entry"]), run_id=str(calibration["run_id"]),
            )
            calibration_P0 = float(calibration["P0_cal_Pa"])
            Pb_used: float | str = PARK_BACKPRESSURE_PA
            role = "PREDICTION"
        elif source == "SOZZI_SUTHERLAND" and source_row["geometry_id"] == "SOZZI_NOZZLE3_D12.7_L512.7":
            metadata = sozzi_nozzle3_metadata(D, L)
            calibration_P0 = ""
            Pb_used = source_row.get("Pb_Pa", "")
            role = "PREDICTION"
        elif source == "MARVIKEN" and source_row["geometry_id"] in marviken:
            item = marviken[source_row["geometry_id"]]
            metadata = marviken_metadata(
                geometry_id=source_row["geometry_id"], D=D, L=L,
                K=float(item["K"]), run_id=str(item["run_id"]), quality=str(item["quality"]),
                K_method=str(item["method"]), K_source=str(item["source"]),
                K_selection_method=str(item["selection_rule"]),
            )
            calibration_P0 = ""
            Pb_used = source_row.get("Pb_Pa", "")
            role = "CALIBRATION" if source_row["run_id"] in marviken_calibration_ids else "PREDICTION"
        else:
            row["M2H1_status"] = "NO_HYDRAULIC_METADATA"
            output.append(row)
            continue

        meta_dict = asdict(metadata)
        meta_key = (metadata.geometry_id, metadata.K_calibration_run_id, f"{metadata.K_entry:.16g}")
        if meta_key not in metadata_keys:
            metadata_rows.append(meta_dict)
            metadata_keys.add(meta_key)
        row.update({
            "Pb_M2H1_Pa": Pb_used,
            "epsilon_m": metadata.epsilon_m,
            "epsilon_over_D": metadata.epsilon_m / D,
            "epsilon_method": metadata.epsilon_method,
            "K_entry": metadata.K_entry,
            "K_method": metadata.K_method,
            "K_calibration_run_id": metadata.K_calibration_run_id,
            "K_calibration_P0_Pa": calibration_P0,
            "K_selection_method": metadata.K_selection_method,
            "validation_class": metadata.validation_class,
            "evaluation_role": role,
        })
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
            if isinstance(Pb_used, float) and result.Pt <= Pb_used:
                warnings.append("CRITICAL_ROOT_BELOW_BACKPRESSURE")
            row.update({
                "mu0_Pas": result.mu0_Pas,
                "Re_M2H1": result.Re,
                "f_D_M2H1": result.f_D,
                "zeta_entry_M2H1": result.zeta_entry,
                "zeta_friction_M2H1": result.zeta_friction,
                "zeta_H1": result.zeta_H1,
                "Pc_M2H1_Pa": result.Pt,
                "G_M2H1_kgm2s": result.Gc,
                "xeq_M2H1": result.x_eq_t,
                "N_M2H1": result.N,
                "eta_M2H1": result.eta_c,
                "residual_M2H1": result.residual,
                "root_count_M2H1": result.root_count,
                "iterations_M2H1": result.iterations,
                "G_error_M2H1_pct": "" if not experimental else 100.0 * (result.Gc - experimental) / experimental,
                "Pc_error_M2H1_pct": "" if not pc_exp else 100.0 * (result.Pt - pc_exp) / pc_exp,
                "Delta_zeta_M1_minus_H1": "" if fitted_zeta is None else fitted_zeta - result.zeta_H1,
                "M2H1_status": "OK",
                "M2H1_warning": "; ".join(warnings),
            })
        except Exception as exc:
            row["M2H1_status"] = "FAILED"
            row["M2H1_warning"] = f"{type(exc).__name__}: {exc}"
        output.append(row)

    fields = list(dict.fromkeys(list(rows[0].keys()) + M2_FIELDS))
    write_csv(args.output_dir / "M2H1_all_points.csv", fields, output)
    write_csv(args.output_dir / "PARK_K_calibration.csv", list(park_calibrations[0].keys()), park_calibrations)
    park_holdout = [row for row in output if row["source"] == "PARK"]
    write_csv(args.output_dir / "PARK_high_temperature_holdout.csv", fields, park_holdout)
    write_csv(args.output_dir / "geometry_hydraulic_metadata.csv", list(metadata_rows[0].keys()), metadata_rows)
    write_csv(args.output_dir / "MARVIKEN_K_stability.csv", list(stability[0].keys()), stability)
    status_counts: dict[str, int] = {}
    for row in output:
        status = str(row["M2H1_status"])
        status_counts[status] = status_counts.get(status, 0) + 1
    print({"rows": len(output), "status_counts": status_counts, "park_calibrations": len(park_calibrations)})


if __name__ == "__main__":
    main()
