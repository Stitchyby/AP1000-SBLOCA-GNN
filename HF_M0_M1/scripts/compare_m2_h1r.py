"""Create M2-H1R scoped metrics and the principal M2-H1 diagnostic figures."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from HF_M0_M1.scripts._common import PROJECT_ROOT


MODELS = {
    "M0": "G_M0_kgm2s",
    "M1": "G_M1_kgm2s",
    "M2-H1R": "G_M2H1R_kgm2s",
}
COLORS = {"M0": "#9CA3AF", "M1": "#2563EB", "M2-H1R": "#DC2626"}


def _metrics(frame: pd.DataFrame, prediction: str) -> dict[str, float]:
    rel = frame[prediction] / frame["G_exp_kgm2s"] - 1.0
    return {
        "n": int(len(rel)),
        "MAPE_pct": float(rel.abs().mean() * 100.0),
        "median_absolute_relative_error_pct": float(rel.abs().median() * 100.0),
        "bias_pct": float(rel.mean() * 100.0),
        "relative_RMSE": float(np.sqrt(np.mean(rel * rel))),
        "P90_absolute_relative_error_pct": float(rel.abs().quantile(0.9) * 100.0),
    }


def _metric_table(valid: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for scope, column in (("source", "source"), ("geometry", "geometry_id"), ("validation_class", "validation_class")):
        for value, group in valid.groupby(column):
            for model, prediction in MODELS.items():
                clean = group.dropna(subset=[prediction, "G_exp_kgm2s"])
                if not clean.empty:
                    rows.append({"scope": scope, "scope_value": value, "model": model, **_metrics(clean, prediction)})
    return pd.DataFrame(rows)


def _save(fig: plt.Figure, path: Path) -> None:
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _scatter_identity(valid: pd.DataFrame, output: Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 6))
    for source, group in valid.groupby("source"):
        ax.scatter(group["G_exp_kgm2s"], group["G_M2H1R_kgm2s"], s=17, alpha=0.6, label=source)
    lo = min(valid["G_exp_kgm2s"].min(), valid["G_M2H1R_kgm2s"].min())
    hi = max(valid["G_exp_kgm2s"].max(), valid["G_M2H1R_kgm2s"].max())
    ax.plot([lo, hi], [lo, hi], "k--", lw=1)
    ax.set(xlabel="Experimental mass flux (kg m$^{-2}$ s$^{-1}$)", ylabel="M2-H1R mass flux (kg m$^{-2}$ s$^{-1}$)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    _save(fig, output)


def _error_vs_ld(valid: pd.DataFrame, output: Path) -> None:
    fig, ax = plt.subplots(figsize=(8, 5))
    for model, prediction in MODELS.items():
        error = 100.0 * (valid[prediction] / valid["G_exp_kgm2s"] - 1.0)
        ax.scatter(valid["L_over_D"], error, s=13, alpha=0.45, label=model, color=COLORS[model])
    ax.axhline(0.0, color="black", lw=1)
    ax.set(xlabel="L/D", ylabel="Mass-flux error (%)")
    ax.legend()
    ax.grid(alpha=0.2)
    _save(fig, output)


def _residual_scatter(valid: pd.DataFrame, x: str, xlabel: str, output: Path) -> None:
    clean = valid.dropna(subset=[x, "G_error_M2H1R_pct"])
    fig, ax = plt.subplots(figsize=(7, 5))
    for source, group in clean.groupby("source"):
        ax.scatter(group[x], group["G_error_M2H1R_pct"], s=17, alpha=0.6, label=source)
    ax.axhline(0.0, color="black", lw=1)
    ax.set(xlabel=xlabel, ylabel="M2-H1R mass-flux error (%)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    _save(fig, output)


def _friction_plot(valid: pd.DataFrame, output: Path) -> None:
    valid = valid.dropna(subset=["Re_M2H1R", "f_D_M2H1R"])
    fig, ax = plt.subplots(figsize=(7, 5))
    for source, group in valid.groupby("source"):
        ax.scatter(group["Re_M2H1R"], group["f_D_M2H1R"], s=16, alpha=0.6, label=source)
    ax.set_xscale("log")
    ax.set(xlabel="Re", ylabel="Darcy friction factor")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    _save(fig, output)


def _hydraulic_loss_plot(valid: pd.DataFrame, output: Path) -> None:
    grouped = valid.groupby(["source", "geometry_id"])["zeta_H1R"].median().sort_index()
    fig, ax = plt.subplots(figsize=(11, 6))
    x = np.arange(len(grouped))
    colors = [{"PARK": "#F59E0B", "SOZZI_SUTHERLAND": "#16A34A", "MARVIKEN": "#2563EB"}.get(source, "#6B7280") for source, _ in grouped.index]
    ax.bar(x, grouped.values, color=colors)
    ax.set_xticks(x, [geometry for _, geometry in grouped.index], rotation=55, ha="right", fontsize=8)
    ax.set_ylabel("Median hydraulic loss zeta")
    ax.grid(axis="y", alpha=0.2)
    _save(fig, output)


def _zeta_compare(valid: pd.DataFrame, output: Path) -> None:
    clean = valid.dropna(subset=["fitted_zeta_h", "zeta_H1R"])
    fig, ax = plt.subplots(figsize=(6, 6))
    for source, group in clean.groupby("source"):
        ax.scatter(group["zeta_H1R"], group["fitted_zeta_h"], s=17, alpha=0.6, label=source)
    lo = min(clean["zeta_H1R"].min(), clean["fitted_zeta_h"].min())
    hi = max(clean["zeta_H1R"].max(), clean["fitted_zeta_h"].max())
    ax.plot([lo, hi], [lo, hi], "k--", lw=1)
    ax.set(xlabel="M2-H1R hydraulic baseline zeta", ylabel="M1 fitted zeta")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    _save(fig, output)


def _delta_plot(valid: pd.DataFrame, x: str, xlabel: str, output: Path) -> None:
    clean = valid.dropna(subset=[x, "Delta_zeta_M1_minus_H1R"])
    fig, ax = plt.subplots(figsize=(7, 5))
    for source, group in clean.groupby("source"):
        ax.scatter(group[x], group["Delta_zeta_M1_minus_H1R"], s=17, alpha=0.6, label=source)
    ax.axhline(0.0, color="black", lw=1)
    ax.set(xlabel=xlabel, ylabel="M1 fitted zeta - M2-H1R zeta")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    _save(fig, output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "results/m2_h1r/M2H1R_all_points.csv")
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "results/m2_h1r")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(args.input)
    numeric = [
        "G_exp_kgm2s", "G_M0_kgm2s", "G_M1_kgm2s", "G_M2H1R_kgm2s", "L_over_D",
        "subcooling_K", "xeq_M2H1R", "Re_M2H1R", "f_D_M2H1R", "zeta_entry_M2H1R",
        "zeta_friction_M2H1R", "zeta_H1R", "fitted_zeta_h", "Delta_zeta_M1_minus_H1R",
        "G_error_M2H1R_pct", "zeta_cold_CV", "zeta_model_a", "zeta_model_b_log10_Re",
    ]
    for column in numeric:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    valid = df[(df["M2H1R_status"] == "OK") & (df["evaluation_role"] == "PREDICTION")].dropna(subset=["G_exp_kgm2s", "G_M2H1R_kgm2s"])
    _metric_table(valid).to_csv(args.output_dir / "M2H1R_metrics.csv", index=False, encoding="utf-8-sig")
    _scatter_identity(valid, args.output_dir / "01_G_M2H1R_vs_exp.png")
    _error_vs_ld(valid, args.output_dir / "02_error_vs_LD.png")
    _residual_scatter(valid, "subcooling_K", "Upstream subcooling (K)", args.output_dir / "03_M2H1R_error_vs_subcooling.png")
    _residual_scatter(valid, "xeq_M2H1R", "M2-H1R throat equilibrium quality", args.output_dir / "04_M2H1R_error_vs_xeq.png")
    _friction_plot(valid, args.output_dir / "05_fD_vs_Re.png")
    _hydraulic_loss_plot(valid, args.output_dir / "06_hydraulic_loss_by_geometry.png")
    _zeta_compare(valid, args.output_dir / "07_M1_zeta_vs_M2H1R_zeta.png")
    _delta_plot(valid, "subcooling_K", "Upstream subcooling (K)", args.output_dir / "08_Delta_zeta_vs_subcooling.png")
    _delta_plot(valid, "xeq_M2H1R", "M2-H1R throat equilibrium quality", args.output_dir / "09_Delta_zeta_vs_xeq.png")
    park = valid[valid["source"] == "PARK"]
    park_metric = _metrics(park, "G_M2H1R_kgm2s")
    geometry_lines = []
    for geometry, group in park.groupby("geometry_id"):
        metric = _metrics(group, "G_M2H1R_kgm2s")
        first = group.iloc[0]
        geometry_lines.append(
            f"- {geometry}：模型={first['hydraulic_model_kind']}，n={metric['n']}，"
            f"MAPE={metric['MAPE_pct']:.3f}%，bias={metric['bias_pct']:.3f}%，"
            f"相对RMSE={metric['relative_RMSE']:.5f}。"
        )
    extrapolated = int(park["cold_Re_extrapolation"].astype(str).str.upper().eq("TRUE").sum())
    summary = [
        "# Park 总冷水损失更新后的 M2-H1R 预测摘要",
        "",
        "Park 的水力基线直接来自冷水实验反算的总损失，不再假设粗糙度为0，也不再拆分为 K 与 f_D L/D。",
        "",
        f"106 个独立高温预测点的 MAPE={park_metric['MAPE_pct']:.3f}%，"
        f"中位绝对相对误差={park_metric['median_absolute_relative_error_pct']:.3f}%，"
        f"bias={park_metric['bias_pct']:.3f}%，相对RMSE={park_metric['relative_RMSE']:.5f}，"
        f"P90绝对相对误差={park_metric['P90_absolute_relative_error_pct']:.3f}%。",
        "",
        "## 分几何结果",
        "",
        *geometry_lines,
        "",
        "## 标定规则与限制",
        "",
        "- 四种 Park 几何均固定使用该几何全部有效冷水点的总损失中位数；CV仅作为离散程度诊断。",
        "- D=7.1 mm、L=100 mm 固定使用三个冷水点的中位数 zeta=0.17258029，不再使用三点 log-Re 外推。",
        "- 所有高温临界流数据均只用于预测评价，没有参与水力中位数标定。",
        f"- 常数模型不进行 Reynolds 数外推，因此外推标记点数为 {extrapolated}。",
    ]
    (args.output_dir / "M2H1R_Park_total_loss_summary.md").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print(f"wrote M2-H1R metrics, summary, and nine figures to {args.output_dir}")


if __name__ == "__main__":
    main()
