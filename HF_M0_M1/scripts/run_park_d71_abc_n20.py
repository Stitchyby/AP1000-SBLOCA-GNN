"""Run Park D7.1-L100 hydraulic Cases A/B/C while holding N=20*x_E fixed."""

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
    from ._common import PROJECT_ROOT, number, read_csv, truthy, write_csv
    from .run_m2_h1 import _input_kwargs
except ImportError:
    from HF_M0_M1.scripts._common import PROJECT_ROOT, number, read_csv, truthy, write_csv
    from HF_M0_M1.scripts.run_m2_h1 import _input_kwargs

from HF_M0_M1.m2_h1.park_d71_abc import (
    HF1971N20TotalLossSolver,
    clipped_log_re_model,
    constant_median_model,
)
from HF_M0_M1.m2_h1.total_cold_loss import model_from_summary


GEOMETRY_ID = "PARK_D7.1_L100"
RETIRED_LOG_RE_INTERCEPT = -5.443204517185024
RETIRED_LOG_RE_SLOPE = 1.0363453483003309
CASE_LABELS = {
    "A": "retired cold-only log10(Re) relation",
    "B": "adopted constant median of three cold-water losses",
    "C": "cold-only log10(Re) relation clipped to observed zeta range",
}


def _metrics(relative_error: pd.Series) -> dict[str, float | int]:
    return {
        "n": int(len(relative_error)),
        "MAPE_pct": float(relative_error.abs().mean() * 100.0),
        "median_absolute_relative_error_pct": float(relative_error.abs().median() * 100.0),
        "bias_pct": float(relative_error.mean() * 100.0),
        "relative_RMSE": float(np.sqrt(np.mean(relative_error * relative_error))),
        "P90_absolute_relative_error_pct": float(relative_error.abs().quantile(0.9) * 100.0),
    }


def _metric_rows(frame: pd.DataFrame) -> list[dict[str, object]]:
    output: list[dict[str, object]] = []
    for case, group in frame.groupby("case"):
        rel = group["G_error_pct"] / 100.0
        output.append({
            "scope": "ALL_D7.1_L100",
            "scope_value": GEOMETRY_ID,
            "case": case,
            "case_description": CASE_LABELS[case],
            **_metrics(rel),
            "Re_extrapolation_count": int(group["Re_outside_cold_range"].sum()),
            "zeta_clip_count": int(group["zeta_clip_applied"].sum()),
            "zeta_clip_low_count": int((group["zeta_used"] == group["zeta_cold_min"]).sum()) if case == "C" else 0,
            "zeta_clip_high_count": int((group["zeta_used"] == group["zeta_cold_max"]).sum()) if case == "C" else 0,
        })
        for pressure, pressure_group in group.groupby("P0_level_MPa"):
            pressure_rel = pressure_group["G_error_pct"] / 100.0
            output.append({
                "scope": "P0_LEVEL_MPA",
                "scope_value": pressure,
                "case": case,
                "case_description": CASE_LABELS[case],
                **_metrics(pressure_rel),
                "Re_extrapolation_count": int(pressure_group["Re_outside_cold_range"].sum()),
                "zeta_clip_count": int(pressure_group["zeta_clip_applied"].sum()),
                "zeta_clip_low_count": int((pressure_group["zeta_used"] == pressure_group["zeta_cold_min"]).sum()) if case == "C" else 0,
                "zeta_clip_high_count": int((pressure_group["zeta_used"] == pressure_group["zeta_cold_max"]).sum()) if case == "C" else 0,
            })
    return output


