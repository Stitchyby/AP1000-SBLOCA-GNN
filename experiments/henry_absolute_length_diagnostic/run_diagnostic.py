"""Frozen-H0/H1 absolute-length and nominal-residence-time diagnostic.

This script never solves a critical-flow point.  It reuses the frozen 679-point
H0/H1 exports and evaluates only the inlet liquid state needed for density.
"""

from __future__ import annotations

from itertools import combinations
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import pearsonr, rankdata, spearmanr


HERE = Path(__file__).resolve().parent
PLOTS = HERE / "plots"
HF_ROOT = Path(r"D:\TRANSFORM_Codex\HF")
H1_DIR = HF_ROOT / "HF_M0_M1" / "experiments" / "henry_h1_derivative_ab"
META_CSV = HF_ROOT / "HF_M0_M1" / "results" / "m2_h1r" / "M2H1R_all_points.csv"
L3_SOURCE = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\HF_validation"
    r"\L3_1_manual_redigitized_uniform_dataset_2026-10-11"
    r"\L3_1_manual_complete_23_99s_1s.csv"
)

FACILITY_LABEL = {
    "PARK": "Park",
    "MARVIKEN": "Marviken",
    "SOZZI_SUTHERLAND": "Sozzi Nozzle 3",
    "LOFT_L3-1": "LOFT L3-1",
}
COLORS = {
    "PARK": "#1f77b4",
    "MARVIKEN": "#d62728",
    "SOZZI_SUTHERLAND": "#2ca02c",
    "LOFT_L3-1": "#9467bd",
}


def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    h1 = pd.read_csv(H1_DIR / "H1_pointwise_predictions.csv")
    h0 = pd.read_csv(H1_DIR / "H0_critical_term_diagnostics.csv")
    meta = pd.read_csv(META_CSV)
    if len(h1) != 679 or len(h0) != 679:
        raise RuntimeError(f"expected 679 frozen points, got H1={len(h1)}, H0={len(h0)}")
    for frame, name in ((h1, "H1"), (h0, "H0")):
        if frame.duplicated(["source", "run_id"]).any():
            raise RuntimeError(f"duplicate source/run_id in {name}")
    return h1, h0, meta


def compute_inlet_density(df: pd.DataFrame) -> pd.DataFrame:
    sys.path.insert(0, str(HF_ROOT))
    from HF_M0_M1.m2_ehf_henry1970 import Henry1970EHFSolver

    solver = Henry1970EHFSolver()
    rho: list[float] = []
    basis: list[str] = []
    for row in df.itertuples(index=False):
        mode = str(row.input_mode).upper() if pd.notna(row.input_mode) else ""
        if "T0" in mode and pd.notna(row.T0_K):
            liquid = solver._upstream_liquid(float(row.P0_Pa), float(row.T0_K), None)
            basis.append("IAPWS97_FROM_FROZEN_P0_T0")
        elif pd.notna(row.h0_Jkg):
            liquid = solver._upstream_liquid(float(row.P0_Pa), None, float(row.h0_Jkg))
            basis.append("IAPWS97_FROM_FROZEN_P0_H0")
        elif pd.notna(row.T0_K):
            liquid = solver._upstream_liquid(float(row.P0_Pa), float(row.T0_K), None)
            basis.append("IAPWS97_FROM_FROZEN_P0_T0_FALLBACK")
        else:
            raise RuntimeError(f"no inlet state for {row.source}/{row.run_id}")
        rho.append(1.0 / liquid.v)
    out = df.copy()
    out["rho_l0_model_kgm3"] = rho
    out["rho_l0_basis"] = basis
    return out


