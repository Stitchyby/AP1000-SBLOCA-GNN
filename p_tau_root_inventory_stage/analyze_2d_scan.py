"""Summarize the completed three-geometry coarse scan without extrapolation cases."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

FIELDS = ("J_Park", "J_Sozzi", "J_joint")


def distribution(group: pd.DataFrame) -> dict:
    out = {"n": len(group), "n_valid": int(group.Phi_R.notna().sum()),
           "mape_pct": group.error_pct.abs().mean(),
           "bias_pct": group.error_pct.mean(),
           "phi_ge_095_fraction": group.Phi_R.ge(.95).mean()}
    for name, series in (("tau_dev_ms", 1000 * group.tau_dev_s), ("Phi_R", group.Phi_R)):
        out.update({f"{name}_{q}": series.quantile(v) for q, v in
                    (("min", 0), ("p25", .25), ("median", .5), ("p75", .75), ("max", 1))})
    return out


def sensitivity(points: pd.DataFrame, a: tuple[int, float], b: tuple[int, float],
                label: str) -> list[dict]:
    x = points[points.p.eq(a[0]) & points.tau_star_ms.eq(a[1])]
    y = points[points.p.eq(b[0]) & points.tau_star_ms.eq(b[1])]
    merged = x[["row_index", "geometry_id", "G_pred_kgm2s"]].merge(
        y[["row_index", "G_pred_kgm2s"]], on="row_index", suffixes=("_a", "_b"))
    merged["delta_pct"] = 100 * (merged.G_pred_kgm2s_b / merged.G_pred_kgm2s_a - 1)
    return [{"comparison": label, "geometry_id": geometry, "n": len(g),
             "delta_G_median_pct": g.delta_pct.median(),
             "abs_delta_G_median_pct": g.delta_pct.abs().median(),
             "delta_G_min_pct": g.delta_pct.min(), "delta_G_max_pct": g.delta_pct.max()}
            for geometry, g in merged.groupby("geometry_id")]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan-dir", type=Path, required=True)
    args = ap.parse_args()
    folder = args.scan_dir
    obj = pd.read_csv(folder / "coarse_objectives.csv")
    points = pd.read_csv(folder / "coarse_predictions.csv")
    assert len(obj) == 200 and len(points) == 47 * 200
    assert set(points.geometry_id) == {"PARK_D3.4_L100", "PARK_D7.1_L100",
                                       "SOZZI_NOZZLE2_D12.7_LD8.5"}

    minima = []
    for field in FIELDS:
        for p, group in obj.groupby("p"):
            best = group.loc[group[field].idxmin()]
            minima.append({"objective": field, "p": p, "tau_star_ms": best.tau_star_ms,
                           "minimum_pct": best[field], "J_Park_pct": best.J_Park,
                           "J_Sozzi_pct": best.J_Sozzi, "J_joint_pct": best.J_joint})
    pd.DataFrame(minima).to_csv(folder / "per_p_minima.csv", index=False, encoding="utf-8-sig")

    best = obj.loc[obj.J_joint.idxmin()]
    near = obj[obj.J_joint.le(best.J_joint * 1.05)].copy()
    near.to_csv(folder / "near_optimal_joint_5pct.csv", index=False, encoding="utf-8-sig")
    outlined = obj[obj.J_joint.le(best.J_joint + .25)].copy()
    outlined.to_csv(folder / "near_optimal_joint_delta0p25pp.csv", index=False,
                    encoding="utf-8-sig")
    obj[obj.J_joint.le(best.J_joint * 1.10)].to_csv(
        folder / "near_optimal_joint_10pct.csv", index=False, encoding="utf-8-sig")

    facility = []
    for (p, tau, geometry), group in points.groupby(["p", "tau_star_ms", "geometry_id"]):
        facility.append({"p": p, "tau_star_ms": tau, "geometry_id": geometry,
                         **distribution(group)})
    facility = pd.DataFrame(facility)
    facility.to_csv(folder / "facility_response_grid.csv", index=False, encoding="utf-8-sig")
    facility.merge(near[["p", "tau_star_ms"]], on=["p", "tau_star_ms"]).to_csv(
        folder / "near_optimal_facility_distributions.csv", index=False,
        encoding="utf-8-sig")

    comparisons = [((2, 2.0), (2, 5.6), "tau: 2.0 to 5.6 ms at p=2"),
                   ((2, 2.0), (3, 2.0), "p: 2 to 3 at tau=2.0 ms"),
                   ((2, 2.0), (5, 2.0), "p: 2 to 5 at tau=2.0 ms")]
    pd.DataFrame([row for a, b, label in comparisons for row in
                  sensitivity(points, a, b, label)]).to_csv(
        folder / "facility_parameter_sensitivity.csv", index=False, encoding="utf-8-sig")

    park_best = obj.loc[obj.J_Park.idxmin()]
    sozzi_best = obj.loc[obj.J_Sozzi.idxmin()]
    p2_best = obj[obj.p.eq(2)].loc[obj[obj.p.eq(2)].J_joint.idxmin()]
    at_best = points[points.p.eq(best.p) & points.tau_star_ms.eq(best.tau_star_ms)]
    park = at_best[at_best.source.eq("PARK")]
    sozzi = at_best[at_best.source.eq("SOZZI_SUTHERLAND")]
    invalid = obj[obj.J_joint.isna()]
    collapsed = pd.read_csv(folder / "collapsed_near_duplicate_roots.csv")
    near_park = obj[obj.J_Park.le(obj.J_Park.min() * 1.05)]
    near_sozzi = obj[obj.J_Sozzi.le(obj.J_Sozzi.min() * 1.05)]
    fmt = lambda x: f"{x:.3f}"
    report = f"""# Park–Sozzi 二维参数粗扫描报告

