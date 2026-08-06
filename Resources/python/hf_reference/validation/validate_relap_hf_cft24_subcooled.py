"""用 Marviken CFT-24 验证 RELAP5 公开 HF 过冷入口分支。

本脚本只对入口仍为严格过冷液体的时间点评分。饱和液体、两相和蒸汽入口点会
保留在逐点结果中，但标记为“不适用”，不会用旧模型结果填充，也不会混入误差
指标。这样能够明确区分当前新公式已经验证的范围和仍待实现的范围。
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import matplotlib

# 验证脚本在无桌面的批处理环境运行，固定使用不依赖 Tcl/Tk 的 PNG 后端。
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from hf_reference import RELAPHFConfig, RELAPHenryFauskeSubcooledSolver
from hf_reference.validation.run_marviken_cft24 import (
    根据边界条件求比焓,
    计算指标,
    读取干度曲线,
    读取无表头曲线,
)


def 写入表格(路径: Path, rows: list[dict]) -> None:
    路径.parent.mkdir(parents=True, exist_ok=True)
    with 路径.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="验证RELAP5公开HF过冷入口分支")
    parser.add_argument(
        "--references",
        type=Path,
        default=Path("AP1000_test/HF_validation/references"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(
            "AP1000_test/HF_validation/CFT24_RELAP_HF_subcooled_validation"
        ),
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    pressure_time, pressure_values = 读取无表头曲线(
        args.references / "CFT24压力.csv"
    )
    temperature_time, temperature_values = 读取无表头曲线(
        args.references / "CFT24温度.csv"
    )
    flow_time, flow_values = 读取无表头曲线(args.references / "CFT24流量.csv")
    quality_time, quality_values = 读取干度曲线(
        args.references / "CFT24干度_处理.csv"
    )

    # 与原 CFT-24 验证保持相同的2至54秒、1秒间隔评分网格。
    times = np.arange(2.0, 54.0 + 1.0e-9, 1.0)
    pressures = np.interp(times, pressure_time, pressure_values)
    temperatures = np.interp(times, temperature_time, temperature_values)
    measured_flow = np.interp(times, flow_time, flow_values)
    qualities = np.interp(times, quality_time, quality_values)

    config = RELAPHFConfig(
        nonequilibrium_constant=0.14,
        discharge_coefficient=1.0,
        scan_points=180,
        derivative_step_fraction=1.0e-4,
    )
    solver = RELAPHenryFauskeSubcooledSolver(config)
    diameter = 0.500
    backpressure = 101325.0

    rows: list[dict] = []
    valid_times: list[float] = []
    valid_measured: list[float] = []
    valid_calculated: list[float] = []
    valid_subcooling: list[float] = []

    for time_s, pressure, temperature, quality, experiment_flow in zip(
        times, pressures, temperatures, qualities, measured_flow
    ):
        enthalpy, enthalpy_source, saturation_temperature = 根据边界条件求比焓(
            float(pressure), float(temperature), float(quality)
        )
        common = {
            "时间_s": float(time_s),
            "实测压力_Pa": float(pressure),
            "实测温度_K": float(temperature),
            "饱和温度_K": float(saturation_temperature),
            "图4.28入口静态干度": float(quality),
            "入口比焓_J_kg": float(enthalpy),
            "比焓处理方式": enthalpy_source,
            "实测质量流量_kg_s": float(experiment_flow),
        }
        try:
            result = solver.solve(
                float(pressure), enthalpy, backpressure, diameter
            )
        except (ValueError, RuntimeError) as error:
            rows.append(
                {
                    **common,
                    "过冷HF分支是否适用": False,
                    "不适用原因": str(error),
                    "临界压力_Pa": "",
                    "平衡喉部干度": "",
                    "非平衡因子N": "",
                    "计算质量流量_kg_s": "",
                    "计算误差_kg_s": "",
                }
            )
            continue

        valid_times.append(float(time_s))
        valid_measured.append(float(experiment_flow))
        valid_calculated.append(float(result.m_flow))
        valid_subcooling.append(float(saturation_temperature - temperature))
        rows.append(
            {
                **common,
                "过冷HF分支是否适用": True,
                "不适用原因": "",
                "临界压力_Pa": result.critical_pressure,
                "平衡喉部干度": result.equilibrium_quality_c,
                "非平衡因子N": result.nonequilibrium_factor_c,
                "计算质量流量_kg_s": result.m_flow,
                "计算误差_kg_s": result.m_flow - experiment_flow,
            }
        )

    if len(valid_times) < 2:
        raise RuntimeError("CFT-24时间序列中没有足够的严格过冷液体入口点")

    score_time = np.asarray(valid_times)
    score_measured = np.asarray(valid_measured)
    score_calculated = np.asarray(valid_calculated)
    score_subcooling = np.asarray(valid_subcooling)
    direct_metrics = 计算指标(score_measured, score_calculated, score_time)

    # 5 K 仅用于诊断拆分，不是 HF 公式的流态切换阈值。这样可以看清主要误差
    # 是来自充分过冷区，还是来自数字化温度已非常接近饱和线的最后几个点。
    clear_mask = score_subcooling >= 5.0
    near_saturation_mask = ~clear_mask
    clear_metrics = 计算指标(
        score_measured[clear_mask],
        score_calculated[clear_mask],
        score_time[clear_mask],
    )
    near_saturation_metrics = 计算指标(
        score_measured[near_saturation_mask],
        score_calculated[near_saturation_mask],
        score_time[near_saturation_mask],
    )

    # 仅给出单参数最小二乘值作为后续判断依据，不把它当作独立验证结果。
    fitted_cd = float(
        np.dot(score_calculated, score_measured)
        / np.dot(score_calculated, score_calculated)
    )
    fitted_metrics = 计算指标(
        score_measured, fitted_cd * score_calculated, score_time
    )

    summary = {
        "试验": "Marviken CFT-24",
        "验证模型": "RELAP5公开Henry--Fauske过冷液体入口分支",
        "公式依据": "NUREG/IA-0457式(5)，N=min(1,x_eq/CNE)",
        "参数": {"CNE": 0.14, "Cd": 1.0},
        "几何": {"直径_m": diameter, "长度_m": 0.166, "L_D": 0.3},
        "全时间网格": [float(times[0]), float(times[-1]), int(len(times))],
        "严格过冷有效时间范围_s": [
            float(score_time[0]),
            float(score_time[-1]),
        ],
        "严格过冷有效点数": int(len(score_time)),
        "不适用点数": int(len(times) - len(score_time)),
        "默认参数直接验证指标": direct_metrics,
        "诊断拆分_明确过冷_过冷度至少5K": {
            "时间范围_s": [
                float(score_time[clear_mask][0]),
                float(score_time[clear_mask][-1]),
            ],
            "点数": int(np.count_nonzero(clear_mask)),
            "指标": clear_metrics,
        },
        "诊断拆分_近饱和_过冷度不足5K": {
            "时间范围_s": [
                float(score_time[near_saturation_mask][0]),
                float(score_time[near_saturation_mask][-1]),
            ],
            "点数": int(np.count_nonzero(near_saturation_mask)),
            "指标": near_saturation_metrics,
        },
        "诊断用最小二乘Cd_不是独立验证": fitted_cd,
        "诊断用拟合Cd指标": fitted_metrics,
        "结论口径": (
            "只评价严格过冷入口阶段；饱和及两相阶段等待一般式实现，"
            "不得用本结果宣称完整CFT-24全程验证"
        ),
    }

    写入表格(args.output / "CFT24_RELAP_HF过冷分支逐点结果.csv", rows)
    (args.output / "CFT24_RELAP_HF过冷分支验证总结.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    plt.rcParams["font.sans-serif"] = [
        "Microsoft YaHei",
        "SimHei",
        "Arial Unicode MS",
        "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False
    figure, axis = plt.subplots(figsize=(10.5, 6.2))
    axis.plot(times, measured_flow, color="0.65", linewidth=2.0, label="CFT-24实测（全程）")
    axis.plot(
        score_time,
        score_measured,
        color="black",
        linewidth=2.8,
        label="实测（过冷分支有效区间）",
    )
    axis.plot(
        score_time,
        score_calculated,
        color="#0072B2",
        linewidth=2.4,
        label="公开HF公式：CNE=0.14，Cd=1.0",
    )
    axis.axvline(
        score_time[-1],
        color="0.35",
        linestyle="--",
        linewidth=1.2,
        label="当前过冷分支验证终点",
    )
    near_start = float(score_time[near_saturation_mask][0])
    axis.axvspan(
        near_start,
        float(score_time[-1]),
        color="#E69F00",
        alpha=0.10,
        label="近饱和诊断区（过冷度<5 K）",
    )
    axis.set_title("Marviken CFT-24：RELAP5公开HF过冷入口分支验证")
    axis.set_xlabel("试验时间 (s)")
    axis.set_ylabel("质量流量 (kg/s)")
    axis.grid(True, alpha=0.25)
    axis.legend(frameon=False)
    figure.tight_layout()
    figure.savefig(
        args.output / "CFT24_RELAP_HF过冷分支对比.png", dpi=220
    )
    plt.close(figure)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
