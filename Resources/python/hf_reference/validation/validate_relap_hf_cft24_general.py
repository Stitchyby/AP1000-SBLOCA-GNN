"""用 CFT-24 全程数据检查 HF 过冷与一般两相分支的组合结果。"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import matplotlib

# 批处理验证固定使用无界面的 PNG 后端。
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from iapws import IAPWS97

from hf_reference import (
    RELAPHFConfig,
    RELAPHenryFauskeSubcooledSolver,
    RELAPHenryFauskeTwoPhaseSolver,
)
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


def 计算组合曲线(
    *,
    pressures: np.ndarray,
    enthalpies: np.ndarray,
    backpressure: float,
    diameter: float,
    cne_subcooled: float,
    cne_two_phase: float,
    transition_quality_width: float | None = None,
) -> tuple[np.ndarray, list[str], list[float], list[float]]:
    """按入口状态选择公式，并可在饱和线前连续过渡 CNE。

    ``transition_quality_width`` 为 ``None`` 时，严格使用传入的两个固定值；这
    适合固定 CNE 对照，也能复现分状态硬切换。给定正值时，以入口焓定义有符号
    平衡干度 ``(h-hf)/(hg-hf)``，在 ``[-width, 0]`` 内用五次 smoothstep 对
    ``log(CNE)`` 插值。这样饱和线上已经达到两相 CNE，同时 CNE 及其一、二阶
    变化均连续。该连续化是工程处理，不冒充 RELAP5 内置自动切换。
    """
    if transition_quality_width is not None and transition_quality_width <= 0.0:
        raise ValueError("CNE 连续过渡宽度必须大于 0")
    config = RELAPHFConfig(
        nonequilibrium_constant=cne_subcooled,
        two_phase_nonequilibrium_constant=cne_two_phase,
        discharge_coefficient=1.0,
        scan_points=180,
        derivative_step_fraction=1.0e-4,
    )
    subcooled_solver = RELAPHenryFauskeSubcooledSolver(config)
    two_phase_solver = RELAPHenryFauskeTwoPhaseSolver(config)
    flow: list[float] = []
    branches: list[str] = []
    inlet_qualities: list[float] = []
    effective_cnes: list[float] = []

    for pressure, enthalpy in zip(pressures, enthalpies):
        liquid = IAPWS97(P=float(pressure) * 1.0e-6, x=0)
        vapor = IAPWS97(P=float(pressure) * 1.0e-6, x=1)
        h_f = float(liquid.h) * 1.0e3
        h_g = float(vapor.h) * 1.0e3
        signed_quality = (float(enthalpy) - h_f) / (h_g - h_f)

        point_subcooled_solver = subcooled_solver
        point_two_phase_solver = two_phase_solver
        if transition_quality_width is None:
            effective_cne = (
                cne_subcooled if signed_quality < 0.0 else cne_two_phase
            )
        else:
            if signed_quality <= -transition_quality_width:
                effective_cne = cne_subcooled
            elif signed_quality >= 0.0:
                effective_cne = cne_two_phase
            else:
                u = (signed_quality + transition_quality_width) / transition_quality_width
                weight = u**3 * (10.0 + u * (-15.0 + 6.0 * u))
                effective_cne = math.exp(
                    (1.0 - weight) * math.log(cne_subcooled)
                    + weight * math.log(cne_two_phase)
                )
            point_config = RELAPHFConfig(
                nonequilibrium_constant=effective_cne,
                two_phase_nonequilibrium_constant=effective_cne,
                discharge_coefficient=1.0,
                scan_points=180,
                derivative_step_fraction=1.0e-4,
            )
            point_subcooled_solver = RELAPHenryFauskeSubcooledSolver(point_config)
            point_two_phase_solver = RELAPHenryFauskeTwoPhaseSolver(point_config)

        if enthalpy < h_f - config.saturation_enthalpy_margin:
            result = point_subcooled_solver.solve(
                float(pressure), float(enthalpy), backpressure, diameter
            )
            branches.append("过冷式(5)")
            inlet_qualities.append(0.0)
        else:
            result = point_two_phase_solver.solve(
                float(pressure), float(enthalpy), backpressure, diameter
            )
            branches.append("一般两相式(4)")
            inlet_qualities.append(float(result.inlet_quality))
        flow.append(float(result.m_flow))
        effective_cnes.append(effective_cne)
    return np.asarray(flow), branches, inlet_qualities, effective_cnes


def main() -> int:
    parser = argparse.ArgumentParser(description="验证HF一般两相入口公式")
    parser.add_argument(
        "--references",
        type=Path,
        default=Path("AP1000_test/HF_validation/references"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(
            "AP1000_test/HF_validation/CFT24_RELAP_HF_general_validation"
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

    times = np.arange(2.0, 54.0 + 1.0e-9, 1.0)
    pressures = np.interp(times, pressure_time, pressure_values)
    temperatures = np.interp(times, temperature_time, temperature_values)
    measured_flow = np.interp(times, flow_time, flow_values)
    qualities = np.interp(times, quality_time, quality_values)

    enthalpies: list[float] = []
    enthalpy_sources: list[str] = []
    saturation_temperatures: list[float] = []
    for pressure, temperature, quality in zip(pressures, temperatures, qualities):
        enthalpy, source, saturation_temperature = 根据边界条件求比焓(
            float(pressure), float(temperature), float(quality)
        )
        enthalpies.append(enthalpy)
        enthalpy_sources.append(source)
        saturation_temperatures.append(saturation_temperature)
    enthalpy_array = np.asarray(enthalpies)

    diameter = 0.500
    backpressure = 101325.0
    flow_cne014, branches, inlet_qualities, _ = 计算组合曲线(
        pressures=pressures,
        enthalpies=enthalpy_array,
        backpressure=backpressure,
        diameter=diameter,
        cne_subcooled=0.14,
        cne_two_phase=0.14,
    )
    flow_cne001, _, _, _ = 计算组合曲线(
        pressures=pressures,
        enthalpies=enthalpy_array,
        backpressure=backpressure,
        diameter=diameter,
        cne_subcooled=0.01,
        cne_two_phase=0.01,
    )
    flow_hard_switch, _, _, hard_switch_cnes = 计算组合曲线(
        pressures=pressures,
        enthalpies=enthalpy_array,
        backpressure=backpressure,
        diameter=diameter,
        cne_subcooled=0.14,
        cne_two_phase=0.01,
    )
    # CFT-24宽度敏感性显示0.01仍有较陡的逐点变化，0.05又会过早降低流量。
    # 0.02作为兼顾误差和平滑性的临时工程值；最终值仍需其他试验交叉验证。
    transition_quality_width = 0.02
    flow_smooth_transition, _, _, smooth_cnes = 计算组合曲线(
        pressures=pressures,
        enthalpies=enthalpy_array,
        backpressure=backpressure,
        diameter=diameter,
        cne_subcooled=0.14,
        cne_two_phase=0.01,
        transition_quality_width=transition_quality_width,
    )

    rows: list[dict] = []
    for values in zip(
        times,
        pressures,
        temperatures,
        saturation_temperatures,
        qualities,
        enthalpies,
        enthalpy_sources,
        inlet_qualities,
        branches,
        measured_flow,
        flow_cne014,
        flow_cne001,
        flow_hard_switch,
        flow_smooth_transition,
        hard_switch_cnes,
        smooth_cnes,
    ):
        (
            time_s,
            pressure,
            temperature,
            saturation_temperature,
            digitized_quality,
            enthalpy,
            enthalpy_source,
            inlet_quality,
            branch,
            measured,
            calculated_014,
            calculated_001,
            calculated_hard_switch,
            calculated_smooth_transition,
            hard_switch_cne,
            smooth_cne,
        ) = values
        rows.append(
            {
                "时间_s": time_s,
                "实测压力_Pa": pressure,
                "实测温度_K": temperature,
                "饱和温度_K": saturation_temperature,
                "图4.28入口静态干度": digitized_quality,
                "入口比焓_J_kg": enthalpy,
                "比焓处理方式": enthalpy_source,
                "HF入口干度": inlet_quality,
                "使用分支": branch,
                "实测质量流量_kg_s": measured,
                "CNE_0.14计算流量_kg_s": calculated_014,
                "CNE_0.01计算流量_kg_s": calculated_001,
                "分状态硬切换CNE计算流量_kg_s": calculated_hard_switch,
                "连续过渡CNE计算流量_kg_s": calculated_smooth_transition,
                "分状态硬切换CNE": hard_switch_cne,
                "连续过渡CNE": smooth_cne,
                "CNE_0.14误差_kg_s": calculated_014 - measured,
                "CNE_0.01误差_kg_s": calculated_001 - measured,
                "分状态硬切换CNE误差_kg_s": calculated_hard_switch - measured,
                "连续过渡CNE误差_kg_s": calculated_smooth_transition - measured,
            }
        )

    early = times <= 25.0
    later = times >= 26.0
    summary = {
        "试验": "Marviken CFT-24",
        "模型": "公开HF过冷式(5)+一般两相式(4)",
        "评分时间_s": [2.0, 54.0],
        "早期实测峰值": {
            "说明": "取原始数字化流量0至5秒范围；该阶段不参与HF评分",
            "峰值时间_s": float(
                flow_time[(flow_time >= 0.0) & (flow_time <= 5.0)][
                    np.argmax(flow_values[(flow_time >= 0.0) & (flow_time <= 5.0)])
                ]
            ),
            "峰值流量_kg_s": float(
                np.max(flow_values[(flow_time >= 0.0) & (flow_time <= 5.0)])
            ),
            "不评分原因": (
                "压力数字化曲线约1.34秒才开始，且零维HF不包含试验阀门开启、"
                "流体惯性和传播延迟"
            ),
        },
        "几何": {"直径_m": diameter, "长度_m": 0.166, "L_D": 0.3},
        "CNE_0.14全程指标": 计算指标(measured_flow, flow_cne014, times),
        "CNE_0.01全程指标": 计算指标(measured_flow, flow_cne001, times),
        "分状态硬切换CNE全程指标_仅诊断": 计算指标(
            measured_flow, flow_hard_switch, times
        ),
        "连续过渡CNE全程指标_工程敏感性": 计算指标(
            measured_flow, flow_smooth_transition, times
        ),
        "连续过渡设置": {
            "有符号平衡干度区间": [-transition_quality_width, 0.0],
            "过冷侧CNE": 0.14,
            "饱和及两相侧CNE": 0.01,
            "插值": "五次smoothstep对log(CNE)插值",
        },
        "CNE_0.14过冷及近饱和_2至25s": 计算指标(
            measured_flow[early], flow_cne014[early], times[early]
        ),
        "CNE_0.14饱和及两相_26至54s": 计算指标(
            measured_flow[later], flow_cne014[later], times[later]
        ),
        "CNE_0.01饱和及两相_26至54s": 计算指标(
            measured_flow[later], flow_cne001[later], times[later]
        ),
        "说明": (
            "固定CNE=0.01仅用于公开敏感性对照。NUREG/IA-0186分别给出过冷"
            "与饱和吹放的经验推荐值，但RELAP5不会在一次瞬态中自动硬切参数。"
            "硬切换曲线仅用于解释台阶来源；连续过渡曲线是显式标注的工程敏感性方案。"
        ),
    }
    写入表格(args.output / "CFT24_HF一般式逐点结果.csv", rows)
    (args.output / "CFT24_HF一般式验证总结.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    plt.rcParams["font.sans-serif"] = [
        "Microsoft YaHei",
        "SimHei",
        "Arial Unicode MS",
        "DejaVu Sans",
    ]
    plt.rcParams["axes.unicode_minus"] = False
    figure, axis = plt.subplots(figsize=(10.8, 6.3))
    axis.plot(
        times,
        measured_flow,
        color="black",
        linewidth=2.8,
        label="CFT-24实测",
    )
    axis.plot(
        times,
        flow_cne014,
        color="#0072B2",
        linewidth=2.2,
        label="HF组合模型：CNE=0.14",
    )
    axis.plot(
        times,
        flow_cne001,
        color="#D55E00",
        linewidth=2.0,
        linestyle="--",
        label="HF组合模型：CNE=0.01（敏感性）",
    )
    axis.plot(
        times,
        flow_smooth_transition,
        color="#009E73",
        linewidth=2.5,
        label="HF组合模型：CNE连续过渡（工程敏感性）",
    )
    first_general = next(i for i, branch in enumerate(branches) if "一般" in branch)
    axis.axvline(
        times[first_general],
        color="0.45",
        linestyle=":",
        linewidth=1.4,
        label="进入一般式(4)",
    )
    axis.set_title("Marviken CFT-24：HF过冷式与一般两相式组合验证")
    axis.set_xlabel("试验时间 (s)")
    axis.set_ylabel("质量流量 (kg/s)")
    axis.set_xlim(2.0, 54.0)
    axis.grid(True, alpha=0.25)
    axis.legend(frameon=False)
    figure.tight_layout()
    figure.savefig(args.output / "CFT24_HF一般式全程对比.png", dpi=220)
    plt.close(figure)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
