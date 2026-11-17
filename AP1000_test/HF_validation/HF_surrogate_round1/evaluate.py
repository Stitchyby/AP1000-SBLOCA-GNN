"""One-time held-out evaluation, figures, and per-call timing for round one."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch

from generate_database import initialize_worker, solve_candidate
from surrogate_common import FEATURES, PB_PA, inputs, inverse_one, metrics, read_split
from train_mlp import MLPPredictor
from train_rbf import basis, parameter_count
from iapws.iapws97 import _Region1, _TSat_P


HERE = Path(__file__).resolve().parent


class RBFPredictor:
    def __init__(self, path: Path):
        with np.load(path) as loaded:
            self.model = {key: loaded[key].copy() for key in loaded.files}
        self.output = str(self.model["output"])
        self.parameter_count = parameter_count(path)

    def predict(self, frame: pd.DataFrame) -> np.ndarray:
        model = self.model
        x = (inputs(frame) - model["x_mean"]) / model["x_scale"]
        phi = basis(x, model["centers"], float(model["width"]))
        scaled = (phi - model["phi_mean"]) @ model["coefficients"] + model["intercept"]
        transformed = scaled.reshape(-1) * float(model["y_scale"]) + float(model["y_mean"])
        return inverse_one(transformed, self.output, frame["P0_Pa"].to_numpy(float))


def predictor_bundle(root: Path):
    rbf_g = RBFPredictor(root / "models/rbf/rbf_Gc.npz")
    rbf_p = RBFPredictor(root / "models/rbf/rbf_Pc.npz")
    mlp_g = MLPPredictor(root / "models/mlp/mlp_Gc.pt")
    mlp_p = MLPPredictor(root / "models/mlp/mlp_Pc.pt")
    mlp_joint = MLPPredictor(root / "models/mlp/mlp_joint.pt")
    return {
        "RBF": (lambda frame: {"Gc": rbf_g.predict(frame), "Pc": rbf_p.predict(frame)},
                rbf_g.parameter_count + rbf_p.parameter_count),
        "MLP independent": (lambda frame: {"Gc": mlp_g.predict(frame)["Gc"],
                                    "Pc": mlp_p.predict(frame)["Pc"]},
                            mlp_g.parameter_count + mlp_p.parameter_count),
        "MLP joint": (lambda frame: mlp_joint.predict(frame), mlp_joint.parameter_count),
    }


def grouped_metrics(frame: pd.DataFrame, prediction: pd.DataFrame) -> pd.DataFrame:
    groups = {
        "sampling_class": frame["sampling_class"].astype(str),
        "subcooling_K": pd.cut(frame["subcooling_K"], [0, 2, 4, 10, 30, np.inf],
                                labels=["0-2", "2-4", "4-10", "10-30", ">30"], include_lowest=True),
        "D_inch": pd.cut(frame["D_m"] / 0.0254, [2, 3.33, 4.67, 6.001],
                         labels=["2-3.33", "3.33-4.67", "4.67-6"], include_lowest=True),
        "L_over_D": pd.cut(frame["L_over_D"], [0, 1.5, 3, np.inf],
                           labels=["<1.5", "1.5-3", ">3"], include_lowest=True),
        "K_entry": pd.cut(frame["K_entry"], [0, 0.5, 1, 1.5, 2.001],
                          labels=["0.04-0.5", "0.5-1", "1-1.5", "1.5-2"], include_lowest=True),
        "P0_MPa": pd.cut(frame["P0_Pa"] * 1e-6, [5, 8, 12, 16.051],
                         labels=["5-8", "8-12", "12-16.05"], include_lowest=True),
    }
    rows = []
    for group_name, labels in groups.items():
        for value in pd.unique(labels.dropna()):
            mask = (labels == value).to_numpy(bool)
            if not mask.any():
                continue
            for method in ("RBF", "MLP independent", "MLP joint"):
                for output in ("Gc", "Pc"):
                    actual = frame.loc[mask, f"{output}_ref"].to_numpy(float)
                    predicted = prediction.loc[mask, f"{method}_{output}"].to_numpy(float)
                    rows.append({"group": group_name, "bin": str(value), "n": int(mask.sum()),
                                 "method": method, "output": output, **metrics(actual, predicted)})
    return pd.DataFrame(rows)


def make_plots(frame: pd.DataFrame, prediction: pd.DataFrame, root: Path) -> None:
    plot_dir = root / "plots"
    plot_dir.mkdir(exist_ok=True)
    actual = frame["Gc_ref"].to_numpy(float)
    fig, axes = plt.subplots(1, 3, figsize=(15, 5), constrained_layout=True)
    for ax, method in zip(axes, ("RBF", "MLP independent", "MLP joint")):
        ax.scatter(actual / 1000, prediction[f"{method}_Gc"] / 1000, s=5, alpha=.3)
        limits = [min(actual.min(), prediction[f"{method}_Gc"].min()) / 1000,
                  max(actual.max(), prediction[f"{method}_Gc"].max()) / 1000]
        ax.plot(limits, limits, "k--", lw=1)
        ax.set(xlabel="Reference Gc (10³ kg m⁻² s⁻¹)", ylabel="Surrogate Gc (10³ kg m⁻² s⁻¹)",
               title=method)
    fig.savefig(plot_dir / "gc_predicted_vs_reference.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 5), constrained_layout=True)
    for method, color in (("RBF", "tab:blue"), ("MLP independent", "tab:orange"),
                          ("MLP joint", "tab:green")):
        error = 100 * (prediction[f"{method}_Gc"].to_numpy(float) / actual - 1)
        ax.scatter(frame["subcooling_K"], error, s=5, alpha=.22, label=method, color=color)
    ax.axhline(0, color="black", lw=.8)
    ax.axvspan(2, 4, color="grey", alpha=.12, label="Hybrid transition")
    ax.set(xlabel="Upstream subcooling (K)", ylabel="Gc relative error (%)", title="Test error vs subcooling")
    ax.legend()
    fig.savefig(plot_dir / "gc_error_vs_subcooling.png", dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(11, 9), constrained_layout=True)
    coordinates = ((frame["P0_Pa"] / 1e6, "P0 (MPa)"),
                   (frame["D_m"] / .0254, "D (inch)"),
                   (frame["L_over_D"], "L/D"), (frame["K_entry"], "K entry"))
    for ax, (x, label) in zip(axes.flat, coordinates):
        for method, color in (("RBF", "tab:blue"), ("MLP independent", "tab:orange"),
                              ("MLP joint", "tab:green")):
            error = 100 * (prediction[f"{method}_Gc"].to_numpy(float) / actual - 1)
            ax.scatter(x, error, s=5, alpha=.18, label=method, color=color)
        ax.axhline(0, color="black", lw=.8)
        ax.set(xlabel=label, ylabel="Gc relative error (%)")
    axes[0, 0].legend()
    fig.savefig(plot_dir / "gc_error_vs_pressure_geometry.png", dpi=180)
    plt.close(fig)

    curves = pd.concat([pd.read_csv(root / "models/rbf/learning_curve.csv"),
                        pd.read_csv(root / "models/mlp/learning_curve.csv")], ignore_index=True)
    fig, ax = plt.subplots(figsize=(7, 4), constrained_layout=True)
    for method, part in curves.groupby("method"):
        part = part.sort_values("train_size")
        ax.plot(part["train_size"], part["validation_MAPE_pct"], "o-", label=method)
    ax.set(xlabel="Training samples", ylabel="Validation Gc MAPE (%)", title="Learning curve")
    ax.legend()
    fig.savefig(plot_dir / "learning_curve.png", dpi=180)
    plt.close(fig)


def continuity_checks(validation: pd.DataFrame, bundle: dict) -> pd.DataFrame:
    base = validation.sample(n=min(120, len(validation)), random_state=1024).copy()
    rows = []
    for method, (predictor, _) in bundle.items():
        original = predictor(base)
        for feature in FEATURES:
            moved = base.copy()
            step = np.maximum(np.abs(moved[feature].to_numpy(float)) * 1e-4,
                              1e-6 if feature != "P0_Pa" else 100)
            moved[feature] = moved[feature].to_numpy(float) + step
            changed = predictor(moved)
            for output in ("Gc", "Pc"):
                drift = np.abs(changed[output] / original[output] - 1) * 100
                rows.append({"method": method, "feature": feature, "output": output,
                             "perturbation": "relative 1e-4", "max_output_change_pct": float(drift.max()),
                             "P99_output_change_pct": float(np.percentile(drift, 99)),
                             "all_finite": bool(np.isfinite(changed[output]).all()),
                             "all_physical": bool((changed[output] > 0).all() if output == "Gc" else
                                                  ((changed[output] > PB_PA) &
                                                   (changed[output] < moved["P0_Pa"].to_numpy(float))).all())})
    # Explicitly cross both frozen Hybrid weight boundaries with a 0.002 K gap.
    for threshold in (2.0, 4.0):
        cases = []
        for pressure_mpa in (5.1, 10.0, 16.0):
            for diameter_inch in (2.0, 4.0, 6.0):
                for length_m in (0.1, 0.2, 0.3):
                    for loss in (0.04, 0.5, 2.0):
                        for offset in (-0.001, 0.001):
                            p0 = pressure_mpa * 1e6
                            d = diameter_inch * 0.0254
                            t = _TSat_P(pressure_mpa) - (threshold + offset)
                            cases.append({"P0_Pa": p0, "h0_J_kg": _Region1(t, pressure_mpa)["h"] * 1000,
                                          "D_m": d, "L_over_D": length_m / d, "K_entry": loss})
        boundary = pd.DataFrame(cases)
        for method, (predictor, _) in bundle.items():
            result = predictor(boundary)
            for output in ("Gc", "Pc"):
                left = result[output][::2]
                right = result[output][1::2]
                drift = 100 * np.abs(right / left - 1)
                rows.append({"method": method, "feature": f"subcooling_boundary_{threshold:g}K",
                             "output": output, "perturbation": "cross +/-0.001 K",
                             "max_output_change_pct": float(drift.max()),
                             "P99_output_change_pct": float(np.percentile(drift, 99)),
                             "all_finite": bool(np.isfinite(result[output]).all()),
                             "all_physical": bool((result[output] > 0).all() if output == "Gc" else
                                                  ((result[output] > PB_PA) &
                                                   (result[output] < boundary.P0_Pa.to_numpy(float))).all())})
    return pd.DataFrame(rows)


def timing(frame: pd.DataFrame, bundle: dict, hf_root: Path) -> pd.DataFrame:
    chosen = frame.sample(n=min(60, len(frame)), random_state=24).copy().reset_index(drop=True)
    initialize_worker(str(hf_root))
    solver_times = []
    for _, row in chosen.iterrows():
        candidate = {key: row[key] for key in ("sample_id", "sampling_class", "P0_Pa", "h0_J_kg",
                                                "D_m", "L_over_D", "L_m", "K_entry")}
        result = solve_candidate(candidate)
        if result["solver_success"]:
            solver_times.append(float(result["reference_call_s"]))
    if len(solver_times) < len(chosen):
        raise RuntimeError("reference solver failed during timing")
    solver_median = float(np.median(solver_times))
    one = chosen.iloc[:1]
    result = [{"method": "Reference HF Hybrid", "output": "Gc+Pc", "calls": len(solver_times),
               "median_call_ms": solver_median * 1000, "speedup_vs_reference": 1.0}]
    for method, (predictor, _) in bundle.items():
        for _ in range(20):
            predictor(one)
        times = []
        for _ in range(300):
            start = time.perf_counter()
            predictor(one)
            times.append(time.perf_counter() - start)
        median = float(np.median(times))
        result.append({"method": method, "output": "Gc+Pc", "calls": len(times),
                       "median_call_ms": median * 1000,
                       "speedup_vs_reference": solver_median / median})
    return pd.DataFrame(result)


def write_report(root: Path, metadata: dict, summary: pd.DataFrame, subgroups: pd.DataFrame,
                 timing_data: pd.DataFrame, checks: pd.DataFrame, test: pd.DataFrame) -> None:
    fmt = lambda n: f"{float(n):.3f}"
    lines = ["# 过冷液体 HF 代理第一轮独立测试报告", "",
             "## 参考模型与数据域", "",
             "- 参考 Gc：已核验的 M2-HYB 平滑权重，过冷度 2–4 K；Pc：获批准后新增的相同权重压力输出。原 HF/EHF/N20/Hybrid Gc 公式未改。",
             "- 三个集合在训练前固定；测试集仅在模型结构、超参数由验证集选定后读取一次。",
             f"- 样本：训练 {metadata['split_counts']['train']}、验证 {metadata['split_counts']['validation']}、测试 {metadata['split_counts']['test']}；Sobol 种子 {metadata['seed']}。",
             "- 输入：P0、h0、D、L/D、K；L=100–300 mm，D=2–6 inch，ε=25 μm 固定，K=0.04–2.0 为待定入口形式扫描。Pb=101325 Pa 固定。",
             "- 过冷入口来自已有 AP1000 2/4/6 inch 轨迹及近饱和、过渡、深过冷补充采样；该数据库不包含两相入口。",
             "- 高压 AP1000 域超出部分既有实验压力域。下列精度仅为代理相对参考求解器的逼近，不表示该物理模型已经在 AP1000 全域完成实验验证。",
             "- Pc 混合定义只有极少独立实验 Pc，尚不能视为已独立确认的临界压力物理定律。",
             "- 参数量按同时提供 Gc 和 Pc 所需的全部权重与归一化参数统计；RBF 与独立 MLP 为两套模型合计。",
             "", "## 最终测试指标", "",
             "| 方法 | 输出 | MAPE % | Bias % | RMSErel | P90 % | P99 % | 最大 % | 参数量 |", "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for _, row in summary.iterrows():
        lines.append(f"| {row['method']} | {row['output']} | {fmt(row['MAPE_pct'])} | {fmt(row['bias_pct'])} | {fmt(row['RMSErel'])} | {fmt(row['P90_abs_rel_pct'])} | {fmt(row['P99_abs_rel_pct'])} | {fmt(row['max_abs_rel_pct'])} | {int(row['parameter_count'])} |")
    lines.extend(["", "## 最坏工况", ""])
    for _, row in summary.iterrows():
        lines.append(f"- {row['method']} {row['output']}：样本 {row['max_sample_id']}，P0={fmt(row['max_P0_MPa'])} MPa，h0={fmt(row['max_h0_kJ_kg'])} kJ/kg，过冷度={fmt(row['max_subcooling_K'])} K，D={fmt(row['max_D_inch'])} inch，L/D={fmt(row['max_L_over_D'])}，K={fmt(row['max_K_entry'])}；参考值={fmt(row['max_reference'])}，预测值={fmt(row['max_prediction'])}。")
    lines.extend(["", "## 各区域误差", "", "完整分组在 `subgroup_metrics.csv`，覆盖过冷度、压力、D、L/D、K 与采样类别。以下为 Gc 过冷度 MAPE：", "",
                  "| 区间 K | 样本数 | RBF % | 独立 MLP % | 联合 MLP % |", "|---|---:|---:|---:|---:|"])
    for bin_name in ("0-2", "2-4", "4-10", "10-30", ">30"):
        part = subgroups[(subgroups.group == "subcooling_K") & (subgroups.bin == bin_name) & (subgroups.output == "Gc")]
        if not part.empty:
            values = {r.method: r.MAPE_pct for r in part.itertuples()}
            lines.append(f"| {bin_name} | {int(part.iloc[0]['n'])} | {fmt(values['RBF'])} | {fmt(values['MLP independent'])} | {fmt(values['MLP joint'])} |")
    lines.extend(["", "## 推理耗时", "", "单样本、进程内模型预加载后的中位耗时。参考求解器为相同两个子模型和 Pc 混合的一次调用。", "",
                  "| 方法 | 中位耗时 ms | 相对参考加速 |", "|---|---:|---:|"])
    for _, row in timing_data.iterrows():
        lines.append(f"| {row['method']} | {fmt(row['median_call_ms'])} | {fmt(row['speedup_vs_reference'])}× |")
    lines.extend(["", "## 物理边界与稳定性", ""])
    for method in ("RBF", "MLP independent", "MLP joint"):
        local = checks[(checks.method == method) & (checks.perturbation == "relative 1e-4")]
        boundary = checks[(checks.method == method) & (checks.perturbation == "cross +/-0.001 K")]
        gc = summary[(summary.method == method) & (summary.output == "Gc")].iloc[0]
        pc = summary[(summary.method == method) & (summary.output == "Pc")].iloc[0]
        lines.append(f"- {method}：测试集 Gc 正值 {int(gc['physical_count'])}/{len(test)}，Pb<Pc<P0 {int(pc['physical_count'])}/{len(test)}；验证集各输入 +0.01% 扰动的最大输出相对变化 {fmt(local.max_output_change_pct.max())}%；2/4 K 边界两侧相隔 0.002 K 的最大输出变化 {fmt(boundary.max_output_change_pct.max())}%；全为有限值且在物理界内：{bool(checks[checks.method == method].all_physical.all() and checks[checks.method == method].all_finite.all())}。")
    lines.extend(["", "## 图件", "",
                  "- [Gc 预测值与参考值](plots/gc_predicted_vs_reference.png)",
                  "- [误差与过冷度](plots/gc_error_vs_subcooling.png)",
                  "- [误差与压力、几何](plots/gc_error_vs_pressure_geometry.png)",
                  "- [学习曲线](plots/learning_curve.png)", "",
                  "## 推荐", ""])
    independent = summary[summary.output == "Gc"].set_index("method")
    eligible = independent[(independent.MAPE_pct < 1.0) & (independent.P99_abs_rel_pct < 3.0)]
    ranking = eligible if not eligible.empty else independent
    winner = ranking.sort_values(["MAPE_pct", "P99_abs_rel_pct"]).index[0]
    achieved = "达到首轮 Gc MAPE <1% 且 P99 <3% 目标" if not eligible.empty else "尚未同时达到首轮 Gc MAPE <1% 与 P99 <3% 目标"
    lines.append(f"优先推荐 **{winner}**：测试 Gc MAPE {fmt(independent.loc[winner, 'MAPE_pct'])}%，P99 {fmt(independent.loc[winner, 'P99_abs_rel_pct'])}%，{achieved}。本轮仅建议离线使用；K 与临界压力的物理定义仍需后续确认。")
    (root / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE)
    parser.add_argument("--hf-root", type=Path, default=Path(r"D:\TRANSFORM_Codex\HF"))
    args = parser.parse_args()
    root = args.root
    data = root / "data/round1"
    train = read_split(data / "train.csv")
    validation = read_split(data / "validation.csv")
    test = read_split(data / "test.csv")
    identifiers = [set(part.sample_id) for part in (train, validation, test)]
    if any(identifiers[i] & identifiers[j] for i, j in ((0, 1), (0, 2), (1, 2))):
        raise RuntimeError("train, validation, test overlap")
    torch.set_num_threads(1)
    bundle = predictor_bundle(root)
    prediction = test[["sample_id", "Gc_ref", "Pc_ref"]].copy()
    summary_rows = []
    for method, (predictor, count) in bundle.items():
        result = predictor(test)
        for output in ("Gc", "Pc"):
            estimate = np.asarray(result[output], dtype=float)
            actual = test[f"{output}_ref"].to_numpy(float)
            prediction[f"{method}_{output}"] = estimate
            worst = int(np.argmax(np.abs(estimate / actual - 1)))
            case = test.iloc[worst]
            physical = (estimate > 0) if output == "Gc" else ((estimate > PB_PA) & (estimate < test.P0_Pa.to_numpy(float)))
            summary_rows.append({"method": method, "output": output, "n": len(test),
                                 **metrics(actual, estimate), "parameter_count": count,
                                 "physical_count": int(physical.sum()), "max_sample_id": case.sample_id,
                                 "max_P0_MPa": case.P0_Pa * 1e-6,
                                 "max_h0_kJ_kg": case.h0_J_kg * 1e-3,
                                 "max_subcooling_K": case.subcooling_K,
                                 "max_D_inch": case.D_m / .0254,
                                 "max_L_over_D": case.L_over_D,
                                 "max_K_entry": case.K_entry,
                                 "max_reference": actual[worst], "max_prediction": estimate[worst]})
    summary = pd.DataFrame(summary_rows)
    subgroups = grouped_metrics(test, prediction)
    checks = continuity_checks(validation, bundle)
    make_plots(test, prediction, root)
    timing_data = timing(test, bundle, args.hf_root)
    prediction.to_csv(root / "prediction_test.csv", index=False)
    summary.to_csv(root / "test_metrics.csv", index=False)
    subgroups.to_csv(root / "subgroup_metrics.csv", index=False)
    checks.to_csv(root / "stability_checks.csv", index=False)
    timing_data.to_csv(root / "timing.csv", index=False)
    metadata = json.loads((data / "metadata.json").read_text(encoding="utf-8"))
    write_report(root, metadata, summary, subgroups, timing_data, checks, test)
    print(summary[["method", "output", "MAPE_pct", "P99_abs_rel_pct", "max_abs_rel_pct"]].to_string(index=False))
    print(timing_data[["method", "median_call_ms", "speedup_vs_reference"]].to_string(index=False))


if __name__ == "__main__":
    main()
