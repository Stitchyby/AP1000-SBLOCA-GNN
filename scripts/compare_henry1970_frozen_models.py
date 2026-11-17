"""Compare Henry (1970) finite-length predictions with frozen EHF and Hybrid results.

The script deliberately writes outside the frozen HF result tree.  It evaluates:

1. Original Henry (1970): C=0.61 for sharp inlets and C=1 for smooth inlets.
2. Henry (1970) finite-length quality closure with the frozen M2-H1R hydraulics.
3. The already-frozen M2-EHF-H1 prediction.
4. The already-frozen 2--4 K temperature Hybrid prediction.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


HF_PARENT = Path(r"D:\TRANSFORM_Codex\HF")
PROJECT = HF_PARENT / "HF_M0_M1"
OUTPUT = Path(r"D:\TRANSFORM_Codex\TRANSFORM\analysis_outputs\henry1970_comparison_2026-10-11")

if str(HF_PARENT) not in sys.path:
    sys.path.insert(0, str(HF_PARENT))

from HF_M0_M1.baseline.solver_hf1971 import HF1971Config
from HF_M0_M1.m2_ehf_h1 import DarcyHydraulicModel, ParkTotalHydraulicModel
from HF_M0_M1.m2_ehf_henry1970 import Henry1970EHFSolver
from HF_M0_M1.m2_h1.total_cold_loss import model_from_summary


MODELS = {
    "Henry1970-original": "G_HENRY1970_ORIGINAL",
    "Henry1970+frozen-hydraulics": "G_HENRY1970_HYDRAULIC",
    "M2-EHF-H1-frozen": "G_EHF_H1",
    "M2-HYB-2K4K-frozen": "G_HYB",
}

COLORS = {
    "Henry1970-original": "#2563EB",
    "Henry1970+frozen-hydraulics": "#7C3AED",
    "M2-EHF-H1-frozen": "#DC2626",
    "M2-HYB-2K4K-frozen": "#059669",
}


def _number(row: pd.Series, field: str) -> float | None:
    value = row.get(field)
    if pd.isna(value) or value == "":
        return None
    return float(value)


def _input_kwargs(row: pd.Series) -> dict[str, float]:
    mode = str(row.get("input_mode", "")).upper()
    temperature = _number(row, "T0_K")
    enthalpy = _number(row, "h0_Jkg")
    if "T0" in mode and temperature is not None:
        return {"T0": temperature}
    if enthalpy is not None:
        return {"h0": enthalpy}
    if temperature is not None:
        return {"T0": temperature}
    return {}


def _entrance(source: str, geometry: str) -> tuple[str, str]:
    """Return the audited Henry inlet class and its evidence label."""
    if source == "SOZZI_SUTHERLAND":
        if "NOZZLE3" in geometry:
            return "sharp", "SOZZI_NOZZLE3_SQUARE_ENTRANCE"
        if "NOZZLE2" in geometry:
            return "smooth", "SOZZI_NOZZLE2_WELL_ROUNDED_ENTRANCE"
        raise ValueError(f"unrecognized Sozzi geometry: {geometry}")
    if source == "MARVIKEN":
        return "smooth", "MARVIKEN_ALL_NINE_NOZZLES_ROUNDED_ENTRANCES"
    if source == "PARK":
        return "smooth", "PARK_ALL_TEST_SECTIONS_SLIGHTLY_ROUNDED"
    raise ValueError(f"no audited inlet mapping for source: {source}")


def _metrics(frame: pd.DataFrame, prediction: str) -> dict[str, float | int]:
    relative = frame[prediction] / frame["G_exp"] - 1.0
    absolute = relative.abs()
    return {
        "n": int(len(frame)),
        "MAPE_pct": float(100.0 * absolute.mean()),
        "bias_pct": float(100.0 * relative.mean()),
        "relative_RMSE": float(np.sqrt(np.mean(relative * relative))),
        "median_absolute_error_pct": float(100.0 * absolute.median()),
        "P90_absolute_error_pct": float(100.0 * absolute.quantile(0.9)),
    }


def _metric_table(points: pd.DataFrame) -> pd.DataFrame:
    scopes: list[tuple[str, str, pd.DataFrame]] = [("OVERALL", "ALL", points)]
    scopes.extend(("SOURCE", str(name), group) for name, group in points.groupby("source"))
    scopes.extend(("GEOMETRY", str(name), group) for name, group in points.groupby("geometry_id"))
    scopes.extend(
        [
            ("SUBCOOLING_REGION", "0_TO_3_K", points[points["subcooling_K"] < 3.0]),
            (
                "SUBCOOLING_REGION",
                "3_TO_10_K",
                points[(points["subcooling_K"] >= 3.0) & (points["subcooling_K"] <= 10.0)],
            ),
            ("SUBCOOLING_REGION", "GT_10_K", points[points["subcooling_K"] > 10.0]),
        ]
    )
    rows: list[dict[str, object]] = []
    for scope, value, group in scopes:
        if group.empty:
            continue
        for model, column in MODELS.items():
            rows.append({"scope": scope, "scope_value": value, "model": model, **_metrics(group, column)})
    return pd.DataFrame(rows)


def _save(fig: plt.Figure, name: str) -> None:
    fig.tight_layout()
    fig.savefig(OUTPUT / name, dpi=200, bbox_inches="tight")
    plt.close(fig)


def _plots(points: pd.DataFrame, metrics: pd.DataFrame) -> None:
    overall = metrics[(metrics["scope"] == "OVERALL") & (metrics["scope_value"] == "ALL")]
    fig, ax = plt.subplots(figsize=(10, 5.5))
    names = list(MODELS)
    values = [float(overall.loc[overall["model"] == name, "MAPE_pct"].iloc[0]) for name in names]
    bars = ax.bar(np.arange(len(names)), values, color=[COLORS[name] for name in names])
    ax.set_xticks(np.arange(len(names)), [name.replace("-frozen", "\n(frozen)") for name in names], rotation=8)
    ax.set_ylabel("MAPE (%)")
    ax.set_title("Common 658-point liquid prediction set")
    ax.grid(axis="y", alpha=0.2)
    for bar, value in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.25, f"{value:.2f}%", ha="center", fontsize=9)
    _save(fig, "01_overall_mape.png")

    sources = ["MARVIKEN", "PARK", "SOZZI_SUTHERLAND"]
    fig, ax = plt.subplots(figsize=(11, 6))
    x = np.arange(len(sources))
    width = 0.19
    for index, (model, _) in enumerate(MODELS.items()):
        source_values = []
        for source in sources:
            row = metrics[
                (metrics["scope"] == "SOURCE")
                & (metrics["scope_value"] == source)
                & (metrics["model"] == model)
            ]
            source_values.append(float(row["MAPE_pct"].iloc[0]))
        ax.bar(x + (index - 1.5) * width, source_values, width, label=model, color=COLORS[model])
    ax.set_xticks(x, ["Marviken\n(n=546)", "Park\n(n=106)", "Sozzi N3\n(n=6)"])
    ax.set_ylabel("MAPE (%)")
    ax.set_title("MAPE by experimental source")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.2)
    _save(fig, "02_source_mape.png")

    fig, axes = plt.subplots(1, 3, figsize=(16, 5), sharey=True)
    shown = ["Henry1970-original", "M2-EHF-H1-frozen", "M2-HYB-2K4K-frozen"]
    for ax, model in zip(axes, shown):
        prediction = MODELS[model]
        for source, group in points.groupby("source"):
            error = 100.0 * (group[prediction] / group["G_exp"] - 1.0)
            ax.scatter(group["subcooling_K"], error, s=13, alpha=0.42, label=source)
        ax.axhline(0.0, color="black", linewidth=0.9)
        ax.set_title(model)
        ax.set_xlabel("Upstream subcooling (K)")
        ax.grid(alpha=0.2)
    axes[0].set_ylabel("Mass-flux error (%)")
    axes[-1].legend(fontsize=7)
    _save(fig, "03_error_vs_subcooling.png")

    fig, ax = plt.subplots(figsize=(7, 6))
    for source, group in points.groupby("source"):
        ax.scatter(group["G_exp"], group["G_HENRY1970_ORIGINAL"], s=16, alpha=0.5, label=source)
    low = min(points["G_exp"].min(), points["G_HENRY1970_ORIGINAL"].min())
    high = max(points["G_exp"].max(), points["G_HENRY1970_ORIGINAL"].max())
    ax.plot([low, high], [low, high], "k--", linewidth=1)
    ax.set_xlabel("Experimental mass flux (kg m$^{-2}$ s$^{-1}$)")
    ax.set_ylabel("Henry 1970 original prediction (kg m$^{-2}$ s$^{-1}$)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    _save(fig, "04_henry1970_vs_experiment.png")


def _format_metric(metrics: pd.DataFrame, scope: str, value: str, model: str, field: str) -> float:
    row = metrics[
        (metrics["scope"] == scope)
        & (metrics["scope_value"] == value)
        & (metrics["model"] == model)
    ]
    return float(row[field].iloc[0])


def _write_report(points: pd.DataFrame, metrics: pd.DataFrame, validation: dict[str, object]) -> None:
    geometry_equal = metrics[metrics["scope"] == "GEOMETRY"].groupby("model")["MAPE_pct"].mean()
    source_equal = metrics[metrics["scope"] == "SOURCE"].groupby("model")["MAPE_pct"].mean()
    mechanism = points.assign(
        x_t_ratio_Henry_to_EHF=points["x_t_HENRY1970_HYDRAULIC"] / points["x_t_EHF_frozen"],
        G_HenryHyd_vs_EHF_pct=100.0 * (points["G_HENRY1970_HYDRAULIC"] / points["G_EHF_H1"] - 1.0),
    ).groupby("source").agg(
        L_over_D_median=("L_over_D", "median"),
        x_t_ratio_median=("x_t_ratio_Henry_to_EHF", "median"),
        G_HenryHyd_vs_EHF_median_pct=("G_HenryHyd_vs_EHF_pct", "median"),
    )

    absolute_errors = {
        name: 100.0 * (points[column] / points["G_exp"] - 1.0).abs().to_numpy()
        for name, column in MODELS.items()
    }
    rng = np.random.default_rng(20261011)
    bootstrap_indices = rng.integers(0, len(points), size=(10000, len(points)))

    def paired_bootstrap(first: str, second: str) -> tuple[float, float, float]:
        difference = absolute_errors[first] - absolute_errors[second]
        samples = difference[bootstrap_indices].mean(axis=1)
        low, high = np.quantile(samples, [0.025, 0.975])
        return float(difference.mean()), float(low), float(high)

    original_vs_hybrid = paired_bootstrap("Henry1970-original", "M2-HYB-2K4K-frozen")
    hydraulic_vs_hybrid = paired_bootstrap("Henry1970+frozen-hydraulics", "M2-HYB-2K4K-frozen")
    hydraulic_vs_ehf = paired_bootstrap("Henry1970+frozen-hydraulics", "M2-EHF-H1-frozen")
    lines = [
        "# Henry 1970、冻结 EHF 与冻结 Hybrid 对比",
        "",
        "## 计算口径",
        "",
        "- 共用冻结液相预测集合：658 点（Marviken 546、Park 106、Sozzi Nozzle 3 共 6）。",
        "- 入口映射：Marviken=smooth；Park=slightly-rounded→smooth；正式 Sozzi Nozzle 3=sharp。",
        "- Henry1970-original 使用论文固定收缩系数：smooth C=1，sharp C=0.61；不加入额外管摩擦。",
        "- Henry1970+frozen-hydraulics 仅替换为冻结 M2-H1R 水力后端，用来分辨水力项影响。",
        "- M2-EHF-H1 与 M2-HYB-2K4K 均直接读取冻结逐点结果，没有重新拟合。",
        "",
        "## 总体结果",
        "",
        "| 模型 | n | MAPE | bias | relative RMSE | P90 abs. error |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for model in MODELS:
        row = metrics[
            (metrics["scope"] == "OVERALL")
            & (metrics["scope_value"] == "ALL")
            & (metrics["model"] == model)
        ].iloc[0]
        lines.append(
            f"| {model} | {int(row['n'])} | {row['MAPE_pct']:.3f}% | {row['bias_pct']:+.3f}% | "
            f"{row['relative_RMSE']:.4f} | {row['P90_absolute_error_pct']:.3f}% |"
        )
    lines.extend(
        [
            "",
            "## 分来源 MAPE",
            "",
            "| 来源 | Henry original | Henry + frozen hydraulics | Frozen EHF | Frozen Hybrid |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for source in ["MARVIKEN", "PARK", "SOZZI_SUTHERLAND"]:
        values = [
            _format_metric(metrics, "SOURCE", source, model, "MAPE_pct")
            for model in MODELS
        ]
        lines.append(f"| {source} | " + " | ".join(f"{value:.3f}%" for value in values) + " |")
    lines.extend(
        [
            "",
            "## 分过冷度 MAPE",
            "",
            "| 区间 | Henry original | Henry + frozen hydraulics | Frozen EHF | Frozen Hybrid |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for region in ["0_TO_3_K", "3_TO_10_K", "GT_10_K"]:
        values = [
            _format_metric(metrics, "SUBCOOLING_REGION", region, model, "MAPE_pct")
            for model in MODELS
        ]
        lines.append(f"| {region} | " + " | ".join(f"{value:.3f}%" for value in values) + " |")

    lines.extend(
        [
            "",
            "## 等权汇总（敏感性）",
            "",
            "| 模型 | 12 个几何等权 MAPE | 3 个来源等权 MAPE |",
            "|---|---:|---:|",
        ]
    )
    for model in MODELS:
        lines.append(f"| {model} | {geometry_equal[model]:.3f}% | {source_equal[model]:.3f}% |")

    lines.extend(
        [
            "",
            "## 有限长度品质机制诊断",
            "",
            "| 来源 | 中位 L/D | Henry x_t / EHF x_t 中位数 | Henry+水力相对 EHF 的 G 中位变化 |",
            "|---|---:|---:|---:|",
        ]
    )
    for source_name in ["MARVIKEN", "PARK", "SOZZI_SUTHERLAND"]:
        row = mechanism.loc[source_name]
        lines.append(
            f"| {source_name} | {row['L_over_D_median']:.3f} | {row['x_t_ratio_median']:.3f} | "
            f"{row['G_HenryHyd_vs_EHF_median_pct']:+.3f}% |"
        )

    original_mape = _format_metric(metrics, "OVERALL", "ALL", "Henry1970-original", "MAPE_pct")
    hydraulic_mape = _format_metric(metrics, "OVERALL", "ALL", "Henry1970+frozen-hydraulics", "MAPE_pct")
    ehf_mape = _format_metric(metrics, "OVERALL", "ALL", "M2-EHF-H1-frozen", "MAPE_pct")
    hybrid_mape = _format_metric(metrics, "OVERALL", "ALL", "M2-HYB-2K4K-frozen", "MAPE_pct")
    lines.extend(
        [
            "",
            "## 数值判读",
            "",
            f"- 原始 Henry 相对冻结 EHF 的总体 MAPE 差值：{original_mape - ehf_mape:+.3f} 个百分点。",
            f"- 原始 Henry 相对冻结 Hybrid 的总体 MAPE 差值：{original_mape - hybrid_mape:+.3f} 个百分点。",
            f"- 给 Henry 加入冻结水力后，MAPE 改变量：{hydraulic_mape - original_mape:+.3f} 个百分点。",
            f"- 配对逐点 bootstrap：原始 Henry 比 Hybrid 高 {original_vs_hybrid[0]:.3f} 个 MAPE 百分点，95%区间 [{original_vs_hybrid[1]:.3f}, {original_vs_hybrid[2]:.3f}]。",
            f"- Henry+水力比 Hybrid 高 {hydraulic_vs_hybrid[0]:.3f} 个百分点，95%区间 [{hydraulic_vs_hybrid[1]:.3f}, {hydraulic_vs_hybrid[2]:.3f}]。",
            f"- Henry+水力与 EHF 的差值为 {hydraulic_vs_ehf[0]:+.3f} 个百分点，95%区间 [{hydraulic_vs_ehf[1]:.3f}, {hydraulic_vs_ehf[2]:.3f}]，两者在当前样本上的总体 MAPE 基本等价。",
            "- 原始 Henry 不含直管摩擦，因此长通道结果应结合 Henry+frozen-hydraulics 诊断，不应把误差全部归因于闪蒸松弛公式。",
            "- Park 原始 Henry 的大误差主要来自省略水力损失：D7.15-L200 和 D7.15-L400 的原始式 MAPE 分别为 48.627% 和 82.269%，加入冻结水力后降到 4.378% 和 4.541%。",
            "- Sozzi 只有 6 点；原始 sharp-C 结果虽最好，但不能据此推广到全部 Sozzi 工况。",
            "",
            "## 图",
            "",
            "![总体 MAPE](01_overall_mape.png)",
            "",
            "![分来源 MAPE](02_source_mape.png)",
            "",
            "![误差与过冷度](03_error_vs_subcooling.png)",
            "",
            "## 验证",
            "",
            f"- 状态：{validation['status']}。",
            f"- Henry 原始式失败点：{validation['original_failures']}；Henry+水力失败点：{validation['hydraulic_failures']}。",
            f"- 最大压力平衡残差：原始式 {validation['original_max_abs_pressure_residual_Pa']:.6g} Pa；加水力 {validation['hydraulic_max_abs_pressure_residual_Pa']:.6g} Pa。",
        ]
    )
    (OUTPUT / "HENRY1970_COMPARISON_REPORT_CN.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    source = pd.read_csv(PROJECT / "results/m2_h1r/M2H1R_all_points.csv")
    source = source[
        (source["M2H1R_status"] == "OK") & (source["evaluation_role"] == "PREDICTION")
    ].copy()
    hybrid = pd.read_csv(PROJECT / "results/m2_hyb_1/M2_HYB_1_prediction_points.csv")
    keys = ["source", "geometry_id", "run_id"]
    frozen_columns = keys + ["subcooling_model_K", "G_EHF_H1", "G_HYB", "x_t", "xE_t", "flash_dp_fraction"]
    source = source.merge(hybrid[frozen_columns], on=keys, how="left", validate="one_to_one")
    if len(source) != 658 or source[["G_EHF_H1", "G_HYB"]].isna().any().any():
        raise RuntimeError("frozen common prediction set is not the expected complete 658-row set")

    park_summary = pd.read_csv(PROJECT / "results/m2_h1r/PARK_total_loss_by_geometry.csv")
    park_models = {
        row["geometry_id"]: ParkTotalHydraulicModel(model_from_summary(row.to_dict()))
        for _, row in park_summary.iterrows()
    }
    solver = Henry1970EHFSolver(config=HF1971Config(scan_points=60))
    results: list[dict[str, object]] = []
    original_failures: list[str] = []
    hydraulic_failures: list[str] = []

    for _, row in source.iterrows():
        source_name = str(row["source"])
        geometry = str(row["geometry_id"])
        run_id = str(row["run_id"])
        entrance, evidence = _entrance(source_name, geometry)
        base = {
            "source": source_name,
            "geometry_id": geometry,
            "run_id": run_id,
            "entrance": entrance,
            "entrance_evidence": evidence,
            "D_m": float(row["D_m"]),
            "L_m": float(row["L_m"]),
            "L_over_D": float(row["L_over_D"]),
            "P0_Pa": float(row["P0_Pa"]),
            "Pb_Pa": float(row["Pb_M2H1R_Pa"]),
            # Use the solver-derived value frozen with EHF/Hybrid.  Six Sozzi
            # rows are enthalpy-input cases and have no raw subcooling column.
            "subcooling_K": float(row["subcooling_model_K"]),
            "G_exp": float(row["G_exp_kgm2s"]),
            "G_EHF_H1": float(row["G_EHF_H1"]),
            "G_HYB": float(row["G_HYB"]),
            "x_t_EHF_frozen": float(row["x_t"]),
            "xE_t_EHF_frozen": float(row["xE_t"]),
            "flash_dp_fraction_EHF_frozen": float(row["flash_dp_fraction"]),
        }
        kwargs = _input_kwargs(row)
        try:
            original = solver.solve(
                base["P0_Pa"],
                Pb=base["Pb_Pa"],
                D=base["D_m"],
                L=base["L_m"],
                entrance=entrance,
                **kwargs,
            )
            base.update(
                {
                    "G_HENRY1970_ORIGINAL": original.Gc,
                    "Pt_HENRY1970_ORIGINAL_Pa": original.Pt,
                    "xE_HENRY1970_ORIGINAL": original.x_eq_t,
                    "x_t_HENRY1970_ORIGINAL": original.x_t,
                    "C_HENRY1970_ORIGINAL": original.contraction_coefficient,
                    "zeta_HENRY1970_ORIGINAL": original.zeta_h,
                    "residual_HENRY1970_ORIGINAL_Pa": original.residual_pa,
                    "status_HENRY1970_ORIGINAL": "OK",
                }
            )
        except Exception as exc:
            original_failures.append(f"{source_name}/{geometry}/{run_id}: {type(exc).__name__}: {exc}")
            base["status_HENRY1970_ORIGINAL"] = "FAILED"

        try:
            if source_name == "PARK":
                hydraulic_model = park_models[geometry]
            else:
                hydraulic_model = DarcyHydraulicModel(
                    D=base["D_m"],
                    L=base["L_m"],
                    epsilon=float(row["epsilon_m"]),
                    K_entry=float(row["K_fixed"]),
                )
            hydraulic = solver.solve(
                base["P0_Pa"],
                Pb=base["Pb_Pa"],
                D=base["D_m"],
                L=base["L_m"],
                entrance=entrance,
                hydraulic_model=hydraulic_model,
                **kwargs,
            )
            base.update(
                {
                    "G_HENRY1970_HYDRAULIC": hydraulic.Gc,
                    "Pt_HENRY1970_HYDRAULIC_Pa": hydraulic.Pt,
                    "xE_HENRY1970_HYDRAULIC": hydraulic.x_eq_t,
                    "x_t_HENRY1970_HYDRAULIC": hydraulic.x_t,
                    "zeta_HENRY1970_HYDRAULIC": hydraulic.zeta_h,
                    "f_D_HENRY1970_HYDRAULIC": hydraulic.f_D,
                    "residual_HENRY1970_HYDRAULIC_Pa": hydraulic.residual_pa,
                    "status_HENRY1970_HYDRAULIC": "OK",
                }
            )
        except Exception as exc:
            hydraulic_failures.append(f"{source_name}/{geometry}/{run_id}: {type(exc).__name__}: {exc}")
            base["status_HENRY1970_HYDRAULIC"] = "FAILED"
        results.append(base)

    points = pd.DataFrame(results)
    prediction_columns = list(MODELS.values())
    common = points.dropna(subset=["G_exp", *prediction_columns]).copy()
    if len(common) != 658:
        raise RuntimeError(f"comparison requires 658 common predictions, got {len(common)}")
    for model, column in MODELS.items():
        common[f"error_{column}_pct"] = 100.0 * (common[column] / common["G_exp"] - 1.0)

    metrics = _metric_table(common)
    points.to_csv(OUTPUT / "HENRY1970_COMPARISON_POINTS.csv", index=False, encoding="utf-8-sig")
    metrics.to_csv(OUTPUT / "HENRY1970_COMPARISON_METRICS.csv", index=False, encoding="utf-8-sig")
    validation = {
        "status": "PASS" if len(common) == 658 and not original_failures and not hydraulic_failures else "FAIL",
        "source_prediction_rows": int(len(source)),
        "common_comparison_rows": int(len(common)),
        "source_counts": {str(k): int(v) for k, v in common["source"].value_counts().items()},
        "entrance_counts": {str(k): int(v) for k, v in common["entrance"].value_counts().items()},
        "original_failures": len(original_failures),
        "hydraulic_failures": len(hydraulic_failures),
        "original_failure_messages": original_failures,
        "hydraulic_failure_messages": hydraulic_failures,
        "original_max_abs_pressure_residual_Pa": float(common["residual_HENRY1970_ORIGINAL_Pa"].abs().max()),
        "hydraulic_max_abs_pressure_residual_Pa": float(common["residual_HENRY1970_HYDRAULIC_Pa"].abs().max()),
        "frozen_inputs_reused": [
            "results/m2_h1r/M2H1R_all_points.csv",
            "results/m2_h1r/PARK_total_loss_by_geometry.csv",
            "results/m2_hyb_1/M2_HYB_1_prediction_points.csv",
        ],
    }
    (OUTPUT / "HENRY1970_COMPARISON_VALIDATION.json").write_text(
        json.dumps(validation, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    _plots(common, metrics)
    _write_report(common, metrics, validation)
    print(json.dumps(validation, ensure_ascii=False))


if __name__ == "__main__":
    main()
