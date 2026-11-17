"""Run EPRI NP-3395 with root-fixed model 07 and model 08 2B-R.

Model 08 is intentionally restricted to the rational response with p=2 and
tau_star=2.25 ms.  The 2B-E model is not imported or evaluated.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time
from typing import Any

from iapws._iapws import _Viscosity
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


PB_PA = 101325.0
C_CONTRACTION = 0.61
K_ENTRY = 1.0 / C_CONTRACTION**2 - 1.0
TAU_STAR_S = 0.00225
P_RESPONSE = 2.0
MODEL: Any = None
MODEL_KEY = ""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--root07", type=Path, required=True)
    parser.add_argument("--root08", type=Path, required=True)
    parser.add_argument("--baseline-predictions", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=max(1, min(6, (os.cpu_count() or 2) - 1)))
    return parser.parse_args()


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def worker_init(root_text: str, model_key: str) -> None:
    global MODEL, MODEL_KEY
    root = Path(root_text)
    sys.path.insert(0, str(root))
    MODEL_KEY = model_key
    if model_key == "M07":
        path = root / "H_HYD_ZU_SEG_20261019" / "source" / "model.py"
    else:
        path = root / "N_change_time_stage2BER_global_quality_20261022" / "source" / "model_both_r.py"
    MODEL = load_module(f"epri_{model_key.lower()}_{os.getpid()}", path)


def phase_i_roughness(test_no: int) -> tuple[float, str]:
    if 1 <= test_no <= 3:
        return 0.3e-6, "Phase I tests 1-3: measured epsilon=0.3 um"
    if 4 <= test_no <= 22 or 26 <= test_no <= 27:
        return 6.2e-6, "Phase I tests 4-22,26-27: measured epsilon=6.2 um"
    if 23 <= test_no <= 25:
        return 10.2e-6, "Phase I tests 23-25: measured epsilon=10.2 um"
    raise ValueError(f"No roughness rule for Phase I test {test_no}")


def standardized_records(raw: pd.DataFrame) -> list[dict[str, Any]]:
    ready = raw["eval_ready"].astype(str).str.lower().eq("true")
    records: list[dict[str, Any]] = []
    for _, row in raw.loc[ready].iterrows():
        phase, test_no = str(row["phase"]), int(row["test_no"])
        if phase == "I":
            epsilon, epsilon_basis = phase_i_roughness(test_no)
        else:
            epsilon = 5.0e-6
            epsilon_basis = "Phase II model value epsilon=5 um; not pointwise measured"
        records.append(
            {
                "source_id": str(row["source_id"]),
                "phase": phase,
                "test_no": test_no,
                "P0_Pa": float(row["P0_MPa"]) * 1e6,
                "T0_K": float(row["T0_C"]) + 273.15,
                "Pb_Pa": PB_PA,
                "D_m": float(row["D_h_mm"]) * 1e-3,
                "L_m": float(row["L_mm"]) * 1e-3,
                "epsilon_m": epsilon,
                "epsilon_basis": epsilon_basis,
                "K_entry": K_ENTRY,
                "G_exp_kgm2s": float(row["Gexp_kg_m2_s"]),
                "geometry_assumption": (
                    "uniform-area equivalent rectangular crack"
                    if phase == "I"
                    else "uniform-area equivalent crack; area variation, turns, and blockage not modeled"
                ),
            }
        )
    return records


def solve_07(row: dict[str, Any]):
    case = MODEL.CaseInput(
        P0=row["P0_Pa"], T0=row["T0_K"], Pb=row["Pb_Pa"], D=row["D_m"],
        L_channel=row["L_m"], L_hydraulic=row["L_m"], epsilon=row["epsilon_m"],
        K_entry=row["K_entry"],
    )
    solver = MODEL.ZUSegSolver()
    ponset = MODEL.nucleation_onset_pressure(case.T0)
    lower = max(case.Pb * 1.000001, 701.0)
    upper = min(case.P0 * 0.999999, ponset * 0.999999)
    result = None
    warnings: list[str] = []
    attempts = 0
    for g0, fraction in ((50000.0, 0.70), (30000.0, 0.82), (80000.0, 0.58), (120000.0, 0.90)):
        attempts += 1
        pc0 = lower + fraction * (upper - lower) if lower < upper else max(lower, min(case.P0 * 0.8, ponset * 0.8))
        candidate = solver.solve(case, G_initial=g0, Pc_initial=pc0, variant="SEG")
        result = candidate
        if candidate.status.startswith("OK") and candidate.trial is not None:
            break
        if candidate.warning:
            warnings.append(candidate.warning)
    assert result is not None
    if not (result.status.startswith("OK") and result.trial is not None):
        fallback = solver.solve_no_internal_flash(case, variant="SEG")
        attempts += 1
        if fallback.status.startswith("OK") and fallback.trial is not None:
            result = fallback
        elif fallback.warning:
            warnings.append(fallback.warning)
    return case, solver, result, attempts, warnings, {}


def solve_08(row: dict[str, Any]):
    case = MODEL.ForwardCase(
        P0=row["P0_Pa"], T0=row["T0_K"], Pb=row["Pb_Pa"], D=row["D_m"],
        L_channel=row["L_m"], L_hydraulic=row["L_m"], epsilon=row["epsilon_m"],
        K_entry=row["K_entry"], friction_mode="COLEBROOK_FROM_EPSILON", f_D_fixed=None,
    )
    solver = MODEL.RationalDerivativeSolver(tau_star_s=TAU_STAR_S, p=P_RESPONSE)
    ponset = MODEL.nucleation_onset_pressure(case.T0)
    lower = max(case.Pb * 1.000001, 701.0)
    upper = min(case.P0 * 0.999999, ponset * 0.999999)
    result = None
    warnings: list[str] = []
    attempts = 0
    for g0, fraction in ((50000.0, 0.70), (30000.0, 0.82), (80000.0, 0.58), (120000.0, 0.90)):
        attempts += 1
        pc0 = lower + fraction * (upper - lower) if lower < upper else max(lower, min(case.P0 * 0.8, ponset * 0.8))
        candidate = solver.solve(case, G_initial=g0, Pc_initial=pc0, variant="SEG")
        result = candidate
        if candidate.status.startswith("OK") and candidate.trial is not None:
            break
        if candidate.warning:
            warnings.append(candidate.warning)
    assert result is not None
    diagnostics: dict[str, Any] = {}
    if result.trial is not None:
        try:
            diagnostics = solver.diagnostics(case, result.trial)
        except Exception as exc:
            diagnostics = {"diagnostics_error": f"{type(exc).__name__}: {exc}"}
    return case, solver, result, attempts, warnings, diagnostics


def solve_one(row: dict[str, Any]) -> dict[str, Any]:
    label = "M07_Ponset095_rootfix" if MODEL_KEY == "M07" else "M08_2BR_p2_tau2.25ms_rootfix"
    output = dict(row)
    output.update(
        {
            "model": label,
            "model_family": MODEL_KEY,
            "onset_factor": 0.95,
            "tau_star_ms": math.nan if MODEL_KEY == "M07" else 2.25,
            "response_p": math.nan if MODEL_KEY == "M07" else 2.0,
            "Pb_basis": "ASSUMED_0.101325_MPa; Phase I reported exit pressure not used as Pb",
            "L_over_Dh": row["L_m"] / row["D_m"],
        }
    )
    try:
        case, solver, result, attempts, warnings, diagnostics = solve_07(row) if MODEL_KEY == "M07" else solve_08(row)
        trial = result.trial
        success = bool(result.status.startswith("OK") and trial is not None)
        output.update(
            {
                "Psat_T0_Pa": MODEL.saturation_pressure(case.T0),
                "Ponset_Pa": MODEL.nucleation_onset_pressure(case.T0),
                "success": success,
                "status": result.status,
                "warning": result.warning or (" | ".join(warnings[-2:]) if warnings else ""),
                "solve_attempts": attempts,
                "residual_norm": result.residual_norm,
                "nfev": result.nfev,
                "failure_type": "",
                "failure_message": "",
            }
        )
        if trial is None:
            output.update({"G_pred_kgm2s": math.nan, "Pc_pred_Pa": math.nan, "error_pct": math.nan, "abs_error_pct": math.nan})
            return output
        output.update({f"trial_{key}": value for key, value in asdict(trial).items()})
        output.update({f"diag_{key}": value for key, value in diagnostics.items()})
        liquid0 = solver.properties.state_PT(case.P0, case.T0)
        mu0 = float(_Viscosity(1.0 / liquid0.v, case.T0))
        g_pred = float(trial.G)
        error = g_pred - row["G_exp_kgm2s"]
        dp_friction = float(trial.dp_f_l + trial.dp_f_tp)
        zeta_f_equiv = 2.0 * dp_friction / (g_pred * g_pred * liquid0.v)
        output.update(
            {
                "G_pred_kgm2s": g_pred,
                "Pc_pred_Pa": float(trial.Pc),
                "Re_inlet": g_pred * case.D / mu0,
                "mu0_Pas": mu0,
                "f_D_inlet": float(trial.f_D_inlet),
                "K_f_equiv_inlet_dynamic_head": zeta_f_equiv,
                "zeta_total_equiv": case.K_entry + zeta_f_equiv,
                "error_kgm2s": error,
                "error_pct": 100.0 * error / row["G_exp_kgm2s"],
                "abs_error_pct": 100.0 * abs(error) / row["G_exp_kgm2s"],
            }
        )
    except Exception as exc:
        output.update(
            {
                "success": False,
                "status": "EXCEPTION",
                "warning": "",
                "G_pred_kgm2s": math.nan,
                "Pc_pred_Pa": math.nan,
                "error_kgm2s": math.nan,
                "error_pct": math.nan,
                "abs_error_pct": math.nan,
                "failure_type": type(exc).__name__,
                "failure_message": str(exc),
            }
        )
    return output


def run_pool(records: list[dict[str, Any]], root: Path, key: str, workers: int) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=workers, initializer=worker_init, initargs=(str(root), key)) as pool:
        for index, result in enumerate(pool.map(solve_one, records, chunksize=2), start=1):
            results.append(result)
            if index % 20 == 0 or index == len(records):
                print(f"{key}: {index}/{len(records)}", flush=True)
    return results


def metrics(points: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for (phase, family, model), group in points.groupby(["phase", "model_family", "model"], sort=True):
        valid = group[group["success"].astype(bool) & group["G_pred_kgm2s"].notna()]
        residual = valid["G_pred_kgm2s"] - valid["G_exp_kgm2s"]
        relative = residual / valid["G_exp_kgm2s"]
        rows.append(
            {
                "phase": phase,
                "model_family": family,
                "model": model,
                "attempted": len(group),
                "converged": len(valid),
                "failed": len(group) - len(valid),
                "convergence_rate_pct": 100.0 * len(valid) / len(group),
                "MAPE_pct": 100.0 * relative.abs().mean() if len(valid) else math.nan,
                "Bias_pct": 100.0 * relative.mean() if len(valid) else math.nan,
                "Bias_kgm2s": residual.mean() if len(valid) else math.nan,
                "RMSE_kgm2s": math.sqrt(float(np.mean(residual**2))) if len(valid) else math.nan,
                "median_error_pct": 100.0 * relative.median() if len(valid) else math.nan,
            }
        )
    return pd.DataFrame(rows)


def plot_points(points: pd.DataFrame, path: Path, *, title: str) -> None:
    plt.style.use("seaborn-v0_8-whitegrid")
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.4), constrained_layout=True)
    colors = {"H0": "#3366CC", "H1": "#D95F02", "M07": "#7B3294", "M08": "#008C95"}
    markers = {"H0": "o", "H1": "s", "M07": "D", "M08": "^"}
    for ax, phase in zip(axes, ("I", "II")):
        subset = points[(points["phase"] == phase) & points["plot_success"]]
        values = pd.concat([subset["G_exp"], subset["G_pred"]]).dropna()
        lower, upper = float(values.min()), float(values.max())
        pad = 0.06 * (upper - lower)
        lower, upper = max(0.0, lower - pad), upper + pad
        ax.plot([lower, upper], [lower, upper], "k--", linewidth=1.2, label="1:1")
        for key in ("H0", "H1", "M07", "M08"):
            part = subset[subset["plot_model"] == key]
            if part.empty:
                continue
            ax.scatter(part["G_exp"], part["G_pred"], s=31, alpha=0.72, edgecolors="white", linewidths=0.4,
                       color=colors[key], marker=markers[key], label=key)
        ax.set(xlim=(lower, upper), ylim=(lower, upper), title=f"Phase {phase}")
        ax.set_xlabel(r"Experimental mass flux, $G_{exp}$ (kg m$^{-2}$ s$^{-1}$)")
        ax.set_ylabel(r"Predicted mass flux, $G_{pred}$ (kg m$^{-2}$ s$^{-1}$)")
        ax.set_aspect("equal", adjustable="box")
        ax.legend(frameon=True)
    fig.suptitle(title, fontsize=13)
    fig.savefig(path, dpi=240, bbox_inches="tight")
    plt.close(fig)


def markdown_table(frame: pd.DataFrame) -> str:
    if frame.empty:
        return "(no data)"
    columns = [str(column) for column in frame.columns]
    lines = ["| " + " | ".join(columns) + " |", "| " + " | ".join("---" for _ in columns) + " |"]
    for row in frame.itertuples(index=False, name=None):
        values: list[str] = []
        for value in row:
            if pd.isna(value):
                values.append("")
            elif isinstance(value, (float, np.floating)):
                values.append(f"{float(value):.6g}")
            else:
                values.append(str(value).replace("|", "\\|").replace("\n", " "))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def write_report(summary: pd.DataFrame, points: pd.DataFrame, path: Path, elapsed: float) -> None:
    lines = [
        "# EPRI NP-3395: models 07 and 08-2B-R prediction summary", "",
        "- M07: Ponset = 0.95 Psat(T0), root-fixed segmented hydraulic/onset model.",
        "- M08: 2B-R only, p = 2 and tau_star = 2.25 ms. 2B-E was not run.",
        "- K_entry = 1/0.61^2 - 1; Pb = 0.101325 MPa assumed; Phase I reported exit pressure was not used as Pb.",
        "- Phase II roughness = 5 um model value; variable area, turns, and blockage are not modeled.",
        f"- Elapsed time: {elapsed:.1f} s.", "", "## Metrics", "",
        markdown_table(summary), "", "## Status counts", "",
        markdown_table(points.groupby(["model_family", "phase", "status"], dropna=False).size().rename("n").reset_index()), "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8-sig")


def main() -> None:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(args.input)
    ready = raw["eval_ready"].astype(str).str.lower().eq("true")
    if len(raw) != 109 or int(ready.sum()) != 102:
        raise ValueError(f"Expected 109 total and 102 ready; got {len(raw)} and {int(ready.sum())}")
    records = standardized_records(raw)
    start = time.perf_counter()
    output = run_pool(records, args.root07, "M07", args.workers)
    output.extend(run_pool(records, args.root08, "M08", args.workers))
    points = pd.DataFrame(output)
    points.to_csv(args.output_dir / "EPRI_NP3395_M07_M08_2BR_predictions.csv", index=False, encoding="utf-8-sig")
    failures = points[~points["success"].astype(bool)]
    failures.to_csv(args.output_dir / "EPRI_NP3395_M07_M08_2BR_failures.csv", index=False, encoding="utf-8-sig")
    summary = metrics(points)
    summary.to_csv(args.output_dir / "EPRI_NP3395_M07_M08_2BR_metrics.csv", index=False, encoding="utf-8-sig")

    plot_new = points.rename(columns={"G_exp_kgm2s": "G_exp", "G_pred_kgm2s": "G_pred"}).copy()
    plot_new["plot_model"] = plot_new["model_family"]
    plot_new["plot_success"] = plot_new["success"].astype(bool)
    plot_points(plot_new, args.output_dir / "EPRI_NP3395_M07_M08_2BR_Gpred_vs_Gexp.png", title="EPRI NP-3395: models 07 and 08-2B-R")

    combined_metrics = summary.copy()
    if args.baseline_predictions is not None and args.baseline_predictions.exists():
        baseline = pd.read_csv(args.baseline_predictions)
        baseline = baseline[baseline["model"].isin(["H0", "H1"])].copy()
        base_plot = pd.DataFrame(
            {
                "source_id": baseline["source_id"], "phase": baseline["phase"],
                "plot_model": baseline["model"], "G_exp": baseline["Gexp_kg_m2_s"],
                "G_pred": baseline["Gpred_kg_m2_s"], "plot_success": baseline["status"].eq("converged"),
            }
        )
        new_plot = plot_new[["source_id", "phase", "plot_model", "G_exp", "G_pred", "plot_success"]]
        plot_points(pd.concat([base_plot, new_plot], ignore_index=True),
                    args.output_dir / "EPRI_NP3395_H0_H1_M07_M08_comparison.png",
                    title="EPRI NP-3395: H0/H1 versus onset and time-response models")
        base_rows: list[dict[str, Any]] = []
        for (phase, model), group in baseline.groupby(["phase", "model"]):
            valid = group[group["status"].eq("converged")]
            residual = valid["Gpred_kg_m2_s"] - valid["Gexp_kg_m2_s"]
            relative = residual / valid["Gexp_kg_m2_s"]
            base_rows.append({"phase": phase, "model_family": model, "model": model, "attempted": len(group),
                              "converged": len(valid), "failed": len(group)-len(valid),
                              "convergence_rate_pct":100*len(valid)/len(group), "MAPE_pct":100*relative.abs().mean(),
                              "Bias_pct":100*relative.mean(), "Bias_kgm2s":residual.mean(),
                              "RMSE_kgm2s":math.sqrt(float(np.mean(residual**2))), "median_error_pct":100*relative.median()})
        combined_metrics = pd.concat([pd.DataFrame(base_rows), summary], ignore_index=True)
        combined_metrics.to_csv(args.output_dir / "EPRI_NP3395_H0_H1_M07_M08_metrics.csv", index=False, encoding="utf-8-sig")

    elapsed = time.perf_counter() - start
    write_report(summary, points, args.output_dir / "EPRI_NP3395_M07_M08_2BR_summary.md", elapsed)
    manifest = {"rows_original":109,"rows_eval_ready":102,"prediction_rows":len(points),"failures":len(failures),
                "models":["M07_Ponset095_rootfix","M08_2BR_p2_tau2.25ms_rootfix"],"two_b_e_run":False,
                "tau_star_ms":2.25,"p":2.0,"onset_factor":0.95,"K_entry":K_ENTRY,"Pb_assumed_Pa":PB_PA}
    (args.output_dir / "EPRI_NP3395_M07_M08_2BR_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(summary.to_string(index=False))
    print(f"failures={len(failures)} elapsed_s={elapsed:.1f}")


if __name__ == "__main__":
    main()