## 数据、模型与目标函数

- 仅使用指定的三组几何：Park D=3.4 mm、L=100 mm（21 条），Park D=7.1 mm、L=100 mm（19 条），Sozzi D=12.7 mm、L=107.95 mm（7 条），共 47 条。L3-1 未参与标定。
- 保持原物理模型和水力参数，仅枚举 p=2、3、4、5 与 τ*=0.2–10.0 ms（步长 0.2 ms）的 200 个组合。按用户要求，不做 0.02 ms 局部细扫。
- J_Park = 40 条 Park 的 MAPE；J_Sozzi = 7 条 Sozzi 的 MAPE；J_joint = (J_Park + J_Sozzi)/2，设施等权。
- 多个管内根时不选根，该参数组合的联合目标记为缺失。

## 主要结果

| 目标 | 最优 p | 最优 τ* (ms) | 目标值 (%) | 同点 Park MAPE (%) | 同点 Sozzi MAPE (%) |
|---|---:|---:|---:|---:|---:|
| Park | {int(park_best.p)} | {park_best.tau_star_ms:.1f} | {fmt(park_best.J_Park)} | {fmt(park_best.J_Park)} | {fmt(park_best.J_Sozzi)} |
| Sozzi | {int(sozzi_best.p)} | {sozzi_best.tau_star_ms:.1f} | {fmt(sozzi_best.J_Sozzi)} | {fmt(sozzi_best.J_Park)} | {fmt(sozzi_best.J_Sozzi)} |
| 联合等设施 MAPE | {int(best.p)} | {best.tau_star_ms:.1f} | {fmt(best.J_joint)} | {fmt(best.J_Park)} | {fmt(best.J_Sozzi)} |

Park 和 Sozzi 的 5% 相对近最优区域在此网格上不重叠：Park 仅 p=2、τ*=5.0–7.0 ms；Sozzi 仅 p=2、τ*=1.8–2.0 ms。联合最优落在 Sozzi 的区域；在该点 Park MAPE 为 {fmt(best.J_Park)}%，高于自身最优 {fmt(park_best.J_Park)}%，而 Park 最优点的 Sozzi MAPE 达 {fmt(park_best.J_Sozzi)}%。因此是两设施偏好冲突的情形 C，不能把联合最小值解释为共同识别两个参数。

