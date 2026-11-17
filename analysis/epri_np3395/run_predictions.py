"""Batch evaluation of EPRI NP-3395 crack tests with the existing Henry1970 solver.

This script is an analysis wrapper only.  It does not alter the Henry1970
equations, constants, convergence settings, or source files.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


C_CONTRACTION = 0.61
K_ENTRY = 1.0 / C_CONTRACTION**2 - 1.0
PB_ASSUMED_PA = 0.101325e6


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--solver-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    return parser.parse_args()


def phase_i_roughness(test_no: int) -> tuple[float, str]:
    if 1 <= test_no <= 3:
        return 0.3e-6, "Phase I tests 1-3: measured epsilon=0.3 um"
    if 4 <= test_no <= 22 or 26 <= test_no <= 27:
        return 6.2e-6, "Phase I tests 4-22,26-27: measured epsilon=6.2 um"
    if 23 <= test_no <= 25:
        return 10.2e-6, "Phase I tests 23-25: measured epsilon=10.2 um"
    raise ValueError(f"No Phase I roughness rule for test {test_no}")


def exclusion_reason(row: pd.Series) -> str:
    reasons: list[str] = []
    if pd.isna(row.get("Gexp_kg_m2_s")):
        reasons.append("experimental mass flux unavailable")
    if pd.isna(row.get("D_h_mm")) or float(row.get("D_h_mm", 0.0) or 0.0) <= 0.0:
        reasons.append("hydraulic diameter unavailable")
    subcooling = pd.to_numeric(pd.Series([row.get("subcooling_reported_C")]), errors="coerce").iloc[0]
    if pd.notna(subcooling) and subcooling < 0.0:
        reasons.append("reported negative subcooling; liquid-inlet branch invalid")
    audit = str(row.get("audit_notes", "")).strip()
    if audit and audit.lower() != "nan":
        reasons.append(audit)
    return "; ".join(dict.fromkeys(reasons)) or "eval_ready=False in curated database"


def model_cases(phase: str, test_no: int) -> list[dict[str, object]]:
    cases: list[dict[str, object]] = [
        {
            "model": "H0",
            "epsilon_m": math.nan,
            "roughness_basis": "not used; fixed Henry contraction only",
        }
    ]
    if phase == "I":
        epsilon, basis = phase_i_roughness(test_no)
    else:
        epsilon, basis = 5.0e-6, "Phase II baseline model value epsilon=5 um; not pointwise measured"
    cases.append({"model": "H1", "epsilon_m": epsilon, "roughness_basis": basis})
    if phase == "II":
        cases.append(
            {
                "model": "H2",
                "epsilon_m": 1.78e-6,
                "roughness_basis": "Phase II comparison model value epsilon=1.78 um; not pointwise measured",
            }
        )
    return cases


def run_case(solver, darcy_cls, row: pd.Series, case: dict[str, object]) -> dict[str, object]:
    phase = str(row["phase"])
    test_no = int(row["test_no"])
    model = str(case["model"])
    p0_pa = float(row["P0_MPa"]) * 1e6
    t0_k = float(row["T0_C"]) + 273.15
    length_m = float(row["L_mm"]) * 1e-3
    diameter_m = float(row["D_h_mm"]) * 1e-3
    g_exp = float(row["Gexp_kg_m2_s"])
    common = {
        "source_id": row["source_id"],
        "phase": phase,
        "test_no": test_no,
        "model": model,
        "P0_MPa": float(row["P0_MPa"]),
        "T0_C": float(row["T0_C"]),
        "Pb_MPa": PB_ASSUMED_PA * 1e-6,
        "Pb_basis": "assumed ambient backpressure; Phase I reported exit pressure not used as Pb",
        "L_mm": float(row["L_mm"]),
        "D_h_mm": float(row["D_h_mm"]),
        "L_over_Dh": length_m / diameter_m,
        "roughness_m": case["epsilon_m"],
        "roughness_basis": case["roughness_basis"],
        "geometry_assumption": (
            "uniform-area equivalent rectangular crack"
            if phase == "I"
            else "uniform-area equivalent crack; area variation, turns, and blockage not modeled"
        ),
        "Gexp_kg_m2_s": g_exp,
        "K_entry": K_ENTRY,
        "contraction_C": C_CONTRACTION,
        "entrance_quality_formula": "sharp (finite-length distance L/Dh-12)",
    }
    try:
        if model == "H0":
            result = solver.solve(
                p0_pa,
                Pb=PB_ASSUMED_PA,
                D=diameter_m,
                L=length_m,
                entrance="sharp",
                C=C_CONTRACTION,
                T0=t0_k,
            )
            f_d = math.nan
            k_f = 0.0
        else:
            hydraulic = darcy_cls(
                D=diameter_m,
                L=length_m,
                epsilon=float(case["epsilon_m"]),
                K_entry=K_ENTRY,
            )
            result = solver.solve(
                p0_pa,
                Pb=PB_ASSUMED_PA,
                D=diameter_m,
                L=length_m,
                entrance="sharp",
                hydraulic_model=hydraulic,
                T0=t0_k,
            )
            f_d = float(result.f_D)
            k_f = float(result.zeta_friction)
        g_pred = float(result.Gc)
        error = g_pred - g_exp
        common.update(
            {
                "Gpred_kg_m2_s": g_pred,
                "Pc_MPa": float(result.Pt) * 1e-6,
                "Re": float(result.Re),
                "f_D": f_d,
                "K_f": k_f,
                "zeta_h_total": float(result.zeta_h),
                "error_kg_m2_s": error,
                "error_pct": 100.0 * error / g_exp,
                "abs_error_pct": 100.0 * abs(error) / g_exp,
                "status": "converged",
                "iterations": int(result.iterations),
                "root_count": int(result.root_count),
                "residual_pa": float(result.residual_pa),
                "warnings": " | ".join(result.warnings),
                "failure_type": "",
                "failure_message": "",
            }
        )
    except Exception as exc:  # retain every failed point in the output
        common.update(
            {
                "Gpred_kg_m2_s": math.nan,
                "Pc_MPa": math.nan,
                "Re": math.nan,
                "f_D": math.nan,
                "K_f": math.nan,
                "zeta_h_total": math.nan,
                "error_kg_m2_s": math.nan,
                "error_pct": math.nan,
                "abs_error_pct": math.nan,
                "status": "failed",
                "iterations": math.nan,
                "root_count": math.nan,
                "residual_pa": math.nan,
                "warnings": "",
                "failure_type": type(exc).__name__,
                "failure_message": str(exc),
            }
        )
    return common


def summarize(predictions: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for (phase, model), group in predictions.groupby(["phase", "model"], sort=True):
        ok = group[group["status"] == "converged"].copy()
        residual = ok["Gpred_kg_m2_s"] - ok["Gexp_kg_m2_s"]
        rel = residual / ok["Gexp_kg_m2_s"]
        rows.append(
            {
                "phase": phase,
                "model": model,
                "attempted": len(group),
                "converged": len(ok),
                "failed": len(group) - len(ok),
                "convergence_rate_pct": 100.0 * len(ok) / len(group),
                "MAPE_pct": 100.0 * rel.abs().mean() if len(ok) else math.nan,
                "Bias_pct": 100.0 * rel.mean() if len(ok) else math.nan,
                "Bias_kg_m2_s": residual.mean() if len(ok) else math.nan,
                "RMSE_kg_m2_s": math.sqrt(float(np.mean(residual**2))) if len(ok) else math.nan,
            }
        )
    return pd.DataFrame(rows)


def compare_h1_h0(summary: pd.DataFrame) -> pd.DataFrame:
    output: list[dict[str, object]] = []
    for phase in sorted(summary["phase"].unique()):
        subset = summary[summary["phase"] == phase].set_index("model")
        if not {"H0", "H1"}.issubset(subset.index):
            continue
        h0, h1 = subset.loc["H0"], subset.loc["H1"]
        output.append(
            {
                "phase": phase,
                "H0_MAPE_pct": h0["MAPE_pct"],
                "H1_MAPE_pct": h1["MAPE_pct"],
                "MAPE_change_H1_minus_H0_pct_points": h1["MAPE_pct"] - h0["MAPE_pct"],
                "H0_RMSE_kg_m2_s": h0["RMSE_kg_m2_s"],
                "H1_RMSE_kg_m2_s": h1["RMSE_kg_m2_s"],
                "RMSE_change_H1_minus_H0_kg_m2_s": h1["RMSE_kg_m2_s"] - h0["RMSE_kg_m2_s"],
                "H1_improves_both_MAPE_and_RMSE": bool(
                    h1["MAPE_pct"] < h0["MAPE_pct"]
                    and h1["RMSE_kg_m2_s"] < h0["RMSE_kg_m2_s"]
                ),
            }
        )
    return pd.DataFrame(output)


def plot_predictions(predictions: pd.DataFrame, output_path: Path) -> None:
    plt.style.use("seaborn-v0_8-whitegrid")
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4), constrained_layout=True)
    colors = {"H0": "#3366CC", "H1": "#D95F02", "H2": "#1B9E77"}
    markers = {"H0": "o", "H1": "s", "H2": "^"}
    for ax, phase in zip(axes, ["I", "II"]):
        phase_data = predictions[(predictions["phase"] == phase) & (predictions["status"] == "converged")]
        values = pd.concat([phase_data["Gexp_kg_m2_s"], phase_data["Gpred_kg_m2_s"]]).dropna()
        lower, upper = float(values.min()), float(values.max())
        pad = 0.06 * (upper - lower)
        lower, upper = max(0.0, lower - pad), upper + pad
        ax.plot([lower, upper], [lower, upper], "k--", linewidth=1.2, label="1:1")
        for model in ["H0", "H1", "H2"]:
            part = phase_data[phase_data["model"] == model]
            if part.empty:
                continue
            ax.scatter(
                part["Gexp_kg_m2_s"],
                part["Gpred_kg_m2_s"],
                s=34,
                alpha=0.78,
                edgecolors="white",
                linewidths=0.45,
                color=colors[model],
                marker=markers[model],
                label=model,
            )
        ax.set(xlim=(lower, upper), ylim=(lower, upper), title=f"Phase {phase}")
        ax.set_xlabel(r"Experimental mass flux, $G_{exp}$ (kg m$^{-2}$ s$^{-1}$)")
        ax.set_ylabel(r"Predicted mass flux, $G_{pred}$ (kg m$^{-2}$ s$^{-1}$)")
        ax.set_aspect("equal", adjustable="box")
        ax.legend(frameon=True)
    fig.suptitle("EPRI NP-3395 crack tests: Henry1970 prediction comparison", fontsize=13)
    fig.savefig(output_path, dpi=240, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(args.solver_root))
    from HF_M0_M1.m2_ehf_h1 import DarcyHydraulicModel
    from HF_M0_M1.m2_ehf_henry1970 import Henry1970EHFSolver

    raw = pd.read_csv(args.input)
    if len(raw) != 109:
        raise ValueError(f"Expected 109 rows, found {len(raw)}")
    ready = raw["eval_ready"].astype(str).str.lower().eq("true")
    if int(ready.sum()) != 102:
        raise ValueError(f"Expected 102 eval_ready rows, found {int(ready.sum())}")

    audit = raw.copy()
    audit["prediction_eligibility"] = np.where(ready, "included", "excluded")
    audit["prediction_exclusion_reason"] = ""
    audit.loc[~ready, "prediction_exclusion_reason"] = audit.loc[~ready].apply(exclusion_reason, axis=1)
    audit.to_csv(args.output_dir / "EPRI_NP3395_all109_audit.csv", index=False, encoding="utf-8-sig")
    audit.loc[~ready].to_csv(args.output_dir / "EPRI_NP3395_excluded_7.csv", index=False, encoding="utf-8-sig")

    solver = Henry1970EHFSolver()
    records: list[dict[str, object]] = []
    for _, row in raw.loc[ready].iterrows():
        phase, test_no = str(row["phase"]), int(row["test_no"])
        for case in model_cases(phase, test_no):
            records.append(run_case(solver, DarcyHydraulicModel, row, case))
    predictions = pd.DataFrame(records)
    predictions.to_csv(args.output_dir / "EPRI_NP3395_predictions_long.csv", index=False, encoding="utf-8-sig")

    failures = predictions[predictions["status"] != "converged"].copy()
    failures.to_csv(args.output_dir / "EPRI_NP3395_solver_failures.csv", index=False, encoding="utf-8-sig")
    summary = summarize(predictions)
    summary.to_csv(args.output_dir / "EPRI_NP3395_metrics_by_phase_model.csv", index=False, encoding="utf-8-sig")
    comparison = compare_h1_h0(summary)
    comparison.to_csv(args.output_dir / "EPRI_NP3395_H1_vs_H0.csv", index=False, encoding="utf-8-sig")
    plot_predictions(predictions, args.output_dir / "EPRI_NP3395_Gpred_vs_Gexp.png")

    manifest = {
        "input": str(args.input),
        "solver_root": str(args.solver_root),
        "rows_original": len(raw),
        "rows_eval_ready": int(ready.sum()),
        "rows_excluded": int((~ready).sum()),
        "prediction_rows": len(predictions),
        "solver_failures": len(failures),
        "assumed_backpressure_MPa": PB_ASSUMED_PA * 1e-6,
        "contraction_C": C_CONTRACTION,
        "K_entry_exact": K_ENTRY,
        "henry_B": "unchanged in existing solver (0.0523)",
        "core_solver_modified": False,
    }
    (args.output_dir / "EPRI_NP3395_run_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(summary.to_string(index=False))
    print("\nH1 vs H0")
    print(comparison.to_string(index=False))
    print(f"\nfailures={len(failures)} output={args.output_dir}")


if __name__ == "__main__":
    main()