def build_pointwise() -> pd.DataFrame:
    h1, h0, meta = load_inputs()
    # H1 export already carries the H0 critical terms and pressure components.
    # Merge only fields that are absent there, plus independent equality checks.
    h0_keep = [
        "source", "geometry_id", "run_id", "F_H", "dxE_dPt", "Pt_Pa",
        "Gc_kgm2s", "K_entry", "f_D", "zeta_h", "status", "warning",
    ]
    h0r = h0[h0_keep].rename(columns={
        "F_H": "F_H_H0", "dxE_dPt": "dxE_dPt_H0",
        "Pt_Pa": "Pc_H0_check_Pa", "Gc_kgm2s": "G_H0_check_kgm2s",
        "K_entry": "K_entry_H0",
        "f_D": "f_D_H0", "zeta_h": "zeta_h_H0",
        "status": "status_H0", "warning": "warning_H0",
    })
    point = h1.merge(h0r, on=["source", "geometry_id", "run_id"], how="left", validate="one_to_one")

    meta_cols = [
        "source", "geometry_id", "run_id", "source_dataset", "h0_Jkg",
        "data_grade", "data_provenance", "input_mode", "source_file",
        "source_warning", "hydraulic_loss_basis", "hydraulic_model_kind",
        "hydraulic_selection_rule", "epsilon_m", "epsilon_over_D",
        "epsilon_method", "K_fixed", "K_method", "validation_class",
    ]
    point = point.merge(meta[meta_cols], on=["source", "geometry_id", "run_id"], how="left", validate="one_to_one")
    l3 = point["source"].eq("LOFT_L3-1")
    point.loc[l3, "source_dataset"] = "LOFT L3-1 early transient, manually redigitized uniform 1 s series"
    point.loc[l3, "data_grade"] = "MANUAL_REDIGITIZED_INSTRUMENT_RECONSTRUCTION"
    point.loc[l3, "data_provenance"] = "Manual reconstruction from early L3-1 instrumentation record; retain original uncertainty caveat"
    point.loc[l3, "input_mode"] = "P0_T0_LIQUID"
    point.loc[l3, "source_file"] = str(L3_SOURCE)
    point.loc[l3, "source_warning"] = "EARLY_TRANSIENT_INSTRUMENT_RECONSTRUCTION; MAIN_DOMAIN_23_TO_43_S"
    point.loc[l3, "hydraulic_loss_basis"] = "K_PLUS_TRIAL_DARCY_FRICTION"
    point.loc[l3, "hydraulic_model_kind"] = "K_PLUS_FD_L_OVER_D"
    point.loc[l3, "hydraulic_selection_rule"] = "FROZEN_L3_VALIDATION_INPUT"
    point.loc[l3, "epsilon_m"] = 25e-6
    point.loc[l3, "epsilon_over_D"] = 25e-6 / point.loc[l3, "D_m"]
    point.loc[l3, "epsilon_method"] = "FROZEN_L3_VALIDATION_INPUT"
    point.loc[l3, "K_fixed"] = 0.15
    point.loc[l3, "K_method"] = "FROZEN_L3_VALIDATION_INPUT"
    point.loc[l3, "validation_class"] = "L3_EARLY_TRANSIENT_DIAGNOSTIC"

    point["Facility"] = point["source"].map(FACILITY_LABEL)
    point["Pc_H0_Pa"] = point["Pt_H0_Pa"]
    point["residual_H0_Pa"] = point["residual_reconstructed_H0_Pa"]
    point["relative_error_H0_fraction"] = point["error_H0_pct"] / 100.0
    point["absolute_error_H0_pct"] = point["error_H0_pct"].abs()
    point["G_H1_over_H0"] = point["G_H1_kgm2s"] / point["G_H0_kgm2s"]
    point["Pc_H1_minus_H0_Pa"] = point["Pt_H1_Pa"] - point["Pt_H0_Pa"]
    point["Pc_H1_minus_H0_pct_of_H0"] = 100.0 * point["Pc_H1_minus_H0_Pa"] / point["Pt_H0_Pa"]
    point["H1_branch_jump_or_multiroot"] = point["root_count_H1"].fillna(0).gt(1)
    point["H1_branch_note"] = np.where(
        point["H1_branch_jump_or_multiroot"],
        "MULTIROOT_SENSITIVITY; selected frozen H1 branch",
        "SINGLE_ROOT",
    )

    point = compute_inlet_density(point)
    point["rho_in_tau_exp_kgm3"] = point["rho_l0_model_kgm3"]
    point["rho_exp_measured_kgm3"] = np.nan
    point["rho_model_minus_measured_kgm3"] = np.nan
    point["rho_exp_measurement_available"] = False
    point["rho_tau_exp_basis_note"] = (
        "No independent measured inlet density in frozen evaluation export; uses the same "
        "IAPWS-97 inlet liquid density as tau_H0. Difference to measured density is unavailable."
    )
    point["tau_H0_s"] = point["L_m"] * point["rho_l0_model_kgm3"] / point["G_H0_kgm2s"]
    point["tau_H0_ms"] = 1000.0 * point["tau_H0_s"]
    point["tau_exp_s"] = point["L_m"] * point["rho_in_tau_exp_kgm3"] / point["G_exp_kgm2s"]
    point["tau_exp_ms"] = 1000.0 * point["tau_exp_s"]
    point["u_H0_nominal_ms"] = point["G_H0_kgm2s"] / point["rho_l0_model_kgm3"]
    point["u_exp_nominal_ms"] = point["G_exp_kgm2s"] / point["rho_in_tau_exp_kgm3"]
    point["dPdz_H0_nominal_Pa_per_m"] = (point["P0_Pa"] - point["Pt_H0_Pa"]) / point["L_m"]
    point["dPdt_H0_nominal_Pa_per_s"] = (point["P0_Pa"] - point["Pt_H0_Pa"]) / point["tau_H0_s"]
    point["dP_rate_note"] = "Whole-length nominal averages; not a measured local pressure history"

    if not np.allclose(point["G_H0_kgm2s"], point["G_H0_check_kgm2s"], rtol=1e-11, atol=1e-8):
        raise RuntimeError("H0 flux mismatch between frozen exports")
    if not np.allclose(point["Pt_H0_Pa"], point["Pc_H0_check_Pa"], rtol=1e-11, atol=1e-6):
        raise RuntimeError("H0 pressure mismatch between frozen exports")
    if point["rho_l0_model_kgm3"].isna().any() or (point["tau_H0_s"] <= 0).any():
        raise RuntimeError("invalid inlet density or residence time")
    return point


