"""Predict all 21 L3-1 rows at the predeclared Park/Sozzi near-optimal points."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from scan_park_sozzi import DATA, _case_scan

L3_SOURCE = "LOFT_L3_1_FORMAL21"
L3_GEOMETRY = "L3_1_FORMAL21_D16p191_L54"


def aggregate(folder: Path, plan: pd.DataFrame, grid_scale: int) -> None:
    files = sorted((folder / "cases").glob(f"case_*_p*_g{grid_scale}.csv"))
    points = pd.concat((pd.read_csv(path) for path in files), ignore_index=True)
    points = points.sort_values(["row_index", "p", "tau_star_ms"])
    assert len(points) == 21 * len(plan)
    assert points.groupby("row_index").size().eq(len(plan)).all()
    assert set(map(tuple, points[["p", "tau_star_ms"]].drop_duplicates().to_numpy())) == \
           set(map(tuple, plan[["p", "tau_star_ms"]].to_numpy()))
    points.to_csv(folder / "l3_1_predictions.csv", index=False, encoding="utf-8-sig")

    reviews = sorted((folder / "reviews").glob(f"case_*_p*_g{grid_scale}.csv"))
    if reviews:
        pd.concat((pd.read_csv(path) for path in reviews), ignore_index=True).to_csv(
            folder / "multiple_internal_roots_review.csv", index=False, encoding="utf-8-sig")
    else:
        pd.DataFrame(columns=["row_index", "run_id", "p", "tau_star_ms",
                              "root_number", "G", "Pc", "l_n_raw"]).to_csv(
            folder / "multiple_internal_roots_review.csv", index=False,
            encoding="utf-8-sig")

    parameter_rows = []
    for (p, tau), group in points.groupby(["p", "tau_star_ms"]):
        valid = group.status.str.startswith("OK") & group.error_pct.notna()
        item = {"p": p, "tau_star_ms": tau, "n_total": len(group),
                "n_valid": int(valid.sum()),
                "n_multi_internal": int(group.status.eq("REVIEW_MULTIPLE_INTERNAL_ROOTS").sum()),
                "n_other_failed": int((~valid & ~group.status.eq("REVIEW_MULTIPLE_INTERNAL_ROOTS")).sum())}
        if valid.all():
            error = group.error_pct
            item.update(MAPE_pct=error.abs().mean(), Bias_pct=error.mean(),
                        MaxAPE_pct=error.abs().max(),
                        G_pred_min_kgm2s=group.G_pred_kgm2s.min(),
                        G_pred_max_kgm2s=group.G_pred_kgm2s.max(),
                        Phi_R_median=group.Phi_R.median(),
                        tau_dev_median_ms=1000 * group.tau_dev_s.median())
        parameter_rows.append(item)
    summary = pd.DataFrame(parameter_rows).sort_values(["p", "tau_star_ms"])
    summary.to_csv(folder / "l3_1_parameter_summary.csv", index=False,
                   encoding="utf-8-sig")

    ranges = []
    for row_index, group in points.groupby("row_index"):
        good = group[group.status.str.startswith("OK") & group.G_pred_kgm2s.notna()]
        ranges.append({"row_index": row_index, "run_id": group.run_id.iloc[0],
                       "G_exp_kgm2s": group.G_exp_kgm2s.iloc[0],
                       "n_parameter_combinations": len(group), "n_valid": len(good),
                       "G_pred_min_kgm2s": good.G_pred_kgm2s.min(),
                       "G_pred_max_kgm2s": good.G_pred_kgm2s.max(),
                       "G_pred_span_pct_of_exp": 100 * (
                           good.G_pred_kgm2s.max() - good.G_pred_kgm2s.min()) /
                           group.G_exp_kgm2s.iloc[0],
                       "error_min_pct": good.error_pct.min(),
                       "error_max_pct": good.error_pct.max(),
                       "min_abs_error_pct": good.error_pct.abs().min(),
                       "max_abs_error_pct": good.error_pct.abs().max()})
    ranges = pd.DataFrame(ranges).sort_values("row_index")
    ranges.to_csv(folder / "l3_1_pointwise_range.csv", index=False,
                  encoding="utf-8-sig")

    valid_all = summary.n_valid.eq(21).all()
    if valid_all:
        text = f"""# L3-1 预测范围（Park+Sozzi 近最优参数组）

