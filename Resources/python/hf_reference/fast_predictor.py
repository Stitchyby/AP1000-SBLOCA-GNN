"""可平滑导出到Modelica的Henry-Fauske快速RBF预测器。

模型只使用上游压力和比焓，不在在线预测阶段调用IAPWS物性程序。RBF核和
低阶多项式均为连续可导函数，便于后续写入Modelica并由DASSL求导。
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np


@dataclass
class FastHFPrediction:
    """快速模型的三个主要输出。"""

    critical_pressure: np.ndarray
    throat_quality: np.ndarray
    ideal_mass_flux: np.ndarray

    def exit_pressure(self, p_down_pa: float) -> np.ndarray:
        """实际出口压力：阻塞时为临界压力，非阻塞时不能低于背压。"""
        return np.maximum(self.critical_pressure, p_down_pa)


@dataclass
class FastHFRBFPredictor:
    """高斯RBF与二次多项式组合的平滑预测模型。"""

    input_mean: np.ndarray
    input_scale: np.ndarray
    centers: np.ndarray
    length_scale: float
    weights: np.ndarray
    output_mean: np.ndarray
    output_scale: np.ndarray
    p_down_pa: float

    @staticmethod
    def _raw_inputs(p_up: np.ndarray, h_up: np.ndarray) -> np.ndarray:
        """把有量纲输入转换为适合拟合的基础坐标，不调用水物性。"""
        return np.column_stack((np.log(p_up * 1.0e-6), h_up * 1.0e-6))

    def _standard_inputs(self, p_up: np.ndarray, h_up: np.ndarray) -> np.ndarray:
        raw = self._raw_inputs(p_up, h_up)
        return (raw - self.input_mean) / self.input_scale

    def _features(self, standardized: np.ndarray) -> np.ndarray:
        delta = standardized[:, None, :] - self.centers[None, :, :]
        distance_squared = np.sum(delta * delta, axis=2)
        rbf = np.exp(-distance_squared / (self.length_scale * self.length_scale))
        x1 = standardized[:, 0]
        x2 = standardized[:, 1]
        polynomial = np.column_stack(
            (
                np.ones(len(standardized)),
                x1,
                x2,
                x1 * x1,
                x1 * x2,
                x2 * x2,
            )
        )
        return np.column_stack((rbf, polynomial))

    def predict_transformed(self, p_up: float | np.ndarray, h_up: float | np.ndarray) -> np.ndarray:
        """返回约束前的三个变换输出，供残差校正层使用。"""
        pressure = np.atleast_1d(np.asarray(p_up, dtype=float))
        enthalpy = np.atleast_1d(np.asarray(h_up, dtype=float))
        pressure, enthalpy = np.broadcast_arrays(pressure, enthalpy)
        standardized = self._standard_inputs(pressure.ravel(), enthalpy.ravel())
        normalized_output = self._features(standardized) @ self.weights
        return normalized_output * self.output_scale + self.output_mean

    def _physical_outputs(
        self, pressure: np.ndarray, transformed: np.ndarray
    ) -> FastHFPrediction:
        """把变换输出还原为物理量，并施加不可违反的物理边界。"""
        pressure_flat = pressure.ravel()
        # 理论临界压力可以低于背压；实际出口压力由max(Pc, p_down)另行得到。
        critical_ratio = np.clip(np.exp(transformed[:, 0]), 1.0e-8, 0.999999)
        quality = np.clip(transformed[:, 1], 0.0, 1.0)
        mass_flux = np.exp(np.clip(transformed[:, 2], -50.0, 50.0))
        shape = pressure.shape
        return FastHFPrediction(
            critical_pressure=(critical_ratio * pressure_flat).reshape(shape),
            throat_quality=quality.reshape(shape),
            ideal_mass_flux=mass_flux.reshape(shape),
        )

    def predict(self, p_up: float | np.ndarray, h_up: float | np.ndarray) -> FastHFPrediction:
        """预测临界压力、喉部干度和不含Cd的理想临界质量通量。"""
        pressure = np.atleast_1d(np.asarray(p_up, dtype=float))
        enthalpy = np.atleast_1d(np.asarray(h_up, dtype=float))
        pressure, enthalpy = np.broadcast_arrays(pressure, enthalpy)
        if np.any(pressure <= self.p_down_pa):
            raise ValueError("快速模型要求上游压力大于固定大气背压")

        transformed = self.predict_transformed(pressure, enthalpy)
        return self._physical_outputs(pressure, transformed)

    def to_dict(self) -> dict:
        return {
            "model_type": "gaussian_rbf_plus_quadratic_polynomial",
            "input_definition": ["ln(p_up_MPa)", "h_up_MJ_kg"],
            "output_transformation": ["ln(Pc/p_up)", "xc", "ln(G_ideal)"],
            "input_mean": self.input_mean.tolist(),
            "input_scale": self.input_scale.tolist(),
            "centers": self.centers.tolist(),
            "length_scale": self.length_scale,
            "weights": self.weights.tolist(),
            "output_mean": self.output_mean.tolist(),
            "output_scale": self.output_scale.tolist(),
            "p_down_pa": self.p_down_pa,
        }

    def save_json(self, path: Path) -> None:
        path.write_text(json.dumps(self.to_dict(), ensure_ascii=False), encoding="utf-8")

    @classmethod
    def from_dict(cls, data: dict) -> "FastHFRBFPredictor":
        return cls(
            input_mean=np.asarray(data["input_mean"], dtype=float),
            input_scale=np.asarray(data["input_scale"], dtype=float),
            centers=np.asarray(data["centers"], dtype=float),
            length_scale=float(data["length_scale"]),
            weights=np.asarray(data["weights"], dtype=float),
            output_mean=np.asarray(data["output_mean"], dtype=float),
            output_scale=np.asarray(data["output_scale"], dtype=float),
            p_down_pa=float(data["p_down_pa"]),
        )

    @classmethod
    def load_json(cls, path: Path) -> "FastHFRBFPredictor":
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))


@dataclass
class AdaptiveCorrectedHFPredictor:
    """基础RBF加局部残差RBF和自适应可信度权重。"""

    base: FastHFRBFPredictor
    correction_centers: np.ndarray
    correction_length_scale: float
    correction_weights: np.ndarray
    gate_scale: float
    correction_gain: float

    def _correction(self, standardized: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        delta = standardized[:, None, :] - self.correction_centers[None, :, :]
        distance_squared = np.sum(delta * delta, axis=2)
        kernels = np.exp(
            -distance_squared / (self.correction_length_scale * self.correction_length_scale)
        )

        # 最近中心越远，说明该状态越缺少数据库支持，校正量应自动衰减。
        nearest_distance_squared = np.min(distance_squared, axis=1)
        confidence = np.exp(-nearest_distance_squared / (self.gate_scale * self.gate_scale))
        correction = self.correction_gain * confidence[:, None] * (kernels @ self.correction_weights)
        return correction, confidence

    def predict(
        self, p_up: float | np.ndarray, h_up: float | np.ndarray
    ) -> FastHFPrediction:
        pressure = np.atleast_1d(np.asarray(p_up, dtype=float))
        enthalpy = np.atleast_1d(np.asarray(h_up, dtype=float))
        pressure, enthalpy = np.broadcast_arrays(pressure, enthalpy)
        if np.any(pressure <= self.base.p_down_pa):
            raise ValueError("快速模型要求上游压力大于固定大气背压")

        standardized = self.base._standard_inputs(pressure.ravel(), enthalpy.ravel())
        base_transformed = self.base.predict_transformed(pressure, enthalpy)
        correction, _ = self._correction(standardized)
        return self.base._physical_outputs(pressure, base_transformed + correction)

    def confidence(
        self, p_up: float | np.ndarray, h_up: float | np.ndarray
    ) -> np.ndarray:
        """返回0到1之间的数据库覆盖可信度，1表示非常靠近校正中心。"""
        pressure = np.atleast_1d(np.asarray(p_up, dtype=float))
        enthalpy = np.atleast_1d(np.asarray(h_up, dtype=float))
        pressure, enthalpy = np.broadcast_arrays(pressure, enthalpy)
        standardized = self.base._standard_inputs(pressure.ravel(), enthalpy.ravel())
        _, confidence = self._correction(standardized)
        return confidence.reshape(pressure.shape)

    def to_dict(self) -> dict:
        return {
            "model_type": "adaptive_physical_residual_rbf",
            "structure": "base_rbf + confidence * gain * residual_rbf",
            "base": self.base.to_dict(),
            "correction_centers": self.correction_centers.tolist(),
            "correction_length_scale": self.correction_length_scale,
            "correction_weights": self.correction_weights.tolist(),
            "gate_scale": self.gate_scale,
            "correction_gain": self.correction_gain,
            "physical_constraints": [
                "0 < Pc < p_up",
                "p_exit = max(Pc, p_down)",
                "0 <= xc <= 1",
                "G_ideal > 0",
            ],
        }

    def save_json(self, path: Path) -> None:
        path.write_text(json.dumps(self.to_dict(), ensure_ascii=False), encoding="utf-8")

    @classmethod
    def from_dict(cls, data: dict) -> "AdaptiveCorrectedHFPredictor":
        return cls(
            base=FastHFRBFPredictor.from_dict(data["base"]),
            correction_centers=np.asarray(data["correction_centers"], dtype=float),
            correction_length_scale=float(data["correction_length_scale"]),
            correction_weights=np.asarray(data["correction_weights"], dtype=float),
            gate_scale=float(data["gate_scale"]),
            correction_gain=float(data["correction_gain"]),
        )

    @classmethod
    def load_json(cls, path: Path) -> "AdaptiveCorrectedHFPredictor":
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))
