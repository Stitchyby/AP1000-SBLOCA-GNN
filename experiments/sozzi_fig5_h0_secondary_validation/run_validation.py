"""Frozen-H0 secondary validation of digitized Sozzi Fig. 5 data.

This script intentionally does not modify the H0/H1 implementation or the
frozen 679-point evaluation set. Model residuals create REVIEW flags only;
they are not used as an exclusion rule.
"""

from __future__ import annotations

import itertools
import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


PROJECT = Path(r"D:\TRANSFORM_Codex\HF\HF_M0_M1")
SOURCE = PROJECT / "experiments" / "sozzi_fig5_data_audit" / "sozzi_fig5_h0_liquid_candidates.csv"
FULL_SOURCE = PROJECT / "experiments" / "sozzi_fig5_data_audit" / "sozzi_fig5_point_audit.csv"
OUT = Path(__file__).resolve().parent

# Put the external HF project before the similarly named package in the current
# TRANSFORM checkout. This is the frozen H0 named by the research handoff.
sys.path.insert(0, str(PROJECT.parent))
from HF_M0_M1.m2_ehf_h1 import DarcyHydraulicModel  # noqa: E402
from HF_M0_M1.m2_ehf_henry1970 import Henry1970EHFSolver  # noqa: E402


P0 = 6.56e6
PB = 101325.0
D = 0.0127
ROUGHNESS_SENSITIVITY_M = 10.16e-6
H_CLOSE_TOL_JKG = 2109.0  # 3 px, based on the audited Fig. 5 x scale.
G_LARGE_SCATTER_FRAC = 0.10

CASES = {
    # The original test-tube roughness was unavailable. Darby et al.'s later
    # Nozzle-2 calculation explicitly assumed 0.01016 mm; use that independent
    # literature assumption as the primary case, not as a fit to Fig. 5.
    "baseline": {"epsilon": ROUGHNESS_SENSITIVITY_M, "length_col": "L_straight_m"},
    "smooth_pipe_sensitivity": {"epsilon": 0.0, "length_col": "L_straight_m"},
    "total_length_friction_sensitivity": {"epsilon": ROUGHNESS_SENSITIVITY_M, "length_col": "L_total_m"},
}


def solve_case(solver: Henry1970EHFSolver, row: pd.Series, case: dict[str, float | str]):
    hydraulic = DarcyHydraulicModel(
        D=D,
        L=float(row[str(case["length_col"])]),
        epsilon=float(case["epsilon"]),
        K_entry=0.0,
    )
    return solver.solve(
        P0,
        Pb=PB,
        D=D,
        L=float(row["L_total_m"]),
        entrance="smooth",
        h0=float(row["h0_digitized_Jkg"]),
        hydraulic_model=hydraulic,
    )


def add_case_columns(out: dict[str, object], prefix: str, result, g_exp: float) -> None:
    out.update(
        {
            f"G_H0_{prefix}_kgm2s": result.Gc,
            f"G_ratio_H0_over_exp_{prefix}": result.Gc / g_exp,
            f"error_pct_{prefix}": 100.0 * (result.Gc / g_exp - 1.0),
            f"Pc_H0_{prefix}_Pa": result.Pt,
            f"xE_H0_{prefix}": result.x_eq_t,
            f"xt_H0_{prefix}": result.x_t,
            f"N_H0_{prefix}": result.N,
            f"Re_H0_{prefix}": result.Re,
            f"fD_H0_{prefix}": result.f_D,
            f"zeta_friction_H0_{prefix}": result.zeta_friction,
            f"dp_hydraulic_H0_{prefix}_Pa": result.dp_hydraulic,
            f"root_count_H0_{prefix}": result.root_count,
            f"residual_H0_{prefix}": result.residual,
        }
    )