在查看 L3-1 前，已按 Park+Sozzi 联合目标 `J_joint ≤ J_min + 0.25` 个百分点固定 5 个参数组合。用当前物理模型及选根逻辑、两倍密度根网格，预测数据库中的全部 21 条 L3-1 工况。L3-1 不参与参数选择。

| p | τ* (ms) | L3-1 MAPE (%) | Bias (%) | 最大绝对误差 (%) |
|---:|---:|---:|---:|---:|
"""
        for item in summary.itertuples():
            text += (f"| {int(item.p)} | {item.tau_star_ms:.1f} | {item.MAPE_pct:.3f} | "
                     f"{item.Bias_pct:.3f} | {item.MaxAPE_pct:.3f} |\n")
        text += f"""
五组参数的 L3-1 MAPE 范围为 **{summary.MAPE_pct.min():.3f}–{summary.MAPE_pct.max():.3f}%**，Bias 范围为 **{summary.Bias_pct.min():.3f}–{summary.Bias_pct.max():.3f}%**。逐工况跨参数的预测质量通量范围及误差范围见 `l3_1_pointwise_range.csv`；全部 105 条单次预测见 `l3_1_predictions.csv`。

跨不同实验工况的预测质量通量总范围为 {points.G_pred_kgm2s.min():.3f}–{points.G_pred_kgm2s.max():.3f} kg/(m²·s)，实验质量通量总范围为 {points.G_exp_kgm2s.min():.3f}–{points.G_exp_kgm2s.max():.3f} kg/(m²·s)。这两个总体范围同时包含工况差异，参数影响应看逐工况范围表。

对同一条实验工况，五组参数给出的质量通量跨度为该点实验值的 {ranges.G_pred_span_pct_of_exp.min():.3f}–{ranges.G_pred_span_pct_of_exp.max():.3f}%（中位数 {ranges.G_pred_span_pct_of_exp.median():.3f}%）。全部单次预测的有符号误差为 {points.error_pct.min():.3f}–{points.error_pct.max():.3f}%。可用 `l3_1_prediction_range.png` 直观看逐点范围。

根状态：105 条预测全部有效，且均为入口截断闪蒸分支；`multiple_internal_roots_review.csv` 无待审行。上述范围仅针对预先固定的 5 个粗网格参数点，不是统计预测区间或连续参数域的极值。
"""
    else:
        text = ("# L3-1 预测范围\n\n存在未选根或失败的参数－工况点，"
                "因此不能给出完整 5 组参数的 MAPE 范围。请检查"
                " `l3_1_parameter_summary.csv`、`l3_1_predictions.csv` 和根审查 CSV。\n")
    (folder / "报告_L3_1近最优参数预测.md").write_text(text, encoding="utf-8")
    print(summary[["p", "tau_star_ms", "n_valid", "n_multi_internal", "MAPE_pct", "Bias_pct"]]
          .to_string(index=False))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parameter-csv", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--grid-scale", type=int, choices=(1, 2), default=2)
    args = ap.parse_args()
    plan = pd.read_csv(args.parameter_csv)[["p", "tau_star_ms"]].drop_duplicates()
    data = pd.read_csv(DATA)
    data = data[data.source.eq(L3_SOURCE) & data.geometry_id.eq(L3_GEOMETRY)]
    assert len(data) == 21
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "cases").mkdir(exist_ok=True)
    (args.output_dir / "reviews").mkdir(exist_ok=True)
    plan.sort_values(["p", "tau_star_ms"]).to_csv(
        args.output_dir / "input_parameter_combinations.csv", index=False,
        encoding="utf-8-sig")
    tasks = [(int(index), row, int(p), [float(tau) for tau in subset.tau_star_ms],
              str(args.output_dir), args.grid_scale)
             for p, subset in plan.groupby("p") for index, row in data.to_dict("index").items()]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(_case_scan, task) for task in tasks]
        for i, future in enumerate(as_completed(futures), 1):
            row_index, p, state, n = future.result()
            print(f"{i}/{len(tasks)} row={row_index} p={p} {state} tau_count={n}",
                  flush=True)
    aggregate(args.output_dir, plan, args.grid_scale)


if __name__ == "__main__":
    main()
