"""运行Henry-Fauske快速预测模型的简单示例。

请先运行train_fast_hf_predictor.py生成模型参数文件，再运行本文件。
"""

from __future__ import annotations

import math
import sys
from pathlib import Path


PYTHON_ROOT = Path(__file__).resolve().parents[2]
if str(PYTHON_ROOT) not in sys.path:
    sys.path.insert(0, str(PYTHON_ROOT))

from hf_reference.fast_predictor import FastHFRBFPredictor


# 根据本文件的位置反向查找工程根目录，避免程序依赖终端当前所在文件夹。
# 因此无论从工程根目录还是validation目录启动，都可以找到模型参数文件。
PROJECT_ROOT = Path(__file__).resolve().parents[4]

# 该模型由固定大气背压数据库训练，因此这里只适用于排向大气的工况。
MODEL_PATH = (
    PROJECT_ROOT
    / "AP1000_test"
    / "HF_validation"
    / "HF_fast_predictor_v1"
    / "fast_hf_rbf_model_v1.json"
)
CD = 1.10


def main() -> None:
    model = FastHFRBFPredictor.load_json(MODEL_PATH)

    # 示例输入：上游压力15.5 MPa、上游比焓1.20 MJ/kg。
    p_up = 15.5e6
    h_up = 1.20e6
    prediction = model.predict(p_up, h_up)

    critical_pressure = float(prediction.critical_pressure[0])
    throat_quality = float(prediction.throat_quality[0])
    ideal_mass_flux = float(prediction.ideal_mass_flux[0])

    print("快速预测结果")
    print(f"临界压力：{critical_pressure / 1.0e6:.6f} MPa")
    print(f"喉部干度：{throat_quality:.6f}")
    # 使用m^2写法，兼容部分Windows终端的GBK编码。
    print(f"理想质量通量：{ideal_mass_flux:.6f} kg/(m^2*s)")

    # 直径只负责把质量通量换算为质量流量，不需要重新训练模型。
    for name, diameter in (("2英寸", 0.0508), ("4英寸", 0.1016), ("6英寸", 0.1524)):
        area = math.pi * diameter**2 / 4.0
        mass_flow = CD * ideal_mass_flux * area
        print(f"{name}破口质量流量：{mass_flow:.6f} kg/s")


if __name__ == "__main__":
    main()
