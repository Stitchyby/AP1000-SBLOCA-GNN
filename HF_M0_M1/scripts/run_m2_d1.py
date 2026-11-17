"""Run M2-D1 inverse diagnostics without modifying the formal M2-H1R solver."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
import os
from pathlib import Path

from HF_M0_M1.diagnostics import invert_extra_zeta, invert_required_N
from HF_M0_M1.m2_h1.solver_hf_m2h1 import HF1971M2H1Solver
from HF_M0_M1.m2_h1.total_cold_loss import ParkTotalLossModel

try:
    from ._common import PROJECT_ROOT, number, read_csv, write_csv
    from .run_m2_h1 import _input_kwargs
except ImportError:
    from _common import PROJECT_ROOT, number, read_csv, write_csv
    from run_m2_h1 import _input_kwargs


OUTPUT_FIELDS = [
    "source", "geometry_id", "run_id", "diagnostic_scope", "diagnostic_role",
    "P0_Pa", "T0_K", "h0_Jkg", "Pb_Pa", "Pb_available", "Pb_basis", "subcooling_K",
    "D_m", "L_m", "L_over_D", "hydraulic_loss_basis", "hydraulic_model_kind",
    "epsilon_m", "K_fixed", "zeta_model_a", "zeta_model_b_log10_Re",
    "G_exp_kgm2s", "Pc_exp_Pa",
    "Pc_M2H1R_Pa", "G_M2H1R_kgm2s", "error_M2H1R_pct",
    "Re_exp", "f_D_exp", "zeta_H1_exp",
    "Pc_N_required", "Pc_N_lower_bound", "Pc_N_lower_bound_source",
    "xeq_N_required", "N_HF_at_PcN", "N_required",
    "N_ratio_required_to_HF", "Delta_N", "G_N_reconstructed",
    "N_reconstruction_error", "N_inversion_status", "N_inversion_flag",
    "Pc_zeta_required", "Pc_zeta_lower_bound", "Pc_zeta_lower_bound_source",
    "xeq_zeta_required", "N_HF_at_Pczeta", "zeta_total_required",
    "zeta_H1_physical", "zeta_extra", "zeta_test", "G_zeta_reconstructed",
    "zeta_reconstruction_error", "zeta_root_count",
    "zeta_inversion_status", "zeta_inversion_flag",
    "diagnostic_status", "diagnostic_warning",
]


def _diagnose_row(source_row: dict[str, str]) -> dict[str, object]:
    output: dict[str, object] = {
        "source": source_row["source"],
        "geometry_id": source_row["geometry_id"],
        "run_id": source_row["run_id"],
        "diagnostic_scope": "DIAGNOSTIC_ONLY",
        "diagnostic_role": source_row.get("evaluation_role", ""),
        "P0_Pa": source_row.get("P0_Pa", ""),
        "T0_K": source_row.get("T0_K", ""),
        "h0_Jkg": source_row.get("h0_Jkg", ""),
        "Pb_Pa": source_row.get("Pb_M2H1R_Pa", ""),
        "Pb_available": "TRUE" if number(source_row, "Pb_M2H1R_Pa") is not None else "FALSE",
        "Pb_basis": source_row.get("Pb_basis_M2H1R", "BACKPRESSURE_INPUT"),
        "subcooling_K": source_row.get("subcooling_K", ""),
        "D_m": source_row.get("D_m", ""),
        "L_m": source_row.get("L_m", ""),
        "L_over_D": source_row.get("L_over_D", ""),
        "hydraulic_loss_basis": source_row.get("hydraulic_loss_basis", ""),
        "hydraulic_model_kind": source_row.get("hydraulic_model_kind", ""),
        "epsilon_m": source_row.get("epsilon_m", ""),
        "K_fixed": source_row.get("K_fixed", ""),
        "zeta_model_a": source_row.get("zeta_model_a", ""),
        "zeta_model_b_log10_Re": source_row.get("zeta_model_b_log10_Re", ""),
        "G_exp_kgm2s": source_row.get("G_exp_kgm2s", ""),
        "Pc_exp_Pa": source_row.get("Pc_exp_Pa", ""),
        "Pc_M2H1R_Pa": source_row.get("Pc_M2H1R_Pa", ""),
        "G_M2H1R_kgm2s": source_row.get("G_M2H1R_kgm2s", ""),
        "error_M2H1R_pct": source_row.get("G_error_M2H1R_pct", ""),
    }
    for field in OUTPUT_FIELDS:
        output.setdefault(field, "")
    try:
        P0 = float(source_row["P0_Pa"])
        Pb = number(source_row, "Pb_M2H1R_Pa")
        Pb_basis = source_row.get("Pb_basis_M2H1R", "BACKPRESSURE_INPUT")
        G_exp = float(source_row["G_exp_kgm2s"])
        D = float(source_row["D_m"])
        L = float(source_row["L_m"])
        epsilon = number(source_row, "epsilon_m")
        K_fixed = number(source_row, "K_fixed")
        solver = HF1971M2H1Solver()
        kwargs = _input_kwargs(source_row)
        liquid0 = solver._upstream_liquid(P0, kwargs.get("T0"), kwargs.get("h0"))
        mu0 = solver._viscosity_from_state(P0, liquid0)
        zeta_override = None
        if source_row.get("hydraulic_loss_basis") == "PARK_COLD_WATER_TOTAL_LOSS_NOT_DECOMPOSED":
            model = ParkTotalLossModel(
                kind=source_row["hydraulic_model_kind"],
                intercept=float(source_row["zeta_model_a"]),
                slope_log10_re=float(source_row["zeta_model_b_log10_Re"]),
                cv_zeta=float(source_row["zeta_cold_CV"]),
                calibration_re_min=float(source_row["cold_Re_min"]),
                calibration_re_max=float(source_row["cold_Re_max"]),
            )
            zeta_override = model.evaluate(G_exp * D / mu0)
        n_result = invert_required_N(
            solver,
            P0=P0,
            Pb=Pb,
            Pb_basis=Pb_basis,
            G_exp=G_exp,
            D=D,
            L=L,
            epsilon=epsilon,
            K_fixed=K_fixed,
            liquid0=liquid0,
            mu0=mu0,
            zeta_H1_override=zeta_override,
        )
        eta_hints = tuple(
            value
            for value in (
                number(source_row, "eta_M0"),
                number(source_row, "eta_M2H1R"),
            )
            if value is not None
        )
        zeta_result = invert_extra_zeta(
            solver,
            P0=P0,
            Pb=Pb,
            Pb_basis=Pb_basis,
            G_exp=G_exp,
            D=D,
            L=L,
            epsilon=epsilon,
            K_fixed=K_fixed,
            liquid0=liquid0,
            mu0=mu0,
            eta_hints=eta_hints,
            zeta_H1_override=zeta_override,
        )
        n_values = asdict(n_result)
        zeta_values = asdict(zeta_result)
        output.update(
            {
                "Re_exp": n_values.pop("Re_exp"),
                "f_D_exp": n_values.pop("f_D_exp"),
                "zeta_H1_exp": n_values.pop("zeta_H1_exp"),
                "Pc_N_required": n_values.pop("Pc_N_required"),
                "Pc_N_lower_bound": n_values.pop("Pc_lower_bound"),
                "Pc_N_lower_bound_source": n_values.pop("Pc_lower_bound_source"),
                "xeq_N_required": n_values.pop("xeq_N_required"),
                "N_HF_at_PcN": n_values.pop("N_HF_at_PcN"),
                "N_required": n_values.pop("N_required"),
                "N_ratio_required_to_HF": n_values.pop("N_ratio_required_to_HF"),
                "Delta_N": n_values.pop("Delta_N"),
                "G_N_reconstructed": n_values.pop("N_reconstructed"),
                "N_reconstruction_error": n_values.pop("N_reconstruction_error"),
                "N_inversion_status": n_values.pop("N_inversion_status"),
                "N_inversion_flag": n_values.pop("N_inversion_flag"),
                "Pc_zeta_required": zeta_values.pop("Pc_zeta_required"),
                "Pc_zeta_lower_bound": zeta_values.pop("Pc_lower_bound"),
                "Pc_zeta_lower_bound_source": zeta_values.pop("Pc_lower_bound_source"),
                "xeq_zeta_required": zeta_values.pop("xeq_zeta_required"),
                "N_HF_at_Pczeta": zeta_values.pop("N_HF_at_Pczeta"),
                "zeta_total_required": zeta_values.pop("zeta_total_required"),
                "zeta_H1_physical": zeta_values.pop("zeta_H1_physical"),
                "zeta_extra": zeta_values.pop("zeta_extra"),
                "zeta_test": zeta_values.pop("zeta_test"),
                "G_zeta_reconstructed": zeta_values.pop("G_zeta_reconstructed"),
                "zeta_reconstruction_error": zeta_values.pop("zeta_reconstruction_error"),
                "zeta_root_count": zeta_values.pop("zeta_root_count"),
                "zeta_inversion_status": zeta_values.pop("zeta_inversion_status"),
                "zeta_inversion_flag": zeta_values.pop("zeta_inversion_flag"),
            }
        )
        n_ok = output["N_inversion_status"] == "OK"
        zeta_ok = output["zeta_inversion_status"] == "OK"
        output["diagnostic_status"] = "OK" if n_ok and zeta_ok else "PARTIAL_OR_FAILED"
        output["diagnostic_warning"] = ""
    except Exception as exc:
        output["N_inversion_status"] = "DIAGNOSTIC_ROW_FAILED"
        output["zeta_inversion_status"] = "DIAGNOSTIC_ROW_FAILED"
        output["diagnostic_status"] = "FAILED"
        output["diagnostic_warning"] = f"{type(exc).__name__}: {exc}"
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "results/m2_h1r/M2H1R_all_points.csv")
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "results/m2_d1")
    parser.add_argument("--workers", type=int, default=max(1, min(8, os.cpu_count() or 1)))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rows = [row for row in read_csv(args.input) if row.get("M2H1R_status") == "OK"]
    if args.workers <= 1:
        output = [_diagnose_row(row) for row in rows]
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as executor:
            output = list(executor.map(_diagnose_row, rows, chunksize=4))
    write_csv(args.output_dir / "M2D1_diagnostics_all_points.csv", OUTPUT_FIELDS, output)
    counts: dict[str, int] = {}
    for row in output:
        status = str(row["diagnostic_status"])
        counts[status] = counts.get(status, 0) + 1
    print({"rows": len(output), "status_counts": counts, "workers": args.workers})


if __name__ == "__main__":
    main()