联合目标的 5% 近最优集合有 {len(near)} 个网格点，p={sorted(near.p.unique().tolist())}，τ*={near.tau_star_ms.min():.1f}–{near.tau_star_ms.max():.1f} ms。Park MAPE 范围 {fmt(near.J_Park.min())}–{fmt(near.J_Park.max())}%，Sozzi 为 {fmt(near.J_Sozzi.min())}–{fmt(near.J_Sozzi.max())}%。Park D3.4 的 MAPE 为 {fmt(near['MAPE_PARK_D3.4_L100'].min())}–{fmt(near['MAPE_PARK_D3.4_L100'].max())}%；D7.1 为 {fmt(near['MAPE_PARK_D7.1_L100'].min())}–{fmt(near['MAPE_PARK_D7.1_L100'].max())}%。具体组合见 CSV。

联合热图上的白色阶梯状边界采用 J_joint ≤ J_min + 0.25 个百分点，即 J_joint ≤ {best.J_joint + .25:.3f}%，共 {len(outlined)} 个网格点。它是粗网格上的描述性近最优区，不是统计置信区间；具体点位见 `near_optimal_joint_delta0p25pp.csv`。红星标出单点最小值。

固定 p=2 时最优 τ*=2.0 ms，J_joint={fmt(p2_best.J_joint)}%；允许 p 变化后全局最优仍在同一点，新增自由参数在当前网格上带来的联合 MAPE 改善为 0。p=3、τ*=2.0 ms 的 J_joint={fmt(obj[(obj.p.eq(3)) & (obj.tau_star_ms.eq(2.0))].iloc[0].J_joint)}%，只比最优高 {100*(obj[(obj.p.eq(3)) & (obj.tau_star_ms.eq(2.0))].iloc[0].J_joint/best.J_joint-1):.1f}%。数据偏好 p=2，但不能据此认定 p 已可靠、唯一识别；也没有理由为改善 L3-1 而选 p。

各 p 的联合最优 τ* 依次为 {', '.join(f'p={int(r.p)}: {r.tau_star_ms:.1f} ms' for r in obj.loc[obj.groupby('p').J_joint.idxmin()].itertuples())}。高 p 的最优 τ* 略低，但只有 4 个离散 p、τ* 步长 0.2 ms，现有网格不足以确认平滑的参数补偿关系。

## 时间响应与敏感性

联合最优处，Park 的 τ_dev 中位数为 {1000*park.tau_dev_s.median():.3f} ms，Φ_R 中位数为 {park.Phi_R.median():.3f}；40 条中仅 {int(park.Phi_R.ge(.95).sum())} 条 Φ_R≥0.95。Sozzi 的 τ_dev 中位数为 {1000*sozzi.tau_dev_s.median():.3f} ms，Φ_R 中位数为 {sozzi.Phi_R.median():.3f}。因此“Park 大多数 Φ_R 接近 1”在联合最优点不成立。

保持 p=2，把 τ* 从 2.0 增至 5.6 ms，Park 两组预测质量通量的中位变化分别仅约 3.85% 和 2.84%，Sozzi 为 38.67%；这解释了为何联合 τ* 主要受 Sozzi 牵引。Park 的预测对时间响应参数并非完全不敏感，但当前数据不能证明它与 Sozzi 共同约束同一个 τ*。逐几何 τ_dev、Φ_R 分布和参数敏感性见 CSV。

## 根审查、边界与冻结建议

200 个参数组合中 {int(obj.J_joint.notna().sum())} 个可计算完整联合目标，未解多管内根参数点 {len(invalid)} 个。先前被标为多根的 {len(collapsed)} 组其实是 G 和 Pc 极近的数值候选对：仅当两个候选均为管内根、相对 G 差不超过 1×10⁻⁶、Pc 绝对差不超过 5 Pa 时，合并为一根并保留 G 较高者；明显分离的多根仍不自动选取。逐组保留/舍弃记录见 `collapsed_near_duplicate_roots.csv`，修改前的原始候选见 `previous_unmerged_root_candidates.csv`，当前 `multiple_internal_roots_review.csv` 无待审行。这是数值去重规则，并非数学上的无漏根证明。

