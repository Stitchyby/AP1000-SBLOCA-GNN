"""Create M2-H1 scoped metrics, diagnostic figures, and the Chinese summary."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

try:
    from ._common import PROJECT_ROOT
except ImportError:
    from _common import PROJECT_ROOT


MODELS = {
    "M0": "G_M0_kgm2s",
    "M1": "G_M1_kgm2s",
    "M2-H1": "G_M2H1_kgm2s",
}
COLORS = {"M0": "#9CA3AF", "M1": "#2563EB", "M2-H1": "#DC2626"}


def _metrics(frame: pd.DataFrame, prediction: str) -> dict[str, float]:
    rel = frame[prediction] / frame["G_exp_kgm2s"] - 1.0
    return {
        "n": int(len(rel)),
        "MAPE_pct": float(rel.abs().mean() * 100),
        "median_absolute_relative_error_pct": float(rel.abs().median() * 100),
        "bias_pct": float(rel.mean() * 100),
        "relative_RMSE": float(np.sqrt(np.mean(rel * rel))),
        "P90_absolute_relative_error_pct": float(rel.abs().quantile(0.9) * 100),
    }


def _metric_table(valid: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    scopes = [
        ("source", "source"),
        ("geometry", "geometry_id"),
        ("validation_class", "validation_class"),
    ]
    for scope, column in scopes:
        for value, group in valid.groupby(column):
            for model, prediction in MODELS.items():
                clean = group.dropna(subset=[prediction, "G_exp_kgm2s"])
                if clean.empty:
                    continue
                rows.append({"scope": scope, "scope_value": value, "model": model, **_metrics(clean, prediction)})
    return pd.DataFrame(rows)


def _save(fig: plt.Figure, path: Path) -> None:
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _scatter_identity(valid: pd.DataFrame, output: Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 6))
    for source, group in valid.groupby("source"):
        ax.scatter(group["G_exp_kgm2s"], group["G_M2H1_kgm2s"], s=18, alpha=0.65, label=source)
    lo = min(valid["G_exp_kgm2s"].min(), valid["G_M2H1_kgm2s"].min())
    hi = max(valid["G_exp_kgm2s"].max(), valid["G_M2H1_kgm2s"].max())
    ax.plot([lo, hi], [lo, hi], "k--", lw=1)
    ax.set(xlabel="Experimental mass flux (kg m$^{-2}$ s$^{-1}$)", ylabel="M2-H1 mass flux (kg m$^{-2}$ s$^{-1}$)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    _save(fig, output)


def _error_vs_ld(valid: pd.DataFrame, output: Path) -> None:
    fig, ax = plt.subplots(figsize=(8, 5))
    for model, prediction in MODELS.items():
        error = 100 * (valid[prediction] / valid["G_exp_kgm2s"] - 1)
        ax.scatter(valid["L_over_D"], error, s=13, alpha=0.45, label=model, color=COLORS[model])
    ax.axhline(0, color="black", lw=1)
    ax.set(xlabel="L/D", ylabel="Mass-flux error (%)")
    ax.legend()
    ax.grid(alpha=0.2)
    _save(fig, output)


def _residual_scatter(valid: pd.DataFrame, x: str, xlabel: str, output: Path) -> None:
    clean = valid.dropna(subset=[x, "G_error_M2H1_pct"])
    fig, ax = plt.subplots(figsize=(7, 5))
    for source, group in clean.groupby("source"):
        ax.scatter(group[x], group["G_error_M2H1_pct"], s=17, alpha=0.6, label=source)
    ax.axhline(0, color="black", lw=1)
    ax.set(xlabel=xlabel, ylabel="M2-H1 mass-flux error (%)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    _save(fig, output)


def _friction_plot(valid: pd.DataFrame, output: Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 5))
    for source, group in valid.groupby("source"):
        ax.scatter(group["Re_M2H1"], group["f_D_M2H1"], s=16, alpha=0.6, label=source)
    ax.set_xscale("log")
    ax.set(xlabel="Re", ylabel="Darcy friction factor")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    _save(fig, output)


def _contribution_plot(valid: pd.DataFrame, output: Path) -> None:
    grouped = valid.groupby("geometry_id")[["zeta_entry_M2H1", "zeta_friction_M2H1"]].median().sort_index()
    fig, ax = plt.subplots(figsize=(11, 6))
    x = np.arange(len(grouped))
    ax.bar(x, grouped["zeta_entry_M2H1"], label="K entry", color="#2563EB")
    ax.bar(x, grouped["zeta_friction_M2H1"], bottom=grouped["zeta_entry_M2H1"], label="fD L/D", color="#F59E0B")
    ax.set_xticks(x, grouped.index, rotation=55, ha="right", fontsize=8)
    ax.set_ylabel("Median hydraulic-loss contribution")
    ax.legend()
    ax.grid(axis="y", alpha=0.2)
    _save(fig, output)


def _zeta_compare(valid: pd.DataFrame, output: Path) -> None:
    clean = valid.dropna(subset=["fitted_zeta_h", "zeta_H1"])
    fig, ax = plt.subplots(figsize=(6, 6))
    for source, group in clean.groupby("source"):
        ax.scatter(group["zeta_H1"], group["fitted_zeta_h"], s=17, alpha=0.6, label=source)
    lo = min(clean["zeta_H1"].min(), clean["fitted_zeta_h"].min())
    hi = max(clean["zeta_H1"].max(), clean["fitted_zeta_h"].max())
    ax.plot([lo, hi], [lo, hi], "k--", lw=1)
    ax.set(xlabel="M2-H1: K + fD L/D", ylabel="M1 fitted zeta")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    _save(fig, output)


def _delta_plot(valid: pd.DataFrame, x: str, xlabel: str, output: Path) -> None:
    clean = valid.dropna(subset=[x, "Delta_zeta_M1_minus_H1"])
    fig, ax = plt.subplots(figsize=(7, 5))
    for source, group in clean.groupby("source"):
        ax.scatter(group[x], group["Delta_zeta_M1_minus_H1"], s=17, alpha=0.6, label=source)
    ax.axhline(0, color="black", lw=1)
    ax.set(xlabel=xlabel, ylabel="M1 fitted zeta - M2-H1 zeta")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    _save(fig, output)


def _rho(frame: pd.DataFrame, x: str, y: str) -> tuple[float, int]:
    clean = frame.dropna(subset=[x, y])
    if len(clean) < 3:
        return float("nan"), len(clean)
    return float(spearmanr(clean[x], clean[y]).statistic), len(clean)


def _summary(valid: pd.DataFrame, metrics: pd.DataFrame, park_cal: pd.DataFrame, stability: pd.DataFrame, output: Path) -> None:
    def metric(scope: str, value: str, model: str) -> pd.Series:
        return metrics[(metrics.scope == scope) & (metrics.scope_value == value) & (metrics.model == model)].iloc[0]

    lines = [
        "# M2-H1 完整分析摘要",
        "",
        "M2-H1 在正式预测中不读取 M1 的 fitted_zeta_h；M1 参数只在计算结束后用于诊断比较。当前固定 L_eff=L，不引入两相摩擦、闪蒸位置迁移或 N 关联式修改。",
        "",
        "## 1. 水力参数来源与质量等级",
        "",
        "- Park：K 由19个约13–25°C低温水力点按单相方程反算；每个高温点在同一几何内选择入口压力最接近的标定点。Pb=101325 Pa，epsilon 未见可靠记录，采用 epsilon=0 的 ASSUMED_SMOOTH 基线，因此列为 CLASS_D。",
        "- Sozzi Nozzle 3：epsilon=10.16 μm、K=0.4，均为后续 Darby 建模采用值，不是原始直接测量值；当前 Sozzi 数据未参与标定，列为 CLASS_B。",
        "- Marviken：epsilon=25 μm 为原报告制造表面 finish；K 只用每种几何最高过冷度的一个临界流状态做代理标定，其余状态预测，列为 CLASS_C。",
        "",
        "## 2. 按数据源的预测误差（只统计 PREDICTION，不含 Marviken 标定点）",
        "",
    ]
    for source in sorted(valid["source"].unique()):
        parts = []
        for model in MODELS:
            row = metric("source", source, model)
            parts.append(f"{model} MAPE={row.MAPE_pct:.2f}%、偏差={row.bias_pct:.2f}%、相对RMSE={row.relative_RMSE:.3f}")
        lines.append(f"- {source}（n={int(metric('source', source, 'M2-H1').n)}）：" + "；".join(parts) + "。")

    sozzi = metric("source", "SOZZI_SUTHERLAND", "M2-H1")
    marviken = metric("source", "MARVIKEN", "M2-H1")
    park = metric("source", "PARK", "M2-H1")
    delta_sub, n_sub = _rho(valid, "subcooling_K", "Delta_zeta_M1_minus_H1")
    delta_xeq, n_xeq = _rho(valid, "xeq_M2H1", "Delta_zeta_M1_minus_H1")
    err_sub, n_err_sub = _rho(valid, "subcooling_K", "G_error_M2H1_pct")
    err_xeq, n_err_xeq = _rho(valid, "xeq_M2H1", "G_error_M2H1_pct")
    unstable = stability[stability["stability_flag"] == "K_PROXY_UNSTABLE"]["geometry_id"].nunique()
    negative = int((park_cal["K_entry"] < 0).sum())
    lines.extend([
        "",
        "## 3. 三套数据的关键结论",
        "",
        f"- Park：按入口压力最近的冷水 K 匹配后，M2-H1 MAPE={park.MAPE_pct:.2f}%。19个标定值中有{negative}个负的有效K，说明光滑管与大气背压假设下仍存在压力测点定义或未记录水力因素的不确定性，未进行截零处理。",
        f"- Sozzi 真正外部预测：未利用当前 Sozzi G_exp 调参，M2-H1 MAPE={sozzi.MAPE_pct:.2f}%，偏差={sozzi.bias_pct:.2f}%，相对RMSE={sozzi.relative_RMSE:.3f}。",
        f"- Marviken 跨状态预测：每种几何只用1个最高过冷状态标定，排除这7个标定点后 M2-H1 MAPE={marviken.MAPE_pct:.2f}%。top-3 K 稳定性检查中有{unstable}种几何标记为 K_PROXY_UNSTABLE。",
        "",
        "## 4. M1 黑箱损失与 M2-H1 物理损失的差异",
        "",
        f"Delta_zeta 与过冷度的 Spearman rho={delta_sub:.3f}（n={n_sub}），与 M2-H1 喉部平衡含汽率的 rho={delta_xeq:.3f}（n={n_xeq}）。",
        f"M2-H1 质量通量误差与过冷度的 rho={err_sub:.3f}（n={n_err_sub}），与喉部平衡含汽率的 rho={err_xeq:.3f}（n={n_err_xeq}）。",
        "Delta_zeta 并非普遍接近零，说明 M1 fitted_zeta 除入口损失和单相 Darcy 摩擦外，还吸收了状态相关的模型误差。",
        "",
        "## 5. 下一阶段判断",
        "",
    ])
    if abs(delta_sub) >= abs(delta_xeq):
        lines.append("从当前相关性强弱看，优先检查 L_eff=L_flash（闪蒸位置/有效单相长度）更有价值；N(x_E) 仍保留为后续备选，但本阶段不修改。")
    else:
        lines.append("从当前相关性强弱看，优先复核 HF 的 N(x_E) 状态依赖更有价值；L_eff=L_flash 仍保留为后续备选，但本阶段不修改。")
    lines.extend([
        "",
        "该判断仍属于诊断性结论：Park 粗糙度与压力测点定义不完整，Marviken K 为代理标定，且时间序列点并非相互独立。M2-H1 完成后在此停止。",
    ])
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "results/m2_h1/M2H1_all_points.csv")
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "results/m2_h1")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(args.input)
    numeric = [
        "G_exp_kgm2s", "G_M0_kgm2s", "G_M1_kgm2s", "G_M2H1_kgm2s", "L_over_D",
        "subcooling_K", "xeq_M2H1", "Re_M2H1", "f_D_M2H1", "zeta_entry_M2H1",
        "zeta_friction_M2H1", "zeta_H1", "fitted_zeta_h", "Delta_zeta_M1_minus_H1",
        "G_error_M2H1_pct",
    ]
    for column in numeric:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    valid = df[(df["M2H1_status"] == "OK") & (df["evaluation_role"] == "PREDICTION")].dropna(subset=["G_exp_kgm2s", "G_M2H1_kgm2s"])
    metrics = _metric_table(valid)
    metrics.to_csv(args.output_dir / "M2H1_metrics_by_scope.csv", index=False, encoding="utf-8-sig")
    _scatter_identity(valid, args.output_dir / "01_G_M2H1_vs_exp.png")
    _error_vs_ld(valid, args.output_dir / "02_error_vs_LD.png")
    _residual_scatter(valid, "subcooling_K", "Upstream subcooling (K)", args.output_dir / "03_M2H1_error_vs_subcooling.png")
    _residual_scatter(valid, "xeq_M2H1", "M2-H1 throat equilibrium quality", args.output_dir / "04_M2H1_error_vs_xeq.png")
    _friction_plot(valid, args.output_dir / "05_fD_vs_Re.png")
    _contribution_plot(valid, args.output_dir / "06_K_and_fLD_contributions.png")
    _zeta_compare(valid, args.output_dir / "07_M1_zeta_vs_M2H1_zeta.png")
    _delta_plot(valid, "subcooling_K", "Upstream subcooling (K)", args.output_dir / "08_Delta_zeta_vs_subcooling.png")
    _delta_plot(valid, "xeq_M2H1", "M2-H1 throat equilibrium quality", args.output_dir / "09_Delta_zeta_vs_xeq.png")
    park_cal = pd.read_csv(args.output_dir / "PARK_K_calibration.csv")
    stability = pd.read_csv(args.output_dir / "MARVIKEN_K_stability.csv")
    _summary(valid, metrics, park_cal, stability, args.output_dir / "M2H1_summary.md")
    print(f"wrote metrics, nine figures, and summary to {args.output_dir}")


if __name__ == "__main__":
    main()