def robust_review_flags(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["log_exp_over_H0_baseline"] = np.log(
        df["G_exp_digitized_kgm2s"] / df["G_H0_baseline_kgm2s"]
    )
    df["geometry_log_residual_median"] = np.nan
    df["geometry_log_residual_MAD"] = np.nan
    df["geometry_robust_z"] = np.nan
    for geom, idx in df.groupby("geometry_id").groups.items():
        vals = df.loc[idx, "log_exp_over_H0_baseline"].to_numpy()
        med = float(np.median(vals))
        mad = float(np.median(np.abs(vals - med)))
        df.loc[idx, "geometry_log_residual_median"] = med
        df.loc[idx, "geometry_log_residual_MAD"] = mad
        if mad > 0:
            df.loc[idx, "geometry_robust_z"] = 0.67448975 * (vals - med) / mad
    df["model_residual_review_flag"] = df["geometry_robust_z"].abs() > 3.5
    return df


def close_pair_table(df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for geom, group in df.groupby("geometry_id"):
        group = group.reset_index(drop=True)
        for i, j in itertools.combinations(range(len(group)), 2):
            a, b = group.iloc[i], group.iloc[j]
            dh = abs(float(a.h0_digitized_Jkg) - float(b.h0_digitized_Jkg))
            if dh > H_CLOSE_TOL_JKG:
                continue
            gmean = 0.5 * (float(a.G_exp_digitized_kgm2s) + float(b.G_exp_digitized_kgm2s))
            dg_frac = abs(float(a.G_exp_digitized_kgm2s) - float(b.G_exp_digitized_kgm2s)) / gmean
            rows.append(
                {
                    "geometry_id": geom,
                    "run_id_1": a.run_id,
                    "run_id_2": b.run_id,
                    "delta_h0_Jkg": dh,
                    "G_exp_1_kgm2s": a.G_exp_digitized_kgm2s,
                    "G_exp_2_kgm2s": b.G_exp_digitized_kgm2s,
                    "relative_G_separation_pct": 100.0 * dg_frac,
                    "large_internal_scatter_review_flag": dg_frac > G_LARGE_SCATTER_FRAC,
                    "interpretation": (
                        "REVIEW_SOURCE_OR_POINTWISE_CONDITIONS"
                        if dg_frac > G_LARGE_SCATTER_FRAC
                        else "WITHIN_10_PERCENT"
                    ),
                }
            )
    return pd.DataFrame(rows).sort_values(
        ["large_internal_scatter_review_flag", "relative_G_separation_pct"],
        ascending=[False, False],
    )


def geometry_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for geom, g in df.groupby("geometry_id"):
        row: dict[str, object] = {
            "geometry_id": geom,
            "L_over_D_total": g.L_over_D_total.iloc[0],
            "L_total_m": g.L_total_m.iloc[0],
            "L_straight_m": g.L_straight_m.iloc[0],
            "n_liquid_candidates": len(g),
            "h0_min_Jkg": g.h0_digitized_Jkg.min(),
            "h0_max_Jkg": g.h0_digitized_Jkg.max(),
            "subcooling_min_K": g.subcooling_reconstructed_K.min(),
            "subcooling_max_K": g.subcooling_reconstructed_K.max(),
            "model_residual_review_count": int(g.model_residual_review_flag.sum()),
        }
        for prefix in CASES:
            err = g[f"error_pct_{prefix}"].to_numpy()
            row[f"MAPE_pct_{prefix}"] = float(np.mean(np.abs(err)))
            row[f"Bias_pct_{prefix}"] = float(np.mean(err))
            row[f"Median_error_pct_{prefix}"] = float(np.median(err))
            row[f"RMSE_pct_{prefix}"] = float(np.sqrt(np.mean(err**2)))
        rows.append(row)
    return pd.DataFrame(rows).sort_values("L_over_D_total")


def prediction_curves(solver: Henry1970EHFSolver, df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for geom, g in df.groupby("geometry_id"):
        template = g.iloc[0].copy()
        h_grid = np.linspace(g.h0_digitized_Jkg.min(), g.h0_digitized_Jkg.max(), 36)
        for h0 in h_grid:
            template["h0_digitized_Jkg"] = h0
            try:
                r = solve_case(solver, template, CASES["baseline"])
            except Exception:
                continue
            rows.append(
                {
                    "geometry_id": geom,
                    "L_over_D_total": template.L_over_D_total,
                    "h0_Jkg": h0,
                    "G_H0_baseline_kgm2s": r.Gc,
                }
            )
    return pd.DataFrame(rows)


def common_h_comparison(solver: Henry1970EHFSolver, df: pd.DataFrame) -> pd.DataFrame:
    common_low = max(g.h0_digitized_Jkg.min() for _, g in df.groupby("geometry_id"))
    common_high = min(g.h0_digitized_Jkg.max() for _, g in df.groupby("geometry_id"))
    h_ref = 0.5 * (common_low + common_high)
    rows = []
    for geom, g in df.groupby("geometry_id"):
        template = g.iloc[0].copy()
        template["h0_digitized_Jkg"] = h_ref
        r = solve_case(solver, template, CASES["baseline"])
        nearest_idx = (g.h0_digitized_Jkg - h_ref).abs().idxmin()
        nearest = g.loc[nearest_idx]
        rows.append(
            {
                "geometry_id": geom,
                "L_over_D_total": template.L_over_D_total,
                "h_common_low_Jkg": common_low,
                "h_common_high_Jkg": common_high,
                "h_reference_Jkg": h_ref,
                "G_H0_at_reference_kgm2s": r.Gc,
                "nearest_run_id": nearest.run_id,
                "nearest_h0_Jkg": nearest.h0_digitized_Jkg,
                "nearest_G_exp_kgm2s": nearest.G_exp_digitized_kgm2s,
                "nearest_delta_h_Jkg": abs(nearest.h0_digitized_Jkg - h_ref),
            }
        )
    return pd.DataFrame(rows).sort_values("L_over_D_total")


def build_decision_table(points: pd.DataFrame, pairs: pd.DataFrame) -> pd.DataFrame:
    """Assign scope/review labels using domain and internal-consistency evidence.

    H0 residual size is deliberately never used to mark a point for deletion.
    """
    full = pd.read_csv(FULL_SOURCE)
    result_cols = [
        "run_id", "G_H0_baseline_kgm2s", "error_pct_baseline",
        "geometry_robust_z", "model_residual_review_flag",
    ]
    full = full.merge(points[result_cols], on="run_id", how="left", validate="one_to_one")
    bad_pairs = pairs[pairs.large_internal_scatter_review_flag]
    scatter_ids = set(bad_pairs.run_id_1) | set(bad_pairs.run_id_2)
    full["internal_scatter_review_flag"] = full.run_id.isin(scatter_ids)

    statuses, reasons = [], []
    for row in full.itertuples():
        if not bool(row.H0_liquid_branch_eligible):
            status = "HOLD_OUTSIDE_H0_LIQUID_BRANCH"
            reason = "h0 is at/above saturated-liquid enthalpy at nominal P0; retain for a two-phase-inlet model"
        elif bool(row.near_saturation_sensitivity_flag):
            status = "REVIEW_NEAR_SATURATION"
            reason = "reconstructed subcooling is below 2 K; branch classification is sensitive to digitization and nominal P0"
        elif bool(row.internal_scatter_review_flag):
            status = "REVIEW_INTERNAL_SCATTER"
            reason = "same-geometry pair within 2.109 kJ/kg differs by more than 10% in G; pointwise source conditions are needed"
        elif bool(row.model_residual_review_flag):
            status = "REVIEW_MODEL_RESIDUAL_ONLY"
            reason = "large within-geometry robust residual; review only, never exclude from H0 error alone"
        else:
            status = "KEEP_SECONDARY_VALIDATION"
            reason = "within H0 liquid domain and no independent internal-scatter flag"
        statuses.append(status)
        reasons.append(reason)
    full["recommended_status"] = statuses
    full["status_reason"] = reasons
    full["delete_based_on_current_evidence"] = False
    return full


def make_plots(df: pd.DataFrame, curves: pd.DataFrame, summary: pd.DataFrame) -> None:
    plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.25})
    geoms = summary.geometry_id.tolist()
    colors = plt.cm.viridis(np.linspace(0.1, 0.9, len(geoms)))
    color_by_geom = dict(zip(geoms, colors))

    fig, axes = plt.subplots(2, 3, figsize=(13.2, 7.8), constrained_layout=True)
    for ax, geom in zip(axes.flat, geoms):
        g = df[df.geometry_id == geom]
        c = curves[curves.geometry_id == geom]
        flagged = g.model_residual_review_flag
        ax.scatter(g.h0_digitized_Jkg / 1e6, g.G_exp_digitized_kgm2s / 1e3,
                   s=28, facecolors="none", edgecolors=color_by_geom[geom], label="digitized exp")
        ax.plot(c.h0_Jkg / 1e6, c.G_H0_baseline_kgm2s / 1e3,
                color=color_by_geom[geom], lw=2, label="frozen H0")
        if flagged.any():
            ax.scatter(g.loc[flagged, "h0_digitized_Jkg"] / 1e6,
                       g.loc[flagged, "G_exp_digitized_kgm2s"] / 1e3,
                       marker="x", color="crimson", s=45, label="residual review")
        ld = g.L_over_D_total.iloc[0]
        ax.set_title(f"L/D={ld:g}, n={len(g)}")
        ax.set_xlabel("h0 (MJ/kg)")
        ax.set_ylabel("G (10³ kg m⁻² s⁻¹)")
        ax.legend(fontsize=7)
    axes.flat[-1].axis("off")
    fig.suptitle("Sozzi Fig. 5 liquid candidates: experiment vs frozen Henry + hydraulic loss")
    fig.savefig(OUT / "h0_prediction_by_geometry.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9.2, 5.3), constrained_layout=True)
    for geom in geoms:
        g = df[df.geometry_id == geom]
        ax.scatter(g.h0_digitized_Jkg / 1e6, g.error_pct_baseline, s=26,
                   color=color_by_geom[geom], label=f"L/D={g.L_over_D_total.iloc[0]:g}")
    ax.axhline(0, color="black", lw=1)
    ax.set_xlabel("h0 (MJ/kg)")
    ax.set_ylabel("H0 error, 100(G_H0/G_exp - 1) (%)")
    ax.set_title("Residual structure (not an exclusion criterion)")
    ax.legend(ncol=3, fontsize=8)
    fig.savefig(OUT / "h0_residuals.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.7, 5.0), constrained_layout=True)
    x = np.arange(len(summary))
    width = 0.25
    for k, prefix in enumerate(CASES):
        ax.bar(x + (k - 1) * width, summary[f"Bias_pct_{prefix}"], width,
               label=prefix.replace("_", " "))
    ax.axhline(0, color="black", lw=1)
    ax.set_xticks(x, [f"L/D={v:g}" for v in summary.L_over_D_total])
    ax.set_ylabel("Bias (%)")
    ax.set_title("Geometry-level bias and hydraulic assumptions")
    ax.legend(fontsize=8)
    fig.savefig(OUT / "geometry_bias_sensitivity.png", dpi=180)
    plt.close(fig)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    source = pd.read_csv(SOURCE)
    solver = Henry1970EHFSolver()
    rows = []
    for _, row in source.iterrows():
        out = row.to_dict()
        g_exp = float(row.G_exp_digitized_kgm2s)
        baseline_result = None
        for prefix, case in CASES.items():
            result = solve_case(solver, row, case)
            add_case_columns(out, prefix, result, g_exp)
            if prefix == "baseline":
                baseline_result = result
        assert baseline_result is not None
        rho_in = 1.0 / baseline_result.vf0
        out["rho_in_H0_kgm3"] = rho_in
        out["tau_H0_total_s"] = float(row.L_total_m) * rho_in / baseline_result.Gc
        out["tau_exp_total_s_diagnostic_only"] = float(row.L_total_m) * rho_in / g_exp
        rows.append(out)

    points = robust_review_flags(pd.DataFrame(rows))
    pairs = close_pair_table(points)
    summary = geometry_summary(points)
    curves = prediction_curves(solver, points)
    common = common_h_comparison(solver, points)
    decisions = build_decision_table(points, pairs)

    points.to_csv(OUT / "sozzi_fig5_h0_point_results.csv", index=False)
    pairs.to_csv(OUT / "sozzi_fig5_close_h_pairs.csv", index=False)
    summary.to_csv(OUT / "sozzi_fig5_h0_geometry_summary.csv", index=False)
    curves.to_csv(OUT / "sozzi_fig5_h0_prediction_curves.csv", index=False)
    common.to_csv(OUT / "sozzi_fig5_common_h_comparison.csv", index=False)
    decisions.to_csv(OUT / "sozzi_fig5_point_review_decisions.csv", index=False)
    make_plots(points, curves, summary)

    print(summary.to_string(index=False))
    print("\nReview points:", int(points.model_residual_review_flag.sum()))
    print("Close-h pairs:", len(pairs))
    print("Large-scatter close-h pairs:", int(pairs.large_internal_scatter_review_flag.sum()))
    print("\nRecommended status counts:\n", decisions.recommended_status.value_counts().to_string())
    print("\nCommon-h comparison:\n", common.to_string(index=False))


if __name__ == "__main__":
    main()
