"""绘制Marviken CFT-24实测、两种HF结果和RELAP5结果对比图。

四条曲线均使用已有结果文件，不在本脚本中重新求解或训练：
1. NUREG/IA-0186图4.93数字化得到的CFT-24实测质量流量；
2. 当前HF组合模型：过冷CNE=0.14、饱和/两相CNE=0.01，并在有符号
   平衡干度[-0.02, 0]内连续过渡，Cd=1.00；
3. 旧附图使用的HF参考模型：统一CNE=0.025、Cd=1.10；
4. NUREG/IA-0186图4.93中RELAP5 nozzle as junction、dp=0.01曲线的近似数字化结果。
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

def 读取试验边界和实测结果(路径: Path) -> dict[float, dict[str, float]]:
    """读取CFT-24边界条件和实测流量。"""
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


def 读取旧HF参考结果(路径: Path) -> dict[float, float]:
    """读取统一参数Henry-Fauske参考求解器的逐点质量流量。"""
    result: dict[float, float] = {}
    with 路径.open("r", encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            result[float(row["时间_s"])] = float(row["校准模型质量流量_kg_s"])
    return result


def 读取连续过渡HF结果(路径: Path) -> dict[float, float]:
    """读取当前HF组合模型连续过渡方案的逐点质量流量。"""
    result: dict[float, float] = {}
    with 路径.open("r", encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            result[float(row["时间_s"])] = float(row["连续过渡CNE计算流量_kg_s"])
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
        description="绘制CFT-24实测、两种HF结果和RELAP5结果对比图"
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
        "--hf-reference-data",
        type=Path,
        default=(
            PROJECT_ROOT
            / "AP1000_test"
            / "HF_validation"
            / "CFT24_uniform_calibration"
            / "CFT24校准参数逐点结果.csv"
        ),
        help="旧附图所用统一参数HF参考模型逐点结果CSV",
    )
    parser.add_argument(
        "--hf-continuous-data",
        type=Path,
        default=(
            PROJECT_ROOT
            / "AP1000_test"
            / "HF_validation"
            / "CFT24_RELAP_HF_general_validation"
            / "CFT24_HF一般式逐点结果.csv"
        ),
        help="当前HF组合模型连续过渡方案逐点结果CSV",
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
    parser.add_argument("--show", action="store_true", help="保存后弹出图形窗口")
    args = parser.parse_args()

    experiment_result = 读取试验边界和实测结果(args.experiment_data)
    hf_reference_result = 读取旧HF参考结果(args.hf_reference_data)
    hf_continuous_result = 读取连续过渡HF结果(args.hf_continuous_data)
    relap_time, relap_flow = 读取RELAP数字化结果(args.relap_data)
    common_time = sorted(
        set(experiment_result) & set(hf_reference_result) & set(hf_continuous_result)
    )
    if not common_time:
        raise ValueError("实测、当前连续过渡HF和旧HF参考结果没有共同时间点")

    time_s = np.asarray(common_time, dtype=float)
    measured_flow = np.asarray(
        [experiment_result[t]["实测质量流量"] for t in common_time], dtype=float
    )
    hf_reference_flow = np.asarray(
        [hf_reference_result[t] for t in common_time], dtype=float
    )
    hf_continuous_flow = np.asarray(
        [hf_continuous_result[t] for t in common_time], dtype=float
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
        hf_continuous_flow,
        color="#0072b2",
        linewidth=2.3,
        label="当前HF组合模型（CNE连续过渡）",
    )
    flow_axis.plot(
        time_s,
        hf_reference_flow,
        color="#d55e00",
        linewidth=2.2,
        label="旧HF参考模型（CNE=0.025，Cd=1.10）",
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
    flow_axis.set_title("Marviken CFT-24：实测、HF连续组合、旧HF参考与RELAP5对比")
    flow_axis.set_xlim(2.0, 54.0)
    flow_axis.set_xticks([2, 10, 20, 30, 40, 50, 54])
    flow_axis.set_ylim(bottom=0.0)
    flow_axis.grid(True, color="#d6d6d6", linewidth=0.7, alpha=0.75)
    flow_axis.legend(loc="upper right", frameon=False)

    figure.subplots_adjust(left=0.10, right=0.98, top=0.91, bottom=0.15)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    png_path = args.output_dir / "CFT24实测_HF连续组合_旧HF参考_RELAP对比.png"
    pdf_path = args.output_dir / "CFT24实测_HF连续组合_旧HF参考_RELAP对比.pdf"
    figure.savefig(png_path, dpi=220, bbox_inches="tight")
    figure.savefig(pdf_path, bbox_inches="tight")

    def nrmse_by_mean(prediction: np.ndarray, reference: np.ndarray) -> float:
        return float(
            np.sqrt(np.mean((prediction - reference) ** 2))
            / np.mean(reference)
        )

    relap_in_range = (
        (relap_time >= float(time_s[0]))
        & (relap_time <= float(time_s[-1]))
        & (relap_flow > 0.0)
    )
    print(f"PNG图片已保存：{png_path.resolve()}")
    print(f"PDF图片已保存：{pdf_path.resolve()}")
    print(
        "当前HF连续组合相对实测NRMSE（按实测均值归一）："
        f"{nrmse_by_mean(hf_continuous_flow, measured_flow):.3%}"
    )
    print(
        "旧HF参考模型相对实测NRMSE（按实测均值归一）："
        f"{nrmse_by_mean(hf_reference_flow, measured_flow):.3%}"
    )
    relap_on_grid = np.interp(time_s, relap_time[relap_in_range], relap_flow[relap_in_range])
    print(
        "RELAP5数字化曲线相对实测NRMSE（按实测均值归一，仅供趋势参考）："
        f"{nrmse_by_mean(relap_on_grid, measured_flow):.3%}"
    )

    if args.show:
        plt.show()
    else:
        plt.close(figure)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
