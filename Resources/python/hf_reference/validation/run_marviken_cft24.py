"""使用NUREG/IA-0186的CFT-24数据验证零维Henry--Fauske求解器。"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
from iapws import IAPWS97

from hf_reference import HFConfig, HenryFauskeSolver


def 读取无表头曲线(路径: Path) -> tuple[np.ndarray, np.ndarray]:
    """读取用户数字化的两列CSV，并按时间排序、合并完全重复的时间。"""
    data = np.loadtxt(路径, delimiter=",")
    if data.ndim != 2 or data.shape[1] != 2:
        raise ValueError(f"{路径.name}必须恰好包含时间和值两列")
    order = np.argsort(data[:, 0], kind="stable")
    time_values = data[order, 0]
    curve_values = data[order, 1]

    unique_time, inverse = np.unique(time_values, return_inverse=True)
    sums = np.zeros_like(unique_time)
    counts = np.zeros_like(unique_time)
    np.add.at(sums, inverse, curve_values)
    np.add.at(counts, inverse, 1.0)
    return unique_time, sums / counts


def 读取干度曲线(路径: Path) -> tuple[np.ndarray, np.ndarray]:
    """读取经原图核对后的图4.28静态干度数据。"""
    time_values: list[float] = []
    quality_values: list[float] = []
    with 路径.open("r", encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            time_values.append(float(row["time_s"]))
            quality_values.append(float(row["static_quality"]))
    return np.asarray(time_values), np.asarray(quality_values)


def 根据边界条件求比焓(压力: float, 温度: float, 静态干度: float) -> tuple[float, str, float]:
    """把实测压力、温度和静态干度转换成求解器需要的入口比焓。

    图4.28在约50秒以前与零轴重合。此阶段如果数字化的温度因线宽误差略高于
    饱和温度，仍按饱和液体处理，避免把液体错误识别成蒸汽。
    """
    pressure_mpa = 压力 * 1.0e-6
    saturated_liquid = IAPWS97(P=pressure_mpa, x=0)
    saturated_vapor = IAPWS97(P=pressure_mpa, x=1)
    saturation_temperature = saturated_liquid.T

    if 静态干度 > 0.0:
        enthalpy = (
            (1.0 - 静态干度) * saturated_liquid.h
            + 静态干度 * saturated_vapor.h
        ) * 1.0e3
        return enthalpy, "由实测静态干度重构两相比焓", saturation_temperature

    if 温度 < saturation_temperature - 0.25:
        enthalpy = IAPWS97(P=pressure_mpa, T=温度).h * 1.0e3
        return enthalpy, "由实测压力和温度计算过冷液体比焓", saturation_temperature

    return saturated_liquid.h * 1.0e3, "静态干度为0，按饱和液体处理", saturation_temperature


def 计算指标(实测: np.ndarray, 计算: np.ndarray, 时间: np.ndarray) -> dict[str, float]:
    """计算预先规定的质量流量误差指标。"""
    error = 计算 - 实测
    rmse = float(np.sqrt(np.mean(error**2)))
    measured_mean = float(np.mean(实测))
    measured_range = float(np.max(实测) - np.min(实测))
    measured_mass = float(np.trapezoid(实测, 时间))
    calculated_mass = float(np.trapezoid(计算, 时间))
    return {
        "均方根误差_kg_s": rmse,
        "NRMSE_按实测均值归一": rmse / measured_mean,
        "NRMSE_按实测极差归一": rmse / measured_range,
        "平均偏差_kg_s": float(np.mean(error)),
        "平均相对偏差": float(np.mean(error) / measured_mean),
        "平均绝对相对误差": float(np.mean(np.abs(error) / 实测)),
        "峰值相对误差": float((np.max(计算) - np.max(实测)) / np.max(实测)),
        "实测累计排放质量_kg": measured_mass,
        "计算累计排放质量_kg": calculated_mass,
        "累计排放质量相对误差": (calculated_mass - measured_mass) / measured_mass,
    }


def 写入逐点结果(路径: Path, rows: list[dict]) -> None:
    路径.parent.mkdir(parents=True, exist_ok=True)
    with 路径.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="执行Marviken CFT-24独立验证")
    parser.add_argument(
        "--references",
        type=Path,
        default=Path("AP1000_test/HF_validation/references"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("AP1000_test/HF_validation/CFT24_results"),
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    pressure_time, pressure_values = 读取无表头曲线(args.references / "CFT24压力.csv")
    temperature_time, temperature_values = 读取无表头曲线(args.references / "CFT24温度.csv")
    flow_time, flow_values = 读取无表头曲线(args.references / "CFT24流量.csv")
    quality_time, quality_values = 读取干度曲线(args.references / "CFT24干度_处理.csv")

    # 表4.1规定CFT-24持续54秒；2秒以前是阀门开启和曲线尖峰阶段，且压力曲线
    # 没有完整覆盖0到1.34秒，故主评分采用2到54秒、间隔1秒的统一时间网格。
    calculation_time = np.arange(2.0, 54.0 + 1.0e-9, 1.0)
    pressures = np.interp(calculation_time, pressure_time, pressure_values)
    temperatures = np.interp(calculation_time, temperature_time, temperature_values)
    measured_flow = np.interp(calculation_time, flow_time, flow_values)
    qualities = np.interp(calculation_time, quality_time, quality_values)

    solver = HenryFauskeSolver(
        HFConfig(
            nonequilibrium_constant=0.14,
            discharge_coefficient=1.0,
            quadrature_order=24,
            scan_points=36,
        )
    )
    diameter = 0.500
    backpressure = 101325.0
    rows: list[dict] = []
    ideal_flow_values: list[float] = []

    for time_s, pressure, temperature, quality, experiment_flow in zip(
        calculation_time, pressures, temperatures, qualities, measured_flow
    ):
        enthalpy, enthalpy_source, saturation_temperature = 根据边界条件求比焓(
            float(pressure), float(temperature), float(quality)
        )
        result = solver.solve(float(pressure), enthalpy, backpressure, diameter)
        ideal_flow_values.append(result.m_flow)
        rows.append(
            {
                "时间_s": time_s,
                "实测压力_Pa": pressure,
                "实测温度_K": temperature,
                "饱和温度_K": saturation_temperature,
                "图4.28入口静态干度": quality,
                "入口比焓_J_kg": enthalpy,
                "比焓处理方式": enthalpy_source,
                "临界压力_Pa": result.critical_pressure,
                "喉部实际干度": result.xc,
                "是否阻塞": result.choked,
                "实测质量流量_kg_s": experiment_flow,
                "Cd等于1计算质量流量_kg_s": result.m_flow,
            }
        )

    ideal_flow = np.asarray(ideal_flow_values)
    # 最小二乘排放系数只作为CFT-24校准候选；独立验证结论仍以Cd=1直接预测为准。
    fitted_cd = float(np.dot(ideal_flow, measured_flow) / np.dot(ideal_flow, ideal_flow))
    fitted_flow = fitted_cd * ideal_flow
    for row, calculated in zip(rows, fitted_flow):
        row["拟合Cd计算质量流量_kg_s"] = calculated
        row["Cd等于1误差_kg_s"] = row["Cd等于1计算质量流量_kg_s"] - row["实测质量流量_kg_s"]
        row["拟合Cd误差_kg_s"] = calculated - row["实测质量流量_kg_s"]

    direct_metrics = 计算指标(measured_flow, ideal_flow, calculation_time)
    fitted_metrics = 计算指标(measured_flow, fitted_flow, calculation_time)
    summary = {
        "试验": "Marviken CFT-24",
        "试验几何": {"直径_m": diameter, "长度_m": 0.166, "L_D": 0.3},
        "主评分时间_s": [2.0, 54.0],
        "模型参数": {"C_ne": 0.14, "直接预测_Cd": 1.0},
        "图4.28处理": "0至50秒曲线与横轴重合，静态干度取0；50至54秒按曲线数字化",
        "Cd等于1直接预测指标": direct_metrics,
        "CFT24最小二乘拟合Cd_仅作候选": fitted_cd,
        "拟合Cd指标_非独立验证": fitted_metrics,
        "预验收限值": {"NRMSE_按实测均值归一": 0.15, "累计排放质量相对误差绝对值": 0.10},
        "Cd等于1是否通过预验收": bool(
            direct_metrics["NRMSE_按实测均值归一"] <= 0.15
            and abs(direct_metrics["累计排放质量相对误差"]) <= 0.10
        ),
    }
    写入逐点结果(args.output / "CFT24逐点验证结果.csv", rows)
    (args.output / "CFT24验证总结.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
