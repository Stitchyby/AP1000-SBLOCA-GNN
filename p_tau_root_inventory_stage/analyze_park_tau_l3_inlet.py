"""List Park development times and audit why L3-1 selects the inlet branch."""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from rational_model import RationalDerivativeSolver, nucleation_onset_pressure
from run_selected_database import case_from_row
from scan_park_sozzi import DATA


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--park-predictions", type=Path, required=True)
    ap.add_argument("--l3-predictions", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    args = ap.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    data = pd.read_csv(DATA)

    park = pd.read_csv(args.park_predictions)
    park = park[park.source.eq("PARK") & park.p.eq(2) & park.tau_star_ms.eq(2.0)].copy()
    assert len(park) == 40
    park["tau_dev_ms"] = park.tau_dev_s * 1000
    park["l_n_raw_mm"] = park.l_n_raw_m * 1000
    park["l_n_used_mm"] = park.l_n_used_m * 1000
    park["L_dev_mm"] = 100 - park.l_n_used_mm
    park["APE_pct"] = park.error_pct.abs()
    park["signed_error_pct"] = park.error_pct
    park = park.sort_values(["geometry_id", "run_id"])
    park[["row_index", "geometry_id", "run_id", "status", "G_exp_kgm2s",
          "G_pred_kgm2s", "l_n_raw_mm", "l_n_used_mm", "L_dev_mm",
          "tau_dev_ms", "Phi_R", "APE_pct", "signed_error_pct"]].to_csv(
        args.output_dir / "park_all_tau_dev_p2_tau2ms.csv", index=False,
        encoding="utf-8-sig")
    park_summary = pd.concat([
        park.groupby("geometry_id").agg(n=("run_id", "size"),
                                        MAPE_pct=("APE_pct", "mean"),
                                        Bias_pct=("signed_error_pct", "mean")).reset_index(),
        pd.DataFrame([{"geometry_id": "PARK_ALL", "n": len(park),
                       "MAPE_pct": park.APE_pct.mean(),
                       "Bias_pct": park.signed_error_pct.mean()}])
    ], ignore_index=True)
    park_summary.to_csv(args.output_dir / "park_geometry_mape_bias_p2_tau2ms.csv",
                        index=False, encoding="utf-8-sig")

    predictions = pd.read_csv(args.l3_predictions)
    assert len(predictions) == 105
    solver = RationalDerivativeSolver(p=2, tau_star_s=.002)
    records = []
    for prediction in predictions.itertuples():
        source = data.loc[int(prediction.row_index)]
        case = case_from_row(source)
        liquid0, _, mu0, _ = solver._upstream(case)
        Pn = nucleation_onset_pressure(case.T0)
        onset_drop = case.P0 - Pn
        q = .5 * prediction.G_pred_kgm2s**2 * liquid0.v
        entry_drop = (1 + case.K_entry) * q
        fD = solver.friction_factor(case, G=prediction.G_pred_kgm2s, mu=mu0)
        raw_rebuilt = case.D / fD * (onset_drop / q - (1 + case.K_entry))
        records.append({"row_index": prediction.row_index, "run_id": prediction.run_id,
                        "p": prediction.p, "tau_star_ms": prediction.tau_star_ms,
                        "status": prediction.status,
                        "internal_root_count": prediction.internal_root_count,
                        "inlet_root_count": prediction.inlet_root_count,
                        "outlet_available": prediction.outlet_available,
                        "G_pred_kgm2s": prediction.G_pred_kgm2s,
                        "G_exp_kgm2s": prediction.G_exp_kgm2s,
                        "P0_MPa": case.P0 / 1e6, "Pn_MPa": Pn / 1e6,
                        "onset_pressure_drop_MPa": onset_drop / 1e6,
                        "entry_pressure_drop_MPa": entry_drop / 1e6,
                        "entry_minus_onset_MPa": (entry_drop - onset_drop) / 1e6,
                        "entry_to_onset_ratio": entry_drop / onset_drop,
                        "pressure_after_entry_MPa": (case.P0 - entry_drop) / 1e6,
                        "K_entry": case.K_entry,
                        "liquid_specific_volume_m3kg": liquid0.v,
                        "f_D_inlet": fD,
                        "l_n_raw_m": prediction.l_n_raw_m,
                        "l_n_raw_rebuilt_m": raw_rebuilt,
                        "l_n_used_m": prediction.l_n_used_m,
                        "L_channel_m": case.L_channel,
                        "tau_dev_ms": 1000 * prediction.tau_dev_s,
                        "Phi_R": prediction.Phi_R})
    l3 = pd.DataFrame(records)
    assert (l3.status == "OK_INLET_FLASH_BOUNDARY").all()
    assert l3.internal_root_count.eq(0).all() and l3.inlet_root_count.eq(1).all()
    assert l3.entry_minus_onset_MPa.gt(0).all()
    assert l3.l_n_raw_m.lt(0).all() and l3.l_n_used_m.eq(0).all()
    assert (l3.l_n_raw_rebuilt_m - l3.l_n_raw_m).abs().max() < 1e-8
    l3.sort_values(["row_index", "p", "tau_star_ms"]).to_csv(
        args.output_dir / "l3_1_inlet_branch_diagnostics.csv", index=False,
        encoding="utf-8-sig")

    summary = l3.groupby(["p", "tau_star_ms"]).agg(
        n=("run_id", "size"),
        onset_drop_min_MPa=("onset_pressure_drop_MPa", "min"),
        onset_drop_max_MPa=("onset_pressure_drop_MPa", "max"),
        entry_drop_min_MPa=("entry_pressure_drop_MPa", "min"),
        entry_drop_max_MPa=("entry_pressure_drop_MPa", "max"),
        entry_to_onset_ratio_min=("entry_to_onset_ratio", "min"),
        entry_to_onset_ratio_max=("entry_to_onset_ratio", "max"),
        l_n_raw_min_m=("l_n_raw_m", "min"),
        l_n_raw_max_m=("l_n_raw_m", "max"),
        tau_dev_min_ms=("tau_dev_ms", "min"),
        tau_dev_max_ms=("tau_dev_ms", "max"),
    ).reset_index()
    summary.to_csv(args.output_dir / "l3_1_inlet_branch_summary.csv",
                   index=False, encoding="utf-8-sig")

    lines = ["# Park 闪蒸发展时间与 L3-1 入口截断分析", "",
             "## Park 全部 40 条工况", "",
             "固定 p=2、τ*=2.0 ms。τ_dev = ρ_l,0 (L−l_n_used)/G。",
             "它是闪蒸起始后流经剩余管段的模型停留时间，单位 ms；不是待标定的 τ*。",
             "单点有符号误差 e=100(G_pred/G_exp−1)；APE=|e|。Bias 是一组工况的 e 均值，不能把单点 e 称为组 Bias。", "",
             "| 几何 | 工况 | τ_dev (ms) | APE (%) | 单点有符号误差 (%) | 分支 |",
             "|---|---|---:|---:|---:|---|"]
    for row in park.itertuples():
        branch = "入口截断" if row.status == "OK_INLET_FLASH_BOUNDARY" else "管内闪蒸"
        lines.append(f"| {row.geometry_id} | {row.run_id} | {row.tau_dev_ms:.3f} | "
                     f"{row.APE_pct:.3f} | {row.signed_error_pct:+.3f} | {branch} |")
    lines += ["", "| 几何组 | n | MAPE (%) | Bias (%) |", "|---|---:|---:|---:|"]
    for row in park_summary.itertuples():
        lines.append(f"| {row.geometry_id} | {row.n} | {row.MAPE_pct:.3f} | {row.Bias_pct:+.3f} |")
    lines += ["", "## L3-1 为什么都进入入口截断分支", "",
              "模型的未截断闪蒸起始位置满足",
              "", "`l_n_raw = (D/f_D) [(P0−Pn)/q − (1+K_entry)]`，",
              "其中 `q=G²v_l,0/2`、`Pn=0.95 Psat(T0)`。",
              "因此当入口总压降 `(1+K_entry)q` 大于从 P0 降到 Pn 所需的压降 `P0−Pn` 时，",
              "`l_n_raw<0`：液体在到达管内正长度位置之前已满足闪蒸起始压力条件。",
              "模型把该负的外推位置截到 `l_n_used=0`，从管入口开始计算闪蒸发展。", ""]
    lines += [f"本次 5 组参数×21 条 L3-1 工况共 {len(l3)} 次预测中，"
              f"`P0−Pn` 为 {l3.onset_pressure_drop_MPa.min():.3f}–"
              f"{l3.onset_pressure_drop_MPa.max():.3f} MPa，入口总压降为 "
              f"{l3.entry_pressure_drop_MPa.min():.3f}–"
              f"{l3.entry_pressure_drop_MPa.max():.3f} MPa；其比值为 "
              f"{l3.entry_to_onset_ratio.min():.3f}–"
              f"{l3.entry_to_onset_ratio.max():.3f}，全部大于 1。"
              f"入口压降超出的裕量为 {l3.entry_minus_onset_MPa.min():.3f}–"
              f"{l3.entry_minus_onset_MPa.max():.3f} MPa；"
              f"数据库中的 K_entry={l3.K_entry.iloc[0]:.2f}。",
              f"未截断 `l_n_raw` 为 {l3.l_n_raw_m.min():.3f}–"
              f"{l3.l_n_raw_m.max():.3f} m，而管长仅 "
              f"{l3.L_channel_m.iloc[0]:.3f} m；这些负值是压力公式的外推位置，"
              "不能理解成真实闪蒸点在入口上游几十分之一米。", "",
              "根清单在 105 次计算中均为 `internal_root_count=0`、"
              "`inlet_root_count=1`，故按已确定的优先顺序选择入口根。"
              "出口候选虽存在，但排在入口根之后。数值根扫描不能构成数学上的无根证明。", "",
              "逐条压降和起始位置见 `l3_1_inlet_branch_diagnostics.csv`。"]
    (args.output_dir / "报告_Park_tau_dev与L3入口截断.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8")
    print(f"Park rows: {len(park)}; L3 rows: {len(l3)}; "
          f"entry/onset ratio {l3.entry_to_onset_ratio.min():.3f}–"
          f"{l3.entry_to_onset_ratio.max():.3f}")


if __name__ == "__main__":
    main()
