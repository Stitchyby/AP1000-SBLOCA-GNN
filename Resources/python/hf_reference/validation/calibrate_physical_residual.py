"""为快速RBF模型训练物理边界约束和自适应残差校正层。"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np


PYTHON_ROOT = Path(__file__).resolve().parents[2]
if str(PYTHON_ROOT) not in sys.path:
    sys.path.insert(0, str(PYTHON_ROOT))
PROJECT_ROOT = Path(__file__).resolve().parents[4]

from hf_reference.fast_predictor import (
    AdaptiveCorrectedHFPredictor,
    FastHFRBFPredictor,
)
from hf_reference.validation.train_fast_hf_predictor import (
    写入逐点结果,
    变换目标,
    拟合模型,
    提取数组,
    最远点中心,
    计算指标,
    读取数据库,
)


def 拟合残差层(
    base: FastHFRBFPredictor,
    rows: list[dict[str, str]],
    center_count: int,
    length_scale: float,
    ridge: float,
    gate_scale: float,
    gain: float,
) -> AdaptiveCorrectedHFPredictor:
    """拟合基础模型与参考求解器之间的变换空间残差。"""
    p_up, h_up, pc, quality, mass_flux = 提取数组(rows)
    standardized = base._standard_inputs(p_up, h_up)
    centers = 最远点中心(standardized, center_count)

    reference_transformed = 变换目标(p_up, pc, quality, mass_flux)
    base_transformed = base.predict_transformed(p_up, h_up)
    residual = reference_transformed - base_transformed

    delta = standardized[:, None, :] - centers[None, :, :]
    kernels = np.exp(-np.sum(delta * delta, axis=2) / (length_scale * length_scale))
    normal_matrix = kernels.T @ kernels + ridge * np.eye(kernels.shape[1])
    weights = np.linalg.solve(normal_matrix, kernels.T @ residual)

    return AdaptiveCorrectedHFPredictor(
        base=base,
        correction_centers=centers,
        correction_length_scale=length_scale,
        correction_weights=weights,
        gate_scale=gate_scale,
        correction_gain=gain,
    )


def 分压力范围指标(
    model: AdaptiveCorrectedHFPredictor, rows: list[dict[str, str]]
) -> dict[str, dict[str, float]]:
    result: dict[str, dict[str, float]] = {}
    for lower_mpa in (0.12, 0.5, 1.0, 2.0, 4.0):
        selected = [row for row in rows if float(row["p_up_Pa"]) >= lower_mpa * 1.0e6]
        metrics = 计算指标(model, selected)
        result[f"p_up不低于{lower_mpa:g}MPa"] = {
            "点数": len(selected),
            "Pc_MAPE": metrics["Pc_MAPE"],
            "xc_MAE": metrics["xc_MAE"],
            "G_MAPE": metrics["G_MAPE"],
            "G_P95绝对相对误差": metrics["G_P95绝对相对误差"],
        }
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="训练物理残差与自适应校正模型")
    parser.add_argument(
        "--database",
        type=Path,
        default=(
            PROJECT_ROOT
            / "AP1000_test"
            / "HF_validation"
            / "HF_database_v1"
            / "HF_state_database.csv"
        ),
    )
    parser.add_argument(
        "--base-model",
        type=Path,
        default=(
            PROJECT_ROOT
            / "AP1000_test"
            / "HF_validation"
            / "HF_fast_predictor_v1"
            / "fast_hf_rbf_model_v1.json"
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=(PROJECT_ROOT / "AP1000_test" / "HF_validation" / "HF_fast_predictor_v2"),
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    all_rows = 读取数据库(args.database)
    train_rows = [
        row
        for row in all_rows
        if row["split"] == "train" and not row["quality_flag"].startswith("review")
    ]
    test_rows = [row for row in all_rows if row["split"] == "test"]

    # 内部验证集只用于选择校正参数；正式测试集在参数固定前完全不参与选择。
    fit_rows = [
        row
        for row in train_rows
        if (int(row["pressure_index"]) * 19 + int(row["state_index"]) * 23) % 5 != 0
    ]
    validation_rows = [row for row in train_rows if row not in fit_rows]

    # 使用第一版已经固定的基础层结构，在内部拟合集上重新训练以避免数据泄漏。
    search_base = 拟合模型(fit_rows, center_count=160, length_scale=0.25, ridge=1.0e-10)
    candidates: list[dict[str, Any]] = []
    for center_count in (40, 80, 120, 160):
        for length_scale in (0.12, 0.20, 0.30, 0.45):
            for ridge in (1.0e-8, 1.0e-6):
                for gate_scale in (0.15, 0.30, 0.60):
                    for gain in (0.25, 0.50, 0.75, 1.00):
                        model = 拟合残差层(
                            search_base,
                            fit_rows,
                            center_count,
                            length_scale,
                            ridge,
                            gate_scale,
                            gain,
                        )
                        metrics = 计算指标(model, validation_rows)
                        candidates.append(
                            {
                                "center_count": center_count,
                                "length_scale": length_scale,
                                "ridge": ridge,
                                "gate_scale": gate_scale,
                                "gain": gain,
                                **metrics,
                            }
                        )

    candidates.sort(key=lambda item: item["综合评分"])
    best = candidates[0]
    final_base = FastHFRBFPredictor.load_json(args.base_model)
    final_model = 拟合残差层(
        final_base,
        train_rows,
        int(best["center_count"]),
        float(best["length_scale"]),
        float(best["ridge"]),
        float(best["gate_scale"]),
        float(best["gain"]),
    )

    base_test_metrics = 计算指标(final_base, test_rows)
    corrected_train_metrics = 计算指标(final_model, train_rows)
    corrected_test_metrics = 计算指标(final_model, test_rows)

    p_test, h_test, _, _, _ = 提取数组(test_rows)
    repeated_p = np.tile(p_test, 200)
    repeated_h = np.tile(h_test, 200)
    start = time.perf_counter()
    speed_prediction = final_model.predict(repeated_p, repeated_h)
    elapsed = time.perf_counter() - start
    if not np.all(np.isfinite(speed_prediction.ideal_mass_flux)):
        raise RuntimeError("速度测试产生非有限预测结果")
    predictor_us_per_point = elapsed / len(repeated_p) * 1.0e6

    # 密集路径检查数值连续性以及三项物理边界。
    dense_p: list[float] = []
    dense_h: list[float] = []
    for p_mpa in (0.15, 0.5, 1.0, 4.0, 9.0, 15.5):
        same_pressure = [row for row in all_rows if abs(float(row["p_up_MPa"]) - p_mpa) < 1.0e-9]
        h_min = min(float(row["h_up_J_kg"]) for row in same_pressure)
        h_max = max(float(row["h_up_J_kg"]) for row in same_pressure)
        h_line = np.linspace(h_min, h_max, 600)
        dense_p.extend([p_mpa * 1.0e6] * len(h_line))
        dense_h.extend(h_line)
    dense_p_array = np.asarray(dense_p)
    dense_prediction = final_model.predict(dense_p_array, np.asarray(dense_h))
    constraints_passed = bool(
        np.all(np.isfinite(dense_prediction.critical_pressure))
        and np.all(np.isfinite(dense_prediction.throat_quality))
        and np.all(np.isfinite(dense_prediction.ideal_mass_flux))
        and np.all(dense_prediction.critical_pressure > 0.0)
        and np.all(dense_prediction.critical_pressure < dense_p_array)
        and np.all((dense_prediction.throat_quality >= 0.0) & (dense_prediction.throat_quality <= 1.0))
        and np.all(dense_prediction.ideal_mass_flux > 0.0)
    )

    final_model.save_json(args.output / "adaptive_hf_rbf_model_v2.json")
    写入逐点结果(args.output / "adaptive_hf_test_predictions.csv", final_model, test_rows)
    with (args.output / "adaptive_hf_hyperparameter_search.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=list(candidates[0]))
        writer.writeheader()
        writer.writerows(candidates)

    summary = {
        "model": "基础RBF + 自适应可信度门控的局部残差RBF",
        "formula": "y = y_base + gain * confidence * residual_rbf",
        "selected_hyperparameters": {
            "center_count": int(best["center_count"]),
            "length_scale": float(best["length_scale"]),
            "ridge": float(best["ridge"]),
            "gate_scale": float(best["gate_scale"]),
            "gain": float(best["gain"]),
            "internal_validation_score": float(best["综合评分"]),
        },
        "base_independent_test_metrics": base_test_metrics,
        "corrected_train_metrics": corrected_train_metrics,
        "corrected_independent_test_metrics": corrected_test_metrics,
        "corrected_test_metrics_by_pressure_range": 分压力范围指标(final_model, test_rows),
        "speed": {"predictor_us_per_point_batch": predictor_us_per_point},
        "physical_constraints": {
            "requirements": [
                "0 < Pc < p_up",
                "p_exit = max(Pc, p_down)",
                "0 <= xc <= 1",
                "G_ideal > 0",
            ],
            "dense_path_points": len(dense_p),
            "all_passed": constraints_passed,
        },
        "test_set_is_untouched_during_parameter_selection": True,
    }
    (args.output / "adaptive_hf_training_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
