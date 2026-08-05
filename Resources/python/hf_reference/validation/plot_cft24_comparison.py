"""绘制Marviken CFT-24实测、HF、RBF和RELAP5结果对比图。

三条曲线使用完全相同的试验时间、上游压力、入口比焓、破口直径和排放系数：
1. NUREG/IA-0186图4.93数字化得到的CFT-24实测质量流量；
2. C_ne=0.025、Cd=1.10的Henry-Fauske参考求解器逐点结果；
3. 自适应HF-RBF对相同压力和比焓的预测结果。
4. NUREG/IA-0186图4.93中RELAP5 nozzle as junction、dp=0.01曲线的近似数字化结果。

RBF直接预测的是不含Cd的理想临界质量通量G_ideal，因此必须通过
m_flow = Cd*pi*D^2/4*G_ideal换算成质量流量，不能把G_ideal直接作图。
"""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
import sys
import tempfile

# 使用系统临时目录保存字体缓存，避免受限环境无法写入用户配置目录。
os.environ.setdefault(
    "MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "hf_reference_matplotlib")
)
import matplotlib.pyplot as plt
import numpy as np


PYTHON_ROOT = Path(__file__).resolve().parents[2]
if str(PYTHON_ROOT) not in sys.path:
    sys.path.insert(0, str(PYTHON_ROOT))
PROJECT_ROOT = Path(__file__).resolve().parents[4]

from hf_reference.fast_predictor import AdaptiveCorrectedHFPredictor


