"""Run the minimal upstream two-phase HF hydraulic A/B experiment.

Case A is the original HF two-phase branch with C=0.84.  Case B keeps the
same HF two-phase equations and replaces the fixed-C loss by the frozen
geometry-dependent ``K + f_D L/D`` backend.  Only rows satisfying the strict
experimental-quality filter ``0 < x0_reported < 1`` are evaluated.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

try:
    from ._common import PROJECT_ROOT
except ImportError:
    from HF_M0_M1.scripts._common import PROJECT_ROOT

from HF_M0_M1.baseline import HF1971Solver
from HF_M0_M1.m2_tp_hydraulic import (
    HF1971TwoPhaseHydraulicSolver,
    equivalent_zeta_from_C,
)


STEM = "TP_HF_C084_vs_explicitHydraulic"
CASE_A = "CASE_A_ORIGINAL_HF_C084"
CASE_B = "CASE_B_HF_EXPLICIT_HYDRAULIC"
REQUIRED_COLUMNS = [
    "source",
    "geometry_id",
    "run_id",
    "D_m",
    "L_m",
    "L_over_D",
    "P0_Pa",
    "x0_reported",
    "Pb_Pa",
    "G_exp_kgm2s",
]


def _metric_row(
    frame: pd.DataFrame,
    *,
    model: str,
    error_column: str,
    scope: str,
    source: str = "ALL",
    geometry_id: str = "ALL",
) -> dict[str, object]:
    errors = frame[error_column].astype(float)
    absolute = errors.abs()
    return {
        "model": model,
        "scope": scope,
        "source": source,
        "geometry_id": geometry_id,
        "n": int(len(frame)),
        "MAPE_pct": float(absolute.mean()),
        "bias_pct": float(errors.mean()),
        "P90_abs_error_pct": float(absolute.quantile(0.90)),
        "meets_MAPE_lt_10pct": bool(absolute.mean() < 10.0),
    }


def _metrics(points: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for model, error_column in (
        (CASE_A, "G_error_case_A_pct"),
        (CASE_B, "G_error_case_B_pct"),
    ):
        rows.append(
            _metric_row(
                points,
                model=model,
                error_column=error_column,
                scope="OVERALL",
            )
        )
        for source, group in points.groupby("source", sort=True):
            rows.append(
                _metric_row(
                    group,
                    model=model,
                    error_column=error_column,
                    scope="SOURCE",
                    source=str(source),
                )
            )
        for (source, geometry_id), group in points.groupby(
            ["source", "geometry_id"], sort=True
        ):
            rows.append(
                _metric_row(
                    group,
                    model=model,
                    error_column=error_column,
                    scope="GEOMETRY",
                    source=str(source),
                    geometry_id=str(geometry_id),
                )
            )
    return pd.DataFrame(rows)


def _load_hydraulic_metadata(path: Path) -> pd.DataFrame:
    metadata = pd.read_csv(path)
    required = [
        "source",
        "geometry_id",
        "D_m",
        "L_m",
        "epsilon_m",
        "K_entry",
        "K_method",
        "K_selection_method",
        "validation_class",
    ]
    missing = [column for column in required if column not in metadata.columns]
    if missing:
        raise ValueError(f"frozen hydraulic metadata is missing columns: {missing}")
    metadata = metadata[
        metadata["source"].isin(["MARVIKEN", "SOZZI_SUTHERLAND"])
    ].copy()
    if metadata["geometry_id"].duplicated().any():
        duplicates = metadata.loc[
            metadata["geometry_id"].duplicated(False), "geometry_id"
        ].tolist()
        raise ValueError(f"duplicate frozen hydraulic metadata: {duplicates}")
    if metadata[["epsilon_m", "K_entry"]].isna().any().any():
        raise ValueError("frozen two-phase hydraulic metadata contains missing values")
    return metadata


def _prepare_points(master_path: Path, metadata_path: Path) -> pd.DataFrame:
    master = pd.read_csv(master_path)
    missing = [column for column in REQUIRED_COLUMNS if column not in master.columns]
    if missing:
        raise ValueError(f"master table is missing required columns: {missing}")
    mask = master["x0_reported"].gt(0.0) & master["x0_reported"].lt(1.0)
    points = master.loc[mask].copy()
    if points.empty:
        raise ValueError("no rows satisfy the strict filter 0 < x0_reported < 1")
    if points[REQUIRED_COLUMNS].isna().any().any():
        counts = points[REQUIRED_COLUMNS].isna().sum()
        raise ValueError(f"selected two-phase rows have missing inputs:\n{counts[counts > 0]}")
    if points.duplicated(["source", "run_id"]).any():
        raise ValueError("selected two-phase rows contain duplicate source/run_id keys")

    metadata = _load_hydraulic_metadata(metadata_path)
    selected_geometries = set(points["geometry_id"])
    metadata_geometries = set(metadata["geometry_id"])
    missing_geometry = sorted(selected_geometries - metadata_geometries)
    if missing_geometry:
        raise ValueError(
            "selected two-phase rows lack frozen hydraulic metadata: "
            + ", ".join(missing_geometry)
        )
    points = points.merge(
        metadata[
            [
                "geometry_id",
                "epsilon_m",
                "K_entry",
                "K_method",
                "K_selection_method",
                "validation_class",
            ]
        ],
        on="geometry_id",
        how="left",
        validate="many_to_one",
    )
    return points.sort_values(["source", "geometry_id", "run_id"]).reset_index(drop=True)


def _run_models(points: pd.DataFrame) -> pd.DataFrame:
    original_solver = HF1971Solver()
    explicit_solver = HF1971TwoPhaseHydraulicSolver()
    rows: list[dict[str, object]] = []
    for record in points.to_dict("records"):
        row = dict(record)
        P0 = float(record["P0_Pa"])
        x0 = float(record["x0_reported"])
        G_exp = float(record["G_exp_kgm2s"])
        Pb = float(record["Pb_Pa"])
        try:
            case_a = original_solver.solve(
                P0, x0=x0, geometry="orifice_short_tube"
            )
            row.update(
                {
                    "case_A_status": "OK",
                    "case_A_warning": "; ".join(case_a.warnings),
                    "C_case_A": 0.84,
                    "zeta_equivalent_case_A": equivalent_zeta_from_C(0.84),
                    "Pc_case_A_Pa": case_a.Pt,
                    "G_case_A_kgm2s": case_a.Gc,
                    "G_error_case_A_pct": 100.0 * (case_a.Gc - G_exp) / G_exp,
                    "xeq_case_A": case_a.x_eq_t,
                    "N_case_A": case_a.N,
                    "eta_case_A": case_a.eta_c,
                    "residual_case_A": case_a.residual,
                    "root_count_case_A": case_a.root_count,
                    "iterations_case_A": case_a.iterations,
                    "case_A_choked_at_Pb": bool(case_a.Pt > Pb),
                }
            )
        except Exception as exc:
            row.update(
                {
                    "case_A_status": "FAILED",
                    "case_A_warning": f"{type(exc).__name__}: {exc}",
                }
            )

        try:
            case_b = explicit_solver.solve(
                P0,
                x0=x0,
                D=float(record["D_m"]),
                L=float(record["L_m"]),
                epsilon=float(record["epsilon_m"]),
                K_entry=float(record["K_entry"]),
            )
            row.update(
                {
                    "case_B_status": "OK",
                    "case_B_warning": "; ".join(case_b.warnings),
                    "C_case_B": 1.0,
                    "mu0_case_B_Pas": case_b.mu0_Pas,
                    "Re_case_B": case_b.Re,
                    "f_D_case_B": case_b.f_D,
                    "zeta_entry_case_B": case_b.zeta_entry,
                    "zeta_friction_case_B": case_b.zeta_friction,
                    "zeta_h_case_B": case_b.zeta_h,
                    "Pc_case_B_Pa": case_b.Pt,
                    "G_case_B_kgm2s": case_b.Gc,
                    "G_error_case_B_pct": 100.0 * (case_b.Gc - G_exp) / G_exp,
                    "xeq_case_B": case_b.x_eq_t,
                    "N_case_B": case_b.N,
                    "eta_case_B": case_b.eta_c,
                    "residual_case_B": case_b.residual,
                    "root_count_case_B": case_b.root_count,
                    "iterations_case_B": case_b.iterations,
                    "case_B_choked_at_Pb": bool(case_b.Pt > Pb),
                }
            )
        except Exception as exc:
            row.update(
                {
                    "case_B_status": "FAILED",
                    "case_B_warning": f"{type(exc).__name__}: {exc}",
                }
            )
        rows.append(row)
    return pd.DataFrame(rows)


def _plot_error_vs_ld(points: pd.DataFrame, output: Path) -> None:
    fig, ax = plt.subplots(figsize=(8.4, 5.6), constrained_layout=True)
    styles = [
        ("G_error_case_A_pct", "Original HF, C=0.84", "#4C78A8", "o"),
        ("G_error_case_B_pct", "HF + explicit $\\zeta_h$", "#E45756", "s"),
    ]
    for column, label, color, marker in styles:
        ax.scatter(
            points["L_over_D"],
            points[column],
            s=20,
            alpha=0.28,
            color=color,
            marker=marker,
            label=f"{label} (points)",
        )
        means = points.groupby("L_over_D", as_index=False)[column].mean()
        ax.plot(
            means["L_over_D"],
            means[column],
            color=color,
            marker=marker,
            linewidth=1.6,
            label=f"{label} (geometry mean)",
        )
    ax.axhline(0.0, color="black", linewidth=0.9)
    ax.set(
        xlabel="$L/D$",
        ylabel="Signed mass-flux error (%)",
        title="Upstream two-phase HF hydraulic A/B residuals",
    )
    ax.grid(alpha=0.2)
    ax.legend(fontsize=8, ncol=2)
    fig.savefig(output, dpi=220)
    plt.close(fig)


def _plot_zeta_vs_ld(points: pd.DataFrame, output: Path) -> None:
    fig, ax = plt.subplots(figsize=(8.2, 5.5), constrained_layout=True)
    for source, group in points.groupby("source", sort=True):
        ax.scatter(
            group["L_over_D"],
            group["zeta_h_case_B"],
            s=28,
            alpha=0.55,
            label=str(source).replace("_", " ").title(),
        )
    zeta_c = equivalent_zeta_from_C(0.84)
    ax.axhline(
        zeta_c,
        color="black",
        linestyle="--",
        linewidth=1.3,
        label=f"Fixed equivalent $\\zeta_C$={zeta_c:.3f}",
    )
    ax.set(
        xlabel="$L/D$",
        ylabel="$\\zeta_h=K+f_D L/D$",
        title="Frozen explicit hydraulic loss versus geometry",
    )
    ax.grid(alpha=0.2)
    ax.legend(fontsize=8)
    fig.savefig(output, dpi=220)
    plt.close(fig)


def _load_liquid_boundary_points(
    liquid_path: Path | None, master_path: Path
) -> pd.DataFrame:
    columns = ["source", "geometry_id", "run_id", "P0_Pa", "G_HYB", "subcooling_K"]
    if liquid_path is None or not liquid_path.is_file():
        return pd.DataFrame(columns=columns)
    liquid = pd.read_csv(liquid_path)
    required = {"source", "geometry_id", "run_id", "G_HYB"}
    if not required.issubset(liquid.columns):
        return pd.DataFrame(columns=columns)
    master = pd.read_csv(master_path)
    merged = liquid.merge(
        master[
            [
                "source",
                "geometry_id",
                "run_id",
                "P0_Pa",
                "x0_reported",
                "subcooling_K",
                "inlet_state",
            ]
        ],
        on=["source", "geometry_id", "run_id"],
        how="left",
        validate="one_to_one",
    )
    near_saturated = merged["subcooling_K"].le(1.0)
    sozzi_liquid = merged["source"].eq("SOZZI_SUTHERLAND") & merged[
        "x0_reported"
    ].le(0.0)
    return merged.loc[near_saturated | sozzi_liquid, columns].copy()


def _add_boundary_matches(
    points: pd.DataFrame, liquid: pd.DataFrame, selected_model: str
) -> pd.DataFrame:
    points = points.copy()
    points["boundary_liquid_run_id"] = ""
    points["boundary_liquid_P0_Pa"] = np.nan
    points["boundary_liquid_G_HYB_kgm2s"] = np.nan
    points["boundary_P0_relative_difference"] = np.nan
    points["boundary_gap_case_A_pct"] = np.nan
    points["boundary_gap_case_B_pct"] = np.nan
    for index, row in points.iterrows():
        candidates = liquid[
            liquid["geometry_id"].eq(row["geometry_id"])
            & liquid["source"].eq(row["source"])
        ]
        if candidates.empty:
            continue
        relative = (candidates["P0_Pa"] - row["P0_Pa"]).abs() / row["P0_Pa"]
        nearest_index = relative.idxmin()
        if float(relative.loc[nearest_index]) > 0.01:
            continue
        matched = candidates.loc[nearest_index]
        G_liquid = float(matched["G_HYB"])
        points.loc[index, "boundary_liquid_run_id"] = str(matched["run_id"])
        points.loc[index, "boundary_liquid_P0_Pa"] = float(matched["P0_Pa"])
        points.loc[index, "boundary_liquid_G_HYB_kgm2s"] = G_liquid
        points.loc[index, "boundary_P0_relative_difference"] = float(
            relative.loc[nearest_index]
        )
        points.loc[index, "boundary_gap_case_A_pct"] = (
            100.0 * (float(row["G_case_A_kgm2s"]) - G_liquid) / G_liquid
        )
        points.loc[index, "boundary_gap_case_B_pct"] = (
            100.0 * (float(row["G_case_B_kgm2s"]) - G_liquid) / G_liquid
        )
    selected_column = (
        "boundary_gap_case_B_pct" if selected_model == CASE_B else "boundary_gap_case_A_pct"
    )
    points["boundary_gap_selected_model_pct"] = points[selected_column]
    return points


def _plot_low_quality_boundary(
    points: pd.DataFrame, liquid: pd.DataFrame, output: Path, selected_model: str
) -> None:
    boundary = points[points["x0_reported"].lt(0.02)].copy()
    geometries = sorted(boundary["geometry_id"].unique())
    ncols = 2
    nrows = math.ceil(len(geometries) / ncols)
    fig, axes = plt.subplots(
        nrows,
        ncols,
        figsize=(11.5, 3.2 * nrows),
        constrained_layout=True,
        squeeze=False,
    )
    for ax, geometry_id in zip(axes.flat, geometries):
        group = boundary[boundary["geometry_id"].eq(geometry_id)]
        ax.scatter(
            group["x0_reported"],
            group["G_case_A_kgm2s"],
            s=22,
            alpha=0.7,
            color="#4C78A8",
            marker="o",
            label="Original HF, C=0.84",
        )
        ax.scatter(
            group["x0_reported"],
            group["G_case_B_kgm2s"],
            s=22,
            alpha=0.7,
            color="#E45756",
            marker="s",
            label="HF + explicit $\\zeta_h$",
        )
        liquid_group = liquid[liquid["geometry_id"].eq(geometry_id)]
        if not liquid_group.empty:
            ax.scatter(
                np.zeros(len(liquid_group)),
                liquid_group["G_HYB"],
                s=30,
                alpha=0.65,
                color="#54A24B",
                marker="^",
                label="Final liquid branch, near saturation",
            )
        ax.set_xscale("symlog", linthresh=1e-5, linscale=0.7)
        ax.set_title(str(geometry_id), fontsize=9)
        ax.set_xlabel("Upstream actual quality $x_0$")
        ax.set_ylabel("Predicted mass flux (kg m$^{-2}$ s$^{-1}$)")
        ax.grid(alpha=0.2)
    for ax in axes.flat[len(geometries) :]:
        ax.remove()
    axes.flat[0].legend(fontsize=7, loc="best")
    fig.savefig(output, dpi=220)
    plt.close(fig)


def _format_metrics_table(metrics: pd.DataFrame, scope: str) -> str:
    selected = metrics[metrics["scope"].eq(scope)].copy()
    columns = [
        "model",
        "source",
        "geometry_id",
        "n",
        "MAPE_pct",
        "bias_pct",
        "P90_abs_error_pct",
    ]
    selected = selected[columns]
    for column in ["MAPE_pct", "bias_pct", "P90_abs_error_pct"]:
        selected[column] = selected[column].map(lambda value: f"{value:.3f}")
    return _markdown_table(selected)


def _markdown_table(frame: pd.DataFrame) -> str:
    """Render a compact Markdown table without the optional tabulate package."""
    headers = [str(column) for column in frame.columns]
    rows = [[str(value) for value in row] for row in frame.itertuples(index=False, name=None)]

    def clean(value: str) -> str:
        return value.replace("|", "\\|").replace("\n", " ")

    lines = [
        "| " + " | ".join(clean(value) for value in headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    lines.extend(
        "| " + " | ".join(clean(value) for value in row) + " |" for row in rows
    )
    return "\n".join(lines)


def _write_report(
    output: Path,
    points: pd.DataFrame,
    metrics: pd.DataFrame,
    selected_model: str,
    support_plots_generated: bool,
) -> None:
    overall = metrics[metrics["scope"].eq("OVERALL")].set_index("model")
    a = overall.loc[CASE_A]
    b = overall.loc[CASE_B]
    either_passes = bool(a["MAPE_pct"] < 10.0 or b["MAPE_pct"] < 10.0)
    explicit_better = bool(b["MAPE_pct"] < a["MAPE_pct"])
    if either_passes:
        if selected_model == CASE_B:
            decision = "采用 Case B：显式水力达到验收线且总体 MAPE 更低。"
        else:
            decision = "保留 Case A：Original HF C=0.84 达到验收线且总体表现不差于 Case B。"
    else:
        decision = (
            "两套方法总体 MAPE 均明显高于 10%，当前最小 A/B 试验未通过验收线；"
            "按预设规则应进入原因诊断，但不得据此重新拟合 K、f_D、zeta_h 或经验修正系数。"
        )

    boundary = points[points["boundary_gap_selected_model_pct"].notna()]
    if boundary.empty:
        boundary_text = (
            "没有找到满足同一几何、入口压力相差不超过 1% 的近饱和液相点，"
            "因此只给出边界散点图，不对跳变大小作数值结论。"
        )
    else:
        abs_gap = boundary["boundary_gap_selected_model_pct"].abs()
        obvious_jump = bool(abs_gap.quantile(0.9) >= 20.0)
        boundary_text = (
            f"在 {len(boundary)} 个近邻匹配点（同一几何、入口压力差不超过 1%）中，"
            f"选定两相模型相对最终液相 Hybrid 的边界差值绝对值中位数为 "
            f"{abs_gap.median():.3f}%，P90 为 {abs_gap.quantile(0.9):.3f}%，"
            f"最大值为 {abs_gap.max():.3f}%。这些点不是严格同工况配对，只作为边界观察，"
            f"未为连续性修改任何公式。按 20% 作为“明显跳变”的观察阈值，当前结果为："
            f"{'存在明显跳变信号' if obvious_jump else '未见明显跳变信号'}。"
        )

    geometry_metrics = metrics[metrics["scope"].eq("GEOMETRY")].pivot(
        index=["source", "geometry_id"], columns="model", values="MAPE_pct"
    ).reset_index()
    zeta_by_geometry = (
        points.groupby(["source", "geometry_id"], as_index=False)["zeta_h_case_B"]
        .median()
        .rename(columns={"zeta_h_case_B": "median_zeta_h_case_B"})
    )
    diagnosis = geometry_metrics.merge(
        zeta_by_geometry, on=["source", "geometry_id"], how="left"
    )
    diagnosis["zeta_C084"] = equivalent_zeta_from_C(0.84)
    diagnosis["Delta_MAPE_B_minus_A_pp"] = (
        diagnosis[CASE_B] - diagnosis[CASE_A]
    )
    diagnosis = diagnosis.rename(
        columns={CASE_A: "MAPE_A_pct", CASE_B: "MAPE_B_pct"}
    )
    for column in [
        "MAPE_A_pct",
        "MAPE_B_pct",
        "median_zeta_h_case_B",
        "zeta_C084",
        "Delta_MAPE_B_minus_A_pp",
    ]:
        diagnosis[column] = diagnosis[column].map(lambda value: f"{value:.3f}")
    positive_a = int(points["G_error_case_A_pct"].gt(0.0).sum())
    positive_b = int(points["G_error_case_B_pct"].gt(0.0).sum())
    lower_loss_geometries = int(
        points.groupby("geometry_id")["zeta_h_case_B"].median().lt(
            equivalent_zeta_from_C(0.84)
        ).sum()
    )

    source_counts = points.groupby("source").size().rename("n").reset_index()
    geometry_counts = (
        points.groupby(["source", "geometry_id"]).size().rename("n").reset_index()
    )
    lines = [
        "# 上游两相 HF 水力修正最小 A/B 验证",
        "",
        "## 结论",
        "",
        f"- Case A（Original HF two-phase, C=0.84）：MAPE {a['MAPE_pct']:.3f}%，"
        f"bias {a['bias_pct']:+.3f}%，P90(|error|) {a['P90_abs_error_pct']:.3f}%。",
        f"- Case B（相同 HF two-phase physics + frozen explicit zeta_h）：MAPE "
        f"{b['MAPE_pct']:.3f}%，bias {b['bias_pct']:+.3f}%，"
        f"P90(|error|) {b['P90_abs_error_pct']:.3f}%。",
        f"- 至少一套达到 MAPE < 10%：{'是' if either_passes else '否'}。",
        f"- explicit hydraulic loss 是否优于 C=0.84：{'是' if explicit_better else '否'}。",
        f"- 当前按总体 MAPE 选定：`{selected_model}`。",
        f"- 决策：{decision}",
        "",
        "## 数据筛选",
        "",
        f"主表中严格满足 `0 < x0_reported < 1` 的点共 {len(points)} 个；"
        f"最小 x0={points['x0_reported'].min():.9g}，最大 x0={points['x0_reported'].max():.9g}。",
        "全部入选点的 P0、x0、D、L、L/D、Pb 和实验质量通量均非空；"
        "Case A/B 使用完全相同的 source/run_id 集合。Park 没有满足该筛选条件的两相点。",
        "",
        _markdown_table(source_counts),
        "",
        _markdown_table(geometry_counts),
        "",
        "## 模型控制",
        "",
        "- Case A 调用冻结的 Original HF 两相分支及 C=0.84。",
        "- Case B 保持相同的 HF Eq. (29)/(35)、N(x_E)、热物性和最高临界压力根选择；"
        "只把 `1/C^2` 替换为 `1+zeta_h`，其中 `zeta_h=K+f_D L/D`。",
        "- K、epsilon、Darcy f_D、Re 和几何规则直接读取冻结的 M2-H1R 元数据；"
        "本次两相实验没有拟合任何参数。",
        "- 两相计算没有调用 M2-EHF-H1 Eq. (7)/(8)，也没有使用 liquid-branch x_t 或 N20。",
        "",
        "## Overall",
        "",
        _format_metrics_table(metrics, "OVERALL"),
        "",
        "## By source",
        "",
        _format_metrics_table(metrics, "SOURCE"),
        "",
        "## By geometry",
        "",
        _format_metrics_table(metrics, "GEOMETRY"),
        "",
        "## 两套方法均未达标时的首轮原因诊断",
        "",
        f"Case A 有 {positive_a}/{len(points)} 点为正误差，Case B 有 "
        f"{positive_b}/{len(points)} 点为正误差；MAPE 与正 bias 接近，说明主特征是系统性高估，"
        "不是少量正负离群点相互抵消。",
        f"固定 C=0.84 在当前压力损失等效关系下对应 zeta_C="
        f"{equivalent_zeta_from_C(0.84):.3f}。七个几何中有 {lower_loss_geometries} 个的冻结显式"
        " zeta_h 中位数低于该固定等效值，因此 Case B 在这些几何上反而减小了损失并进一步抬高预测。"
        "只有显式 zeta_h 高于 zeta_C 的几何会明显降低预测；这解释了 Sozzi 和部分 Marviken 几何"
        "为何改善、其余几何为何恶化。",
        "这项诊断表明，仅用冻结的 geometry-dependent hydraulic loss 替换 C=0.84，"
        "不足以把当前两相数据误差压到 10% 内；本报告不据此调整 HF 两相公式或回拟水力参数。",
        "",
        _markdown_table(diagnosis),
        "",
        "## L/D 支撑图",
        "",
        (
            "Case B 的总体 MAPE 不高于 Case A，因此生成了 `error_vs_L_over_D.png` 和 "
            "`zeta_h_vs_L_over_D.png`。"
            if support_plots_generated
            else "Case B 的总体 MAPE 高于 Case A；按预设规则不生成用于支持显式水力的两张 L/D 论文图。"
        ),
        "",
        "## 低品质边界",
        "",
        boundary_text,
        "",
        "边界图 `low_quality_boundary_continuity.png` 只用于观察，不作公式修正。"
        "图中的 x0=0 液相标记来自现有最终液相 Hybrid 的近饱和点；由于不是严格一一配对，"
        "不能把所有视觉差异都归因于分支不连续。",
        "",
        "## 输出",
        "",
        f"- `{STEM}_all_points.csv`",
        f"- `{STEM}_metrics.csv`",
        f"- `{STEM}_report.md`",
        f"- `{STEM}_validation.json`",
        "- `low_quality_boundary_continuity.png`",
    ]
    if support_plots_generated:
        lines.extend(["- `error_vs_L_over_D.png`", "- `zeta_h_vs_L_over_D.png`"])
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=PROJECT_ROOT / "data/critical_flow_master.csv",
    )
    parser.add_argument(
        "--hydraulic-metadata",
        type=Path,
        default=PROJECT_ROOT / "results/m2_h1r/geometry_hydraulic_metadata.csv",
    )
    parser.add_argument(
        "--liquid-results",
        type=Path,
        default=PROJECT_ROOT / "results/m2_hyb_1/M2_HYB_1_prediction_points.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "results/m2_tp_hydraulic_ab",
    )
    parser.add_argument(
        "--reuse-computed",
        action="store_true",
        help="Reuse a complete existing all-points CSV and regenerate metrics/report/plots.",
    )
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    selected = _prepare_points(args.input, args.hydraulic_metadata)
    all_points_path = args.output_dir / f"{STEM}_all_points.csv"
    if args.reuse_computed and all_points_path.is_file():
        all_results = pd.read_csv(all_points_path)
        selected_keys = set(zip(selected["source"], selected["run_id"]))
        reused_keys = set(zip(all_results["source"], all_results["run_id"]))
        if selected_keys != reused_keys or len(all_results) != len(selected):
            raise ValueError("existing all-points CSV does not match the current strict filter")
    else:
        all_results = _run_models(selected)
    failed_a = int(all_results["case_A_status"].ne("OK").sum())
    failed_b = int(all_results["case_B_status"].ne("OK").sum())
    if failed_a or failed_b:
        all_results.to_csv(all_points_path, index=False, encoding="utf-8-sig")
        raise RuntimeError(
            f"A/B calculation failed for Case A={failed_a}, Case B={failed_b}; "
            f"partial rows written to {all_points_path}"
        )

    metrics = _metrics(all_results)
    overall = metrics[metrics["scope"].eq("OVERALL")].set_index("model")
    selected_model = (
        CASE_B
        if overall.loc[CASE_B, "MAPE_pct"] < overall.loc[CASE_A, "MAPE_pct"]
        else CASE_A
    )

    liquid_boundary = _load_liquid_boundary_points(args.liquid_results, args.input)
    all_results = _add_boundary_matches(all_results, liquid_boundary, selected_model)
    support_plots_generated = bool(
        overall.loc[CASE_B, "MAPE_pct"] <= overall.loc[CASE_A, "MAPE_pct"]
    )
    if support_plots_generated:
        _plot_error_vs_ld(all_results, args.output_dir / "error_vs_L_over_D.png")
        _plot_zeta_vs_ld(all_results, args.output_dir / "zeta_h_vs_L_over_D.png")
    _plot_low_quality_boundary(
        all_results,
        liquid_boundary,
        args.output_dir / "low_quality_boundary_continuity.png",
        selected_model,
    )

    metrics_path = args.output_dir / f"{STEM}_metrics.csv"
    report_path = args.output_dir / f"{STEM}_report.md"
    validation_path = args.output_dir / f"{STEM}_validation.json"
    all_results.to_csv(all_points_path, index=False, encoding="utf-8-sig")
    metrics.to_csv(metrics_path, index=False, encoding="utf-8-sig")
    _write_report(
        report_path,
        all_results,
        metrics,
        selected_model,
        support_plots_generated,
    )

    validation = {
        "status": "PASS",
        "strict_filter": "0 < x0_reported < 1",
        "selected_points": int(len(all_results)),
        "source_counts": {
            str(key): int(value)
            for key, value in all_results.groupby("source").size().items()
        },
        "geometry_counts": {
            str(key): int(value)
            for key, value in all_results.groupby("geometry_id").size().items()
        },
        "x0_min": float(all_results["x0_reported"].min()),
        "x0_max": float(all_results["x0_reported"].max()),
        "case_A_failures": failed_a,
        "case_B_failures": failed_b,
        "case_A_all_above_backpressure": bool(all_results["case_A_choked_at_Pb"].all()),
        "case_B_all_above_backpressure": bool(all_results["case_B_choked_at_Pb"].all()),
        "same_point_set": True,
        "parameters_refitted": False,
        "liquid_EHF_called_by_two_phase_models": False,
        "selected_model_by_overall_MAPE": selected_model,
        "support_plots_generated": support_plots_generated,
        "boundary_close_matches": int(
            all_results["boundary_gap_selected_model_pct"].notna().sum()
        ),
    }
    validation_path.write_text(
        json.dumps(validation, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "selected_points": len(all_results),
                "case_A_MAPE_pct": overall.loc[CASE_A, "MAPE_pct"],
                "case_B_MAPE_pct": overall.loc[CASE_B, "MAPE_pct"],
                "selected_model": selected_model,
                "output_dir": str(args.output_dir),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
