"""比较Dymola连续扫掠结果与Python自适应RBF，验证转换没有数值偏差。"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy.io import loadmat


PYTHON_ROOT = Path(__file__).resolve().parents[2]
if str(PYTHON_ROOT) not in sys.path:
    sys.path.insert(0, str(PYTHON_ROOT))
PROJECT_ROOT = Path(__file__).resolve().parents[4]

from hf_reference.fast_predictor import AdaptiveCorrectedHFPredictor


def 读取变量(mat_data: dict, variable_name: str) -> np.ndarray:
    """按照Dymola MAT v4的dataInfo索引读取变量。"""
    name_matrix = mat_data["name"]
    names = ["".join(name_matrix[:, index]).rstrip() for index in range(name_matrix.shape[1])]
    variable_index = names.index(variable_name)
    data_info = mat_data["dataInfo"]
    data_set = int(data_info[0, variable_index])
    row = int(data_info[1, variable_index])
    sign = 1.0 if row > 0 else -1.0
    return sign * mat_data[f"data_{data_set}"][abs(row) - 1, :]


def main() -> None:
    mat_path = PROJECT_ROOT / "AP1000_test" / "HF_RBF" / "TestSweep.mat"
    model_path = (
        PROJECT_ROOT
        / "AP1000_test"
        / "HF_validation"
        / "HF_fast_predictor_v2"
        / "adaptive_hf_rbf_model_v2.json"
    )
    mat_data = loadmat(mat_path, chars_as_strings=False)
    model = AdaptiveCorrectedHFPredictor.load_json(model_path)

    pressure = 读取变量(mat_data, "p_up")
    enthalpy = 读取变量(mat_data, "h_up")
    prediction = model.predict(pressure, enthalpy)
    confidence = model.confidence(pressure, enthalpy)

    pc_reference = prediction.critical_pressure.ravel()
    flux_reference = prediction.ideal_mass_flux.ravel()
    print(f"比较点数：{len(pressure)}")
    print(
        "Pc最大相对差：",
        np.max(np.abs(pc_reference - 读取变量(mat_data, "Pc")) / pc_reference),
    )
    print(
        "xc最大绝对差：",
        np.max(np.abs(prediction.throat_quality.ravel() - 读取变量(mat_data, "xc"))),
    )
    print(
        "G最大相对差：",
        np.max(np.abs(flux_reference - 读取变量(mat_data, "G_ideal")) / flux_reference),
    )
    print(
        "可信度最大绝对差：",
        np.max(np.abs(confidence.ravel() - 读取变量(mat_data, "confidence"))),
    )


if __name__ == "__main__":
    main()
