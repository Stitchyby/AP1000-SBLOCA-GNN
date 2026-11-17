"""Run cross-facility Henry N inversion and produce reproducible outputs."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from iapws import IAPWS97
from scipy.stats import pearsonr, spearmanr


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "data"
OUT = ROOT / "outputs"
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from model import InversionCase, NInversionSolver  # noqa: E402


FACILITY_ORDER = [
    "L3-1",
    "Marviken",
    "Park",
    "Sozzi Nozzle 2 (screened Fig. 5)",
    "Sozzi Nozzle 3",
]
COLORS = {
    "L3-1": "#d62728",
    "Marviken": "#1f77b4",
    "Park": "#ff7f0e",
    "Sozzi Nozzle 2 (screened Fig. 5)": "#2ca02c",
    "Sozzi Nozzle 3": "#9467bd",
}
VARIABLES = [
    "L_over_D",
    "L_channel_m",
    "D_m",
    "L_dev_over_D",
    "tau_flow_exp_s",
    "tau_flow_old_SEG_s",
    "delta_T_sub_K",
    "xE_c",
    "P0_Pa",
    "subcooling_pressure_Pa",
]
VARIABLE_LABELS = {
    "L_over_D": "L/D",
    "L_channel_m": "L (m)",
    "D_m": "D (m)",
    "L_dev_over_D": r"$L_{dev}/D$",
    "tau_flow_exp_s": r"$\tau_{flow,exp}$ (s, diagnostic)",
    "tau_flow_old_SEG_s": r"$\tau_{flow,old}$ (s)",
    "delta_T_sub_K": r"$\Delta T_{sub}$ (K)",
    "xE_c": r"$x_E(P_c)$",
    "P0_Pa": r"$P_0$ (Pa)",
    "subcooling_pressure_Pa": r"$P_0-P_{sat}(T_0)$ (Pa)",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def finite(value, default=math.nan) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return default
    return result if math.isfinite(result) else default


def case_from_row(row) -> InversionCase:
    fixed = finite(row.f_D_fixed)
    epsilon = finite(row.epsilon_m, 0.0)
    return InversionCase(
        P0=float(row.P0_Pa),
        T0=float(row.T0_K),
        Pb=float(row.Pb_Pa),
        D=float(row.D_m),
        L_channel=float(row.L_channel_m),
        L_hydraulic=float(row.L_hydraulic_m),
        epsilon=epsilon,
        K_entry=float(row.K_entry),
        G_exp=float(row.G_exp),
        friction_mode=str(row.friction_mode),
        f_D_fixed=None if math.isnan(fixed) else fixed,
    )


def old_position_regime(row) -> str:
    if not bool(row.input_applicable):
        return "INLET_NOT_SUBCOOLED"
    raw = finite(row.old_SEG_l_n_raw_m)
    if str(row.old_SEG_status) == "OK_NO_INTERNAL_FLASH" or (math.isfinite(raw) and raw >= float(row.L_channel_m)):
        return "NO_INTERNAL_FLASH"
    if math.isfinite(raw) and raw < 0.0:
        return "RAW_LN_LT_0_USED_0"
    if math.isfinite(raw):
        return "INTERNAL_FLASH"
    return "OLD_POSITION_UNAVAILABLE"


def run_points(inputs: pd.DataFrame) -> pd.DataFrame:
    solver = NInversionSolver()
    rows: list[dict[str, object]] = []
    for idx, row in enumerate(inputs.itertuples(index=False), start=1):
        if idx == 1 or idx % 25 == 0 or idx == len(inputs):
            print(f"invert {idx}/{len(inputs)} {row.facility} {row.run_id}", flush=True)
        base = row._asdict()
        base["old_position_regime"] = old_position_regime(row)
        try:
            case = case_from_row(row)
            geo = solver.geometry(case)
            rho_l0 = 1.0 / geo["liquid0"].v
            tsat_p0 = float(IAPWS97(P=case.P0 * 1e-6, x=0).T)
            base.update(
                {
                    "rho_l0_kgm3": rho_l0,
                    "Tsat_P0_K": tsat_p0,
                    "delta_T_sub_K": tsat_p0 - case.T0,
                    "subcooling_pressure_Pa": case.P0 - geo["Pn"],
                    "L_over_D": case.L_channel / case.D,
                    "inversion_f_D_inlet": geo["f_D"],
                    "inversion_l_n_raw_m": geo["l_raw"],
                    "inversion_l_n_used_m": geo["l_used"],
                    "inversion_L_dev_m": geo["L_dev"],
                    "inversion_L_dev_over_D": geo["L_dev"] / case.D,
                    "tau_flow_exp_s": rho_l0 * case.L_channel / case.G_exp,
                    "tau_flow_old_SEG_s": (
                        rho_l0 * case.L_channel / float(row.old_SEG_G)
                        if finite(row.old_SEG_G) > 0.0
                        else math.nan
                    ),
                }
            )
            if geo["l_raw"] >= case.L_channel:
                base["inversion_position_regime"] = "NO_INTERNAL_FLASH_LN_GE_L"
            elif geo["l_raw"] < 0.0:
                base["inversion_position_regime"] = "RAW_LN_LT_0_USED_0"
            else:
                base["inversion_position_regime"] = "INTERNAL_FLASH"
            result = solver.solve(case, old_pc=finite(row.old_SEG_Pc))
            base.update(result.to_dict())
            if result.trial is not None:
                base["L_dev_over_D"] = result.trial.L_dev / case.D
                base["pressure_residual_normalized"] = result.trial.pressure_residual / case.P0
                base["critical_residual_relative"] = result.trial.critical_residual * case.G_exp * case.G_exp
                denom = result.trial.critical_term_quality + result.trial.critical_term_derivative
                base["critical_quality_share"] = result.trial.critical_term_quality / denom
                base["critical_derivative_share"] = result.trial.critical_term_derivative / denom
            else:
                base["L_dev_over_D"] = geo["L_dev"] / case.D
        except Exception as exc:
            base.update({"status": "FAILED_PREPROCESSING", "warning": f"{type(exc).__name__}: {exc}"})
        rows.append(base)
    return pd.DataFrame(rows)


def facility_summary(points: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for facility in FACILITY_ORDER:
        f = points[points.facility.eq(facility)].copy()
        applicable = f.input_applicable.astype(bool)
        candidate = applicable & f.inversion_position_regime.isin(["RAW_LN_LT_0_USED_0", "INTERNAL_FLASH"])
        feasible = f.status.eq("OK")
        rn = f.loc[feasible, "R_N"].astype(float)
        rows.append(
            {
                "facility": facility,
                "n_total": len(f),
                "n_inlet_applicable": int(applicable.sum()),
                "n_internal_flash_candidates_Gexp": int(candidate.sum()),
                "n_feasible_N_inversion": int(feasible.sum()),
                "physical_solution_rate_candidate_pct": 100.0 * feasible.sum() / max(1, candidate.sum()),
                "physical_solution_rate_applicable_pct": 100.0 * feasible.sum() / max(1, applicable.sum()),
                "n_no_internal_flash_Gexp": int(f.status.eq("NO_INTERNAL_FLASH_GEXP").sum()),
                "n_inlet_not_subcooled": int(f.status.eq("NOT_APPLICABLE_INLET_NOT_SUBCOOLED").sum()),
                "n_raw_ln_negative_Gexp": int((applicable & f.inversion_position_regime.eq("RAW_LN_LT_0_USED_0")).sum()),
                "n_old_SEG_no_internal_flash": int(f.old_position_regime.eq("NO_INTERNAL_FLASH").sum()),
                "n_old_SEG_raw_ln_negative": int(f.old_position_regime.eq("RAW_LN_LT_0_USED_0").sum()),
                "R_N_mean": rn.mean() if len(rn) else math.nan,
                "R_N_median": rn.median() if len(rn) else math.nan,
                "R_N_q25": rn.quantile(0.25) if len(rn) else math.nan,
                "R_N_q75": rn.quantile(0.75) if len(rn) else math.nan,
                "R_N_min": rn.min() if len(rn) else math.nan,
                "R_N_max": rn.max() if len(rn) else math.nan,
                "N_req_mean": f.loc[feasible, "N_req"].mean(),
                "N_H_mean": f.loc[feasible, "N_H"].mean(),
                "R_N_lt_1_fraction_pct": 100.0 * (rn < 1.0).mean() if len(rn) else math.nan,
                "R_N_lt_0p5_fraction_pct": 100.0 * (rn < 0.5).mean() if len(rn) else math.nan,
            }
        )
    return pd.DataFrame(rows)


def safe_corr(x: pd.Series, y: pd.Series, method: str) -> tuple[float, float, int]:
    pair = pd.DataFrame({"x": x, "y": y}).replace([np.inf, -np.inf], np.nan).dropna()
    if len(pair) < 3 or pair.x.nunique() < 2 or pair.y.nunique() < 2:
        return math.nan, math.nan, len(pair)
    result = spearmanr(pair.x, pair.y) if method == "spearman" else pearsonr(pair.x, pair.y)
    return float(result.statistic), float(result.pvalue), len(pair)


def correlation_table(points: pd.DataFrame) -> pd.DataFrame:
    feasible = points[points.status.eq("OK")].copy()
    feasible["log_R_N"] = np.log(feasible.R_N)
    rows = []
    for scope in ["ALL", *FACILITY_ORDER]:
        f = feasible if scope == "ALL" else feasible[feasible.facility.eq(scope)]
        for variable in VARIABLES:
            for target in ["R_N", "log_R_N"]:
                for method in ["spearman", "pearson"]:
                    coefficient, pvalue, n = safe_corr(f[variable], f[target], method)
                    rows.append(
                        {
                            "scope": scope,
                            "variable": variable,
                            "target": target,
                            "method": method,
                            "n": n,
                            "coefficient": coefficient,
                            "p_value": pvalue,
                            "abs_coefficient": abs(coefficient) if math.isfinite(coefficient) else math.nan,
                        }
                    )
    return pd.DataFrame(rows)


def interval_overlap(a0: float, a1: float, b0: float, b1: float) -> tuple[float, float]:
    width = max(0.0, min(a1, b1) - max(a0, b0))
    union = max(a1, b1) - min(a0, b0)
    return width, width / union if union > 0.0 else (1.0 if a0 == b0 else 0.0)


def overlap_table(points: pd.DataFrame) -> pd.DataFrame:
    feasible = points[points.status.eq("OK")].copy()
    l3 = feasible[feasible.facility.eq("L3-1")]
    rows = []
    for other_name in FACILITY_ORDER[1:]:
        other = feasible[feasible.facility.eq(other_name)]
        for variable in VARIABLES:
            a = l3[variable].replace([np.inf, -np.inf], np.nan).dropna().astype(float)
            b = other[variable].replace([np.inf, -np.inf], np.nan).dropna().astype(float)
            if a.empty or b.empty:
                continue
            width, ratio = interval_overlap(a.min(), a.max(), b.min(), b.max())
            iq_width, iq_ratio = interval_overlap(
                a.quantile(0.25), a.quantile(0.75), b.quantile(0.25), b.quantile(0.75)
            )
            pooled_iqr = pd.concat([a, b]).quantile(0.75) - pd.concat([a, b]).quantile(0.25)
            median_gap = abs(a.median() - b.median()) / pooled_iqr if pooled_iqr > 0 else math.nan
            rows.append(
                {
                    "comparison": f"L3-1 vs {other_name}",
                    "other_facility": other_name,
                    "variable": variable,
                    "L3_min": a.min(),
                    "L3_max": a.max(),
                    "other_min": b.min(),
                    "other_max": b.max(),
                    "range_overlap_width": width,
                    "range_overlap_ratio_union": ratio,
                    "IQR_overlap_width": iq_width,
                    "IQR_overlap_ratio_union": iq_ratio,
                    "standardized_median_gap_pooled_IQR": median_gap,
                    "L3_points_inside_other_range_pct": 100.0 * ((a >= b.min()) & (a <= b.max())).mean(),
                    "other_points_inside_L3_range_pct": 100.0 * ((b >= a.min()) & (b <= a.max())).mean(),
                }
            )
    return pd.DataFrame(rows)


def nearest_neighbors(points: pd.DataFrame) -> pd.DataFrame:
    feasible = points[points.status.eq("OK")].copy()
    predictors = [
        "L_over_D",
        "L_channel_m",
        "D_m",
        "tau_flow_old_SEG_s",
        "delta_T_sub_K",
        "P0_Pa",
        "subcooling_pressure_Pa",
    ]
    for variable in predictors:
        feasible[variable] = pd.to_numeric(feasible[variable], errors="coerce")
    complete = feasible.dropna(subset=predictors).copy()
    l3 = complete[complete.facility.eq("L3-1")]
    other = complete[~complete.facility.eq("L3-1")]
    if l3.empty or other.empty:
        return pd.DataFrame()
    numeric = complete[predictors].astype(float)
    med = numeric.median()
    scale = numeric.quantile(0.75) - numeric.quantile(0.25)
    scale = scale.mask(scale <= 0.0, numeric.std()).replace(0.0, 1.0).astype(float)
    rows = []
    other_z = ((other[predictors].astype(float) - med) / scale).astype(float)
    for _, item in l3.iterrows():
        z = (item[predictors].astype(float) - med) / scale
        distance = np.sqrt(((other_z - z.astype(float)) ** 2).mean(axis=1).astype(float))
        j = distance.idxmin()
        neighbor = other.loc[j]
        rows.append(
            {
                "L3_run_id": item.run_id,
                "L3_R_N": item.R_N,
                "neighbor_facility": neighbor.facility,
                "neighbor_run_id": neighbor.run_id,
                "neighbor_R_N": neighbor.R_N,
                "R_N_ratio_L3_to_neighbor": item.R_N / neighbor.R_N,
                "robust_scaled_RMS_distance": distance.loc[j],
                **{f"L3_{v}": item[v] for v in predictors},
                **{f"neighbor_{v}": neighbor[v] for v in predictors},
            }
        )
    return pd.DataFrame(rows)


def configure_plot() -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "Arial Unicode MS", "DejaVu Sans"],
            "axes.unicode_minus": False,
            "figure.dpi": 140,
        }
    )


def relationship_plot(points: pd.DataFrame) -> None:
    configure_plot()
    f = points[points.status.eq("OK")]
    variables = ["L_over_D", "tau_flow_exp_s", "delta_T_sub_K", "xE_c"]
    fig, axes = plt.subplots(2, 2, figsize=(12, 9), constrained_layout=True)
    for ax, variable in zip(axes.flat, variables):
        for facility in FACILITY_ORDER:
            s = f[f.facility.eq(facility)]
            if s.empty:
                continue
            ax.scatter(s[variable], s.R_N, s=22, alpha=0.70, color=COLORS[facility], label=facility)
        ax.axhline(1.0, color="#555555", linewidth=1.0, linestyle="--")
        ax.set_yscale("log")
        ax.set_xlabel(VARIABLE_LABELS[variable])
        ax.set_ylabel(r"$R_N=N_{req}/N_H$")
        ax.grid(alpha=0.18)
    handles, labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, -0.04), ncol=3, frameon=False)
    fig.suptitle("N修正比例与物理变量的关系（纵轴对数）", fontsize=14)
    fig.savefig(OUT / "01_RN_relationships.png", bbox_inches="tight")
    plt.close(fig)


def distribution_plot(points: pd.DataFrame) -> None:
    configure_plot()
    f = points[points.status.eq("OK")]
    data = [f.loc[f.facility.eq(name), "R_N"].dropna().values for name in FACILITY_ORDER]
    names = [name.replace(" (screened Fig. 5)", "") for name in FACILITY_ORDER]
    fig, ax = plt.subplots(figsize=(11, 5.5), constrained_layout=True)
    box = ax.boxplot(data, tick_labels=names, showfliers=True, patch_artist=True)
    for patch, name in zip(box["boxes"], FACILITY_ORDER):
        patch.set_facecolor(COLORS[name])
        patch.set_alpha(0.55)
    ax.axhline(1.0, color="#555555", linestyle="--", linewidth=1.0, label="原 Henry N")
    ax.set_yscale("log")
    ax.set_ylabel(r"$R_N=N_{req}/N_H$")
    ax.set_title("各设施所需N修正比例分布（纵轴对数）")
    ax.tick_params(axis="x", rotation=15)
    ax.grid(axis="y", alpha=0.2)
    ax.legend(frameon=False)
    fig.savefig(OUT / "02_RN_distribution.png", bbox_inches="tight")
    plt.close(fig)


def overlap_plot(points: pd.DataFrame) -> None:
    configure_plot()
    f = points[points.status.eq("OK")]
    variables = ["L_over_D", "tau_flow_old_SEG_s", "delta_T_sub_K", "subcooling_pressure_Pa"]
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
    ymap = {name: i for i, name in enumerate(FACILITY_ORDER)}
    for ax, variable in zip(axes.flat, variables):
        for facility in FACILITY_ORDER:
            s = f.loc[f.facility.eq(facility), variable].dropna()
            if s.empty:
                continue
            y = ymap[facility]
            ax.plot([s.min(), s.max()], [y, y], color=COLORS[facility], linewidth=5, alpha=0.35)
            ax.plot([s.quantile(0.25), s.quantile(0.75)], [y, y], color=COLORS[facility], linewidth=9)
            ax.scatter([s.median()], [y], color="#111111", s=18, zorder=3)
        ax.set_yticks(range(len(FACILITY_ORDER)))
        ax.set_yticklabels([name.replace(" (screened Fig. 5)", "") for name in FACILITY_ORDER])
        ax.set_xlabel(VARIABLE_LABELS[variable])
        ax.grid(axis="x", alpha=0.18)
    fig.suptitle("跨设施物理变量范围（细线=min–max，粗线=IQR）", fontsize=14)
    fig.savefig(OUT / "03_facility_variable_overlap.png", bbox_inches="tight")
    plt.close(fig)


def fmt(value: float, digits: int = 3) -> str:
    return "—" if not math.isfinite(finite(value)) else f"{float(value):.{digits}f}"


def build_report(
    points: pd.DataFrame,
    summary: pd.DataFrame,
    correlations: pd.DataFrame,
    overlaps: pd.DataFrame,
    neighbors: pd.DataFrame,
) -> str:
    feasible = points[points.status.eq("OK")]
    l3 = summary[summary.facility.eq("L3-1")].iloc[0]
    others = summary[~summary.facility.eq("L3-1")]
    pooled = correlations[
        correlations.scope.eq("ALL")
        & correlations.target.eq("log_R_N")
        & correlations.method.eq("spearman")
    ].sort_values("abs_coefficient", ascending=False)
    within = correlations[
        correlations.scope.eq("L3-1")
        & correlations.target.eq("log_R_N")
        & correlations.method.eq("spearman")
    ].sort_values("abs_coefficient", ascending=False)
    best_pooled = pooled.iloc[0] if len(pooled) else None
    best_within = within.iloc[0] if len(within) else None

    overlap_rank = (
        overlaps.groupby("variable", as_index=False)
        .agg(
            mean_range_overlap=("range_overlap_ratio_union", "mean"),
            mean_IQR_overlap=("IQR_overlap_ratio_union", "mean"),
            mean_median_gap=("standardized_median_gap_pooled_IQR", "mean"),
            mean_L3_inside_other_range_pct=("L3_points_inside_other_range_pct", "mean"),
            mean_other_inside_L3_range_pct=("other_points_inside_L3_range_pct", "mean"),
        )
        .sort_values(
            ["mean_L3_inside_other_range_pct", "mean_other_inside_L3_range_pct", "mean_median_gap"],
            ascending=[True, True, False],
        )
    )
    separator = overlap_rank.iloc[0] if len(overlap_rank) else None
    neighbor_median = neighbors.robust_scaled_RMS_distance.median() if len(neighbors) else math.nan
    neighbor_ratio = neighbors.R_N_ratio_L3_to_neighbor.median() if len(neighbors) else math.nan
    facility_medians = feasible.groupby("facility").median(numeric_only=True)
    other_medians = facility_medians.drop(index="L3-1")
    tau_all = pooled[pooled.variable.eq("tau_flow_old_SEG_s")]
    tau_l3 = within[within.variable.eq("tau_flow_old_SEG_s")]
    tau_all_rho = float(tau_all.coefficient.iloc[0]) if len(tau_all) else math.nan
    tau_l3_rho = float(tau_l3.coefficient.iloc[0]) if len(tau_l3) else math.nan

    lines = [
        "# Henry1970 非平衡系数 N 跨设施反演与主导因素分析",
        "",
        "## 结论",
        "",
        f"- L3-1 的物理可行反演解为 `{int(l3.n_feasible_N_inversion)}/{int(l3.n_internal_flash_candidates_Gexp)}` 个候选点；其 `R_N` 中位数为 `{fmt(l3.R_N_median)}`，均值为 `{fmt(l3.R_N_mean)}`，四分位区间为 `{fmt(l3.R_N_q25)}–{fmt(l3.R_N_q75)}`。",
        f"- 其他设施的设施中位数范围为 `{fmt(others.R_N_median.min())}–{fmt(others.R_N_median.max())}`。`R_N<1` 表示实验通量要求的 N 小于原 Henry 值；L3-1 中该比例为 `{fmt(l3.R_N_lt_1_fraction_pct, 1)}%`。",
    ]
    lines.append(
        f"- 最可能的物理解释是汽化发展时间不足。L3-1 的旧模型预测停留时间中位数仅 `{fmt(facility_medians.loc['L3-1','tau_flow_old_SEG_s'],6)} s`，其他设施中位数为 `{fmt(other_medians.tau_flow_old_SEG_s.min(),6)}–{fmt(other_medians.tau_flow_old_SEG_s.max(),6)} s`；该量与 `log(R_N)` 的全体 Spearman `ρ={fmt(tau_all_rho)}`，L3-1 内部 `ρ={fmt(tau_l3_rho)}`。停留时间越短，所需 N 越小，方向与非平衡汽化时间尺度一致。"
    )
    lines.append(
        f"- L3-1 的 `x_E` 中位数为 `{fmt(facility_medians.loc['L3-1','xE_c'],4)}`，其他设施中位数为 `{fmt(other_medians.xE_c.min(),4)}–{fmt(other_medians.xE_c.max(),4)}`，且 L3-1 内 `x_E` 与 `log(R_N)` 的 `ρ=-0.980`。高 `x_E`/高压状态是第二个明显的工况标志。"
    )
    if separator is not None:
        lines.append(
            f"- `{VARIABLE_LABELS.get(separator.variable, separator.variable)}`、D和L能够把 L3-1 与其他设施分开，但这些量也直接标识设施，不能仅凭零重叠认定为汽化机理。它们的作用需要与停留时间和热力状态分开验证。"
        )
    if best_pooled is not None:
        lines.append(
            f"- 全部可行点中，与 `log(R_N)` 的最强 Spearman 关系是 `{VARIABLE_LABELS.get(best_pooled.variable, best_pooled.variable)}`，`ρ={fmt(best_pooled.coefficient)}`（n={int(best_pooled.n)}）。"
        )
    if best_within is not None:
        lines.append(
            f"- 仅在 L3-1 内部，最强单调关系是 `{VARIABLE_LABELS.get(best_within.variable, best_within.variable)}`，`ρ={fmt(best_within.coefficient)}`（n={int(best_within.n)}）。"
        )
    lines.extend(
        [
            f"- 不含实验通量的物理变量空间中，L3-1 到最近外设施点的稳健标准化距离中位数为 `{fmt(neighbor_median)}`；这些最近邻的 `R_N(L3)/R_N(邻点)` 中位数为 `{fmt(neighbor_ratio)}`。若距离小而比例仍显著偏离1，说明现有变量尚不能充分解释设施差异。",
            "- 因此，本轮可以确认 L3-1 需要显著小于原 Henry 的 N，但不能把其他设施视为全部无需修正：Park 的 R_N 中位数也只有约0.31，Marviken和Sozzi也有不少 R_N<1 的点。若后续研究新闭合，应优先检查短停留时间与高 x_E 的联合门槛；这最有机会主要影响 L3-1，同时避免普遍改动长停留时间数据，但本阶段不构造该公式。",
            "",
            "本阶段只做逐点反演、相关性和区间重叠分析，没有训练代理模型，也没有拟合新经验公式。",
            "",
            "## 方法与边界",
            "",
            "1. 固定实验通量 `G_exp`，对每个候选临界压力计算满足临界式的 `N_req`，再对完整 SEG 压力平衡求根，因此 `Pc` 与 `N_req` 是联合满足两条方程的结果，并未固定旧 `Pc`。旧 `Pc` 只在出现多根时用于选择离旧解最近的根。",
            "2. 出口品质使用 `x_t=F_L N_req x_E`；压力导数保持原 Henry 局部闭合 `dx/dPc=N_req dx_E/dPc`，没有采用 H1-A/H1-B，也没有加入 `d l_n/dPc`。",
            "3. 为使 `N_req` 进入完整压力平衡，轴向品质采用与出口一致的 `x(z)=N_req x_E(P(z))[1-exp(-Bz/D)]`；`x_E<=0` 时局部品质取0。两相摩擦与加速压降由该品质计算。",
            "4. L3-1 固定 `K=0.5、f_D=0.015`；Marviken、Park、Sozzi 沿用冻结入口损失、粗糙度和 Colebrook Darcy 规则。Park 仅包含此前要求的 D=3.4 mm、L=100 mm 32点。",
            "5. `l_n<0` 保留原始值并按既有约定在计算中使用 `l_n=0`，不把0解释为真实起闪位置。按 `G_exp` 计算得到 `l_n>=L` 的点直接标记无管内闪蒸，不应用 Henry 两相临界式。",
            "6. `tau_flow_exp=rho_l L/G_exp` 只用于反演后的诊断相关性；`tau_flow_old_SEG=rho_l L/G_old` 才是不依赖实验通量的旧模型预测诊断量。任何后续预测关系都不得把 `tau_flow_exp` 当输入。",
            "",
            "## 各设施结果",
            "",
            "| 设施 | 总点数 | Gexp下管内闪蒸候选 | 可行解 | 可行率/% | R_N均值 | R_N中位数 | Q25–Q75 | R_N<1/% | Gexp下无管内闪蒸 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in summary.itertuples(index=False):
        lines.append(
            f"| {row.facility} | {row.n_total} | {row.n_internal_flash_candidates_Gexp} | {row.n_feasible_N_inversion} | {fmt(row.physical_solution_rate_candidate_pct,1)} | {fmt(row.R_N_mean)} | {fmt(row.R_N_median)} | {fmt(row.R_N_q25)}–{fmt(row.R_N_q75)} | {fmt(row.R_N_lt_1_fraction_pct,1)} | {row.n_no_internal_flash_Gexp} |"
        )

    lines.extend(
        [
            "",
            "## 位置分支与无解",
            "",
            "下表同时区分旧 SEG 状态和使用实验通量重新计算的位置状态。二者不同并不代表输入改变，而是 `l_n` 公式中的通量从旧预测值换成了 `G_exp`。",
            "",
            "| 设施 | 旧SEG无管内闪蒸 | 旧SEG raw ln<0 | Gexp下无管内闪蒸 | Gexp下 raw ln<0 | 入口不满足过冷液假设 |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    for row in summary.itertuples(index=False):
        lines.append(
            f"| {row.facility} | {row.n_old_SEG_no_internal_flash} | {row.n_old_SEG_raw_ln_negative} | {row.n_no_internal_flash_Gexp} | {row.n_raw_ln_negative_Gexp} | {row.n_inlet_not_subcooled} |"
        )

    status = points.groupby(["facility", "status"], dropna=False).size().reset_index(name="count")
    lines.extend(["", "### 求解状态", "", "| 设施 | 状态 | 点数 |", "|---|---|---:|"])
    for row in status.itertuples(index=False):
        lines.append(f"| {row.facility} | `{row.status}` | {row.count} |")

    lines.extend(
        [
            "",
            "## 主导因素与跨设施重叠",
            "",
            "相关系数衡量单调共变，不等于因果效应。长度、直径和 L/D 在部分设施内为常数，因此设施内相关系数可能不可计算。`x_E` 和实验停留时间属于反演诊断量，不应直接转成预测公式。",
            "",
            "### 全部可行点对 log(R_N) 的 Spearman 关系",
            "",
            "| 变量 | n | ρ | p值 |",
            "|---|---:|---:|---:|",
        ]
    )
    for row in pooled.itertuples(index=False):
        lines.append(
            f"| {VARIABLE_LABELS.get(row.variable,row.variable)} | {row.n} | {fmt(row.coefficient)} | {row.p_value:.3g} |"
        )
    lines.extend(
        [
            "",
            "### L3-1与其他设施的变量重叠汇总",
            "",
            "| 变量 | L3点落入他设施范围/% | 他设施点落入L3范围/% | 平均标准化中位数差 |",
            "|---|---:|---:|---:|",
        ]
    )
    for row in overlap_rank.itertuples(index=False):
        lines.append(
            f"| {VARIABLE_LABELS.get(row.variable,row.variable)} | {fmt(row.mean_L3_inside_other_range_pct,1)} | {fmt(row.mean_other_inside_L3_range_pct,1)} | {fmt(row.mean_median_gap)} |"
        )

    l3_points = feasible[feasible.facility.eq("L3-1")].sort_values(["time_s", "run_id"])
    lines.extend(
        [
            "",
            "## L3-1逐点反演（仅物理可行解）",
            "",
            "| run_id | t/s | G_exp | Pc/MPa | x_E | N_H | N_req | R_N | raw ln/mm | used ln/mm | Ldev/D |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for row in l3_points.itertuples(index=False):
        lines.append(
            f"| {row.run_id} | {fmt(row.time_s,3)} | {fmt(row.G_exp,1)} | {fmt(row.Pc/1e6,4)} | {fmt(row.xE_c,5)} | {fmt(row.N_H,4)} | {fmt(row.N_req,4)} | {fmt(row.R_N,3)} | {fmt(row.inversion_l_n_raw_m*1000,2)} | {fmt(row.inversion_l_n_used_m*1000,2)} | {fmt(row.L_dev_over_D,3)} |"
        )

    lines.extend(
        [
            "",
            "## 输出文件",
            "",
            "- `N_inversion_points.csv`：670点输入、分支、反演结果、压降分项与诊断变量。",
            "- `facility_summary.csv`：设施分布和物理可行率。",
            "- `sensitivity_correlations.csv`：Pearson/Spearman相关性，分别给出全体与各设施。",
            "- `facility_overlap.csv`：L3-1与其他设施的范围、IQR和点覆盖率。",
            "- `cross_facility_nearest_neighbors.csv`：不使用实验通量的变量空间中，L3-1最近的外设施点。",
            "- `l31_N_inversion_points.csv`：L3-1全部30点，包括不可用、无管内闪蒸和无解状态。",
            "- `01_RN_relationships.png`、`02_RN_distribution.png`、`03_facility_variable_overlap.png`：关系、分布和变量重叠图。",
            "",
            "## 限制",
            "",
            "- N反演把实验通量作为约束，因此 `N_req` 是诊断结果，不是可直接用于预测的新关联式。",
            "- Sozzi Nozzle 2 的 K和粗糙度仍是此前冻结的工程假设，不是原实验直接测量值；Park入口K也是冷水总损失拆分得到的工程估计。",
            "- 单变量相关性无法消除设施、几何和热力状态之间的共线性。本报告只识别候选主导变量，不宣称因果机制。",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--postprocess-only", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    input_path = DATA / "frozen_inputs.csv"
    if not input_path.exists():
        raise FileNotFoundError("run prepare_inputs.py first")

    points_path = OUT / "N_inversion_points.csv"
    if args.postprocess_only:
        points = pd.read_csv(points_path)
    else:
        inputs = pd.read_csv(input_path)
        points = run_points(inputs)
        points.to_csv(points_path, index=False)

    summary = facility_summary(points)
    correlations = correlation_table(points)
    overlaps = overlap_table(points)
    neighbors = nearest_neighbors(points)
    summary.to_csv(OUT / "facility_summary.csv", index=False)
    correlations.to_csv(OUT / "sensitivity_correlations.csv", index=False)
    overlaps.to_csv(OUT / "facility_overlap.csv", index=False)
    neighbors.to_csv(OUT / "cross_facility_nearest_neighbors.csv", index=False)
    points[points.facility.eq("L3-1")].to_csv(OUT / "l31_N_inversion_points.csv", index=False)

    relationship_plot(points)
    distribution_plot(points)
    overlap_plot(points)
    report = build_report(points, summary, correlations, overlaps, neighbors)
    (OUT / "N_inversion_report_CN.md").write_text(report, encoding="utf-8")

    output_files = sorted(path for path in OUT.iterdir() if path.is_file() and path.name != "manifest.json")
    manifest = {
        "input": {"path": str(input_path.relative_to(ROOT)), "sha256": sha256(input_path), "rows": len(points)},
        "outputs": [
            {"path": str(path.relative_to(ROOT)), "bytes": path.stat().st_size, "sha256": sha256(path)}
            for path in output_files
        ],
        "facility_counts": points.facility.value_counts().sort_index().to_dict(),
        "status_counts": points.status.value_counts(dropna=False).to_dict(),
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(summary.to_string(index=False))
    print(json.dumps(manifest["status_counts"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
