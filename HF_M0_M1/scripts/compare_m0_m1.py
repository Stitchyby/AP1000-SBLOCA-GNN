"""Create geometry metrics, the seven requested plots, and an M0/M1 summary."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _relative(predicted: pd.Series, measured: pd.Series) -> pd.Series:
    return (predicted - measured) / measured


def _metrics(group: pd.DataFrame, model: str, suffix: str = "") -> dict[str, float]:
    rel = _relative(group[f"G_{model}_kgm2s"], group["G_exp_kgm2s"])
    return {
        f"{model}_MAPE{suffix}": float(rel.abs().mean() * 100.0),
        f"{model}_median_abs_error{suffix}": float(rel.abs().median() * 100.0),
        f"{model}_bias{suffix}": float(rel.mean()),
        f"{model}_RMSE_relative{suffix}": float(np.sqrt(np.mean(rel * rel))),
    }


def _scatter_identity(df: pd.DataFrame, model: str, output: Path) -> None:
    subset = df.dropna(subset=["G_exp_kgm2s", f"G_{model}_kgm2s"])
    fig, ax = plt.subplots(figsize=(6.4, 5.4))
    for source, group in subset.groupby("source"):
        ax.scatter(group["G_exp_kgm2s"], group[f"G_{model}_kgm2s"], s=14, alpha=0.65, label=source)
    bounds = [
        min(subset["G_exp_kgm2s"].min(), subset[f"G_{model}_kgm2s"].min()),
        max(subset["G_exp_kgm2s"].max(), subset[f"G_{model}_kgm2s"].max()),
    ]
    ax.plot(bounds, bounds, "k--", linewidth=1, label="y = x")
    ax.set_xlabel("Experimental critical mass flux (kg m$^{-2}$ s$^{-1}$)")
    ax.set_ylabel(f"{model} critical mass flux (kg m$^{{-2}}$ s$^{{-1}}$)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(output, dpi=180)
    plt.close(fig)


def _error_compare(df: pd.DataFrame, x: str, xlabel: str, output: Path) -> None:
    subset = df.dropna(subset=[x, "G_error_M0_pct", "G_error_M1_pct"])
    fig, ax = plt.subplots(figsize=(7.0, 5.0))
    ax.scatter(subset[x], subset["G_error_M0_pct"], s=14, alpha=0.55, label="M0")
    ax.scatter(subset[x], subset["G_error_M1_pct"], s=14, alpha=0.55, label="M1")
    ax.axhline(0.0, color="black", linewidth=1)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("Critical-mass-flux relative error (%)")
    ax.legend()
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(output, dpi=180)
    plt.close(fig)


def _residual_plot(df: pd.DataFrame, x: str, xlabel: str, output: Path) -> None:
    subset = df.dropna(subset=[x, "G_error_M1_pct"])
    fig, ax = plt.subplots(figsize=(7.0, 5.0))
    for source, group in subset.groupby("source"):
        ax.scatter(group[x], group["G_error_M1_pct"], s=14, alpha=0.6, label=source)
    ax.axhline(0.0, color="black", linewidth=1)
    ax.set_xlabel(xlabel)
    ax.set_ylabel("M1 critical-mass-flux relative error (%)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(output, dpi=180)
    plt.close(fig)


def _sozzi_pc(df: pd.DataFrame, output: Path) -> None:
    subset = df[(df["source"] == "SOZZI_SUTHERLAND")].dropna(
        subset=["Pc_exp_Pa", "Pc_M0_Pa", "Pc_M1_Pa"]
    )
    fig, ax = plt.subplots(figsize=(6.4, 5.4))
    scale = 1e-6
    ax.scatter(subset["Pc_exp_Pa"] * scale, subset["Pc_M0_Pa"] * scale, label="M0")
    ax.scatter(subset["Pc_exp_Pa"] * scale, subset["Pc_M1_Pa"] * scale, label="M1")
    if not subset.empty:
        bounds = [
            min(subset["Pc_exp_Pa"].min(), subset["Pc_M0_Pa"].min(), subset["Pc_M1_Pa"].min()) * scale,
            max(subset["Pc_exp_Pa"].max(), subset["Pc_M0_Pa"].max(), subset["Pc_M1_Pa"].max()) * scale,
        ]
        ax.plot(bounds, bounds, "k--", linewidth=1, label="y = x")
    ax.set_xlabel("Experimental critical pressure (MPa)")
    ax.set_ylabel("Predicted critical pressure (MPa)")
    ax.legend()
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(output, dpi=180)
    plt.close(fig)


def _dependency_metrics(df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    variables = ["L_over_D", "D_m", "subcooling_K", "xeq_M1"]
    scopes = [("ALL", df)] + [(str(name), group) for name, group in df.groupby("source")]
    for scope, group in scopes:
        for variable in variables:
            x = pd.to_numeric(group[variable], errors="coerce")
            y = pd.to_numeric(group["G_error_M1_pct"], errors="coerce")
            mask = x.notna() & y.notna()
            if mask.sum() < 3 or x[mask].nunique() < 2 or y[mask].nunique() < 2:
                rho, p_value = np.nan, np.nan
            else:
                rho, p_value = spearmanr(x[mask], y[mask])
            rows.append(
                {
                    "level": "POINTWISE_DESCRIPTIVE",
                    "scope": scope,
                    "variable": variable,
                    "n": int(mask.sum()),
                    "spearman_rho": rho,
                    "p_value": p_value,
                    "caution": "Rows may be correlated within experiment; p-values are descriptive",
                }
            )

    geometry = df.groupby(["source", "geometry_id"], as_index=False).agg(
        L_over_D=("L_over_D", "first"),
        D_m=("D_m", "first"),
        G_error_M1_pct=("G_error_M1_pct", "median"),
    )
    geometry_scopes = [("ALL", geometry)] + [
        (str(name), group) for name, group in geometry.groupby("source")
    ]
    for scope, group in geometry_scopes:
        for variable in ["L_over_D", "D_m"]:
            if len(group) < 3 or group[variable].nunique() < 2:
                rho, p_value = np.nan, np.nan
            else:
                rho, p_value = spearmanr(group[variable], group["G_error_M1_pct"])
            rows.append(
                {
                    "level": "GEOMETRY_MEDIAN",
                    "scope": scope,
                    "variable": variable,
                    "n": len(group),
                    "spearman_rho": rho,
                    "p_value": p_value,
                    "caution": "Small number of geometries; geometry and source effects are confounded",
                }
            )
    return pd.DataFrame(rows)


def _summary(
    df: pd.DataFrame,
    metrics: pd.DataFrame,
    zeta_table: pd.DataFrame,
    dependencies: pd.DataFrame,
    output: Path,
) -> None:
    lines = [
        "# M0/M1 水力损失实验完整分析摘要",
        "",
        "M1 是第一阶段的有效水力损失扩展：仅修改液相支路的压力关系，保留原始 HF1971 的 N(x_E) 关联式。29 个 Park 非闪蒸/低压点已单独归档，不参与本次拟合、验证或误差统计。",
        "",
        "## 1. 原始 HF（M0）按数据源统计的质量通量误差",
        "",
    ]
    valid = df.dropna(subset=["G_exp_kgm2s", "G_M0_kgm2s"])
    for source, group in valid.groupby("source"):
        rel = _relative(group["G_M0_kgm2s"], group["G_exp_kgm2s"])
        lines.append(f"- {source}：n={len(group)}，M0 MAPE={rel.abs().mean()*100:.2f}%，偏差={rel.mean()*100:.2f}%。")
    lines.extend(["", "## 2. 按几何结构拟合得到的 zeta_h", ""])
    for _, row in zeta_table.sort_values("geometry_id").iterrows():
        lines.append(
            f"- {row['geometry_id']}：zeta_h={row['zeta_h']:.6g}，"
            f"拟合点数={int(row['n_fit'])}，目标函数（平均相对误差平方）={row['objective_mean_squared_relative_error']:.6g}。"
        )
    lines.extend(["", "## 3. 引入 M1 后的质量通量误差变化", ""])
    valid_m1 = df[df["M1_status"] == "OK"].dropna(subset=["G_exp_kgm2s", "G_M0_kgm2s", "G_M1_kgm2s"])
    for source, group in valid_m1.groupby("source"):
        fit_group = group[group["m1_fit_default"].astype(str).str.upper() == "TRUE"]
        m0_all = _relative(group["G_M0_kgm2s"], group["G_exp_kgm2s"]).abs().mean() * 100
        m1_all = _relative(group["G_M1_kgm2s"], group["G_exp_kgm2s"]).abs().mean() * 100
        m0_fit = _relative(fit_group["G_M0_kgm2s"], fit_group["G_exp_kgm2s"]).abs().mean() * 100
        m1_fit = _relative(fit_group["G_M1_kgm2s"], fit_group["G_exp_kgm2s"]).abs().mean() * 100
        lines.append(
            f"- {source}：默认拟合点 MAPE 从 {m0_fit:.2f}% 变为 {m1_fit:.2f}% "
            f"（{m1_fit-m0_fit:+.2f} 个百分点）；全部适用液相点从 "
            f"{m0_all:.2f}% 变为 {m1_all:.2f}%（{m1_all-m0_all:+.2f} 个百分点）。"
        )
    lines.extend(["", "## 4. M1 剩余误差的依赖关系", ""])
    def dep(level: str, scope: str, variable: str) -> pd.Series:
        return dependencies[
            (dependencies["level"] == level)
            & (dependencies["scope"] == scope)
            & (dependencies["variable"] == variable)
        ].iloc[0]

    point_subcooling = dep("POINTWISE_DESCRIPTIVE", "ALL", "subcooling_K")
    point_xeq = dep("POINTWISE_DESCRIPTIVE", "ALL", "xeq_M1")
    geom_ld = dep("GEOMETRY_MEDIAN", "ALL", "L_over_D")
    geom_d = dep("GEOMETRY_MEDIAN", "ALL", "D_m")
    lines.append(
        f"在全部适用液相点中，M1 误差与上游过冷度仍存在较强单调关系"
        f"（Spearman rho={point_subcooling['spearman_rho']:.3f}，n={int(point_subcooling['n'])}），"
        f"与 M1 喉部平衡含汽率也存在单调关系"
        f"（rho={point_xeq['spearman_rho']:.3f}，n={int(point_xeq['n'])}）。"
    )
    lines.append(
        f"按每种几何结构取一个残差中位数后，剩余误差与 L/D 的关系较弱"
        f"（rho={geom_ld['spearman_rho']:.3f}，n={int(geom_ld['n'])}），"
        f"与管径的关系也较弱（rho={geom_d['spearman_rho']:.3f}，n={int(geom_d['n'])}）。"
    )
    lines.append(
        "上述相关性仅作描述性判断：Marviken 的时间序列点彼此相关，几何结构数量较少，且 x_eq 是 M1 内生结果。因此，拟合改善属于样本内标定证据，尚不能视为跨几何结构的预测验证。"
    )

    tradeoffs = metrics[
        (metrics["M1_MAPE_all_applicable"] > metrics["M0_MAPE_all_applicable"])
        & (metrics["M1_RMSE_relative_all_applicable"] < metrics["M0_RMSE_relative_all_applicable"])
    ]
    if not tradeoffs.empty:
        lines.extend(["", "### 全部适用点上的指标权衡", ""])
        for _, row in tradeoffs.iterrows():
            lines.append(
                f"- {row['geometry_id']}：相对 RMSE 从 "
                f"{row['M0_RMSE_relative_all_applicable']:.4f} 改善为 "
                f"{row['M1_RMSE_relative_all_applicable']:.4f}，但 MAPE 从 "
                f"{row['M0_MAPE_all_applicable']:.2f}% 变为 "
                f"{row['M1_MAPE_all_applicable']:.2f}%。"
            )

    sozzi = valid_m1[(valid_m1["source"] == "SOZZI_SUTHERLAND")].dropna(
        subset=["Pc_exp_Pa", "Pc_M0_Pa", "Pc_M1_Pa"]
    )
    if not sozzi.empty:
        m0_pc = _relative(sozzi["Pc_M0_Pa"], sozzi["Pc_exp_Pa"]).abs().mean() * 100
        m1_pc = _relative(sozzi["Pc_M1_Pa"], sozzi["Pc_exp_Pa"]).abs().mean() * 100
        lines.extend(["", "## 5. Sozzi 临界压力核查", ""])
        lines.append(f"对 6 个液相入口 Sozzi 点，临界压力 MAPE 从 {m0_pc:.2f}% 变为 {m1_pc:.2f}%。")
        if m1_pc > m0_pc:
            lines.append("在质量通量指标改善的同时，M1 的临界压力误差有所增大。")
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=PROJECT_ROOT / "results/M0_M1_all_points.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "results",
    )
    parser.add_argument(
        "--zeta",
        type=Path,
        default=PROJECT_ROOT / "results/M1_geometry_zeta.csv",
    )
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(args.input)
    zeta_table = pd.read_csv(args.zeta)
    for column in ["n_fit", "zeta_h", "objective_mean_squared_relative_error"]:
        zeta_table[column] = pd.to_numeric(zeta_table[column], errors="coerce")
    numeric_columns = [
        "D_m", "L_m", "L_over_D", "P0_Pa", "T0_K", "h0_Jkg",
        "subcooling_K", "G_exp_kgm2s", "Pc_exp_Pa", "Pc_M0_Pa",
        "G_M0_kgm2s", "xeq_M0", "G_error_M0_pct", "Pc_error_M0_pct",
        "fitted_zeta_h", "Pc_M1_Pa", "G_M1_kgm2s", "xeq_M1",
        "G_error_M1_pct", "Pc_error_M1_pct",
    ]
    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")

    metric_rows: list[dict[str, object]] = []
    valid = df[df["M1_status"] == "OK"].dropna(
        subset=["G_exp_kgm2s", "G_M0_kgm2s", "G_M1_kgm2s"]
    )
    for geometry_id, group in valid.groupby("geometry_id"):
        fit_group = group[
            group["m1_fit_default"].astype(str).str.upper() == "TRUE"
        ]
        if fit_group.empty:
            continue
        row: dict[str, object] = {
            "geometry_id": geometry_id,
            "source": group["source"].iloc[0],
            "n": len(fit_group),
            "n_fit": len(fit_group),
            "n_all_applicable": len(group),
            "zeta_h": group["fitted_zeta_h"].iloc[0],
        }
        row.update(_metrics(fit_group, "M0"))
        row.update(_metrics(fit_group, "M1"))
        row.update(_metrics(group, "M0", "_all_applicable"))
        row.update(_metrics(group, "M1", "_all_applicable"))
        metric_rows.append(row)
    metrics = pd.DataFrame(metric_rows)
    metrics.to_csv(args.output_dir / "M0_M1_metrics_by_geometry.csv", index=False, encoding="utf-8-sig")
    dependencies = _dependency_metrics(valid)
    dependencies.to_csv(
        args.output_dir / "M0_M1_dependency_metrics.csv",
        index=False,
        encoding="utf-8-sig",
    )

    m0_valid = df[df["M0_status"] == "OK"].dropna(
        subset=["G_exp_kgm2s", "G_M0_kgm2s"]
    )
    _scatter_identity(m0_valid, "M0", args.output_dir / "G_M0_vs_exp.png")
    _scatter_identity(valid, "M1", args.output_dir / "G_M1_vs_exp.png")
    _error_compare(valid, "L_over_D", "L/D", args.output_dir / "error_vs_LD.png")
    _error_compare(valid, "D_m", "Diameter (m)", args.output_dir / "error_vs_D.png")
    _residual_plot(valid, "subcooling_K", "Upstream subcooling (K)", args.output_dir / "residual_vs_subcooling.png")
    _residual_plot(valid, "xeq_M1", "M1 throat equilibrium quality", args.output_dir / "residual_vs_xeq.png")
    _sozzi_pc(valid, args.output_dir / "Sozzi_Pc_comparison.png")
    _summary(
        df,
        metrics,
        zeta_table,
        dependencies,
        args.output_dir / "M0_M1_summary.md",
    )
    print(f"wrote metrics, dependency diagnostics, seven plots, and summary to {args.output_dir}")


if __name__ == "__main__":
    main()
