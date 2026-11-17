"""用 Sozzi-Sutherland Table A-1 的 24 个独立点验证当前自适应 HF-RBF。"""

from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import matplotlib
import numpy as np


matplotlib.use("Agg")
import matplotlib.pyplot as plt


PYTHON_ROOT = Path(__file__).resolve().parents[2]
if str(PYTHON_ROOT) not in sys.path:
    sys.path.insert(0, str(PYTHON_ROOT))
PROJECT_ROOT = Path(__file__).resolve().parents[4]

from hf_reference.fast_predictor import AdaptiveCorrectedHFPredictor
from hf_reference import HFConfig, HenryFauskeSolver


MODEL_PATH = (
    PROJECT_ROOT
    / "AP1000_test"
    / "HF_validation"
    / "HF_fast_predictor_v2"
    / "adaptive_hf_rbf_model_v2.json"
)
DATA_PATH = (
    PROJECT_ROOT
    / "AP1000_test"
    / "HF_validation"
    / "references"
    / "Sozzi_Sutherland_Table_A1_24points.csv"
)
OUTPUT_DIR = (
    PROJECT_ROOT
    / "AP1000_test"
    / "HF_validation"
    / "Sozzi_Sutherland_RBF_validation"
)
CURRENT_CD = 1.10


def load_points() -> list[dict[str, str]]:
    with DATA_PATH.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 24:
        raise ValueError(f"期望24个 Sozzi-Sutherland 点，实际读取{len(rows)}个")
    return rows


def relative_metrics(calculated: np.ndarray, reference: np.ndarray) -> dict[str, float | int]:
    relative = (calculated - reference) / reference
    absolute_relative = np.abs(relative)
    return {
        "point_count": int(reference.size),
        "mape": float(np.mean(absolute_relative)),
        "median_ape": float(np.median(absolute_relative)),
        "p95_ape": float(np.percentile(absolute_relative, 95)),
        "max_ape": float(np.max(absolute_relative)),
        "mean_bias": float(np.mean(relative)),
        "rmse": float(np.sqrt(np.mean((calculated - reference) ** 2))),
        "within_10pct": int(np.sum(absolute_relative <= 0.10)),
        "within_20pct": int(np.sum(absolute_relative <= 0.20)),
        "within_30pct": int(np.sum(absolute_relative <= 0.30)),
    }


def absolute_metrics(calculated: np.ndarray, reference: np.ndarray) -> dict[str, float]:
    error = calculated - reference
    return {
        "mae": float(np.mean(np.abs(error))),
        "rmse": float(np.sqrt(np.mean(error**2))),
        "mean_bias": float(np.mean(error)),
        "max_abs_error": float(np.max(np.abs(error))),
    }