若需要一组仅用于当前三几何、当前目标函数的操作性参数，可暂用 p=2、τ*=2.0 ms：它在粗网格上是联合 MAPE 最优，且该点 47 条预测均有唯一被选分支。它不是“Park 与 Sozzi 共同识别出的稳定物理参数”；两设施的最优 τ* 明显冲突。未做局部细扫或重复抽样不确定性分析，因此冻结结论只限于本次粗网格和这 47 条标定数据。固定的近最优 5 组参数对 L3-1 的独立预测另见 `../l3_1_from_park_sozzi_near_optimal5/报告_L3_1近最优参数预测.md`；L3-1 结果未用于回调参数。

## 文件

`coarse_predictions.csv` 为逐工况结果；`coarse_objectives.csv` 为 200 点目标表；`per_p_minima.csv`、`near_optimal_joint_5pct.csv`、`near_optimal_joint_10pct.csv`、`near_optimal_joint_delta0p25pp.csv`、`facility_response_grid.csv`、`near_optimal_facility_distributions.csv`、`facility_parameter_sensitivity.csv` 为分析表；`collapsed_near_duplicate_roots.csv` 为合并审计，`multiple_internal_roots_review.csv` 为仍待审的明显分离根；`heatmap_J_Park.png`、`heatmap_J_Sozzi.png`、`heatmap_J_joint.png` 及相应 `_zoom.png` 为热图。
"""
    merged_check = folder / "collapsed_root_density2_check.csv"
    if merged_check.exists():
        check = pd.read_csv(merged_check)
        assert len(check) == len(collapsed)
        report = report.replace(
            "这是数值去重规则，并非数学上的无漏根证明。",
            f"这是数值去重规则，并非数学上的无漏根证明。对这 {len(check)} 组再用两倍根网格复核，"
            f"每组仍只有 1 个管内根，所选 G 的最大相对变化为 "
            f"{check.relative_G_change_pct.abs().max():.9f}%；见 `collapsed_root_density2_check.csv`。")
    density_file = folder / "root_density2_joint_optimum" / "selected_predictions.csv"
    if density_file.exists():
        dense = pd.read_csv(density_file)
        low = at_best.merge(dense, on=["source", "geometry_id", "run_id"],
                            suffixes=("_g1", "_g2"))
        assert len(low) == 47
        low["relative_G_difference_pct"] = 100 * (
            low.G_pred_kgm2s_g2 / low.G_pred_kgm2s_g1 - 1)
        low[["source", "geometry_id", "run_id", "status_g1", "status_g2",
             "internal_root_count_g1", "internal_root_count_g2",
             "G_pred_kgm2s_g1", "G_pred_kgm2s_g2",
             "relative_G_difference_pct"]].to_csv(
            folder / "root_density2_comparison.csv", index=False, encoding="utf-8-sig")
        assert low.status_g1.eq(low.status_g2).all()
        assert low.internal_root_count_g1.eq(low.internal_root_count_g2).all()
        maximum = low.relative_G_difference_pct.abs().max()
        report = report.replace("## 文件\n", f"""## 联合最优点的根网格复核

在 p=2、τ*=2.0 ms，对全部 47 条数据用两倍密度的根搜索网格重新枚举。47 条的分支状态和管内根数均与粗扫描一致，未发现多管内根；预测质量通量的最大相对差为 {maximum:.8f}%。这支持该点的数值稳定性，但仍不构成数学上的无漏根证明。逐行对比见 `root_density2_comparison.csv`。

## 文件
""")
    (folder / "报告_二维参数粗扫描.md").write_text(report, encoding="utf-8")
    print(f"wrote analysis: {len(near)} near-optimal points, {len(invalid)} unresolved objective points")


if __name__ == "__main__":
    main()