def q10(s: pd.Series) -> float:
    return float(s.quantile(0.10))


def q90(s: pd.Series) -> float:
    return float(s.quantile(0.90))


def summarize(point: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    agg = point.groupby(group_cols, dropna=False).agg(
        n_points=("run_id", "size"),
        D_m=("D_m", "median"), L_m=("L_m", "median"),
        L_over_D=("L_over_D", "median"), entrance=("entrance", "first"),
        P0_min_MPa=("P0_Pa", lambda x: x.min() / 1e6),
        P0_median_MPa=("P0_Pa", lambda x: x.median() / 1e6),
        P0_max_MPa=("P0_Pa", lambda x: x.max() / 1e6),
        subcooling_min_K=("subcooling_K", "min"),
        subcooling_median_K=("subcooling_K", "median"),
        subcooling_max_K=("subcooling_K", "max"),
        G_exp_median_kgm2s=("G_exp_kgm2s", "median"),
        G_H0_median_kgm2s=("G_H0_kgm2s", "median"),
        u_H0_median_ms=("u_H0_nominal_ms", "median"),
        tau_H0_min_ms=("tau_H0_ms", "min"),
        tau_H0_q10_ms=("tau_H0_ms", q10),
        tau_H0_median_ms=("tau_H0_ms", "median"),
        tau_H0_q90_ms=("tau_H0_ms", q90),
        tau_H0_max_ms=("tau_H0_ms", "max"),
        tau_exp_min_ms=("tau_exp_ms", "min"),
        tau_exp_q10_ms=("tau_exp_ms", q10),
        tau_exp_median_ms=("tau_exp_ms", "median"),
        tau_exp_q90_ms=("tau_exp_ms", q90),
        tau_exp_max_ms=("tau_exp_ms", "max"),
        H0_MAPE_pct=("absolute_error_H0_pct", "mean"),
        H0_Bias_pct=("error_H0_pct", "mean"),
        H0_error_median_pct=("error_H0_pct", "median"),
        H1_over_H0_median=("G_H1_over_H0", "median"),
        H1_multiroot_points=("H1_branch_jump_or_multiroot", "sum"),
        dPdt_H0_median_MPa_per_s=("dPdt_H0_nominal_Pa_per_s", lambda x: x.median() / 1e6),
        dPdz_H0_median_MPa_per_m=("dPdz_H0_nominal_Pa_per_m", lambda x: x.median() / 1e6),
    ).reset_index()
    return agg


def corr_pair(x: pd.Series, y: pd.Series) -> tuple[int, float, float]:
    valid = x.notna() & y.notna() & np.isfinite(x) & np.isfinite(y)
    xv, yv = x[valid].to_numpy(float), y[valid].to_numpy(float)
    if len(xv) < 3 or np.ptp(xv) == 0 or np.ptp(yv) == 0:
        return len(xv), np.nan, np.nan
    return len(xv), float(pearsonr(xv, yv).statistic), float(spearmanr(xv, yv).statistic)


def residualize(values: pd.Series, controls: pd.DataFrame, rank: bool = False) -> np.ndarray:
    y = values.to_numpy(float)
    c = controls.to_numpy(float)
    if rank:
        y = rankdata(y)
        c = np.column_stack([rankdata(c[:, i]) for i in range(c.shape[1])])
    design = np.column_stack([np.ones(len(y)), c])
    return y - design @ np.linalg.lstsq(design, y, rcond=None)[0]


def correlation_table(point: pd.DataFrame, geom: pd.DataFrame) -> pd.DataFrame:
    p = point.assign(
        log10_L_m=np.log10(point["L_m"]),
        log10_L_over_D=np.log10(point["L_over_D"]),
        log10_tau_H0_ms=np.log10(point["tau_H0_ms"]),
        log10_tau_exp_ms=np.log10(point["tau_exp_ms"]),
        log10_D_m=np.log10(point["D_m"]),
        log10_dPdt_H0=np.log10(point["dPdt_H0_nominal_Pa_per_s"]),
        log10_dPdz_H0=np.log10(point["dPdz_H0_nominal_Pa_per_m"]),
        P0_MPa=point["P0_Pa"] / 1e6,
    )
    g = geom.assign(
        log10_L_m=np.log10(geom["L_m"]),
        log10_L_over_D=np.log10(geom["L_over_D"]),
        log10_tau_H0_ms=np.log10(geom["tau_H0_median_ms"]),
        log10_tau_exp_ms=np.log10(geom["tau_exp_median_ms"]),
        log10_D_m=np.log10(geom["D_m"]),
        log10_dPdt_H0=np.log10(geom["dPdt_H0_median_MPa_per_s"]),
        log10_dPdz_H0=np.log10(geom["dPdz_H0_median_MPa_per_m"]),
    )
    predictors = [
        "log10_L_m", "log10_L_over_D", "log10_tau_H0_ms",
        "log10_tau_exp_ms", "log10_D_m", "P0_MPa", "subcooling_K",
        "log10_dPdt_H0", "log10_dPdz_H0",
    ]
    rows: list[dict[str, object]] = []

    def add(scope: str, frame: pd.DataFrame, outcomes: list[str], facility: str = "ALL") -> None:
        for outcome in outcomes:
            for predictor in predictors:
                if predictor not in frame.columns:
                    continue
                n, pearson, spearman = corr_pair(frame[predictor], frame[outcome])
                rows.append({
                    "analysis_level": scope, "facility": facility,
                    "outcome": outcome, "predictor": predictor, "n": n,
                    "pearson_r": pearson, "spearman_rho": spearman,
                    "independence_note": (
                        "Point rows are repeated conditions within geometry; do not treat n as independent length experiments"
                        if scope.startswith("point") else
                        "Geometry is the primary independent unit; small-n exploratory statistic"
                    ),
                })

    add("point_all", p, ["error_H0_pct", "absolute_error_H0_pct"])
    for source, frame in p.groupby("source"):
        add("point_within_facility", frame, ["error_H0_pct", "absolute_error_H0_pct"], source)
    add("geometry_all", g, ["H0_Bias_pct", "H0_MAPE_pct"])
    for source, frame in g.groupby("source"):
        add("geometry_within_facility", frame, ["H0_Bias_pct", "H0_MAPE_pct"], source)

    # Facility-centered geometry correlations remove facility-level intercepts.
    # Only Park and Marviken contribute because the other facilities have one geometry.
    multi = g[g.groupby("source")["source"].transform("size") > 1].copy()
    for outcome in ["H0_Bias_pct", "H0_MAPE_pct"]:
        for predictor in predictors:
            if predictor not in multi.columns:
                continue
            x = multi[predictor] - multi.groupby("source")[predictor].transform("mean")
            y = multi[outcome] - multi.groupby("source")[outcome].transform("mean")
            n, pearson, spearman = corr_pair(x, y)
            rows.append({
                "analysis_level": "geometry_facility_centered",
                "facility": "PARK_PLUS_MARVIKEN", "outcome": outcome,
                "predictor": predictor, "n": n, "pearson_r": pearson,
                "spearman_rho": spearman,
                "independence_note": "Geometry-level, facility means removed; Park and Marviken only (11 geometries)",
            })

    # Leave-one-facility-out values expose leverage from a single facility.
    for left_out in sorted(g["source"].unique()):
        frame = g[g["source"] != left_out]
        add("geometry_leave_one_facility_out", frame, ["H0_Bias_pct", "H0_MAPE_pct"], f"EXCLUDE_{left_out}")

    controls = g[["P0_median_MPa", "subcooling_median_K"]]
    for outcome in ["H0_Bias_pct", "H0_MAPE_pct"]:
        for predictor in ["log10_L_m", "log10_L_over_D", "log10_tau_H0_ms", "log10_tau_exp_ms", "log10_D_m", "log10_dPdt_H0", "log10_dPdz_H0"]:
            valid = g[[outcome, predictor, "P0_median_MPa", "subcooling_median_K"]].dropna()
            if len(valid) < 6:
                continue
            rx = residualize(valid[predictor], valid[["P0_median_MPa", "subcooling_median_K"]])
            ry = residualize(valid[outcome], valid[["P0_median_MPa", "subcooling_median_K"]])
            rrx = residualize(valid[predictor], valid[["P0_median_MPa", "subcooling_median_K"]], rank=True)
            rry = residualize(valid[outcome], valid[["P0_median_MPa", "subcooling_median_K"]], rank=True)
            rows.append({
                "analysis_level": "geometry_partial_P0_subcooling",
                "facility": "ALL", "outcome": outcome, "predictor": predictor,
                "n": len(valid), "pearson_r": float(pearsonr(rx, ry).statistic),
                "spearman_rho": float(pearsonr(rrx, rry).statistic),
                "independence_note": "Exploratory partial correlation; 13 geometries only, controls P0 median and subcooling median",
            })
    return pd.DataFrame(rows)


def overlap_width(lo_a: float, hi_a: float, lo_b: float, hi_b: float) -> float:
    return max(0.0, min(hi_a, hi_b) - max(lo_a, lo_b))


def matched_pairs(point: pd.DataFrame, geom: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for ia, ib in combinations(range(len(geom)), 2):
        a, b = geom.iloc[ia], geom.iloc[ib]
        if a["source"] == b["source"] and a["geometry_id"] == b["geometry_id"]:
            continue
        ld_rel = abs(a["L_over_D"] - b["L_over_D"]) / ((a["L_over_D"] + b["L_over_D"]) / 2)
        l_rel = abs(a["L_m"] - b["L_m"]) / ((a["L_m"] + b["L_m"]) / 2)
        l_ratio = max(a["L_m"], b["L_m"]) / min(a["L_m"], b["L_m"])
        ld_ratio = max(a["L_over_D"], b["L_over_D"]) / min(a["L_over_D"], b["L_over_D"])
        near_ld = ld_rel <= 0.15 and l_ratio >= 2.0
        near_l = l_rel <= 0.20 and ld_ratio >= 1.5
        if not (near_ld or near_l):
            continue
        p_overlap = overlap_width(a["P0_min_MPa"], a["P0_max_MPa"], b["P0_min_MPa"], b["P0_max_MPa"])
        s_overlap = overlap_width(a["subcooling_min_K"], a["subcooling_max_K"], b["subcooling_min_K"], b["subcooling_max_K"])
        p_lo, p_hi = max(a["P0_min_MPa"], b["P0_min_MPa"]), min(a["P0_max_MPa"], b["P0_max_MPa"])
        s_lo, s_hi = max(a["subcooling_min_K"], b["subcooling_min_K"]), min(a["subcooling_max_K"], b["subcooling_max_K"])
        subsets = []
        for z in (a, b):
            f = point[(point["source"] == z["source"]) & (point["geometry_id"] == z["geometry_id"])]
            if p_overlap > 0 and s_overlap > 0:
                f = f[(f["P0_Pa"] / 1e6 >= p_lo) & (f["P0_Pa"] / 1e6 <= p_hi) &
                      (f["subcooling_K"] >= s_lo) & (f["subcooling_K"] <= s_hi)]
            else:
                f = f.iloc[0:0]
            subsets.append(f)
        rows.append({
            "comparison_type": "similar_LD_different_L" if near_ld else "similar_L_different_LD",
            "facility_a": a["source"], "geometry_a": a["geometry_id"],
            "facility_b": b["source"], "geometry_b": b["geometry_id"],
            "L_a_m": a["L_m"], "L_b_m": b["L_m"], "L_ratio_max_min": l_ratio,
            "LD_a": a["L_over_D"], "LD_b": b["L_over_D"], "LD_ratio_max_min": ld_ratio,
            "tau_H0_a_median_ms": a["tau_H0_median_ms"], "tau_H0_b_median_ms": b["tau_H0_median_ms"],
            "H0_MAPE_a_pct": a["H0_MAPE_pct"], "H0_MAPE_b_pct": b["H0_MAPE_pct"],
            "H0_Bias_a_pct": a["H0_Bias_pct"], "H0_Bias_b_pct": b["H0_Bias_pct"],
            "P0_overlap_width_MPa": p_overlap, "subcooling_overlap_width_K": s_overlap,
            "joint_overlap_available": bool(p_overlap > 0 and s_overlap > 0),
            "joint_overlap_n_a": len(subsets[0]), "joint_overlap_n_b": len(subsets[1]),
            "joint_overlap_MAPE_a_pct": subsets[0]["absolute_error_H0_pct"].mean() if len(subsets[0]) else np.nan,
            "joint_overlap_MAPE_b_pct": subsets[1]["absolute_error_H0_pct"].mean() if len(subsets[1]) else np.nan,
            "joint_overlap_Bias_a_pct": subsets[0]["error_H0_pct"].mean() if len(subsets[0]) else np.nan,
            "joint_overlap_Bias_b_pct": subsets[1]["error_H0_pct"].mean() if len(subsets[1]) else np.nan,
            "interpretation_limit": "Matched on broad P0/subcool ranges only; D, inlet geometry and measurement method can remain confounded",
        })
    return pd.DataFrame(rows)


def fauske_reference_table(geom: pd.DataFrame) -> pd.DataFrame:
    category = np.select(
        [geom["L_m"] < 0.1 - 1e-9, np.isclose(geom["L_m"], 0.1, atol=1e-9)],
        ["L_below_0.1m", "L_equal_0.1m"], default="L_above_0.1m",
    )
    work = geom.assign(fauske_length_category=category)
    return work.groupby("fauske_length_category").agg(
        n_geometries=("geometry_id", "size"),
        n_points=("n_points", "sum"),
        L_min_m=("L_m", "min"), L_max_m=("L_m", "max"),
        geometry_MAPE_median_pct=("H0_MAPE_pct", "median"),
        geometry_Bias_median_pct=("H0_Bias_pct", "median"),
        tau_H0_geometry_median_ms=("tau_H0_median_ms", "median"),
    ).reset_index()


def scatter_with_groups(ax, point: pd.DataFrame, geom: pd.DataFrame, x: str, y: str,
                        xlabel: str, ylabel: str, logx: bool = True, ref_01: bool = False) -> None:
    for source, frame in point.groupby("source"):
        ax.scatter(frame[x], frame[y], s=11, alpha=0.16, color=COLORS[source], label=FACILITY_LABEL[source])
    gy = "H0_Bias_pct" if y == "error_H0_pct" else "H0_MAPE_pct"
    gx = {"L_m": "L_m", "L_over_D": "L_over_D", "tau_H0_ms": "tau_H0_median_ms", "tau_exp_ms": "tau_exp_median_ms"}[x]
    for source, frame in geom.groupby("source"):
        ax.scatter(frame[gx], frame[gy], s=35 + frame["n_points"] * 0.25, facecolors="white",
                   edgecolors=COLORS[source], linewidths=1.5, zorder=4)
        for row in frame.itertuples(index=False):
            ax.annotate(f"{row.geometry_id}\nn={row.n_points}", (getattr(row, gx), getattr(row, gy)),
                        xytext=(3, 3), textcoords="offset points", fontsize=6, color=COLORS[source])
    if logx:
        ax.set_xscale("log")
    if ref_01:
        ax.axvline(0.1, color="black", linestyle="--", linewidth=1, alpha=0.7, label="0.1 m literature reference")
    ax.axhline(0, color="0.35", linewidth=0.8)
    ax.grid(True, which="both", alpha=0.2)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)


def make_plots(point: pd.DataFrame, geom: pd.DataFrame) -> None:
    PLOTS.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"figure.dpi": 140, "savefig.dpi": 180, "font.size": 9})

    fig, axes = plt.subplots(1, 2, figsize=(15, 6), constrained_layout=True)
    scatter_with_groups(axes[0], point, geom, "L_m", "error_H0_pct", "Absolute length L (m)", "H0 signed flux error (%)", ref_01=True)
    scatter_with_groups(axes[1], point, geom, "L_m", "absolute_error_H0_pct", "Absolute length L (m)", "H0 absolute flux error (%)", ref_01=True)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, -0.03), ncol=5)
    fig.suptitle("Frozen H0 error versus absolute flow length (open symbols: geometry summaries)", y=1.02)
    fig.savefig(PLOTS / "01_error_vs_absolute_length.png", bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(15, 6), constrained_layout=True)
    scatter_with_groups(axes[0], point, geom, "L_over_D", "error_H0_pct", "L/D (-)", "H0 signed flux error (%)")
    scatter_with_groups(axes[1], point, geom, "L_over_D", "absolute_error_H0_pct", "L/D (-)", "H0 absolute flux error (%)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, -0.03), ncol=4)
    fig.suptitle("Frozen H0 error versus L/D", y=1.02)
    fig.savefig(PLOTS / "02_error_vs_L_over_D.png", bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(15, 6), constrained_layout=True)
    scatter_with_groups(axes[0], point, geom, "tau_H0_ms", "error_H0_pct", "Nominal residence time from H0 (ms)", "H0 signed flux error (%)")
    scatter_with_groups(axes[1], point, geom, "tau_exp_ms", "error_H0_pct", "Post-hoc nominal time using G_exp (ms)", "H0 signed flux error (%)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, -0.03), ncol=4)
    fig.suptitle("Residence-time diagnostics (right panel uses experimental flux and is not a predictive input)", y=1.02)
    fig.savefig(PLOTS / "03_error_vs_residence_time.png", bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(2, 3, figsize=(15, 9), constrained_layout=True)
    fields = [
        ("P0_median_MPa", "Median P0 (MPa)", False),
        ("subcooling_median_K", "Median subcooling (K)", False),
        ("D_m", "D (m)", True),
        ("L_m", "L (m)", True),
        ("L_over_D", "L/D (-)", True),
        ("tau_H0_median_ms", "Median tau_H0 (ms)", True),
    ]
    for ax, (field, xlabel, logx) in zip(axes.ravel(), fields):
        for source, frame in geom.groupby("source"):
            ax.scatter(frame[field], frame["H0_Bias_pct"], s=45 + frame["n_points"] * 0.3,
                       color=COLORS[source], alpha=0.8, label=FACILITY_LABEL[source])
            for row in frame.itertuples(index=False):
                ax.annotate(row.geometry_id, (getattr(row, field), row.H0_Bias_pct),
                            xytext=(3, 3), textcoords="offset points", fontsize=5.5)
        if logx:
            ax.set_xscale("log")
        ax.axhline(0, color="0.35", linewidth=0.8)
        ax.grid(True, which="both", alpha=0.2)
        ax.set_xlabel(xlabel)
        ax.set_ylabel("Geometry H0 bias (%)")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, -0.02), ncol=4)
    fig.suptitle("Geometry-level confounder overview (13 independent geometries)", y=1.01)
    fig.savefig(PLOTS / "04_geometry_confounder_overview.png", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    point = build_pointwise()
    facility = summarize(point, ["source", "Facility"])
    geom = summarize(point, ["source", "Facility", "geometry_id"])
    correlations = correlation_table(point, geom)
    pairs = matched_pairs(point, geom)
    fauske = fauske_reference_table(geom)

    preferred = [
        "Facility", "source", "geometry_id", "run_id", "time_s", "source_dataset",
        "P0_Pa", "T0_K", "h0_Jkg", "Pb_Pa", "subcooling_K", "D_m", "L_m",
        "L_over_D", "entrance", "K_entry_H0", "K_fixed", "f_D_H0", "zeta_h_H0",
        "epsilon_m", "epsilon_over_D", "epsilon_method", "hydraulic_loss_basis",
        "data_grade", "data_provenance", "source_file", "source_warning",
        "G_exp_kgm2s", "G_H0_kgm2s", "Pc_H0_Pa", "x_E_H0", "x_t_H0", "N_H0",
        "F_H_H0", "A1_H0", "A2_H0", "Acrit_H0", "A2_fraction_H0",
        "dp_basic_H0_Pa", "dp_hydraulic_H0_Pa", "dp_flashing_H0_Pa",
        "residual_H0_Pa", "error_H0_pct", "relative_error_H0_fraction",
        "absolute_error_H0_pct", "G_H1_kgm2s", "G_H1_over_H0", "Pt_H1_Pa",
        "Pc_H1_minus_H0_Pa", "Pc_H1_minus_H0_pct_of_H0", "root_count_H1",
        "iterations_H1", "H1_branch_jump_or_multiroot", "H1_branch_note",
        "rho_l0_model_kgm3", "rho_l0_basis", "rho_in_tau_exp_kgm3",
        "rho_exp_measured_kgm3", "rho_model_minus_measured_kgm3",
        "rho_exp_measurement_available", "rho_tau_exp_basis_note",
        "tau_H0_s", "tau_H0_ms", "tau_exp_s", "tau_exp_ms",
        "u_H0_nominal_ms", "u_exp_nominal_ms", "dPdz_H0_nominal_Pa_per_m",
        "dPdt_H0_nominal_Pa_per_s", "dP_rate_note",
    ]
    remaining = [c for c in point.columns if c not in preferred]
    point[preferred + remaining].to_csv(HERE / "henry_absolute_length_pointwise.csv", index=False)
    geom.to_csv(HERE / "henry_absolute_length_geometry_summary.csv", index=False)
    facility.to_csv(HERE / "henry_absolute_length_facility_summary.csv", index=False)
    correlations.to_csv(HERE / "henry_length_time_correlations.csv", index=False)
    pairs.to_csv(HERE / "henry_matched_geometry_comparisons.csv", index=False)
    fauske.to_csv(HERE / "fauske_0p1m_reference_summary.csv", index=False)
    make_plots(point, geom)
    print(f"wrote {len(point)} points, {len(geom)} geometries, {len(pairs)} matched comparisons")


if __name__ == "__main__":
    main()
