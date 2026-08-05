"""使用论文公开曲线对AP1000两英寸破口流量进行趋势级验证。

注意：论文压力是系统/稳压器压力，不是破口上游局部压力。因此本程序用于
检查数量级、总体走势和主要转折，不把误差指标解释成严格的局部临界流验证精度。
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path("tmp/matplotlib").resolve()))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

# 允许用户直接从仓库根目录运行本文件，无需额外设置PYTHONPATH。
PYTHON_ROOT = Path(__file__).resolve().parents[2]
if str(PYTHON_ROOT) not in sys.path:
    sys.path.insert(0, str(PYTHON_ROOT))

from hf_reference import HFConfig, HenryFauskeSolver


def 读取验证数据(path: Path, time_step_s: float, max_time_s: float) -> list[dict[str, str]]:
    """读取统一数据，并按指定时间间隔抽取计算点。"""
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        all_rows = list(csv.DictReader(file))
    if not all_rows:
        raise ValueError("验证输入CSV为空")

    selected: list[dict[str, str]] = []
    next_time = 0.0
    for row in all_rows:
        current_time = float(row["time_s"])
        if current_time > max_time_s + 1.0e-9:
            break
        if current_time + 1.0e-9 >= next_time:
            selected.append(row)
            next_time += time_step_s
    return selected


def 计算误差指标(time_s: np.ndarray, paper: np.ndarray, model: np.ndarray) -> dict[str, float]:
    error = model - paper
    rmse = float(np.sqrt(np.mean(error**2)))
    mean_paper = float(np.mean(paper))
    correlation = float(np.corrcoef(paper, model)[0, 1])
    paper_mass = float(np.trapezoid(paper, time_s))
    model_mass = float(np.trapezoid(model, time_s))
    return {
        "均方根误差_kg_s": rmse,
        "按论文平均流量归一化NRMSE": rmse / mean_paper,
        "平均偏差_kg_s": float(np.mean(error)),
        "平均绝对误差_kg_s": float(np.mean(np.abs(error))),
        "趋势相关系数": correlation,
        "论文累计排放质量_kg": paper_mass,
        "模型累计排放质量_kg": model_mass,
        "累计排放质量相对偏差": (model_mass - paper_mass) / paper_mass,
    }


def 计算分阶段指标(time_s: np.ndarray, paper: np.ndarray, model: np.ndarray) -> list[dict[str, object]]:
    """按论文曲线的主要物理转折划分阶段。"""
    stages = [
        ("早期降压", 0.0, 650.0),
        ("第一次空泡波动", 650.0, 800.0),
        ("CMT冷水到达后的高流量段", 800.0, 1050.0),
        ("ADS开启快速降压段", 1050.0, 1200.0),
        ("低压汽相排放段", 1200.0, 1900.0),
    ]
    results: list[dict[str, object]] = []
    for name, start, end in stages:
        mask = (time_s >= start) & (time_s <= end)
        metrics = 计算误差指标(time_s[mask], paper[mask], model[mask])
        results.append(
            {
                "阶段": name,
                "起始时间_s": start,
                "终止时间_s": end,
                "论文平均流量_kg_s": float(np.mean(paper[mask])),
                "模型平均流量_kg_s": float(np.mean(model[mask])),
                **metrics,
            }
        )
    return results


def 设置中文字体() -> None:
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False


def 绘制验证图(path: Path, rows: list[dict[str, object]], summary: dict[str, object]) -> None:
    设置中文字体()
    time_s = np.asarray([float(row["time_s"]) for row in rows])
    paper = np.asarray([float(row["paper_RELAP5_break_flow_kg_s"]) for row in rows])
    model = np.asarray([float(row["model_break_flow_kg_s"]) for row in rows])
    pressure = np.asarray([float(row["upstream_pressure_MPa"]) for row in rows])
    temperature = np.asarray([float(row["break_temperature_K"]) for row in rows])
    void = np.asarray([float(row["break_void_fraction"]) for row in rows])

    fig, axes = plt.subplots(2, 2, figsize=(14, 9), sharex=True)
    ax = axes[0, 0]
    ax.plot(time_s, paper, color="#202124", linewidth=2.2, label="论文RELAP5")
    ax.plot(time_s, model, color="#007C91", linewidth=2.0, label="本模型固定参数预测")
    ax.set_ylabel("破口质量流量（kg/s）")
    ax.set_title("质量流量直接对比")
    ax.legend()

    ax = axes[0, 1]
    paper_norm = paper / max(float(np.max(paper)), 1.0e-12)
    model_norm = model / max(float(np.max(model)), 1.0e-12)
    ax.plot(time_s, paper_norm, color="#202124", linewidth=2.2, label="论文归一化")
    ax.plot(time_s, model_norm, color="#007C91", linewidth=2.0, label="模型归一化")
    ax.set_ylabel("峰值归一化流量（-）")
    ax.set_title(f"趋势形状对比，相关系数={summary['总体指标']['趋势相关系数']:.3f}")
    ax.legend()

    ax = axes[1, 0]
    ax.axhline(0.0, color="#667085", linewidth=0.8)
    ax.plot(time_s, model - paper, color="#B54708", linewidth=1.8)
    ax.set_ylabel("模型－论文（kg/s）")
    ax.set_xlabel("时间（s）")
    ax.set_title("逐时流量偏差")

    ax = axes[1, 1]
    line_pressure = ax.plot(time_s, pressure, color="#175CD3", linewidth=1.8, label="系统压力")[0]
    ax.set_ylabel("压力（MPa）", color="#175CD3")
    ax.tick_params(axis="y", labelcolor="#175CD3")
    ax.set_xlabel("时间（s）")
    ax2 = ax.twinx()
    line_void = ax2.plot(time_s, void, color="#039855", linewidth=1.7, label="破口空泡份额")[0]
    ax2.set_ylabel("空泡份额（-）", color="#039855")
    ax2.tick_params(axis="y", labelcolor="#039855")
    ax2.set_ylim(-0.05, 1.05)
    ax.set_title("用于重构边界的压力与空泡份额")
    ax.legend([line_pressure, line_void], ["系统压力", "破口空泡份额"], loc="upper right")

    for axis in axes.flat:
        axis.grid(True, color="#D9E2E8", linewidth=0.7)
        axis.set_xlim(0.0, 1900.0)

    fig.suptitle(
        "AP1000两英寸破口趋势级验证（系统压力近似破口上游压力）\n"
        f"固定参数：C_ne={summary['固定模型参数']['C_ne']}，Cd={summary['固定模型参数']['Cd']}；"
        f"计算间隔={summary['计算设置']['时间间隔_s']} s",
        fontsize=14,
    )
    fig.tight_layout()
    fig.savefig(path, dpi=220, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description="执行AP1000两英寸破口趋势级验证")
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("AP1000_test/HF_validation/AP1000_2inch_data/AP1000_2inch_验证输入.csv"),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("AP1000_test/HF_validation/AP1000_2inch_results"),
    )
    parser.add_argument("--time-step", type=float, default=25.0, help="计算时间间隔，默认25 s")
    parser.add_argument("--max-time", type=float, default=1900.0, help="验证终止时间")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    source_rows = 读取验证数据(args.input, args.time_step, args.max_time)
    solver = HenryFauskeSolver(
        HFConfig(
            nonequilibrium_constant=0.025,
            discharge_coefficient=1.10,
            quadrature_order=24,
            scan_points=36,
        )
    )

    start_clock = time.perf_counter()
    result_rows: list[dict[str, object]] = []
    for source in source_rows:
        result = solver.solve(
            float(source["upstream_pressure_Pa"]),
            float(source["upstream_enthalpy_J_kg"]),
            float(source["downstream_pressure_Pa"]),
            float(source["break_diameter_m"]),
        )
        result_rows.append(
            {
                **source,
                "model_break_flow_kg_s": result.m_flow,
                "flow_error_kg_s": result.m_flow - float(source["paper_RELAP5_break_flow_kg_s"]),
                "critical_pressure_Pa": result.critical_pressure,
                "throat_quality": result.xc,
                "choked": result.choked,
                "converged": result.converged,
                "solver_iterations": result.iterations,
            }
        )
    elapsed = time.perf_counter() - start_clock

    time_values = np.asarray([float(row["time_s"]) for row in result_rows])
    paper_values = np.asarray([float(row["paper_RELAP5_break_flow_kg_s"]) for row in result_rows])
    model_values = np.asarray([float(row["model_break_flow_kg_s"]) for row in result_rows])
    overall = 计算误差指标(time_values, paper_values, model_values)
    stage_metrics = 计算分阶段指标(time_values, paper_values, model_values)
    summary: dict[str, object] = {
        "验证名称": "AP1000两英寸冷管段破口趋势级验证",
        "验证定位": "系统压力近似破口上游压力，只评价数量级、总体趋势和主要转折",
        "是否使用AP1000数据重新拟合参数": False,
        "固定模型参数": {"C_ne": 0.025, "Cd": 1.10},
        "计算设置": {
            "时间范围_s": [0.0, args.max_time],
            "时间间隔_s": args.time_step,
            "计算点数": len(result_rows),
            "计算耗时_s": elapsed,
        },
        "总体指标": overall,
        "分阶段指标": stage_metrics,
        "全部计算是否收敛": all(bool(row["converged"]) for row in result_rows),
        "全部计算是否阻塞": all(bool(row["choked"]) for row in result_rows),
        "解释限制": [
            "论文压力为系统或稳压器压力，不是破口前局部压力",
            "破口空泡份额按均相无滑移假设换算质量含汽率和比焓",
            "论文曲线来自图片数字化，快速跳变段存在时间和值的读取误差",
        ],
    }

    with (args.output / "AP1000_2inch_逐点验证结果.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=list(result_rows[0]))
        writer.writeheader()
        writer.writerows(result_rows)
    (args.output / "AP1000_2inch_趋势验证总结.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    绘制验证图(args.output / "AP1000_2inch_趋势验证对比图.png", result_rows, summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
