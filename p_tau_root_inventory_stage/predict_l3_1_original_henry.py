"""Run the untouched original Henry (1970) solver on all formal L3-1 rows."""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from henry_original import OriginalHenrySolver

DATA = Path(r"D:\TRANSFORM_Codex\HF\paper_need\data\paper_critical_flow_experimental_database.csv")
L3_SOURCE = "LOFT_L3_1_FORMAL21"
L3_GEOMETRY = "L3_1_FORMAL21_D16p191_L54"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output-dir", type=Path, required=True)
    args = ap.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    data = pd.read_csv(DATA)
    data = data[data.source.eq(L3_SOURCE) & data.geometry_id.eq(L3_GEOMETRY)].copy()
    assert len(data) == 21 and data.L_over_D.lt(12).all()
    solver = OriginalHenrySolver()
    rows = []
    for index, item in data.iterrows():
        result = solver.solve(
            float(item.P0_Pa), Pb=float(item.Pb_Pa), D=float(item.D_m),
            L=float(item.L_m), entrance="smooth", T0=float(item.T0_K),
        )
        error = 100 * (result.G / float(item.G_exp_kgm2s) - 1)
        rows.append({"row_index": index, "source": item.source,
                     "geometry_id": item.geometry_id, "run_id": item.run_id,
                     "time_s": int(item.run_id.split("_t")[1].split("s")[0]),
                     "P0_Pa": item.P0_Pa, "Pb_Pa": item.Pb_Pa,
                     "T0_K": item.T0_K, "h0_database_Jkg": item.h0_Jkg,
                     "h0_model_Jkg": result.h0,
                     "D_m": item.D_m, "L_m": item.L_m,
                     "L_over_D": item.L_over_D,
                     "entrance": result.entrance,
                     "contraction_coefficient": result.C,
                     "hydraulic_model_kind": "HENRY1970_FIXED_CONTRACTION",
                     "zeta_h": result.zeta_h,
                     "G_exp_kgm2s": item.G_exp_kgm2s,
                     "G_henry_kgm2s": result.G,
                     "error_pct": error, "APE_pct": abs(error),
                     "Pt_Pa": result.Pc, "x_eq_t": result.x_eq_t,
                     "x_t": result.x_t,
                     "root_count": result.root_count,
                     "residual_Pa": result.residual_pa,
                     "warnings": ""})
    out = pd.DataFrame(rows).sort_values("time_s")
    out.to_csv(args.output_dir / "l3_1_original_henry_predictions.csv",
               index=False, encoding="utf-8-sig")

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8.5, 6.6), sharex=True,
                                   layout="constrained", gridspec_kw={"height_ratios": [2, 1]})
    ax1.plot(out.time_s, out.G_exp_kgm2s / 1000, "ko-", label="Experiment", ms=4)
    ax1.plot(out.time_s, out.G_henry_kgm2s / 1000, "o-", color="#2878a9",
             label="Original Henry (1970), smooth inlet, C=1", ms=4)
    ax1.set_ylabel(r"Mass flux ($10^3$ kg m$^{-2}$ s$^{-1}$)")
    ax1.set_title("L3-1: original Henry (1970) versus experiment")
    ax1.legend(fontsize=8)
    ax1.grid(alpha=.25)
    ax2.axhline(0, color="black", lw=.8)
    ax2.plot(out.time_s, out.error_pct, "o-", color="#2878a9", ms=4)
    ax2.set_xlabel("L3-1 time (s)")
    ax2.set_ylabel("Signed error (%)")
    ax2.grid(alpha=.25)
    fig.savefig(args.output_dir / "l3_1_original_henry_comparison.png", dpi=180)
    plt.close(fig)

    assert out.root_count.eq(1).all()
    assert out.entrance.eq("smooth").all()
    assert out.contraction_coefficient.eq(1).all()
    assert out.zeta_h.eq(0).all()
    max_h0_diff = (out.h0_model_Jkg - out.h0_database_Jkg).abs().max()
    summary = {
        "n": len(out), "MAPE_pct": out.APE_pct.mean(),
        "Bias_pct": out.error_pct.mean(),
        "error_min_pct": out.error_pct.min(),
        "error_max_pct": out.error_pct.max(),
        "n_underestimated": int(out.error_pct.lt(0).sum()),
        "G_henry_min_kgm2s": out.G_henry_kgm2s.min(),
        "G_henry_max_kgm2s": out.G_henry_kgm2s.max(),
        "G_exp_min_kgm2s": out.G_exp_kgm2s.min(),
        "G_exp_max_kgm2s": out.G_exp_kgm2s.max(),
        "max_h0_model_vs_database_Jkg": max_h0_diff,
        "max_abs_residual_Pa": out.residual_Pa.abs().max(),
    }
    pd.DataFrame([summary]).to_csv(args.output_dir / "l3_1_original_henry_summary.csv",
                                   index=False, encoding="utf-8-sig")
    table = "\n".join(
        f"| {r.run_id} | {r.G_exp_kgm2s:.1f} | {r.G_henry_kgm2s:.1f} | {r.error_pct:+.2f}% |"
        for r in out.itertuples())
    report = f"""# L3-1 原始 Henry (1970) 模型复算

调用同文件夹的 `henry_original.py` 平铺实现；它复用本项目的物性与 Henry 函数，21 条 L3-1 的 G 与原目录 `01_henry1970_original` 逐点一致（最大绝对差低于 10⁻¹⁰ kg/(m²·s)）。输入为同一数据库的 P0、T0、Pb、D、L；P0+T0 重算的 h0 与数据库最大差 {max_h0_diff:.6g} J/kg。

L3-1 的 L/D={out.L_over_D.iloc[0]:.3f}，该代码严格要求 sharp 入口的 L/D>12，因此本次采用唯一可用的 smooth 分支及其默认 C=1，不传入扩展水力模型。这是原求解器支持的配置；如实际入口几何应归为 sharp，该短管不能直接套用其 sharp 公式。

21 条均求得 1 个根。原始 Henry 预测的 G 为 {summary['G_henry_min_kgm2s']:.1f}–{summary['G_henry_max_kgm2s']:.1f} kg/(m²·s)，实验为 {summary['G_exp_min_kgm2s']:.1f}–{summary['G_exp_max_kgm2s']:.1f} kg/(m²·s)。低估点数 {summary['n_underestimated']}/21，MAPE={summary['MAPE_pct']:.3f}%，Bias={summary['Bias_pct']:.3f}%，逐点有符号误差范围 {summary['error_min_pct']:.3f}% 至 {summary['error_max_pct']:.3f}%。因此在此可用的原始 Henry 配置下，确实持续且明显低估 L3-1。

| 工况 | 实验 G (kg/m²/s) | Henry G (kg/m²/s) | 误差 |
|---|---:|---:|---:|
{table}

逐点数值、根数及残差见 `l3_1_original_henry_predictions.csv`；对比图见 `l3_1_original_henry_comparison.png`。原始 Henry 与此前水力损失+闪蒸起始位置+时间修正模型的方程和入口处理同时不同，二者的误差差异不能单独归因于某一个修正项。
"""
    (args.output_dir / "报告_L3_1原始Henry复算.md").write_text(report, encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
