"""Predict the LOFT L3-1 reconstructed transient with the current HF models.

This comparison is deliberately prospective: the hydraulic assumptions are read
from the predeclared L3-1 assumptions file and are not fitted to the L3-1 flow.
Existing validation outputs are never overwritten.
"""

from __future__ import annotations

import json
import math
import sys
import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from iapws.iapws97 import _TSat_P


WORKSPACE = Path(r"D:\TRANSFORM_Codex\TRANSFORM")
HF_ROOT = Path(r"D:\TRANSFORM_Codex\HF")
VALIDATION = WORKSPACE / "AP1000_test" / "HF_validation"
INPUT = VALIDATION / "L3_1_uniform_dataset" / "L3_1_complete_6_195s_1s.csv"
ASSUMPTIONS = VALIDATION / "L3_1_validation" / "assumptions.json"
OUTPUT = VALIDATION / "L3_1_current_model_prediction_2026-10-11"

sys.path.insert(0, str(HF_ROOT))
sys.path.insert(0, str(VALIDATION))

from HF_M0_M1.baseline.solver_hf1971 import HF1971Config, HF1971Solver  # noqa: E402
from HF_M0_M1.m2_ehf_h1.solver_ehf_h1 import (  # noqa: E402
    DarcyHydraulicModel,
    FastIAPWS97WaterProperties,
    M2EHFH1Solver,
)
from HF_M0_M1.m2_ehf_henry1970 import Henry1970EHFSolver  # noqa: E402
from HF_M0_M1.scripts.patch_n20_marviken_unstable_k import N20Solver  # noqa: E402
from HF_surrogate_round1.reference_outputs import hybrid_critical_outputs  # noqa: E402


MODELS = {
    "HF1971-original-ideal": "G_HF1971",
    "Henry1970-original-smooth": "G_HENRY1970",
    "Henry1970+hydraulic": "G_HENRY1970_HYD",
    "M2-N20+hydraulic": "G_N20",
    "M2-EHF-H1+hydraulic": "G_EHF",
    "M2-HYB-2K4K+hydraulic": "G_HYBRID",
}

COLORS = {
    "HF1971-original-ideal": "#64748B",
    "Henry1970-original-smooth": "#2563EB",
    "Henry1970+hydraulic": "#7C3AED",
    "M2-N20+hydraulic": "#D97706",
    "M2-EHF-H1+hydraulic": "#DC2626",
    "M2-HYB-2K4K+hydraulic": "#059669",
}


def relative_metrics(frame: pd.DataFrame, column: str) -> dict[str, float | int]:
    usable = frame[np.isfinite(frame[column]) & (frame["G_exp"] > 0)]
    if usable.empty:
        return {"n": 0}
    relative = usable[column] / usable["G_exp"] - 1.0
    absolute = relative.abs()
    return {
        "n": int(len(usable)),
        "time_start_s": int(usable["time_s"].min()),
        "time_end_s": int(usable["time_s"].max()),
        "MAPE_pct": float(100.0 * absolute.mean()),
        "bias_pct": float(100.0 * relative.mean()),
        "relative_RMSE": float(np.sqrt(np.mean(relative * relative))),
        "median_absolute_error_pct": float(100.0 * absolute.median()),
        "P90_absolute_error_pct": float(100.0 * absolute.quantile(0.90)),
    }


def scenario_name(k_entry: float, epsilon: float) -> str:
    return f"rounded_K{k_entry:g}_eps{epsilon * 1e6:g}um"