def _save_plots(frame: pd.DataFrame, cold: pd.DataFrame, output_dir: Path) -> None:
    colors = {"A": "#DC2626", "B": "#2563EB", "C": "#16A34A"}

    fig, ax = plt.subplots(figsize=(7, 6))
    for case, group in frame.groupby("case"):
        ax.scatter(
            group["G_exp_kgm2s"], group["G_calc_kgm2s"],
            s=30, alpha=0.75, label=f"Case {case}", color=colors[case],
        )
    lo = min(frame["G_exp_kgm2s"].min(), frame["G_calc_kgm2s"].min())
    hi = max(frame["G_exp_kgm2s"].max(), frame["G_calc_kgm2s"].max())
    ax.plot([lo, hi], [lo, hi], "k--", lw=1)
    ax.set(
        xlabel="Experimental mass flux (kg m$^{-2}$ s$^{-1}$)",
        ylabel="Predicted mass flux (kg m$^{-2}$ s$^{-1}$)",
    )
    ax.legend()
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(output_dir / "01_G_predicted_vs_experimental.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 5))
    order = sorted(frame["run_id"].unique())
    x = np.arange(len(order))
    offsets = {"A": -0.22, "B": 0.0, "C": 0.22}
    for case, group in frame.groupby("case"):
        indexed = group.set_index("run_id").reindex(order)
        ax.scatter(x + offsets[case], indexed["G_error_pct"], s=27, label=f"Case {case}", color=colors[case])
    ax.axhline(0.0, color="black", lw=1)
    ax.set_xticks(x, [item.replace("PARK_RUN_", "") for item in order], rotation=60)
    ax.set(xlabel="Park run", ylabel="Mass-flux error (%)")
    ax.legend()
    ax.grid(axis="y", alpha=0.2)
    fig.tight_layout()
    fig.savefig(output_dir / "02_error_by_run.png", dpi=180, bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 5))
    for case, group in frame.groupby("case"):
        ordered = group.sort_values("Re")
        ax.plot(ordered["Re"], ordered["zeta_used"], "o", ms=4, alpha=0.65, label=f"Case {case}", color=colors[case])
    ax.scatter(cold["Re_cal"], cold["zeta_total_cal"], marker="*", s=115, color="black", label="Cold-water points", zorder=5)
    ax.axvspan(cold["Re_cal"].min(), cold["Re_cal"].max(), color="#9CA3AF", alpha=0.12, label="Cold Re range")
    ax.set(xlabel="Reynolds number", ylabel="Hydraulic loss $\\zeta$")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(output_dir / "03_zeta_vs_Re.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def _write_summary(metrics: pd.DataFrame, summary: dict[str, str], output_dir: Path) -> None:
    overall = metrics[metrics["scope"] == "ALL_D7.1_L100"].set_index("case")
    a = overall.loc["A"]
    b = overall.loc["B"]
    c = overall.loc["C"]
    best_case = overall["MAPE_pct"].astype(float).idxmin()
    improvement_c = float(a["MAPE_pct"] - c["MAPE_pct"])
    improvement_b = float(a["MAPE_pct"] - b["MAPE_pct"])
    conclusion = (
        "Case C 明显降低了误差，支持当前 D7.1 主要问题之一是三点 log-Re 水力关系的高 Re 外推过强。"
        if improvement_c >= 3.0
        else "Case C 未使误差下降至少3个百分点，不能把 D7.1 的系统偏差主要归因于水力外推。"
    )
    lines = [
        "# Park D7.1-L100：N20 条件下的水力 A/B/C 小实验",
        "",
        "三组计算只改变 D7.1-L100 的水力损失处理；HF 液体分支统一使用 `N=min(20*x_E, 1)`，入口状态、热物性、求根方法和25个高温预测点均保持不变。未读取 M1 拟合损失。",
        "",
        "## 三个算例",
        "",
        f"- Case A：已停用的冷水关系 `zeta={RETIRED_LOG_RE_INTERCEPT:.8f}+{RETIRED_LOG_RE_SLOPE:.8f}*log10(Re)`。",
        f"- Case B：三个冷水点总损失的中位数，固定 `zeta={float(summary['zeta_median']):.8f}`。",
        f"- Case C：保留 Case A 关系，但把 zeta 限制在冷水实测范围 `{float(summary['zeta_min']):.8f}–{float(summary['zeta_max']):.8f}`。",
        "",
        "## 总体结果",
        "",
        "| Case | n | MAPE | 中位绝对误差 | bias | 相对RMSE | P90绝对误差 | clip点数 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for case in ("A", "B", "C"):
        row = overall.loc[case]
        lines.append(
            f"| {case} | {int(row['n'])} | {float(row['MAPE_pct']):.3f}% | "
            f"{float(row['median_absolute_relative_error_pct']):.3f}% | {float(row['bias_pct']):.3f}% | "
            f"{float(row['relative_RMSE']):.5f} | {float(row['P90_absolute_relative_error_pct']):.3f}% | "
            f"{int(row['zeta_clip_count'])} |"
        )
    lines.extend([
        "",
        "## 判断",
        "",
        f"- MAPE 最低的是 Case {best_case}。",
        f"- Case B 相比 Case A 的 MAPE 下降 {improvement_b:.3f} 个百分点。",
        f"- Case C 相比 Case A 的 MAPE 下降 {improvement_c:.3f} 个百分点。",
        f"- Case C 的25个高温点中，有 {int(c['zeta_clip_high_count'])} 个被截到冷水损失上限，"
        f"有 {int(c['zeta_clip_low_count'])} 个被截到下限。",
        f"- {conclusion}",
        "- 项目已根据本实验正式采用 Case B；Case A/C 仅保留为决策记录。",
        "",
        "逐点结果、分压力等级指标和三张对比图位于同一结果目录。",
    ])
    (output_dir / "PARK_D7.1_ABC_N20_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "results/M0_M1_all_points.csv")
    parser.add_argument(
        "--hydraulic-summary",
        type=Path,
        default=PROJECT_ROOT / "results/m2_h1r/PARK_total_loss_by_geometry.csv",
    )
    parser.add_argument(
        "--cold-calibration",
        type=Path,
        default=PROJECT_ROOT / "results/m2_h1r/PARK_total_loss_calibration.csv",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "results/park_d71_abc_n20",
    )
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    input_rows = [
        row for row in read_csv(args.input)
        if row.get("source") == "PARK"
        and row.get("geometry_id") == GEOMETRY_ID
        and truthy(row.get("m1_applicable"))
    ]
    summaries = [row for row in read_csv(args.hydraulic_summary) if row["geometry_id"] == GEOMETRY_ID]
    if len(summaries) != 1:
        raise ValueError(f"expected one hydraulic summary for {GEOMETRY_ID}, found {len(summaries)}")
    if len(input_rows) != 25:
        raise ValueError(f"expected 25 high-temperature D7.1 rows, found {len(input_rows)}")
    summary = summaries[0]
    model_a = model_from_summary(
        {
            **summary,
            "model_kind": "LINEAR_LOG10_RE",
            "model_intercept_a": str(RETIRED_LOG_RE_INTERCEPT),
            "model_slope_b_log10_Re": str(RETIRED_LOG_RE_SLOPE),
        }
    )
    models = {
        "A": model_a,
        "B": constant_median_model(summary),
        "C": clipped_log_re_model(model_a, summary),
    }
    solver = HF1971N20TotalLossSolver()

    output: list[dict[str, object]] = []
    for row in input_rows:
        for case, model in models.items():
            result = solver.solve(
                float(row["P0_Pa"]),
                D=float(row["D_m"]),
                model=model,
                eta_hint=number(row, "eta_M0"),
                **_input_kwargs(row),
            )
            experimental = float(row["G_exp_kgm2s"])
            raw_zeta = model_a.evaluate(result.Re)
            used_zeta = result.zeta_H1
            output.append({
                "source": "PARK",
                "geometry_id": GEOMETRY_ID,
                "run_id": row["run_id"],
                "case": case,
                "case_description": CASE_LABELS[case],
                "N_model": "min(20*x_E,1)",
                "P0_Pa": float(row["P0_Pa"]),
                "P0_level_MPa": round(float(row["P0_Pa"]) / 500000.0) * 0.5,
                "T0_K": row.get("T0_K", ""),
                "h0_Jkg": row.get("h0_Jkg", ""),
                "subcooling_K": row.get("subcooling_K", ""),
                "G_exp_kgm2s": experimental,
                "G_calc_kgm2s": result.Gc,
                "G_error_pct": 100.0 * (result.Gc / experimental - 1.0),
                "absolute_relative_error_pct": 100.0 * abs(result.Gc / experimental - 1.0),
                "Pc_calc_Pa": result.Pt,
                "eta_calc": result.eta_c,
                "xeq_calc": result.x_eq_t,
                "N_calc": result.N,
                "mu0_Pas": result.mu0_Pas,
                "Re": result.Re,
                "cold_Re_min": float(summary["cold_Re_min"]),
                "cold_Re_max": float(summary["cold_Re_max"]),
                "Re_outside_cold_range": result.Re < float(summary["cold_Re_min"]) or result.Re > float(summary["cold_Re_max"]),
                "zeta_raw_logRe": raw_zeta,
                "zeta_used": used_zeta,
                "zeta_cold_min": float(summary["zeta_min"]),
                "zeta_cold_median": float(summary["zeta_median"]),
                "zeta_cold_max": float(summary["zeta_max"]),
                "zeta_clip_applied": case == "C" and not math.isclose(raw_zeta, used_zeta, rel_tol=0.0, abs_tol=1e-12),
                "root_count": result.root_count,
                "iterations": result.iterations,
                "residual": result.residual,
                "status": "OK",
                "warning": "; ".join(result.warnings),
            })

    fields = list(output[0].keys())
    write_csv(args.output_dir / "PARK_D7.1_ABC_N20_all_points.csv", fields, output)
    frame = pd.DataFrame(output)
    metric_rows = _metric_rows(frame)
    metrics = pd.DataFrame(metric_rows)
    metrics.to_csv(args.output_dir / "PARK_D7.1_ABC_N20_metrics.csv", index=False, encoding="utf-8-sig")
    cold = pd.read_csv(args.cold_calibration)
    cold = cold[cold["geometry_id"] == GEOMETRY_ID].copy()
    _save_plots(frame, cold, args.output_dir)
    _write_summary(metrics, summary, args.output_dir)

    validation = {
        "geometry_id": GEOMETRY_ID,
        "input_rows": len(input_rows),
        "cases": sorted(models),
        "rows_written": len(output),
        "all_status_ok": bool((frame["status"] == "OK").all()),
        "n20_identity_max_abs": float((frame["N_calc"] - np.minimum(20.0 * frame["xeq_calc"], 1.0)).abs().max()),
        "case_b_max_zeta_deviation": float((frame.loc[frame["case"] == "B", "zeta_used"] - float(summary["zeta_median"])).abs().max()),
        "case_c_zeta_within_cold_range": bool(
            frame.loc[frame["case"] == "C", "zeta_used"].between(float(summary["zeta_min"]), float(summary["zeta_max"])).all()
        ),
        "case_a_matches_current_relation_max_abs": float(
            (frame.loc[frame["case"] == "A", "zeta_used"] - frame.loc[frame["case"] == "A", "zeta_raw_logRe"]).abs().max()
        ),
    }
    (args.output_dir / "PARK_D7.1_ABC_N20_validation.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if not (
        validation["rows_written"] == 75
        and validation["all_status_ok"]
        and validation["n20_identity_max_abs"] <= 1e-12
        and validation["case_b_max_zeta_deviation"] <= 1e-12
        and validation["case_c_zeta_within_cold_range"]
        and validation["case_a_matches_current_relation_max_abs"] <= 1e-12
    ):
        raise RuntimeError(f"A/B/C validation failed: {validation}")
    print(metrics[metrics["scope"] == "ALL_D7.1_L100"].to_string(index=False))
    print(f"wrote Park D7.1 A/B/C N20 experiment to {args.output_dir}")


if __name__ == "__main__":
    main()
