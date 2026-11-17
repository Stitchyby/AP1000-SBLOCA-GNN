"""检查 CFT-24 的 CNE 连续宽度和边界数字化不确定性。

本脚本只做敏感性分析，不修改 HF 公式，也不把 CFT-24 单一试验上的最优宽度
写回数据库。输出用于回答两个问题：CNE 过渡是否过陡，以及 25-50 s 的流量
平台有多少来自“近饱和点投影为饱和液体”的边界处理。
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from iapws import IAPWS97

from hf_reference.validation.run_marviken_cft24 import (
    根据边界条件求比焓,
    计算指标,
    读取干度曲线,
    读取无表头曲线,
)
from hf_reference.validation.validate_relap_hf_cft24_general import 计算组合曲线


def 重构比焓(
    压力: float,
    温度: float,
    静态干度: float,
    模式: str,
) -> float:
    """按指定数字化不确定性模式重构入口比焓。"""
    pressure_mpa = 压力 * 1.0e-6
    liquid = IAPWS97(P=pressure_mpa, x=0)
    vapor = IAPWS97(P=pressure_mpa, x=1)
    saturation_temperature = float(liquid.T)

    if 静态干度 > 0.0:
        return float(
            ((1.0 - 静态干度) * liquid.h + 静态干度 * vapor.h) * 1.0e3
        )

    if 模式 == "当前0.25K饱和投影":
        return 根据边界条件求比焓(压力, 温度, 静态干度)[0]

    if 模式 == "保留数字化温度":
        # 图上静态干度为0时，不允许温度误差把状态推到过热蒸汽侧。
        evaluation_temperature = min(温度, saturation_temperature)
        if evaluation_temperature >= saturation_temperature:
            return float(liquid.h) * 1.0e3
        return float(IAPWS97(P=pressure_mpa, T=evaluation_temperature).h) * 1.0e3

    if 模式 == "数字化温度下移0.25K":
        evaluation_temperature = min(温度 - 0.25, saturation_temperature)
        return float(IAPWS97(P=pressure_mpa, T=evaluation_temperature).h) * 1.0e3

    raise ValueError(f"未知边界重构模式：{模式}")


def 最大相邻变化(时间: np.ndarray, 流量: np.ndarray) -> dict[str, float]:
    """返回18-30 s过渡附近的最大逐秒变化，便于量化视觉陡峭程度。"""
    mask = (时间 >= 18.0) & (时间 <= 30.0)
    local_time = 时间[mask]
    local_flow = 流量[mask]
    differences = np.diff(local_flow)
    index = int(np.argmax(np.abs(differences)))
    return {
        "最大相邻变化_kg_s": float(differences[index]),
        "变化起点_s": float(local_time[index]),
        "变化终点_s": float(local_time[index + 1]),
        "相对前一点": float(differences[index] / local_flow[index]),
    }


def main() -> int:
    root = Path("AP1000_test/HF_validation")
    references = root / "references"
    output = root / "CFT24_CNE_transition_sensitivity"
    output.mkdir(parents=True, exist_ok=True)

    pressure_time, pressure_values = 读取无表头曲线(references / "CFT24压力.csv")
    temperature_time, temperature_values = 读取无表头曲线(
        references / "CFT24温度.csv"
    )
    flow_time, flow_values = 读取无表头曲线(references / "CFT24流量.csv")
    quality_time, quality_values = 读取干度曲线(references / "CFT24干度_处理.csv")

    times = np.arange(2.0, 54.0 + 1.0e-9, 1.0)
    pressures = np.interp(times, pressure_time, pressure_values)
    temperatures = np.interp(times, temperature_time, temperature_values)
    measured_flow = np.interp(times, flow_time, flow_values)
    qualities = np.interp(times, quality_time, quality_values)

    boundary_modes = [
        "当前0.25K饱和投影",
        "保留数字化温度",
        "数字化温度下移0.25K",
    ]
    enthalpy_by_mode = {
        mode: np.asarray(
            [
                重构比焓(float(p), float(t), float(x), mode)
                for p, t, x in zip(pressures, temperatures, qualities)
            ]
        )
        for mode in boundary_modes
    }

    widths = [0.005, 0.01, 0.02, 0.03, 0.05]
    width_curves: dict[float, np.ndarray] = {}
    width_summary: list[dict] = []
    for width in widths:
        curve, _, _, cnes = 计算组合曲线(
            pressures=pressures,
            enthalpies=enthalpy_by_mode["当前0.25K饱和投影"],
            backpressure=101325.0,
            diameter=0.500,
            cne_subcooled=0.14,
            cne_two_phase=0.01,
            transition_quality_width=width,
        )
        width_curves[width] = curve
        width_summary.append(
            {
                "连续宽度_qstar": width,
                "指标": 计算指标(measured_flow, curve, times),
                "过渡陡峭度": 最大相邻变化(times, curve),
                "最小逐点CNE": float(min(cnes)),
                "最大逐点CNE": float(max(cnes)),
            }
        )

    selected_width = 0.02
    boundary_curves: dict[str, np.ndarray] = {}
    boundary_summary: list[dict] = []
    for mode in boundary_modes:
        curve, _, _, _ = 计算组合曲线(
            pressures=pressures,
            enthalpies=enthalpy_by_mode[mode],
            backpressure=101325.0,
            diameter=0.500,
            cne_subcooled=0.14,
            cne_two_phase=0.01,
            transition_quality_width=selected_width,
        )
        boundary_curves[mode] = curve
        platform = (times >= 25.0) & (times <= 50.0)
        boundary_summary.append(
            {
                "边界重构模式": mode,
                "连续宽度_qstar": selected_width,
                "全程指标": 计算指标(measured_flow, curve, times),
                "25至50秒计算流量范围_kg_s": [
                    float(np.min(curve[platform])),
                    float(np.max(curve[platform])),
                ],
                "25至50秒计算流量净变化_kg_s": float(
                    curve[platform][-1] - curve[platform][0]
                ),
            }
        )

    summary = {
        "说明": (
            "连续宽度扫描只使用CFT-24，不可据此冻结最终参数；边界包络用于评估"
            "图4.27/4.28分辨率和0.25K饱和投影对平台的影响。"
        ),
        "CNE连续宽度扫描": width_summary,
        "边界重构包络": boundary_summary,
    }
    (output / "CFT24_CNE连续与边界不确定性总结.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    with (output / "CFT24_CNE连续与边界不确定性逐点.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        fieldnames = ["时间_s", "实测流量_kg_s"]
        fieldnames += [f"宽度_{width:g}_kg_s" for width in widths]
        fieldnames += [f"{mode}_kg_s" for mode in boundary_modes]
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for index, time_s in enumerate(times):
            row = {"时间_s": time_s, "实测流量_kg_s": measured_flow[index]}
            row.update(
                {
                    f"宽度_{width:g}_kg_s": width_curves[width][index]
                    for width in widths
                }
            )
            row.update(
                {
                    f"{mode}_kg_s": boundary_curves[mode][index]
                    for mode in boundary_modes
                }
            )
            writer.writerow(row)

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    figure, axes = plt.subplots(2, 1, figsize=(11.2, 10.0), sharex=True)
    axes[0].plot(times, measured_flow, color="black", linewidth=2.6, label="CFT-24实测")
    colors = ["#56B4E9", "#009E73", "#E69F00", "#D55E00", "#CC79A7"]
    for width, color in zip(widths, colors):
        axes[0].plot(
            times,
            width_curves[width],
            color=color,
            linewidth=2.0,
            label=f"连续宽度={width:g}",
        )
    axes[0].set_ylabel("质量流量 (kg/s)")
    axes[0].set_title("CNE连续宽度敏感性（当前0.25 K饱和投影）")
    axes[0].grid(True, alpha=0.25)
    axes[0].legend(frameon=False, ncol=2)

    axes[1].plot(times, measured_flow, color="black", linewidth=2.6, label="CFT-24实测")
    for mode, color in zip(boundary_modes, ["#0072B2", "#009E73", "#D55E00"]):
        axes[1].plot(
            times,
            boundary_curves[mode],
            color=color,
            linewidth=2.1,
            label=mode,
        )
    axes[1].set_xlabel("试验时间 (s)")
    axes[1].set_ylabel("质量流量 (kg/s)")
    axes[1].set_title(f"边界数字化不确定性（连续宽度={selected_width:g}）")
    axes[1].grid(True, alpha=0.25)
    axes[1].legend(frameon=False)
    axes[1].set_xlim(2.0, 54.0)
    figure.tight_layout()
    figure.savefig(output / "CFT24_CNE连续与边界不确定性.png", dpi=220)
    plt.close(figure)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