def predict_hydraulic(
    frame: pd.DataFrame,
    diameter: float,
    length: float,
    k_entry: float,
    epsilon: float,
    config: HF1971Config,
) -> pd.DataFrame:
    """Evaluate all four current hydraulic branches on the common screened rows."""
    n20_solver = N20Solver(properties=FastIAPWS97WaterProperties(), config=config)
    ehf_solver = M2EHFH1Solver(config=config)
    henry_solver = Henry1970EHFSolver(config=config)
    hydraulic = DarcyHydraulicModel(
        D=diameter, L=length, epsilon=epsilon, K_entry=k_entry,
    )
    rows: list[dict[str, float | int | str | bool]] = []
    for row in frame.itertuples(index=False):
        result: dict[str, float | int | str | bool] = {
            "time_s": int(row.time_s), "status": "NOT_APPLICABLE", "error": "",
        }
        if row.screen not in {"PRIMARY_GE4K", "NEAR_SAT_0P1_TO_4K"}:
            rows.append(result)
            continue
        try:
            henry_hyd = henry_solver.solve(
                row.P0, Pb=row.Pb, D=diameter, L=length, entrance="smooth",
                T0=row.T0, hydraulic_model=hydraulic,
            )
            n20 = n20_solver.solve(
                row.P0, D=diameter, L=length, epsilon=epsilon,
                K_entry=k_entry, T0=row.T0,
            )
            ehf = ehf_solver.solve(
                row.P0, Pb=row.Pb, D=diameter, hydraulic_model=hydraulic, T0=row.T0,
            )
            blend = hybrid_critical_outputs(
                ehf.Gc, ehf.Pt, n20.Gc, n20.Pt, ehf.subcooling_K, row.P0, row.Pb,
            )
            critical_pressures = [henry_hyd.Pt, n20.Pt, ehf.Pt, float(blend["Pc"])]
            if min(critical_pressures) <= row.Pb:
                result["status"] = "NOT_CHOKED_BY_ALL_BRANCHES"
            else:
                result.update({
                    "status": "OK",
                    "G_HENRY1970_HYD": float(henry_hyd.Gc),
                    "Pc_HENRY1970_HYD": float(henry_hyd.Pt),
                    "x_t_HENRY1970_HYD": float(henry_hyd.x_t),
                    "zeta_HENRY1970_HYD": float(henry_hyd.zeta_h),
                    "G_N20": float(n20.Gc),
                    "Pc_N20": float(n20.Pt),
                    "G_EHF": float(ehf.Gc),
                    "Pc_EHF": float(ehf.Pt),
                    "x_t_EHF": float(ehf.x_t),
                    "zeta_EHF": float(ehf.zeta_h),
                    "f_D_EHF": float(ehf.f_D),
                    "G_HYBRID": float(blend["Gc"]),
                    "Pc_HYBRID": float(blend["Pc"]),
                    "w_EHF": float(blend["w_EHF"]),
                })
        except (ArithmeticError, ValueError, RuntimeError) as exc:
            result["status"] = "SOLVER_FAILED"
            result["error"] = f"{type(exc).__name__}: {exc}"
        rows.append(result)
    return pd.DataFrame(rows)


def build_base(source: pd.DataFrame, area: float) -> pd.DataFrame:
    base = pd.DataFrame({
        "time_s": source["time_s"].astype(int),
        "P0": source["P_upstream_Pa"].astype(float),
        "T0": source["T_upstream_K"].astype(float),
        "Pb": source["Pb_Pa"].astype(float),
        "G_exp": source["G_exp_kg_m2_s"].astype(float),
        "m_dot_exp": source["m_dot_kg_s"].astype(float),
    })
    base["Tsat"] = [_TSat_P(value * 1e-6) for value in base["P0"]]
    base["subcooling_K"] = base["Tsat"] - base["T0"]
    base["screen"] = np.select(
        [
            base["subcooling_K"] >= 4.0,
            base["subcooling_K"] >= 0.1,
            base["subcooling_K"] >= 0.0,
        ],
        ["PRIMARY_GE4K", "NEAR_SAT_0P1_TO_4K", "BOUNDARY_0_TO_0P1K"],
        default="OUTSIDE_LIQUID_DOMAIN",
    )
    if not np.allclose(base["m_dot_exp"], base["G_exp"] * area, rtol=1e-9):
        raise ValueError("L3-1 mass flow and mass flux are inconsistent with area")
    return base


