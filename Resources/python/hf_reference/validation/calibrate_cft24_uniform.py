"""在CFT-24完整时间序列上统一搜索C_ne和Cd。

这里校准的是当前Henry--Fauske型简化模型，不把所得C_ne解释为RELAP5内部CNE。
"""

from __future__ import annotations

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
import json
import math
import os
from pathlib import Path

import numpy as np

from hf_reference import HFConfig, HenryFauskeSolver


C_NE候选值 = [
    0.005, 0.008, 0.012, 0.018, 0.025, 0.030, 0.035,
    0.040, 0.050, 0.070, 0.100, 0.140, 0.200, 0.300,
]
CD下限 = 0.70
CD上限 = 1.10


def 读取边界状态(路径: Path) -> list[tuple[float, float, float, float]]:
    """读取时间、压力、入口比焓和实测质量流量。"""
    with 路径.open("r", encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    return [
        (
            float(row["时间_s"]),
            float(row["实测压力_Pa"]),
            float(row["入口比焓_J_kg"]),
            float(row["实测质量流量_kg_s"]),
        )
        for row in rows
    ]


def 计算指标(时间: np.ndarray, 实测: np.ndarray, 计算: np.ndarray) -> dict[str, float]:
    error = 计算 - 实测
    rmse = float(np.sqrt(np.mean(error**2)))
    measured_mean = float(np.mean(实测))
    measured_mass = float(np.trapezoid(实测, 时间))
    calculated_mass = float(np.trapezoid(计算, 时间))
    return {
        "均方根误差_kg_s": rmse,
        "NRMSE_按实测均值归一": rmse / measured_mean,
        "平均相对偏差": float(np.mean(error) / measured_mean),
        "平均绝对相对误差": float(np.mean(np.abs(error) / 实测)),
        "累计排放质量相对误差": (calculated_mass - measured_mass) / measured_mass,
    }


def 计算一个CNE(任务: tuple[float, list[tuple[float, float, float, float]], int, int]) -> dict:
    """计算一个C_ne候选值，并解析求出受约束的最小二乘Cd。"""
    c_ne, states, quadrature_order, scan_points = 任务
    solver = HenryFauskeSolver(
        HFConfig(
            nonequilibrium_constant=c_ne,
            discharge_coefficient=1.0,
            quadrature_order=quadrature_order,
            scan_points=scan_points,
        )
    )
    ideal = np.asarray(
        [solver.solve(pressure, enthalpy, 101325.0, 0.500).m_flow for _, pressure, enthalpy, _ in states]
    )
    measured = np.asarray([row[3] for row in states])
    time_values = np.asarray([row[0] for row in states])
    cd_unbounded = float(np.dot(ideal, measured) / np.dot(ideal, ideal))
    cd = min(CD上限, max(CD下限, cd_unbounded))
    calculated = cd * ideal
    return {
        "C_ne": c_ne,
        "Cd_无约束最小二乘值": cd_unbounded,
        "Cd_采用值": cd,
        "Cd是否触及边界": not math.isclose(cd, cd_unbounded, rel_tol=0.0, abs_tol=1.0e-14),
        **计算指标(time_values, measured, calculated),
    }


def 写入表格(路径: Path, rows: list[dict]) -> None:
    with 路径.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="CFT-24统一参数搜索")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("AP1000_test/HF_validation/CFT24_results/CFT24逐点验证结果.csv"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("AP1000_test/HF_validation/CFT24_uniform_calibration"),
    )
    parser.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1))
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    states = 读取边界状态(args.input)

    # 第一级用每3秒一个点筛选参数邻域；第二级只对最优邻域使用完整53点。
    # 最终报告只采用第二级完整时间序列结果。
    coarse_states = states[::3]
    if coarse_states[-1][0] != states[-1][0]:
        coarse_states.append(states[-1])
    tasks = [(value, coarse_states, 12, 18) for value in C_NE候选值]
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        coarse_results = list(executor.map(计算一个CNE, tasks))
    coarse_results.sort(key=lambda row: row["C_ne"])
    coarse_best = min(coarse_results, key=lambda row: row["NRMSE_按实测均值归一"])

    best_index = C_NE候选值.index(coarse_best["C_ne"])
    left = max(0, best_index - 2)
    right = min(len(C_NE候选值), best_index + 3)
    refined_values = C_NE候选值[left:right]
    refined_tasks = [(value, states, 16, 24) for value in refined_values]
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        results = list(executor.map(计算一个CNE, refined_tasks))
    results.sort(key=lambda row: row["C_ne"])
    best = min(results, key=lambda row: row["NRMSE_按实测均值归一"])

    写入表格(args.output / "第一级粗搜索结果.csv", coarse_results)
    写入表格(args.output / "统一参数搜索结果.csv", results)
    summary = {
        "模型说明": "当前Henry--Fauske型简化零维模型，不等同于RELAP5完整公式",
        "训练数据": "Marviken CFT-24，2至54秒，完整53个时间点",
        "C_ne搜索范围": [min(C_NE候选值), max(C_NE候选值)],
        "第一级粗搜索时间点数": len(coarse_states),
        "第二级完整搜索C_ne候选": refined_values,
        "Cd约束范围": [CD下限, CD上限],
        "目标函数": "按实测平均质量流量归一的RMSE",
        "最优候选": best,
        "是否达到原预验收NRMSE限值": best["NRMSE_按实测均值归一"] <= 0.15,
        "是否达到原累计质量限值": abs(best["累计排放质量相对误差"]) <= 0.10,
        "结果性质": "校准误差，不是独立验证误差",
    }
    (args.output / "统一参数搜索总结.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
