"""Run M00/M10/M11 on the same 21 L3-1 rows and draw one clean figure."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from henry_original import OriginalHenrySolver
from rational_model import RationalDerivativeSolver
from run_selected_database import case_from_row
from scan_park_sozzi import DATA

SOURCE = "LOFT_L3_1_FORMAL21"
GEOMETRY = "L3_1_FORMAL21_D16p191_L54"
MODELS = ("M00", "M10", "M11")


def predict_one(task: tuple[int, dict]) -> list[dict]:
    index, row = task
    case = case_from_row(row)
    common = {"row_index": index, "run_id": row["run_id"],
              "time_s": int(row["run_id"].split("_t")[1].split("s")[0]),
              "G_exp_kgm2s": float(row["G_exp_kgm2s"]),
              "P0_Pa": float(row["P0_Pa"]), "T0_K": float(row["T0_K"]),
              "Pb_Pa": float(row["Pb_Pa"]), "D_m": float(row["D_m"]),
              "L_m": float(row["L_m"]), "K_entry": float(row["K_entry"]),
              "epsilon_m": float(row["epsilon_m"])}
    original = OriginalHenrySolver().solve(
        case.P0, Pb=case.Pb, D=case.D, L=case.L_channel,
        entrance="smooth", T0=case.T0)
    outputs = [{**common, "model": "M00", "status": "OK_ORIGINAL_HENRY",
                "G_pred_kgm2s": original.G, "Pc_pred_Pa": original.Pc,
                "root_count": original.root_count,
                "internal_root_count": np.nan, "inlet_root_count": np.nan,
                "outlet_available": np.nan, "l_n_raw_m": np.nan,
                "l_n_used_m": np.nan, "tau_dev_ms": np.nan,
                "Phi_R": np.nan, "tau_star_ms": np.nan,
                "pressure_residual_Pa": original.residual_pa,
                "entrance": original.entrance, "contraction_C": original.C}]
    solver = RationalDerivativeSolver(p=2, tau_star_s=0)
    for model, tau_s in (("M10", 0.0), ("M11", .002)):
        solver.tau_star_s = tau_s
        selected, inventory = solver.solve_with_inventory(
            case, G_initial=50000.0, Pc_initial=case.P0 * .7,
            variant="SEG", grid_scale=2)
        trial = selected.trial
        diagnostics = solver.diagnostics(case, trial) if trial else None
        outputs.append({**common, "model": model, "status": selected.status,
                        "G_pred_kgm2s": trial.G if trial else np.nan,
                        "Pc_pred_Pa": trial.Pc if trial else np.nan,
                        "root_count": np.nan,
                        "internal_root_count": len(inventory.internal),
                        "inlet_root_count": len(inventory.inlet_clamped),
                        "outlet_available": inventory.outlet.trial is not None,
                        "l_n_raw_m": trial.l_n_raw if trial else np.nan,
                        "l_n_used_m": trial.l_n_used if trial else np.nan,
                        "tau_dev_ms": 1000 * diagnostics["tau_res_s"] if diagnostics else np.nan,
                        "Phi_R": diagnostics["Phi_R"] if diagnostics else np.nan,
                        "tau_star_ms": 1000 * tau_s,
                        "pressure_residual_Pa": trial.pressure_residual if trial else np.nan,
                        "entrance": np.nan, "contraction_C": np.nan})
    for record in outputs:
        G = record["G_pred_kgm2s"]
        record["error_pct"] = (100 * (G / common["G_exp_kgm2s"] - 1)
                               if np.isfinite(G) else np.nan)
        record["APE_pct"] = abs(record["error_pct"])
    return outputs


def reference_check(points: pd.DataFrame, model: str, reference_file: Path,
                    reference_model_col: str) -> float:
    reference = pd.read_csv(reference_file)
    if model == "M11":
        reference = reference[reference.p.eq(2) & reference.tau_star_ms.eq(2.0)]
    reference = reference[["run_id", reference_model_col]].rename(
        columns={reference_model_col: "G_reference_kgm2s"})
    joined = points[points.model.eq(model)].merge(
        reference, on="run_id", validate="one_to_one")
    assert len(joined) == 21
    maximum = (joined.G_pred_kgm2s - joined.G_reference_kgm2s).abs().max()
    assert maximum < .01
    return float(maximum)


def make_figure(wide: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 5.4), layout="constrained")
    x = wide.time_s.to_numpy()
    ax.plot(x, wide.G_exp_kgm2s / 1000, color="#111111", marker="o",
            ms=5, lw=2.0, label="Experiment", zorder=5)
    styles = (("M00", "#0072B2", "s", "M00 · original Henry"),
              ("M10", "#E69F00", "^", "M10 · hydraulics + onset"),
              ("M11", "#009E73", "D", "M11 · M10 + time response"))
    for model, color, marker, label in styles:
        ax.plot(x, wide[f"G_{model}_kgm2s"] / 1000, color=color,
                marker=marker, ms=4.2, lw=1.8, label=label)
    ax.set_xlabel("L3-1 time (s)")
    ax.set_ylabel(r"Critical mass flux ($10^3$ kg m$^{-2}$ s$^{-1}$)")
    ax.set_title("L3-1: experiment and three fixed models")
    ax.set_xticks(x[::2])
    ax.grid(alpha=.2)
    ax.legend(frameon=False, ncol=2, fontsize=9, loc="best")
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--output-dir", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--m00-reference", type=Path)
    ap.add_argument("--m11-reference", type=Path)
    args = ap.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    data = pd.read_csv(DATA)
    data = data[data.source.eq(SOURCE) & data.geometry_id.eq(GEOMETRY)].copy()
    assert len(data) == 21 and data.L_over_D.lt(12).all()
    cache = args.output_dir / "l3_1_m00_m10_m11_long.csv"
    points = pd.read_csv(cache) if cache.exists() else None
    if points is None or len(points) != 63 or set(points.model) != set(MODELS):
        tasks = [(int(index), row) for index, row in data.to_dict("index").items()]
        outputs = []
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(predict_one, task) for task in tasks]
            for i, future in enumerate(as_completed(futures), 1):
                outputs.extend(future.result())
                print(f"{i}/21 L3-1 rows", flush=True)
        points = pd.DataFrame(outputs)
        points["model"] = pd.Categorical(points.model, categories=MODELS, ordered=True)
        points = points.sort_values(["time_s", "model"])
        points.to_csv(cache, index=False, encoding="utf-8-sig")

    wide = data[["run_id", "G_exp_kgm2s"]].copy()
    wide["time_s"] = wide.run_id.str.extract(r"_t(\d+)s").astype(int)
    for field, prefix in (("G_pred_kgm2s", "G"), ("error_pct", "error"),
                          ("status", "status")):
        table = points.pivot(index="run_id", columns="model", values=field)
        table.columns = [f"{prefix}_{name}" + ("_kgm2s" if prefix == "G" else
                                         "_pct" if prefix == "error" else "")
                         for name in table.columns]
        wide = wide.merge(table.reset_index(), on="run_id", validate="one_to_one")
    wide = wide.sort_values("time_s")
    wide.to_csv(args.output_dir / "l3_1_m00_m10_m11_pointwise.csv",
                index=False, encoding="utf-8-sig")

    summary = []
    for model, group in points.groupby("model", observed=True):
        valid = group.G_pred_kgm2s.notna() & group.status.astype(str).str.startswith("OK")
        summary.append({"model": model, "n_total": len(group), "n_valid": int(valid.sum()),
                        "MAPE_pct": group.APE_pct.mean() if valid.all() else np.nan,
                        "Bias_pct": group.error_pct.mean() if valid.all() else np.nan,
                        "error_min_pct": group.error_pct.min() if valid.all() else np.nan,
                        "error_max_pct": group.error_pct.max() if valid.all() else np.nan,
                        "G_pred_min_kgm2s": group.G_pred_kgm2s.min(),
                        "G_pred_max_kgm2s": group.G_pred_kgm2s.max(),
                        "n_original_eta_roots": (int(group.root_count.sum())
                                                 if model == "M00" else np.nan),
                        "n_inlet": (np.nan if model == "M00" else
                                    int(group.status.eq("OK_INLET_FLASH_BOUNDARY").sum())),
                        "n_internal": (np.nan if model == "M00" else
                                       int(group.status.eq("OK_INTERNAL_FLASH").sum())),
                        "n_multi_review": int(group.status.eq("REVIEW_MULTIPLE_INTERNAL_ROOTS").sum())})
    summary = pd.DataFrame(summary)
    summary.to_csv(args.output_dir / "l3_1_m00_m10_m11_summary.csv",
                   index=False, encoding="utf-8-sig")
    assert summary.n_valid.eq(21).all()
    assert points[points.model.eq("M00")].root_count.eq(1).all()
    assert points[points.model.eq("M10")].Phi_R.eq(1).all()
    checks = {}
    if args.m00_reference:
        checks["M00_max_abs_G_diff_kgm2s"] = reference_check(
            points, "M00", args.m00_reference, "G_henry_kgm2s")
    if args.m11_reference:
        checks["M11_max_abs_G_diff_kgm2s"] = reference_check(
            points, "M11", args.m11_reference, "G_pred_kgm2s")
    pd.DataFrame([checks]).to_csv(args.output_dir / "reference_parity.csv",
                                  index=False, encoding="utf-8-sig")
    make_figure(wide, args.output_dir / "l3_1_m00_m10_m11_vs_experiment.png")

    rows = []
    for item in summary.itertuples():
        root_text = (f"原始 eta 根 {int(item.n_original_eta_roots)}" if item.model == "M00"
                     else f"入口 {int(item.n_inlet)}，管内 {int(item.n_internal)}")
        rows.append(f"| {item.model} | {item.MAPE_pct:.3f} | {item.Bias_pct:+.3f} | "
                    f"{root_text} |")
    pointwise = []
    for item in wide.itertuples():
        pointwise.append(f"| {item.run_id} | {item.G_exp_kgm2s:.1f} | "
                         f"{item.G_M00_kgm2s:.1f} | {item.G_M10_kgm2s:.1f} | "
                         f"{item.G_M11_kgm2s:.1f} |")
    report = f"""# L3-1 同工况 M00/M10/M11 对比