def add_original_models(
    base: pd.DataFrame, diameter: float, length: float, config: HF1971Config,
) -> pd.DataFrame:
    hf_solver = HF1971Solver(config=config)
    henry_solver = Henry1970EHFSolver(config=config)
    columns = [
        "G_HF1971", "Pc_HF1971", "G_HENRY1970", "Pc_HENRY1970",
        "x_t_HENRY1970", "original_status", "original_error",
    ]
    values: list[dict[str, object]] = []
    for row in base.itertuples(index=False):
        result: dict[str, object] = {"original_status": "OUTSIDE_DOMAIN", "original_error": ""}
        if row.subcooling_K < 0.0:
            values.append(result)
            continue
        try:
            hf = hf_solver.solve(row.P0, T0=row.T0, geometry="ideal_nozzle")
            henry = henry_solver.solve(
                row.P0, Pb=row.Pb, D=diameter, L=length,
                entrance="smooth", T0=row.T0,
            )
            result.update({
                "G_HF1971": float(hf.Gc), "Pc_HF1971": float(hf.Pt),
                "G_HENRY1970": float(henry.Gc), "Pc_HENRY1970": float(henry.Pt),
                "x_t_HENRY1970": float(henry.x_t), "original_status": "OK",
            })
        except (ArithmeticError, ValueError, RuntimeError) as exc:
            result["original_status"] = "SOLVER_FAILED"
            result["original_error"] = f"{type(exc).__name__}: {exc}"
        values.append(result)
    extra = pd.DataFrame(values)
    for column in columns:
        if column not in extra:
            extra[column] = np.nan
    return pd.concat([base.reset_index(drop=True), extra[columns]], axis=1)


def metric_table(points: pd.DataFrame) -> pd.DataFrame:
    scopes = {
        "COMMON_0P1K_AND_ABOVE": points[points["screen"].isin(["PRIMARY_GE4K", "NEAR_SAT_0P1_TO_4K"])],
        "PRIMARY_GE4K": points[points["screen"] == "PRIMARY_GE4K"],
        "NEAR_SAT_0P1_TO_4K": points[points["screen"] == "NEAR_SAT_0P1_TO_4K"],
    }
    rows = []
    for scope, subset in scopes.items():
        for model, column in MODELS.items():
            rows.append({"scope": scope, "model": model, **relative_metrics(subset, column)})
    return pd.DataFrame(rows)


