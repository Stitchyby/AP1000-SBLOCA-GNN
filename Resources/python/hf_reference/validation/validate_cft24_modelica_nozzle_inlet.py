"""用 Modelica 排放管计算的喷嘴入口状态重新诊断 CFT-24 HF 模型。

这个脚本不会标定 HF 参数。它在相同的 HF 公式、CNE、Cd 和喷嘴直径下，
并列比较压力容器底部状态与喷嘴入口状态，以分离边界位置变化带来的影响。
Modelica 排放管由实测流量驱动，因此本结果属于单向诊断，不是独立验证。
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from iapws import IAPWS97

from hf_reference import (
    RELAPHFConfig,
    RELAPHenryFauskeSubcooledSolver,
    RELAPHenryFauskeTwoPhaseSolver,
)
from hf_reference.validation.run_marviken_cft24 import 计算指标
from hf_reference.validation.validate_relap_hf_cft24_general import 计算组合曲线


def 读取模型结果(路径: Path) -> dict[str, np.ndarray]:
    data = np.genfromtxt(路径, delimiter=",", names=True, dtype=float, encoding="utf-8-sig")
    required = {
        "time_s",
        "p_bottom_pa",
        "p_nozzle_pa",
        "h_bottom_j_kg",
        "h_nozzle_j_kg",
        "x_equilibrium",
        "m_flow_kg_s",
    }
    missing = required.difference(data.dtype.names or ())
    if missing:
        raise ValueError(f"Modelica结果缺少列: {sorted(missing)}")
    result = {name: np.atleast_1d(data[name]).astype(float) for name in required}
    if not all(np.all(np.isfinite(values)) for values in result.values()):
        raise ValueError("Modelica结果包含非有限值")
    if np.any(np.diff(result["time_s"]) <= 0.0):
        raise ValueError("Modelica结果时间必须严格递增")
    # TRANSFORM FluidPort 的 m_flow 正方向指向组件内部；排出时端口值为负。
    result["measured_outflow_kg_s"] = -result["m_flow_kg_s"]
    if np.any(result["measured_outflow_kg_s"] <= 0.0):
        raise ValueError("转换后的实测排出流量必须为正")
    return result


def 有符号平衡干度(pressures: np.ndarray, enthalpies: np.ndarray) -> np.ndarray:
    values: list[float] = []
    for pressure, enthalpy in zip(pressures, enthalpies):
        liquid = IAPWS97(P=float(pressure) * 1.0e-6, x=0)
        vapor = IAPWS97(P=float(pressure) * 1.0e-6, x=1)
        values.append((float(enthalpy) * 1.0e-3 - liquid.h) / (vapor.h - liquid.h))
    return np.asarray(values)


def 主曲线数值审计(
    pressures: np.ndarray,
    enthalpies: np.ndarray,
    *,
    backpressure: float,
    diameter: float,
    transition_width: float,
) -> dict[str, object]:
    """独立逐点调用求解器，检查分支、收敛、阻塞和临界残差。"""
    signed_qualities = 有符号平衡干度(pressures, enthalpies)
    branches: list[str] = []
    flows: list[float] = []
    critical_pressures: list[float] = []
    residuals: list[float] = []
    iterations: list[int] = []
    converged: list[bool] = []
    choked: list[bool] = []
    effective_cnes: list[float] = []

    for pressure, enthalpy, quality in zip(pressures, enthalpies, signed_qualities):
        if quality <= -transition_width:
            effective_cne = 0.14
        elif quality >= 0.0:
            effective_cne = 0.01
        else:
            u = (quality + transition_width) / transition_width
            weight = u**3 * (10.0 + u * (-15.0 + 6.0 * u))
            effective_cne = math.exp(
                (1.0 - weight) * math.log(0.14) + weight * math.log(0.01)
            )
        config = RELAPHFConfig(
            nonequilibrium_constant=effective_cne,
            two_phase_nonequilibrium_constant=effective_cne,
            discharge_coefficient=1.0,
            scan_points=180,
            derivative_step_fraction=1.0e-4,
        )
        liquid = IAPWS97(P=float(pressure) * 1.0e-6, x=0)
        h_f = float(liquid.h) * 1.0e3
        if float(enthalpy) < h_f - config.saturation_enthalpy_margin:
            result = RELAPHenryFauskeSubcooledSolver(config).solve(
                float(pressure), float(enthalpy), backpressure, diameter
            )
            branches.append("过冷式(5)")
        else:
            result = RELAPHenryFauskeTwoPhaseSolver(config).solve(
                float(pressure), float(enthalpy), backpressure, diameter
            )
            branches.append("一般两相式(4)")
        flows.append(float(result.m_flow))
        critical_pressures.append(float(result.critical_pressure))
        residuals.append(float(result.critical_residual))
        iterations.append(int(result.iterations))
        converged.append(bool(result.converged))
        choked.append(bool(result.choked))
        effective_cnes.append(effective_cne)

    return {
        "flow": np.asarray(flows),
        "signed_quality": signed_qualities,
        "branch": branches,
        "effective_cne": np.asarray(effective_cnes),
        "critical_pressure": np.asarray(critical_pressures),
        "critical_residual": np.asarray(residuals),
        "iterations": np.asarray(iterations),
        "converged": np.asarray(converged),
        "choked": np.asarray(choked),
    }


def 写入逐点结果(路径: Path, rows: list[dict[str, object]]) -> None:
    with 路径.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="用Modelica喷嘴入口状态诊断CFT-24 HF")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("Marviken_CFT/results/CFT24_Modelica_nozzle_inlet.csv"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("Marviken_CFT/results/HF_nozzle_inlet_diagnostic"),
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    data = 读取模型结果(args.input)

    times = data["time_s"]
    measured = data["measured_outflow_kg_s"]
    p_bottom = data["p_bottom_pa"]
    p_nozzle = data["p_nozzle_pa"]
    h_bottom = data["h_bottom_j_kg"]
    h_nozzle = data["h_nozzle_j_kg"]
    diameter = 0.500
    backpressure = 101325.0
    transition_width = 0.02

    scenarios = {
        "固定CNE_0.14": dict(cne_subcooled=0.14, cne_two_phase=0.14),
        "固定CNE_0.01": dict(cne_subcooled=0.01, cne_two_phase=0.01),
        "分状态硬切换": dict(cne_subcooled=0.14, cne_two_phase=0.01),
    }
    curves: dict[str, dict[str, np.ndarray]] = {}
    metrics: dict[str, dict[str, dict[str, float]]] = {}
    for name, parameters in scenarios.items():
        curves[name] = {}
        metrics[name] = {}
        for location, pressures, enthalpies in (
            ("容器底部", p_bottom, h_bottom),
            ("喷嘴入口", p_nozzle, h_nozzle),
        ):
            flow, _, _, _ = 计算组合曲线(
                pressures=pressures,
                enthalpies=enthalpies,
                backpressure=backpressure,
                diameter=diameter,
                **parameters,
            )
            curves[name][location] = flow
            metrics[name][location] = 计算指标(measured, flow, times)

    main_audits = {
        "容器底部": 主曲线数值审计(
            p_bottom,
            h_bottom,
            backpressure=backpressure,
            diameter=diameter,
            transition_width=transition_width,
        ),
        "喷嘴入口": 主曲线数值审计(
            p_nozzle,
            h_nozzle,
            backpressure=backpressure,
            diameter=diameter,
            transition_width=transition_width,
        ),
    }
    for location, pressures, enthalpies in (
        ("容器底部", p_bottom, h_bottom),
        ("喷嘴入口", p_nozzle, h_nozzle),
    ):
        flow_from_existing, _, _, _ = 计算组合曲线(
            pressures=pressures,
            enthalpies=enthalpies,
            backpressure=backpressure,
            diameter=diameter,
            cne_subcooled=0.14,
            cne_two_phase=0.01,
            transition_quality_width=transition_width,
        )
        if not np.allclose(flow_from_existing, main_audits[location]["flow"], rtol=1e-12):
            raise RuntimeError(f"{location}的独立审计曲线与现有组合函数不一致")

    main_metrics = {
        location: 计算指标(measured, audit["flow"], times)
        for location, audit in main_audits.items()
    }
    rows: list[dict[str, object]] = []
    for index, time_s in enumerate(times):
        rows.append(
            {
                "时间_s": time_s,
                "实测排出流量_kg_s": measured[index],
                "容器底部压力_Pa": p_bottom[index],
                "喷嘴入口压力_Pa": p_nozzle[index],
                "容器底部比焓_J_kg": h_bottom[index],
                "喷嘴入口比焓_J_kg": h_nozzle[index],
                "容器底部有符号平衡干度": main_audits["容器底部"]["signed_quality"][index],
                "喷嘴入口有符号平衡干度": main_audits["喷嘴入口"]["signed_quality"][index],
                "容器底部HF分支": main_audits["容器底部"]["branch"][index],
                "喷嘴入口HF分支": main_audits["喷嘴入口"]["branch"][index],
                "容器底部有效CNE": main_audits["容器底部"]["effective_cne"][index],
                "喷嘴入口有效CNE": main_audits["喷嘴入口"]["effective_cne"][index],
                "容器底部HF流量_kg_s": main_audits["容器底部"]["flow"][index],
                "喷嘴入口HF流量_kg_s": main_audits["喷嘴入口"]["flow"][index],
                "喷嘴入口HF误差_kg_s": main_audits["喷嘴入口"]["flow"][index] - measured[index],
                "喷嘴入口临界压力_Pa": main_audits["喷嘴入口"]["critical_pressure"][index],
                "喷嘴入口临界残差": main_audits["喷嘴入口"]["critical_residual"][index],
                "喷嘴入口迭代次数": main_audits["喷嘴入口"]["iterations"][index],
                "喷嘴入口是否收敛": main_audits["喷嘴入口"]["converged"][index],
                "喷嘴入口是否阻塞": main_audits["喷嘴入口"]["choked"][index],
            }
        )
    写入逐点结果(args.output / "CFT24_喷嘴入口HF逐点诊断.csv", rows)

    def 审计摘要(audit: dict[str, object]) -> dict[str, object]:
        branches = audit["branch"]
        return {
            "点数": len(times),
            "收敛点数": int(np.count_nonzero(audit["converged"])),
            "阻塞点数": int(np.count_nonzero(audit["choked"])),
            "过冷分支点数": branches.count("过冷式(5)"),
            "两相分支点数": branches.count("一般两相式(4)"),
            "最大临界残差": float(np.max(audit["critical_residual"])),
            "最大迭代次数": int(np.max(audit["iterations"])),
            "首次进入两相分支时间_s": next(
                (float(t) for t, branch in zip(times, branches) if "两相" in branch), None
            ),
        }

    nozzle_nrmse = main_metrics["喷嘴入口"]["NRMSE_按实测均值归一"]
    bottom_nrmse = main_metrics["容器底部"]["NRMSE_按实测均值归一"]
    summary = {
        "试验": "Marviken CFT-24",
        "诊断性质": "单向边界转换诊断；排放管由实测流量驱动，不是独立闭环验证",
        "输入文件": str(args.input),
        "评分时间_s": [float(times[0]), float(times[-1])],
        "固定参数": {
            "喷嘴直径_m": diameter,
            "下游压力_Pa": backpressure,
            "Cd": 1.0,
            "主曲线过冷侧CNE": 0.14,
            "主曲线饱和及两相侧CNE": 0.01,
            "主曲线有符号干度过渡区间": [-transition_width, 0.0],
        },
        "主曲线_连续CNE": main_metrics,
        "固定与硬切换敏感性": metrics,
        "数值审计": {location: 审计摘要(audit) for location, audit in main_audits.items()},
        "边界位置改变的影响": {
            "NRMSE变化_喷嘴入口减容器底部": nozzle_nrmse - bottom_nrmse,
            "喷嘴入口相对容器底部HF流量平均变化": float(
                np.mean(main_audits["喷嘴入口"]["flow"] - main_audits["容器底部"]["flow"])
                / np.mean(main_audits["容器底部"]["flow"])
            ),
            "喷嘴入口是否改善NRMSE": bool(nozzle_nrmse < bottom_nrmse),
        },
        "判读": (
            "若所有点收敛、临界残差很小且均为阻塞流，说明当前Python实现对这组输入在数值上自洽；"
            "预测误差是否改善则用于判断原容器底部边界是否造成误差补偿，不能单独证明HF物理公式正确。"
        ),
    }
    (args.output / "CFT24_喷嘴入口HF诊断总结.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    figure, axes = plt.subplots(2, 1, figsize=(10.8, 9.0), sharex=True)
    axes[0].plot(times, measured, color="black", linewidth=2.6, label="CFT-24实测")
    axes[0].plot(
        times, main_audits["容器底部"]["flow"], color="#0072B2", linewidth=2.0,
        label="HF：容器底部状态",
    )
    axes[0].plot(
        times, main_audits["喷嘴入口"]["flow"], color="#D55E00", linewidth=2.2,
        label="HF：Modelica喷嘴入口状态",
    )
    axes[0].set_ylabel("质量流量 (kg/s)")
    axes[0].set_title("CFT-24：上游状态位置对HF预测的影响（参数保持不变）")
    axes[0].grid(True, alpha=0.25)
    axes[0].legend(frameon=False)
    axes[1].plot(times, 100.0 * main_audits["容器底部"]["signed_quality"], label="容器底部")
    axes[1].plot(times, 100.0 * main_audits["喷嘴入口"]["signed_quality"], label="喷嘴入口")
    axes[1].axhline(0.0, color="black", linewidth=1.0, linestyle=":")
    axes[1].set_xlabel("试验时间 (s)")
    axes[1].set_ylabel("有符号平衡干度 (%)")
    axes[1].grid(True, alpha=0.25)
    axes[1].legend(frameon=False)
    figure.tight_layout()
    figure.savefig(args.output / "CFT24_喷嘴入口与容器底部HF对比.png", dpi=220)
    plt.close(figure)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