def save_plot(
    point_ids: list[str],
    g_exp: np.ndarray,
    g_ideal: np.ndarray,
    g_current: np.ndarray,
    pc_ref: np.ndarray,
    pc_pred: np.ndarray,
    xt_ref: np.ndarray,
    xt_pred: np.ndarray,
) -> Path:
    plt.rcParams.update({"font.size": 10})
    fig, axes = plt.subplots(2, 2, figsize=(12, 8), constrained_layout=True)
    index = np.arange(1, len(point_ids) + 1)

    ax = axes[0, 0]
    ax.plot(index, g_exp / 1000.0, "ko-", label="Sozzi-Sutherland measured", ms=4)
    ax.plot(index, g_ideal / 1000.0, "C0s--", label="RBF ideal (Cd=1.00)", ms=4)
    ax.plot(index, g_current / 1000.0, "C3^--", label="Current component (Cd=1.10)", ms=4)
    ax.set(xlabel="Point index", ylabel="Critical mass flux (10^3 kg m^-2 s^-1)")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8)

    ax = axes[0, 1]
    ax.axhline(0.0, color="black", linewidth=0.8)
    ax.axhspan(-20.0, 20.0, color="0.85", alpha=0.55, label="+/-20%")
    ax.plot(index, 100.0 * (g_ideal - g_exp) / g_exp, "C0s-", label="Cd=1.00", ms=4)
    ax.plot(index, 100.0 * (g_current - g_exp) / g_exp, "C3^-", label="Cd=1.10", ms=4)
    ax.set(xlabel="Point index", ylabel="Mass-flux relative error (%)")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8)

    ax = axes[1, 0]
    low = min(float(np.min(pc_ref)), float(np.min(pc_pred))) / 1.0e6
    high = max(float(np.max(pc_ref)), float(np.max(pc_pred))) / 1.0e6
    ax.plot([low, high], [low, high], "k--", linewidth=1, label="1:1")
    ax.scatter(pc_ref / 1.0e6, pc_pred / 1.0e6, c=index, cmap="viridis", s=35)
    ax.set(xlabel="Reference critical pressure (MPa)", ylabel="RBF critical pressure (MPa)")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8)

    ax = axes[1, 1]
    low = min(float(np.min(xt_ref)), float(np.min(xt_pred)))
    high = max(float(np.max(xt_ref)), float(np.max(xt_pred)))
    ax.plot([low, high], [low, high], "k--", linewidth=1, label="1:1")
    ax.scatter(xt_ref, xt_pred, c=index, cmap="viridis", s=35)
    ax.set(xlabel="Reference throat quality", ylabel="RBF throat quality")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8)

    fig.suptitle("Current adaptive HF-RBF vs Sozzi-Sutherland Table A-1 (24 points)")
    output = OUTPUT_DIR / "Sozzi_Sutherland_RBF_validation.png"
    fig.savefig(output, dpi=180)
    plt.close(fig)
    return output


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = load_points()
    model = AdaptiveCorrectedHFPredictor.load_json(MODEL_PATH)

    p_up = np.asarray([float(row["p0_kPa"]) * 1.0e3 for row in rows])
    h_up = np.asarray([float(row["h0_kJ_kg"]) * 1.0e3 for row in rows])
    g_exp = np.asarray([float(row["g_exp_kg_m2_s"]) for row in rows])
    pc_ref = np.asarray([float(row["pt_kPa"]) * 1.0e3 for row in rows])
    xt_ref = np.asarray([float(row["xt"]) for row in rows])

    prediction = model.predict(p_up, h_up)
    confidence = np.asarray(model.confidence(p_up, h_up), dtype=float)
    g_ideal = np.asarray(prediction.ideal_mass_flux, dtype=float)
    g_current = CURRENT_CD * g_ideal
    pc_pred = np.asarray(prediction.critical_pressure, dtype=float)
    xt_pred = np.asarray(prediction.throat_quality, dtype=float)

    direct_solver = HenryFauskeSolver(
        HFConfig(
            nonequilibrium_constant=0.025,
            discharge_coefficient=1.0,
            quadrature_order=24,
            scan_points=36,
        )
    )
    direct_results = [
        direct_solver.solve(float(p), float(h), 101325.0, 0.0127)
        for p, h in zip(p_up, h_up)
    ]
    g_direct_hf = np.asarray([result.Gc for result in direct_results])
    pc_direct_hf = np.asarray([result.critical_pressure for result in direct_results])
    xt_direct_hf = np.asarray([result.xc for result in direct_results])

    fitted_cd = float(np.dot(g_ideal, g_exp) / np.dot(g_ideal, g_ideal))
    g_fitted = fitted_cd * g_ideal
    summary = {
        "validation_name": "current adaptive HF-RBF vs Sozzi-Sutherland Table A-1",
        "model_path": str(MODEL_PATH),
        "source_data_path": str(DATA_PATH),
        "sample_count": len(rows),
        "geometry": {
            "nozzle_number": 3,
            "diameter_mm": 12.7,
            "test_section_length_mm": 512.7,
            "L_over_D": 512.7 / 12.7,
            "type": "long horizontal tube",
        },
        "input_range": {
            "p0_MPa": [float(np.min(p_up) / 1.0e6), float(np.max(p_up) / 1.0e6)],
            "h0_kJ_kg": [float(np.min(h_up) / 1.0e3), float(np.max(h_up) / 1.0e3)],
            "x0": [min(float(row["x0"]) for row in rows), max(float(row["x0"]) for row in rows)],
        },
        "mass_flux": {
            "rbf_ideal_Cd_1_00": relative_metrics(g_ideal, g_exp),
            "current_component_Cd_1_10": relative_metrics(g_current, g_exp),
            "direct_HF_Cd_1_00_vs_experiment": relative_metrics(g_direct_hf, g_exp),
            "rbf_surrogate_vs_direct_HF": relative_metrics(g_ideal, g_direct_hf),
            "diagnostic_least_squares_Cd_not_calibration": fitted_cd,
            "diagnostic_fitted_Cd_metrics": relative_metrics(g_fitted, g_exp),
        },
        "critical_pressure": relative_metrics(pc_pred, pc_ref),
        "throat_quality": absolute_metrics(xt_pred, xt_ref),
        "surrogate_fidelity_to_direct_HF": {
            "critical_pressure": relative_metrics(pc_pred, pc_direct_hf),
            "throat_quality": absolute_metrics(xt_pred, xt_direct_hf),
        },
        "coverage_confidence": {
            "min": float(np.min(confidence)),
            "mean": float(np.mean(confidence)),
            "max": float(np.max(confidence)),
        },
        "interpretation_limit": (
            "Sozzi-Sutherland Nozzle 3 is a long horizontal tube (L/D about 40.37), "
            "whereas the current AP1000 component applies a zero-dimensional HF-RBF plus Cd. "
            "This is an external geometry-transfer check, not a direct thin-orifice validation."
        ),
    }

    csv_path = OUTPUT_DIR / "Sozzi_Sutherland_RBF_pointwise.csv"
    fieldnames = [
        "point_id",
        "p0_MPa",
        "h0_kJ_kg",
        "x0",
        "g_exp_kg_m2_s",
        "g_rbf_ideal_kg_m2_s",
        "g_rbf_current_Cd1p10_kg_m2_s",
        "g_direct_HF_Cd1p00_kg_m2_s",
        "g_ideal_error_pct",
        "g_current_error_pct",
        "rbf_vs_direct_HF_G_error_pct",
        "pt_ref_MPa",
        "pc_rbf_MPa",
        "pc_direct_HF_MPa",
        "pc_error_pct",
        "xt_ref",
        "xt_rbf",
        "xt_direct_HF",
        "xt_error",
        "rbf_coverage_confidence",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        for i, row in enumerate(rows):
            writer.writerow(
                {
                    "point_id": row["point_id"],
                    "p0_MPa": p_up[i] / 1.0e6,
                    "h0_kJ_kg": h_up[i] / 1.0e3,
                    "x0": row["x0"],
                    "g_exp_kg_m2_s": g_exp[i],
                    "g_rbf_ideal_kg_m2_s": g_ideal[i],
                    "g_rbf_current_Cd1p10_kg_m2_s": g_current[i],
                    "g_direct_HF_Cd1p00_kg_m2_s": g_direct_hf[i],
                    "g_ideal_error_pct": 100.0 * (g_ideal[i] - g_exp[i]) / g_exp[i],
                    "g_current_error_pct": 100.0 * (g_current[i] - g_exp[i]) / g_exp[i],
                    "rbf_vs_direct_HF_G_error_pct": 100.0 * (g_ideal[i] - g_direct_hf[i]) / g_direct_hf[i],
                    "pt_ref_MPa": pc_ref[i] / 1.0e6,
                    "pc_rbf_MPa": pc_pred[i] / 1.0e6,
                    "pc_direct_HF_MPa": pc_direct_hf[i] / 1.0e6,
                    "pc_error_pct": 100.0 * (pc_pred[i] - pc_ref[i]) / pc_ref[i],
                    "xt_ref": xt_ref[i],
                    "xt_rbf": xt_pred[i],
                    "xt_direct_HF": xt_direct_hf[i],
                    "xt_error": xt_pred[i] - xt_ref[i],
                    "rbf_coverage_confidence": confidence[i],
                }
            )

    json_path = OUTPUT_DIR / "Sozzi_Sutherland_RBF_summary.json"
    json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    plot_path = save_plot(
        [row["point_id"] for row in rows],
        g_exp,
        g_ideal,
        g_current,
        pc_ref,
        pc_pred,
        xt_ref,
        xt_pred,
    )

    ideal = summary["mass_flux"]["rbf_ideal_Cd_1_00"]
    current = summary["mass_flux"]["current_component_Cd_1_10"]
    pc_metrics = summary["critical_pressure"]
    xt_metrics = summary["throat_quality"]
    surrogate_g = summary["mass_flux"]["rbf_surrogate_vs_direct_HF"]
    surrogate_pc = summary["surrogate_fidelity_to_direct_HF"]["critical_pressure"]
    surrogate_xt = summary["surrogate_fidelity_to_direct_HF"]["throat_quality"]
    report = f"""# 当前 HF-RBF 对 Sozzi-Sutherland 24 点验证

## 结论

本验证直接读取当前 `adaptive_hf_rbf_model_v2.json`，没有重训或使用这24点调整模型。
Sozzi-Sutherland 的 Nozzle 3 是直径 12.7 mm、长 512.7 mm 的水平长管，L/D={512.7/12.7:.2f}；因此这是几何迁移条件下的外部核验，不是 AP1000 薄壁破口的同构验证。

## 质量通量

| 比较方式 | MAPE | 平均偏差 | P95绝对相对误差 | 最大绝对相对误差 | 20%内点数 |
|---|---:|---:|---:|---:|---:|
| RBF理想质量通量，Cd=1.00 | {ideal['mape']:.2%} | {ideal['mean_bias']:.2%} | {ideal['p95_ape']:.2%} | {ideal['max_ape']:.2%} | {ideal['within_20pct']}/24 |
| 当前组件，Cd=1.10 | {current['mape']:.2%} | {current['mean_bias']:.2%} | {current['p95_ape']:.2%} | {current['max_ape']:.2%} | {current['within_20pct']}/24 |

只作为诊断，24点对 RBF 理想质量通量的最小二乘倍率为 {fitted_cd:.4f}。这不是独立验证参数，不应据此直接修改 AP1000 的 Cd。

## RBF代理本身是否正确

为区分“RBF拟合误差”和“HF物理模型对长管实验的偏差”，使用生成数据库时相同的 HF 参数直接重算了24点：

- RBF质量通量相对直接HF：MAPE {surrogate_g['mape']:.3%}，最大绝对相对误差 {surrogate_g['max_ape']:.3%}。
- RBF临界压力相对直接HF：MAPE {surrogate_pc['mape']:.3%}。
- RBF喉部品质相对直接HF：MAE {surrogate_xt['mae']:.6f}。

因此，如果RBF与直接HF接近而二者同时偏离实验，主要问题属于当前HF物理假设向长管几何的迁移，而不是RBF数值代理失真。

## 临界状态输出

- 临界压力：MAPE {pc_metrics['mape']:.2%}，平均偏差 {pc_metrics['mean_bias']:.2%}，最大绝对相对误差 {pc_metrics['max_ape']:.2%}。
- 喉部品质：MAE {xt_metrics['mae']:.5f}，RMSE {xt_metrics['rmse']:.5f}，最大绝对误差 {xt_metrics['max_abs_error']:.5f}。
- RBF数据库覆盖可信度：最小 {summary['coverage_confidence']['min']:.4f}，平均 {summary['coverage_confidence']['mean']:.4f}，最大 {summary['coverage_confidence']['max']:.4f}。

## 判读边界

Sozzi-Sutherland 表中的 Gc 是长管出口临界质量通量，包含长径比、沿程摩擦和热力学非平衡等综合影响。当前 RBF 只以 p0、h0 为输入，未显式使用 L/D；因此误差不能全部解释为 RBF 数值代理误差，而主要检验当前 HF-RBF 从 AP1000 零维破口向长管几何迁移时的适用性。
"""
    report_path = OUTPUT_DIR / "Sozzi_Sutherland_RBF_validation_report.md"
    report_path.write_text(report, encoding="utf-8")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"pointwise_csv={csv_path}")
    print(f"summary_json={json_path}")
    print(f"plot={plot_path}")
    print(f"report={report_path}")


if __name__ == "__main__":
    main()