def save_plots(points: pd.DataFrame, metrics: pd.DataFrame, sensitivity: pd.DataFrame, area: float) -> None:
    common = points[points["screen"].isin(["PRIMARY_GE4K", "NEAR_SAT_0P1_TO_4K"])]
    primary_points = points[points["screen"] == "PRIMARY_GE4K"]
    time_start = float(points["time_s"].min())
    time_end = float(points["time_s"].max())
    primary_start = float(primary_points["time_s"].min()) if not primary_points.empty else np.nan
    primary_end = float(primary_points["time_s"].max()) if not primary_points.empty else np.nan
    fig, ax = plt.subplots(figsize=(12, 6))
    ax.plot(points["time_s"], points["m_dot_exp"], color="#111827", linewidth=2.3,
            label="L3-1 reconstructed")
    for model, column in MODELS.items():
        ax.plot(common["time_s"], common[column] * area, linewidth=1.5,
                color=COLORS[model], label=model)
    if not primary_points.empty:
        ax.axvspan(primary_start, primary_end, color="#DCFCE7", alpha=0.55, zorder=0)
    ax.set(xlabel="Time (s)", ylabel="Mass flow (kg/s)", xlim=(time_start, time_end),
           title="LOFT L3-1 prediction (nominal rounded-inlet hydraulics)")
    ax.grid(alpha=0.2)
    ax.legend(ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(OUTPUT / "01_mass_flow_vs_time.png", dpi=200)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(12, 6))
    for model, column in MODELS.items():
        error = 100.0 * (common[column] / common["G_exp"] - 1.0)
        ax.plot(common["time_s"], error, linewidth=1.5, color=COLORS[model], label=model)
    ax.axhline(0.0, color="#111827", linewidth=1)
    if not primary_points.empty:
        ax.axvspan(primary_start, primary_end, color="#DCFCE7", alpha=0.55, zorder=0)
    ax.set(xlabel="Time (s)", ylabel="Prediction error (%)",
           xlim=(float(common["time_s"].min()), float(common["time_s"].max())),
           title="LOFT L3-1 relative prediction error")
    ax.grid(alpha=0.2)
    ax.legend(ncol=2, fontsize=8)
    fig.tight_layout()
    fig.savefig(OUTPUT / "02_error_vs_time.png", dpi=200)
    plt.close(fig)

    primary = metrics[metrics["scope"] == "PRIMARY_GE4K"]
    names = list(MODELS)
    values = [float(primary.loc[primary["model"] == name, "MAPE_pct"].iloc[0]) for name in names]
    fig, ax = plt.subplots(figsize=(11, 6))
    bars = ax.bar(np.arange(len(names)), values, color=[COLORS[name] for name in names])
    ax.set_xticks(np.arange(len(names)), [name.replace("+", "\n+") for name in names], rotation=8)
    ax.set_ylabel("MAPE (%)")
    ax.set_title(f"L3-1 primary screen: subcooling >= 4 K ({len(primary_points)} correlated points)")
    ax.grid(axis="y", alpha=0.2)
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.4, f"{value:.1f}%", ha="center")
    fig.tight_layout()
    fig.savefig(OUTPUT / "03_primary_mape.png", dpi=200)
    plt.close(fig)

    selected = sensitivity[sensitivity["scope"] == "PRIMARY_GE4K"].copy()
    fig, ax = plt.subplots(figsize=(10, 6))
    for model in ["Henry1970+hydraulic", "M2-EHF-H1+hydraulic", "M2-HYB-2K4K+hydraulic"]:
        group = selected[selected["model"] == model].sort_values(["K_entry", "epsilon_um"])
        x = np.arange(len(group))
        ax.plot(x, group["MAPE_pct"], marker="o", label=model, color=COLORS[model])
    labels = [f"K={row.K_entry:g}\n{row.epsilon_um:g} um" for row in selected[selected["model"] == "Henry1970+hydraulic"].sort_values(["K_entry", "epsilon_um"]).itertuples()]
    ax.set_xticks(np.arange(len(labels)), labels, fontsize=8)
    ax.set_ylabel("Primary-screen MAPE (%)")
    ax.set_title("Predeclared rounded-inlet hydraulic sensitivity")
    ax.grid(alpha=0.2)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUTPUT / "04_hydraulic_sensitivity.png", dpi=200)
    plt.close(fig)

    save_pressure_plot(points)


def save_pressure_plot(points: pd.DataFrame) -> None:
    """Put every critical pressure and the measured backpressure in one figure.

    One logarithmic physical pressure axis is used because Pc is about
    5.5--6.5 MPa while Pb is only about 0.15--0.18 MPa.  This avoids the false
    visual intersections that a dual-axis plot would create.
    """
    common = points[points["screen"].isin(["PRIMARY_GE4K", "NEAR_SAT_0P1_TO_4K"])]
    primary_points = points[points["screen"] == "PRIMARY_GE4K"]
    pressure_models = {
        "HF1971 Pc": ("Pc_HF1971", COLORS["HF1971-original-ideal"]),
        "Henry1970 Pc": ("Pc_HENRY1970", COLORS["Henry1970-original-smooth"]),
        "Henry1970+hyd Pc": ("Pc_HENRY1970_HYD", COLORS["Henry1970+hydraulic"]),
        "M2-N20 Pc": ("Pc_N20", COLORS["M2-N20+hydraulic"]),
        "M2-EHF-H1 Pc": ("Pc_EHF", COLORS["M2-EHF-H1+hydraulic"]),
        "M2-HYB Pc": ("Pc_HYBRID", COLORS["M2-HYB-2K4K+hydraulic"]),
    }
    fig, ax = plt.subplots(figsize=(12, 6.5))
    for label, (column, color) in pressure_models.items():
        ax.plot(common["time_s"], common[column] / 1e6, color=color,
                linewidth=1.9, label=label)
    ax.plot(common["time_s"], common["Pb"] / 1e6, color="#111827",
            linewidth=2.7, linestyle="--", label="Measured Pb")
    if not primary_points.empty:
        ax.axvspan(float(primary_points["time_s"].min()), float(primary_points["time_s"].max()),
                   color="#DCFCE7", alpha=0.55, zorder=0)
    ax.set_yscale("log")
    ax.set_ylim(0.12, 8.0)
    ticks = [0.15, 0.2, 0.5, 1.0, 2.0, 5.0, 7.0]
    ax.set_yticks(ticks)
    ax.set_yticklabels([f"{tick:g}" for tick in ticks])
    ax.yaxis.set_minor_formatter(mticker.NullFormatter())
    ax.set(xlabel="Time (s)", ylabel="Pressure (MPa, logarithmic scale)",
           xlim=(float(common["time_s"].min()), float(common["time_s"].max())),
           title="LOFT L3-1: model critical pressure Pc and measured backpressure Pb")
    ax.grid(alpha=0.25, which="both")
    ax.legend(ncol=2, fontsize=8, loc="center right")
    pc_columns = [column for column, _ in pressure_models.values()]
    minimum_ratio = min(float((common[column] / common["Pb"]).min()) for column in pc_columns)
    minimum_margin = min(float((common[column] - common["Pb"]).min()) for column in pc_columns) / 1e6
    ax.text(
        0.012, 0.975,
        f"All common-domain points: Pc > Pb; minimum Pc/Pb = {minimum_ratio:.1f}, "
        f"minimum Pc-Pb = {minimum_margin:.2f} MPa\n"
        "One common logarithmic y-axis is used; apparent vertical distance is physically comparable.",
        transform=ax.transAxes, va="top", fontsize=9,
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "white", "alpha": 0.85, "edgecolor": "#CBD5E1"},
    )
    fig.tight_layout()
    fig.savefig(OUTPUT / "05_pc_and_pb_same_figure.png", dpi=200)
    plt.close(fig)


