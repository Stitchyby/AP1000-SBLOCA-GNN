"""在AP1000系统轨迹上直接比较Modelica RBF与原Henry-Fauske求解器。"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from scipy.io import loadmat


PYTHON_ROOT = Path(__file__).resolve().parents[2]
if str(PYTHON_ROOT) not in sys.path:
    sys.path.insert(0, str(PYTHON_ROOT))
PROJECT_ROOT = Path(__file__).resolve().parents[4]

from hf_reference import HFConfig, HenryFauskeSolver
from hf_reference.validation.analyze_ap1000_rbf_break_result import 变量名称, 读取变量


def main() -> None:
    result_path = PROJECT_ROOT / "AP1000_test" / "PumpCorrect_SBLOCA_2inch_600.mat"
    data = loadmat(result_path, chars_as_strings=False)
    names = 变量名称(data)
    time = 读取变量(data, names, "Time")
    pressure = 读取变量(data, names, "PHS.breakmodel.p_up")
    enthalpy = 读取变量(data, names, "PHS.breakmodel.h_up")
    rbf_flow = 读取变量(data, names, "PHS.breakmodel.m_break")
    opening = 读取变量(data, names, "PHS.breakmodel.openingActual")

    solver = HenryFauskeSolver(
        HFConfig(
            nonequilibrium_constant=0.025,
            discharge_coefficient=1.10,
            quadrature_order=24,
            scan_points=36,
        )
    )

    print("时间/s  p/MPa  h/MJkg  RBF/kg_s  原HF/kg_s  相对误差  两者阻塞")
    relative_errors: list[float] = []
    for requested_time in (401.0, 410.0, 420.0, 430.0, 440.0, 450.0, 460.0):
        index = int(np.argmin(np.abs(time - requested_time)))
        reference = solver.solve(
            float(pressure[index]),
            float(enthalpy[index]),
            101325.0,
            0.0508,
        )
        model_flow = float(rbf_flow[index] / max(opening[index], 1.0e-12))
        relative_error = (model_flow - reference.m_flow) / reference.m_flow
        relative_errors.append(abs(relative_error))
        print(
            f"{time[index]:7.2f} {pressure[index]/1e6:7.3f} "
            f"{enthalpy[index]/1e6:8.5f} {model_flow:9.3f} "
            f"{reference.m_flow:10.3f} {relative_error:9.2%} "
            f"{int(reference.choked)}"
        )

    print(f"平均绝对相对误差：{np.mean(relative_errors):.3%}")
    print(f"最大绝对相对误差：{np.max(relative_errors):.3%}")


if __name__ == "__main__":
    main()
