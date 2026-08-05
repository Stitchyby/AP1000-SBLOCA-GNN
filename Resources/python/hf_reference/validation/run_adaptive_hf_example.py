"""运行带物理边界和自适应残差校正的Henry-Fauske快速模型。"""

from __future__ import annotations

import math
import sys
from pathlib import Path


PYTHON_ROOT = Path(__file__).resolve().parents[2]
if str(PYTHON_ROOT) not in sys.path:
    sys.path.insert(0, str(PYTHON_ROOT))

from hf_reference.fast_predictor import AdaptiveCorrectedHFPredictor


PROJECT_ROOT = Path(__file__).resolve().parents[4]
MODEL_PATH = (
    PROJECT_ROOT
    / "AP1000_test"
    / "HF_validation"
    / "HF_fast_predictor_v2"
    / "adaptive_hf_rbf_model_v2.json"
)
P_DOWN_PA = 101325.0
CD = 1.10


def main() -> None:
    model = AdaptiveCorrectedHFPredictor.load_json(MODEL_PATH)
    p_up = 15.5e6
    h_up = 1.20e6

    result = model.predict(p_up, h_up)
    confidence = float(model.confidence(p_up, h_up)[0])
    pc = float(result.critical_pressure[0])
    p_exit = float(result.exit_pressure(P_DOWN_PA)[0])
    xc = float(result.throat_quality[0])
    g_ideal = float(result.ideal_mass_flux[0])

    print("物理残差校正快速模型")
    print(f"理论临界压力：{pc / 1.0e6:.6f} MPa")
    print(f"实际出口压力：{p_exit / 1.0e6:.6f} MPa")
    print(f"喉部干度：{xc:.6f}")
    print(f"理想质量通量：{g_ideal:.6f} kg/(m^2*s)")
    print(f"数据库覆盖可信度：{confidence:.6f}")

    for name, diameter in (("2英寸", 0.0508), ("4英寸", 0.1016), ("6英寸", 0.1524)):
        area = math.pi * diameter**2 / 4.0
        mass_flow = CD * g_ideal * area
        print(f"{name}破口质量流量：{mass_flow:.6f} kg/s")


if __name__ == "__main__":
    main()