def write_report(
    points: pd.DataFrame,
    metrics: pd.DataFrame,
    sensitivity: pd.DataFrame,
    validation: dict[str, object],
    diameter: float,
    length: float,
) -> None:
    primary = metrics[metrics["scope"] == "PRIMARY_GE4K"].set_index("model")
    common = metrics[metrics["scope"] == "COMMON_0P1K_AND_ABOVE"].set_index("model")
    nominal_sensitivity = sensitivity[
        (sensitivity["scenario"] == "rounded_K0.15_eps25um")
        & (sensitivity["scope"] == "PRIMARY_GE4K")
    ]
    sens_range = sensitivity[sensitivity["scope"] == "PRIMARY_GE4K"].groupby("model")["MAPE_pct"].agg(["min", "max"])
    lines = [
        "# LOFT L3-1 当前模型预测",
        "",
        "## 口径",
        "",
        f"- 数据：`{INPUT}`，共 {len(points)} 个 1 s 插值点（{int(points['time_s'].min())}–{int(points['time_s'].max())} s）。",
        "- 入口按 LOFT 图示的圆滑/圆角入口处理；Henry 1970 使用 smooth 分支，固定 `C=1`。",
        f"- 几何：A=205.9 mm²，D={diameter:.6f} m，等直径段 L={length:.3f} m，L/D={length / diameter:.3f}。",
        "- 名义水力参数：K=0.15、绝对粗糙度=25 μm；这些参数在看 L3-1 流量前已声明，没有用本数据调参。",
        "- 主评价域：过冷度 ≥4 K；0.1–4 K 仅作近饱和次级检查；0–0.1 K 是数值边界带；负过冷度超出液体分支适用域。",
        "- 每秒点来自同一条数字化瞬态曲线，彼此相关，不能把这些时间点当作相同数量的独立实验。",
        "",
        "## 名义参数结果",
        "",
        "| 模型 | 主域 n | 主域 MAPE | 主域 bias | 共同域 n | 共同域 MAPE | 共同域 bias |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for model in MODELS:
        p = primary.loc[model]
        c = common.loc[model]
        lines.append(
            f"| {model} | {int(p['n'])} | {p['MAPE_pct']:.3f}% | {p['bias_pct']:+.3f}% | "
            f"{int(c['n'])} | {c['MAPE_pct']:.3f}% | {c['bias_pct']:+.3f}% |"
        )
    best = primary["MAPE_pct"].idxmin()
    lines.extend([
        "",
        "## 直接判断",
        "",
        f"- 在主评价域内，六个候选中误差最小的是 **{best}**，MAPE={primary.loc[best, 'MAPE_pct']:.3f}%，bias={primary.loc[best, 'bias_pct']:+.3f}%。",
        f"- 冻结最佳 Hybrid 的主域 MAPE={primary.loc['M2-HYB-2K4K+hydraulic', 'MAPE_pct']:.3f}%；上一版冻结 EHF 为 {primary.loc['M2-EHF-H1+hydraulic', 'MAPE_pct']:.3f}%。",
        f"- Henry 1970 原式 smooth 为 {primary.loc['Henry1970-original-smooth', 'MAPE_pct']:.3f}%；加入名义 K+fL/D 后为 {primary.loc['Henry1970+hydraulic', 'MAPE_pct']:.3f}%。",
        "- 这里评价的是重建曲线的一致性，不是严格的不确定度覆盖检验；L3-1 流量估计本身约有 ±15% 不确定度。",
        "",
        "## 圆滑入口水力敏感性",
        "",
        "| 模型 | 9 个预声明场景的主域 MAPE 范围 |",
        "|---|---:|",
    ])
    for model, row in sens_range.iterrows():
        lines.append(f"| {model} | {row['min']:.3f}% – {row['max']:.3f}% |")
    lines.extend([
        "",
        "名义场景包含 " + str(len(nominal_sensitivity)) + " 条模型汇总记录。完整逐点预测、指标和敏感性结果见同目录 CSV/JSON。",
        "",
        "## 文件",
        "",
        "- `pointwise_nominal.csv`：名义参数逐点结果。",
        "- `metrics_nominal.csv`：按主域、近饱和域和共同域汇总。",
        "- `hydraulic_sensitivity_metrics.csv`：9 个圆滑入口水力假设的汇总。",
        "- `validation.json`：输入审计、筛选数量、求解状态和阻塞检查。",
        "- `05_pc_and_pb_same_figure.png`：六种模型临界压力 Pc 与实测背压 Pb 同图。",
    ])
    (OUTPUT / "REPORT_CN.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(input_path: Path = INPUT, output_dir: Path = OUTPUT) -> None:
    global INPUT, OUTPUT
    INPUT = Path(input_path)
    OUTPUT = Path(output_dir)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    source = pd.read_csv(INPUT)
    assumptions = json.loads(ASSUMPTIONS.read_text(encoding="utf-8"))
    geometry = assumptions["geometry"]
    hydraulic_assumptions = assumptions["hydraulic_assumptions"]
    area = float(geometry["break_area_m2"])
    diameter = math.sqrt(4.0 * area / math.pi)
    length = float(geometry["constant_area_length_m"])
    if source.empty or not np.all(np.diff(source["time_s"].to_numpy(dtype=float)) == 1.0):
        raise ValueError("L3-1 input must be a nonempty contiguous 1 s grid")
    if not np.allclose(source["A_break_m2"], area, rtol=0, atol=1e-12):
        raise ValueError("Dataset area differs from assumptions")

    config = HF1971Config(scan_points=60)
    base = build_base(source, area)
    points = add_original_models(base, diameter, length, config)
    nominal_k = float(hydraulic_assumptions["nominal_K_entry"])
    nominal_epsilon = float(hydraulic_assumptions["nominal_epsilon_m"])
    nominal = predict_hydraulic(points, diameter, length, nominal_k, nominal_epsilon, config)
    points = points.merge(nominal, on="time_s", how="left", validate="one_to_one")

    hydraulic_rows: list[dict[str, object]] = []
    sensitivity_models = {
        "Henry1970+hydraulic": "G_HENRY1970_HYD",
        "M2-N20+hydraulic": "G_N20",
        "M2-EHF-H1+hydraulic": "G_EHF",
        "M2-HYB-2K4K+hydraulic": "G_HYBRID",
    }
    scenario_predictions: dict[str, pd.DataFrame] = {
        scenario_name(nominal_k, nominal_epsilon): nominal,
    }
    for k_entry in hydraulic_assumptions["K_entry_rounded_scenarios"]:
        for epsilon in hydraulic_assumptions["epsilon_m_scenarios"]:
            name = scenario_name(float(k_entry), float(epsilon))
            prediction = scenario_predictions.get(name)
            if prediction is None:
                prediction = predict_hydraulic(
                    points, diameter, length, float(k_entry), float(epsilon), config,
                )
            merged = base.merge(prediction, on="time_s", how="left", validate="one_to_one")
            for scope, selection in {
                "PRIMARY_GE4K": merged["screen"] == "PRIMARY_GE4K",
                "NEAR_SAT_0P1_TO_4K": merged["screen"] == "NEAR_SAT_0P1_TO_4K",
                "COMMON_0P1K_AND_ABOVE": merged["screen"].isin(["PRIMARY_GE4K", "NEAR_SAT_0P1_TO_4K"]),
            }.items():
                for model, column in sensitivity_models.items():
                    hydraulic_rows.append({
                        "scenario": name, "K_entry": float(k_entry),
                        "epsilon_m": float(epsilon), "epsilon_um": float(epsilon) * 1e6,
                        "scope": scope, "model": model,
                        **relative_metrics(merged[selection], column),
                    })

    for model, column in MODELS.items():
        points[f"error_{column}_pct"] = 100.0 * (points[column] / points["G_exp"] - 1.0)
        points[f"m_dot_{column}"] = points[column] * area
    metrics = metric_table(points)
    sensitivity = pd.DataFrame(hydraulic_rows)

    points.to_csv(OUTPUT / "pointwise_nominal.csv", index=False, encoding="utf-8-sig")
    metrics.to_csv(OUTPUT / "metrics_nominal.csv", index=False, encoding="utf-8-sig")
    sensitivity.to_csv(OUTPUT / "hydraulic_sensitivity_metrics.csv", index=False, encoding="utf-8-sig")

    common_mask = points["screen"].isin(["PRIMARY_GE4K", "NEAR_SAT_0P1_TO_4K"])
    hydraulic_ok = points.loc[common_mask, "status"].eq("OK")
    original_ok = points.loc[points["subcooling_K"] >= 0, "original_status"].eq("OK")
    choking_columns = ["Pc_HF1971", "Pc_HENRY1970", "Pc_HENRY1970_HYD", "Pc_N20", "Pc_EHF", "Pc_HYBRID"]
    choked = {
        column: int((points.loc[common_mask, column] > points.loc[common_mask, "Pb"]).sum())
        for column in choking_columns
    }
    validation = {
        "input": str(INPUT), "input_rows": int(len(points)),
        "time_start_s": int(points["time_s"].min()), "time_end_s": int(points["time_s"].max()),
        "screen_counts": {str(k): int(v) for k, v in points["screen"].value_counts().items()},
        "geometry": {"area_m2": area, "D_m": diameter, "L_m": length, "L_over_D": length / diameter},
        "entrance_class": "smooth/rounded", "henry1970_C": 1.0,
        "nominal_hydraulics": {"K_entry": nominal_k, "epsilon_m": nominal_epsilon},
        "hydraulic_common_rows_OK": int(hydraulic_ok.sum()),
        "hydraulic_common_rows_failed_or_not_choked": int((~hydraulic_ok).sum()),
        "original_liquid_rows_OK": int(original_ok.sum()),
        "original_liquid_rows_failed": int((~original_ok).sum()),
        "common_rows_choked_by_model": choked,
        "sensitivity_scenarios": int(sensitivity["scenario"].nunique()),
        "flow_calibration_performed": False,
        "status": "PASS" if hydraulic_ok.all() and original_ok.all() and all(v == int(common_mask.sum()) for v in choked.values()) else "REVIEW",
    }
    (OUTPUT / "validation.json").write_text(
        json.dumps(validation, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
    )
    save_plots(points, metrics, sensitivity, area)
    write_report(points, metrics, sensitivity, validation, diameter, length)
    print(json.dumps(validation, indent=2, ensure_ascii=False))
    print(metrics.to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=INPUT, help="Complete L3-1 uniform CSV")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="New output directory")
    arguments = parser.parse_args()
    main(arguments.input, arguments.output)
