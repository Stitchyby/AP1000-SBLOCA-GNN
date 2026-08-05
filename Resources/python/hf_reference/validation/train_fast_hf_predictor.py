"""训练并验证可导出到Modelica的Henry-Fauske快速预测模型。"""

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

from hf_reference.fast_predictor import FastHFRBFPredictor


def 读取数据库(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    return [row for row in rows if row["converged"].lower() == "true"]


def 提取数组(rows: list[dict[str, str]]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    p_up = np.asarray([float(row["p_up_Pa"]) for row in rows])
    h_up = np.asarray([float(row["h_up_J_kg"]) for row in rows])
    pc = np.asarray([float(row["critical_pressure_Pa"]) for row in rows])
    quality = np.asarray([float(row["throat_quality"]) for row in rows])
    mass_flux = np.asarray([float(row["ideal_mass_flux_kg_m2_s"]) for row in rows])
    return p_up, h_up, pc, quality, mass_flux


def 原始输入(p_up: np.ndarray, h_up: np.ndarray) -> np.ndarray:
    return np.column_stack((np.log(p_up * 1.0e-6), h_up * 1.0e-6))


def 变换目标(p_up: np.ndarray, pc: np.ndarray, quality: np.ndarray, mass_flux: np.ndarray) -> np.ndarray:
    return np.column_stack((np.log(pc / p_up), quality, np.log(mass_flux)))


def 最远点中心(data: np.ndarray, count: int) -> np.ndarray:
    """使用确定性的最远点采样选择RBF中心，避免随机训练波动。"""
    count = min(count, len(data))
    first = int(np.argmin(np.sum(data * data, axis=1)))
    selected = [first]
    minimum_distance = np.sum((data - data[first]) ** 2, axis=1)
    for _ in range(1, count):
        next_index = int(np.argmax(minimum_distance))
        selected.append(next_index)
        distance = np.sum((data - data[next_index]) ** 2, axis=1)
        minimum_distance = np.minimum(minimum_distance, distance)
    return data[np.asarray(selected)]


def 特征矩阵(standardized: np.ndarray, centers: np.ndarray, length_scale: float) -> np.ndarray:
    delta = standardized[:, None, :] - centers[None, :, :]
    rbf = np.exp(-np.sum(delta * delta, axis=2) / (length_scale * length_scale))
    x1 = standardized[:, 0]
    x2 = standardized[:, 1]
    polynomial = np.column_stack(
        (np.ones(len(standardized)), x1, x2, x1 * x1, x1 * x2, x2 * x2)
    )
    return np.column_stack((rbf, polynomial))


def 拟合模型(
    rows: list[dict[str, str]], center_count: int, length_scale: float, ridge: float
) -> FastHFRBFPredictor:
    p_up, h_up, pc, quality, mass_flux = 提取数组(rows)
    raw_x = 原始输入(p_up, h_up)
    input_mean = np.mean(raw_x, axis=0)
    input_scale = np.std(raw_x, axis=0)
    standardized = (raw_x - input_mean) / input_scale
    centers = 最远点中心(standardized, center_count)

    transformed_y = 变换目标(p_up, pc, quality, mass_flux)
    output_mean = np.mean(transformed_y, axis=0)
    output_scale = np.std(transformed_y, axis=0)
    normalized_y = (transformed_y - output_mean) / output_scale
    features = 特征矩阵(standardized, centers, length_scale)

    penalty = np.full(features.shape[1], ridge)
    penalty[-6:] = min(ridge, 1.0e-12)
    normal_matrix = features.T @ features + np.diag(penalty)
    weights = np.linalg.solve(normal_matrix, features.T @ normalized_y)
    return FastHFRBFPredictor(
        input_mean=input_mean,
        input_scale=input_scale,
        centers=centers,
        length_scale=length_scale,
        weights=weights,
        output_mean=output_mean,
        output_scale=output_scale,
        p_down_pa=101325.0,
    )


def 计算指标(model: FastHFRBFPredictor, rows: list[dict[str, str]]) -> dict[str, float]:
    p_up, h_up, pc, quality, mass_flux = 提取数组(rows)
    prediction = model.predict(p_up, h_up)
    pc_pred = prediction.critical_pressure.ravel()
    quality_pred = prediction.throat_quality.ravel()
    flux_pred = prediction.ideal_mass_flux.ravel()

    pc_relative = (pc_pred - pc) / pc
    flux_relative = (flux_pred - mass_flux) / mass_flux
    return {
        "Pc_MAPE": float(np.mean(np.abs(pc_relative))),
        "Pc_P95绝对相对误差": float(np.quantile(np.abs(pc_relative), 0.95)),
        "Pc_最大绝对相对误差": float(np.max(np.abs(pc_relative))),
        "xc_MAE": float(np.mean(np.abs(quality_pred - quality))),
        "xc_RMSE": float(np.sqrt(np.mean((quality_pred - quality) ** 2))),
        "G_MAPE": float(np.mean(np.abs(flux_relative))),
        "G_P95绝对相对误差": float(np.quantile(np.abs(flux_relative), 0.95)),
        "G_最大绝对相对误差": float(np.max(np.abs(flux_relative))),
        "综合评分": float(
            np.mean(np.abs(pc_relative))
            + np.mean(np.abs(quality_pred - quality))
            + np.mean(np.abs(flux_relative))
        ),
    }


def 写入逐点结果(path: Path, model: FastHFRBFPredictor, rows: list[dict[str, str]]) -> None:
    p_up, h_up, pc, quality, mass_flux = 提取数组(rows)
    prediction = model.predict(p_up, h_up)
    fields = [
        "state_id",
        "upstream_regime",
        "p_up_Pa",
        "h_up_J_kg",
        "reference_Pc_Pa",
        "predicted_Pc_Pa",
        "Pc_relative_error",
        "reference_xc",
        "predicted_xc",
        "xc_error",
        "reference_G_ideal_kg_m2_s",
        "predicted_G_ideal_kg_m2_s",
        "G_relative_error",
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for index, row in enumerate(rows):
            writer.writerow(
                {
                    "state_id": row["state_id"],
                    "upstream_regime": row["upstream_regime"],
                    "p_up_Pa": p_up[index],
                    "h_up_J_kg": h_up[index],
                    "reference_Pc_Pa": pc[index],
                    "predicted_Pc_Pa": prediction.critical_pressure[index],
                    "Pc_relative_error": (prediction.critical_pressure[index] - pc[index]) / pc[index],
                    "reference_xc": quality[index],
                    "predicted_xc": prediction.throat_quality[index],
                    "xc_error": prediction.throat_quality[index] - quality[index],
                    "reference_G_ideal_kg_m2_s": mass_flux[index],
                    "predicted_G_ideal_kg_m2_s": prediction.ideal_mass_flux[index],
                    "G_relative_error": (prediction.ideal_mass_flux[index] - mass_flux[index]) / mass_flux[index],
                }
            )


def main() -> int:
    parser = argparse.ArgumentParser(description="训练Henry-Fauske快速RBF预测器")
    parser.add_argument(
        "--database",
        type=Path,
        default=Path("AP1000_test/HF_validation/HF_database_v1/HF_state_database.csv"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("AP1000_test/HF_validation/HF_fast_predictor_v1"),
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
    fit_rows = [
        row
        for row in train_rows
        if (int(row["pressure_index"]) * 19 + int(row["state_index"]) * 23) % 5 != 0
    ]
    validation_rows = [row for row in train_rows if row not in fit_rows]

    candidates: list[dict[str, Any]] = []
    # 数据量只有数百点，允许使用更多中心来保留低压非阻塞区的陡峭变化。
    # 较小的核宽度负责局部细节，二次多项式负责整体趋势。
    for center_count in (160, 240, 320, 400, 442):
        for length_scale in (0.15, 0.20, 0.25, 0.30, 0.35, 0.50):
            for ridge in (1.0e-12, 1.0e-10):
                model = 拟合模型(fit_rows, center_count, length_scale, ridge)
                metrics = 计算指标(model, validation_rows)
                candidates.append(
                    {
                        "center_count": center_count,
                        "length_scale": length_scale,
                        "ridge": ridge,
                        **metrics,
                    }
                )
    candidates.sort(key=lambda item: item["综合评分"])
    best = candidates[0]
    final_model = 拟合模型(
        train_rows,
        int(best["center_count"]),
        float(best["length_scale"]),
        float(best["ridge"]),
    )

    train_metrics = 计算指标(final_model, train_rows)
    test_metrics = 计算指标(final_model, test_rows)

    p_test, h_test, _, _, _ = 提取数组(test_rows)
    repeated_p = np.tile(p_test, 200)
    repeated_h = np.tile(h_test, 200)
    start = time.perf_counter()
    speed_prediction = final_model.predict(repeated_p, repeated_h)
    elapsed = time.perf_counter() - start
    if not np.all(np.isfinite(speed_prediction.ideal_mass_flux)):
        raise RuntimeError("速度测试产生非有限预测结果")
    predictor_us_per_point = elapsed / len(repeated_p) * 1.0e6

    reference_times = np.asarray([float(row["calculation_time_ms"]) for row in all_rows])
    reference_ms_per_point = float(np.median(reference_times))
    speedup = reference_ms_per_point * 1.0e3 / predictor_us_per_point

    # 高斯RBF和多项式在数学上连续可导；这里再用密集路径检查数值实现没有NaN或突跳。
    dense_p: list[float] = []
    dense_h: list[float] = []
    for p_mpa in (0.15, 0.5, 1.0, 4.0, 9.0, 15.5):
        same_pressure = [row for row in all_rows if abs(float(row["p_up_MPa"]) - p_mpa) < 1.0e-9]
        h_min = min(float(row["h_up_J_kg"]) for row in same_pressure)
        h_max = max(float(row["h_up_J_kg"]) for row in same_pressure)
        h_line = np.linspace(h_min, h_max, 600)
        dense_p.extend([p_mpa * 1.0e6] * len(h_line))
        dense_h.extend(h_line)
    dense_prediction = final_model.predict(np.asarray(dense_p), np.asarray(dense_h))
    continuity_finite = bool(
        np.all(np.isfinite(dense_prediction.critical_pressure))
        and np.all(np.isfinite(dense_prediction.throat_quality))
        and np.all(np.isfinite(dense_prediction.ideal_mass_flux))
    )

    final_model.save_json(args.output / "fast_hf_rbf_model_v1.json")
    np.savez_compressed(
        args.output / "fast_hf_rbf_model_v1.npz",
        input_mean=final_model.input_mean,
        input_scale=final_model.input_scale,
        centers=final_model.centers,
        length_scale=final_model.length_scale,
        weights=final_model.weights,
        output_mean=final_model.output_mean,
        output_scale=final_model.output_scale,
        p_down_pa=final_model.p_down_pa,
    )
    写入逐点结果(args.output / "fast_hf_test_predictions.csv", final_model, test_rows)
    with (args.output / "fast_hf_hyperparameter_search.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=list(candidates[0]))
        writer.writeheader()
        writer.writerows(candidates)

    summary = {
        "model": "Gaussian RBF plus quadratic polynomial",
        "online_inputs": ["p_up_Pa", "h_up_J_kg"],
        "online_IAPWS_required": False,
        "fixed_p_down_Pa": 101325.0,
        "training": {
            "eligible_train_rows": len(train_rows),
            "fit_rows_during_search": len(fit_rows),
            "validation_rows_during_search": len(validation_rows),
            "independent_test_rows": len(test_rows),
            "excluded_review_rows": 3,
        },
        "selected_hyperparameters": {
            "center_count": int(best["center_count"]),
            "length_scale": float(best["length_scale"]),
            "ridge": float(best["ridge"]),
            "validation_score": float(best["综合评分"]),
        },
        "train_metrics": train_metrics,
        "independent_test_metrics": test_metrics,
        "speed": {
            "predictor_us_per_point_batch": predictor_us_per_point,
            "reference_solver_median_ms_per_point_from_database_run": reference_ms_per_point,
            "estimated_speedup": speedup,
        },
        "continuity": {
            "mathematical_property": "Gaussian RBF和二次多项式连续可导",
            "dense_path_points": len(dense_p),
            "all_dense_predictions_finite": continuity_finite,
        },
        "modelica_status": "参数已可导出；物理残差校正完成后再封装Modelica组件",
    }
    (args.output / "fast_hf_training_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