def 读取试验边界和实测结果(路径: Path) -> dict[float, dict[str, float]]:
    """读取RBF和参考模型共同使用的CFT-24边界条件。"""
    result: dict[float, dict[str, float]] = {}
    with 路径.open("r", encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            time_s = float(row["时间_s"])
            result[time_s] = {
                "实测质量流量": float(row["实测质量流量_kg_s"]),
                "上游压力": float(row["实测压力_Pa"]),
                "入口比焓": float(row["入口比焓_J_kg"]),
            }
    return result


def 读取HF参考结果(路径: Path) -> dict[float, float]:
    """读取统一参数Henry-Fauske参考求解器的逐点质量流量。"""
    result: dict[float, float] = {}
    with 路径.open("r", encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            result[float(row["时间_s"])] = float(row["校准模型质量流量_kg_s"])
    return result


def 读取RELAP数字化结果(路径: Path) -> tuple[np.ndarray, np.ndarray]:
    """读取图4.93中RELAP5指定节点化方案的近似数字化曲线。"""
    time_values: list[float] = []
    flow_values: list[float] = []
    with 路径.open("r", encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            time_values.append(float(row["时间_s"]))
            flow_values.append(float(row["质量流量_kg_s"]))
    if not time_values:
        raise ValueError("RELAP5数字化曲线为空")
    return np.asarray(time_values, dtype=float), np.asarray(flow_values, dtype=float)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="绘制CFT-24实测、Henry-Fauske参考模型和RBF模型对比图"
    )
    parser.add_argument(
        "--experiment-data",
        type=Path,
        default=(
            PROJECT_ROOT
            / "AP1000_test"
            / "HF_validation"
            / "CFT24_results"
            / "CFT24逐点验证结果.csv"
        ),
        help="包含实测流量、上游压力和入口比焓的CSV",
    )
    parser.add_argument(
        "--hf-data",
        type=Path,
        default=(
            PROJECT_ROOT
            / "AP1000_test"
            / "HF_validation"
            / "CFT24_uniform_calibration"
            / "CFT24校准参数逐点结果.csv"
        ),
        help="Henry-Fauske参考求解器逐点结果CSV",
    )
    parser.add_argument(
        "--rbf-model",
        type=Path,
        default=(
            PROJECT_ROOT
            / "AP1000_test"
            / "HF_validation"
            / "HF_fast_predictor_v2"
            / "adaptive_hf_rbf_model_v2.json"
        ),
        help="自适应HF-RBF模型JSON",
    )
    parser.add_argument(
        "--relap-data",
        type=Path,
        default=(
            PROJECT_ROOT
            / "AP1000_test"
            / "HF_validation"
            / "references"
            / "CFT24_RELAP_nozzle_as_junction_dp001.csv"
        ),
        help="NUREG/IA-0186图4.93中RELAP5曲线的近似数字化CSV",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=(
            PROJECT_ROOT
            / "AP1000_test"
            / "HF_validation"
            / "CFT24_uniform_calibration"
        ),
        help="图片输出目录",
    )
    parser.add_argument(
        "--diameter",
        type=float,
        default=0.500,
        help="CFT-24喷放通道直径，单位m",
    )
    parser.add_argument(
        "--cd",
        type=float,
        default=1.10,
        help="HF参考模型和RBF质量流量共同采用的排放系数",
    )
    parser.add_argument("--show", action="store_true", help="保存后弹出图形窗口")
    args = parser.parse_args()

    if args.diameter <= 0.0:
        raise ValueError("--diameter必须大于0")
    if args.cd <= 0.0:
        raise ValueError("--cd必须大于0")

    experiment_result = 读取试验边界和实测结果(args.experiment_data)
    hf_result = 读取HF参考结果(args.hf_data)
    relap_time, relap_flow = 读取RELAP数字化结果(args.relap_data)
    common_time = sorted(set(experiment_result) & set(hf_result))
    if not common_time:
        raise ValueError("实测边界文件和HF参考结果没有共同时间点")

    time_s = np.asarray(common_time, dtype=float)
    measured_flow = np.asarray(
        [experiment_result[t]["实测质量流量"] for t in common_time], dtype=float
    )
    pressure = np.asarray(
        [experiment_result[t]["上游压力"] for t in common_time], dtype=float
    )
    enthalpy = np.asarray(
        [experiment_result[t]["入口比焓"] for t in common_time], dtype=float
    )
    hf_flow = np.asarray([hf_result[t] for t in common_time], dtype=float)

    rbf_model = AdaptiveCorrectedHFPredictor.load_json(args.rbf_model)
    rbf_prediction = rbf_model.predict(pressure, enthalpy)
    flow_area = np.pi * args.diameter**2 / 4.0
    rbf_flow = args.cd * flow_area * np.asarray(
        rbf_prediction.ideal_mass_flux, dtype=float
    )

    # 按顺序尝试Windows常见中文字体；最后一个字体用于英文和数字兜底。
    plt.rcParams["font.sans-serif"] = [
        "Microsoft YaHei",
        "SimHei",
        "Noto Sans CJK SC",
        "Arial Unicode MS",
        "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False

    figure, flow_axis = plt.subplots(figsize=(11.0, 6.4))

    flow_axis.plot(
        time_s,
        measured_flow,
        color="#1b1b1b",
        linewidth=2.8,
        linestyle="--",
        label="CFT-24实验实测",
    )
    flow_axis.plot(
        time_s,
        hf_flow,
        color="#d50700",
        linewidth=2.3,
        label="Henry-Fauske参考模型",
    )
    flow_axis.plot(
        time_s,
        rbf_flow,
        color="#0072b2",
        linewidth=2.2,
        label="HF-RBF模型",
    )
    flow_axis.plot(
        relap_time,
        relap_flow,
        color="#329449",
        linewidth=2.0,
        linestyle="--",
        label="RELAP5：nozzle as junction，dp=0.01",
    )

    flow_axis.set_xlabel("试验时间（s）")
    flow_axis.set_ylabel("质量流量（kg/s）")
    flow_axis.set_title("Marviken CFT-24：实测、HF、RBF与RELAP5结果对比")
    flow_axis.set_xlim(2.0, 54.0)
    flow_axis.set_xticks([2, 10, 20, 30, 40, 50, 54])
    flow_axis.set_ylim(bottom=0.0)
    flow_axis.grid(True, color="#d6d6d6", linewidth=0.7, alpha=0.75)
    flow_axis.legend(loc="upper right", frameon=False)

    figure.subplots_adjust(left=0.10, right=0.98, top=0.91, bottom=0.15)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    png_path = args.output_dir / "CFT24实测_HF_RBF_RELAP对比.png"
    pdf_path = args.output_dir / "CFT24实测_HF_RBF_RELAP对比.pdf"
    figure.savefig(png_path, dpi=220, bbox_inches="tight")
    figure.savefig(pdf_path, bbox_inches="tight")

    rbf_vs_hf = (rbf_flow - hf_flow) / hf_flow
    relap_in_range = (
        (relap_time >= float(time_s[0]))
        & (relap_time <= float(time_s[-1]))
        & (relap_flow > 0.0)
    )
    rbf_at_relap_time = np.interp(relap_time[relap_in_range], time_s, rbf_flow)
    rbf_vs_relap = (
        rbf_at_relap_time - relap_flow[relap_in_range]
    ) / relap_flow[relap_in_range]
    print(f"PNG图片已保存：{png_path.resolve()}")
    print(f"PDF图片已保存：{pdf_path.resolve()}")
    print(f"RBF相对HF平均绝对误差：{np.mean(np.abs(rbf_vs_hf)):.3%}")
    print(f"RBF相对HF最大绝对误差：{np.max(np.abs(rbf_vs_hf)):.3%}")
    print(
        "RBF相对RELAP5图像数字化曲线平均绝对偏差"
        f"（仅供趋势参考）：{np.mean(np.abs(rbf_vs_relap)):.3%}"
    )
    print(
        "RBF相对RELAP5图像数字化曲线最大绝对偏差"
        f"（仅供趋势参考）：{np.max(np.abs(rbf_vs_relap)):.3%}"
    )

    if args.show:
        plt.show()
    else:
        plt.close(figure)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