固定同一数据库的 21 条 L3-1 输入 P0、T0、Pb、D、L。M00 为原始 Henry (1970) smooth 入口、固定 C=1；L/D={data.L_over_D.iloc[0]:.3f}<12，原求解器的 sharp 入口公式对此短管不适用。M10 与 M11 共用水力损失、Ponset=0.95 Psat(T0)、闪蒸起始位置和当前根清单/选根规则。M10 令 τ*=0，故 Φ_R 恒为 1；M11 固定 p=2、τ*=2.0 ms。未改动任何水力参数。

M00 的平铺实现复用同一文件夹的物性、Henry N、长度因子和临界式，并与原始目录直接运行的 21 条结果逐点核对。参考差异见 `reference_parity.csv`；M11 亦与此前 p=2、τ*=2.0 ms 的预测核对。

| 模型 | MAPE (%) | Bias (%) | 根状态 |
|---|---:|---:|---|
{chr(10).join(rows)}

| 工况 | 实验 G | M00 G | M10 G | M11 G |
|---|---:|---:|---:|---:|
{chr(10).join(pointwise)}

表中 G 单位 kg/(m²·s)。完整逐点误差、根状态、起始位置与 Φ_R 见 `l3_1_m00_m10_m11_long.csv`；简洁对比图见 `l3_1_m00_m10_m11_vs_experiment.png`。M00 与 M10 在入口收缩/水力及模型方程上有多项同时变化，二者误差差异不能归因于单一物理项。M10 与 M11 只改变有限时间响应，因此二者差异才对应时间修正的净影响。
"""
    (args.output_dir / "报告_L3_1三模型对比.md").write_text(report, encoding="utf-8")
    print(summary.to_string(index=False))
    print(checks)


if __name__ == "__main__":
    main()
