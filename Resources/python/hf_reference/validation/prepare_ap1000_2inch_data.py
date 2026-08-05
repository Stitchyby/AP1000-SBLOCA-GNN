"""整理Xie与He论文中的AP1000两英寸冷管段破口数字化数据。

本程序只做可追溯的数据清理和物理量换算，不使用模型结果反向修改论文曲线。
原始CSV始终保留不动；所有整理结果写入单独的输出目录。
"""

from __future__ import annotations

import argparse
import csv
import math
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path("tmp/matplotlib").resolve()))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from iapws import IAPWS97


def 读取两列曲线(path: Path) -> np.ndarray:
    """读取没有表头的“时间,数值”CSV。"""
    data = np.loadtxt(path, delimiter=",")
    if data.ndim != 2 or data.shape[1] != 2:
        raise ValueError(f"{path.name}必须恰好包含两列数据")
    if not np.all(np.isfinite(data)):
        raise ValueError(f"{path.name}含有非有限数值")
    return data.astype(float, copy=True)


def 合并重复时间(data: np.ndarray) -> np.ndarray:
    """按时间排序；相同时间的多个数字化点取平均值。"""
    data = data[np.argsort(data[:, 0], kind="stable")]
    time_unique, inverse = np.unique(data[:, 0], return_inverse=True)
    value_sum = np.zeros_like(time_unique)
    value_count = np.zeros_like(time_unique)
    np.add.at(value_sum, inverse, data[:, 1])
    np.add.at(value_count, inverse, 1.0)
    return np.column_stack((time_unique, value_sum / value_count))


def 写入两列曲线(path: Path, value_name: str, data: np.ndarray) -> None:
    """写入带单位表头的整理曲线。"""
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["time_s", value_name])
        writer.writerows(data)


def 修正原始曲线(reference_dir: Path) -> tuple[dict[str, np.ndarray], list[dict[str, object]]]:
    """执行少量、明确且可审计的修正。"""
    raw = {
        "pressure": 读取两列曲线(reference_dir / "relap压力.csv"),
        "temperature": 读取两列曲线(reference_dir / "relap温度.csv"),
        "void": 读取两列曲线(reference_dir / "relap空泡份额.csv"),
        "flow": 读取两列曲线(reference_dir / "relap流量.csv"),
    }
    cleaned = {name: values.copy() for name, values in raw.items()}
    records: list[dict[str, object]] = []

    # 数字化坐标可能略微落到纵轴左侧。它们代表零时刻，不是负时间实验数据。
    for name in ("pressure", "flow"):
        negative_time = cleaned[name][:, 0] < 0.0
        for time_s, value in cleaned[name][negative_time]:
            records.append(
                {
                    "curve": name,
                    "raw_time_s": time_s,
                    "raw_value": value,
                    "processed_time_s": 0.0,
                    "processed_value": value,
                    "reason": "数字化点略落在纵轴左侧，按零时刻处理",
                }
            )
        cleaned[name][negative_time, 0] = 0.0

    # 图3的RELAP5实线始终为正；约65 s的负流量点明显落在横轴之外。
    flow = cleaned["flow"]
    bad_flow = flow[:, 1] < 0.0
    valid_flow = flow[~bad_flow]
    valid_flow = valid_flow[np.argsort(valid_flow[:, 0])]
    for index in np.flatnonzero(bad_flow):
        time_s, value = flow[index]
        corrected = float(np.interp(time_s, valid_flow[:, 0], valid_flow[:, 1]))
        records.append(
            {
                "curve": "flow",
                "raw_time_s": time_s,
                "raw_value": value,
                "processed_time_s": time_s,
                "processed_value": corrected,
                "reason": "负流量点落在图3横轴外，用相邻RELAP5实线点线性插值",
            }
        )
        flow[index, 1] = corrected

    # 图5显示约700 s以前破口空泡份额为零；早期0.398是误取的孤立点。
    void = cleaned["void"]
    early_bad_void = (void[:, 0] < 600.0) & (void[:, 1] > 0.02)
    for index in np.flatnonzero(early_bad_void):
        time_s, value = void[index]
        records.append(
            {
                "curve": "void",
                "raw_time_s": time_s,
                "raw_value": value,
                "processed_time_s": time_s,
                "processed_value": 0.0,
                "reason": "原论文图5在约700 s以前与零轴重合，判为误取点",
            }
        )
        void[index, 1] = 0.0

    # 由于线宽和坐标读取误差，少量空泡份额略小于0，按物理范围截断。
    outside_void = (void[:, 1] < 0.0) | (void[:, 1] > 1.0)
    for index in np.flatnonzero(outside_void):
        time_s, value = void[index]
        corrected = float(np.clip(value, 0.0, 1.0))
        records.append(
            {
                "curve": "void",
                "raw_time_s": time_s,
                "raw_value": value,
                "processed_time_s": time_s,
                "processed_value": corrected,
                "reason": "按空泡份额物理范围[0,1]截断",
            }
        )
        void[index, 1] = corrected

    # 温度曲线第一个数字化点在52.55 s。根据图4纵轴交点补入约550 K的零时刻点。
    temperature = cleaned["temperature"]
    if np.min(temperature[:, 0]) > 0.0:
        temperature = np.vstack(([0.0, 550.0], temperature))
        cleaned["temperature"] = temperature
        records.append(
            {
                "curve": "temperature",
                "raw_time_s": "",
                "raw_value": "",
                "processed_time_s": 0.0,
                "processed_value": 550.0,
                "reason": "依据图4纵轴交点补充零时刻近似温度",
            }
        )

    # 空泡份额在事故初期为零，补入零时刻点以避免插值端点含糊。
    if np.min(void[:, 0]) > 0.0:
        cleaned["void"] = np.vstack(([0.0, 0.0], void))
        records.append(
            {
                "curve": "void",
                "raw_time_s": "",
                "raw_value": "",
                "processed_time_s": 0.0,
                "processed_value": 0.0,
                "reason": "依据图5补充零时刻空泡份额",
            }
        )

    # 排序并合并完全重复的时间。重复点来自接近竖直的快速变化段。
    for name in cleaned:
        before = len(cleaned[name])
        cleaned[name] = 合并重复时间(cleaned[name])
        after = len(cleaned[name])
        if after < before:
            records.append(
                {
                    "curve": name,
                    "raw_time_s": "",
                    "raw_value": "",
                    "processed_time_s": "",
                    "processed_value": "",
                    "reason": f"{before - after}组完全重复时间点取平均值",
                }
            )

    return raw, cleaned, records


def 根据状态求比焓(pressure_pa: float, temperature_k: float, void_fraction: float) -> tuple[float, float, float, str]:
    """将论文状态曲线转换成求解器需要的比焓。

    两相阶段使用均相流假设，把体积空泡份额换算为质量含汽率。该换算只是
    公开曲线条件下的近似重构，不代表RELAP5内部破口上游节点的完整状态。
    """
    pressure_mpa = pressure_pa * 1.0e-6
    saturated_liquid = IAPWS97(P=pressure_mpa, x=0)
    saturated_vapor = IAPWS97(P=pressure_mpa, x=1)
    saturation_temperature = saturated_liquid.T

    if void_fraction > 0.005:
        numerator = void_fraction * saturated_vapor.rho
        denominator = numerator + (1.0 - void_fraction) * saturated_liquid.rho
        quality = numerator / denominator
        enthalpy = (
            (1.0 - quality) * saturated_liquid.h + quality * saturated_vapor.h
        ) * 1.0e3
        return enthalpy, quality, saturation_temperature, "空泡份额按均相无滑移假设换算两相比焓"

    if temperature_k < saturation_temperature - 0.25:
        enthalpy = IAPWS97(P=pressure_mpa, T=temperature_k).h * 1.0e3
        return enthalpy, 0.0, saturation_temperature, "由压力和温度计算过冷液体比焓"

    return saturated_liquid.h * 1.0e3, 0.0, saturation_temperature, "近饱和且空泡份额接近零，按饱和液体处理"


def 写入验证输入(path: Path, cleaned: dict[str, np.ndarray]) -> list[dict[str, object]]:
    """建立0到1900 s、间隔5 s的统一验证时间轴。"""
    time_grid = np.arange(0.0, 1900.0 + 1.0e-9, 5.0)
    pressure_mpa = np.interp(time_grid, cleaned["pressure"][:, 0], cleaned["pressure"][:, 1])
    temperature_k = np.interp(time_grid, cleaned["temperature"][:, 0], cleaned["temperature"][:, 1])
    void_fraction = np.interp(time_grid, cleaned["void"][:, 0], cleaned["void"][:, 1])
    measured_flow = np.interp(time_grid, cleaned["flow"][:, 0], cleaned["flow"][:, 1])

    diameter_m = 0.0508
    area_m2 = math.pi * diameter_m**2 / 4.0
    downstream_pressure_pa = 101325.0
    rows: list[dict[str, object]] = []

    for time_s, p_mpa, temp_k, alpha, flow in zip(
        time_grid, pressure_mpa, temperature_k, void_fraction, measured_flow
    ):
        pressure_pa = float(p_mpa * 1.0e6)
        enthalpy, quality, saturation_temperature, method = 根据状态求比焓(
            pressure_pa, float(temp_k), float(alpha)
        )
        rows.append(
            {
                "time_s": float(time_s),
                "upstream_pressure_Pa": pressure_pa,
                "upstream_pressure_MPa": float(p_mpa),
                "break_temperature_K": float(temp_k),
                "break_void_fraction": float(alpha),
                "homogeneous_quality": quality,
                "saturation_temperature_K": saturation_temperature,
                "upstream_enthalpy_J_kg": enthalpy,
                "enthalpy_reconstruction_method": method,
                "paper_RELAP5_break_flow_kg_s": float(flow),
                "downstream_pressure_Pa": downstream_pressure_pa,
                "break_diameter_m": diameter_m,
                "break_area_m2": area_m2,
            }
        )

    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def 写入修正记录(path: Path, records: list[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def 设置中文字体() -> None:
    """尽量选择Windows常见中文字体。"""
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial Unicode MS", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False


def 绘制核对图(path: Path, raw: dict[str, np.ndarray], cleaned: dict[str, np.ndarray]) -> None:
    设置中文字体()
    labels = {
        "pressure": ("系统压力", "压力（MPa）"),
        "temperature": ("破口温度", "温度（K）"),
        "void": ("破口空泡份额", "空泡份额（-）"),
        "flow": ("RELAP5破口流量", "质量流量（kg/s）"),
    }
    fig, axes = plt.subplots(2, 2, figsize=(13, 8), sharex=True)
    for axis, name in zip(axes.flat, ("pressure", "temperature", "void", "flow")):
        title, ylabel = labels[name]
        axis.scatter(raw[name][:, 0], raw[name][:, 1], s=22, color="#9CA3AF", label="原始提取点", zorder=2)
        axis.plot(cleaned[name][:, 0], cleaned[name][:, 1], color="#006D77", linewidth=1.8, label="整理后曲线", zorder=3)
        axis.set_title(title)
        axis.set_ylabel(ylabel)
        axis.grid(True, color="#D9E2E8", linewidth=0.7)
        axis.legend(loc="best")
    axes[1, 0].set_xlabel("时间（s）")
    axes[1, 1].set_xlabel("时间（s）")
    axes[0, 0].set_xlim(0.0, 2000.0)
    axes[1, 0].set_ylim(-0.05, 1.05)
    axes[1, 1].set_ylim(bottom=-35.0)
    fig.suptitle("AP1000两英寸破口论文数字化数据核对", fontsize=15)
    fig.tight_layout()
    fig.savefig(path, dpi=220, bbox_inches="tight")
    plt.close(fig)


def main() -> int:
    parser = argparse.ArgumentParser(description="整理AP1000两英寸破口论文数字化数据")
    parser.add_argument(
        "--references",
        type=Path,
        default=Path("AP1000_test/HF_validation/references"),
        help="四个relap原始CSV所在目录",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("AP1000_test/HF_validation/AP1000_2inch_data"),
        help="整理结果输出目录",
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    raw, cleaned, records = 修正原始曲线(args.references)
    写入两列曲线(args.output / "AP1000_2inch_压力_整理.csv", "pressure_MPa", cleaned["pressure"])
    写入两列曲线(args.output / "AP1000_2inch_温度_整理.csv", "temperature_K", cleaned["temperature"])
    写入两列曲线(args.output / "AP1000_2inch_空泡份额_整理.csv", "void_fraction", cleaned["void"])
    写入两列曲线(args.output / "AP1000_2inch_RELAP5流量_整理.csv", "break_flow_kg_s", cleaned["flow"])
    写入修正记录(args.output / "AP1000_2inch_数据修正记录.csv", records)
    rows = 写入验证输入(args.output / "AP1000_2inch_验证输入.csv", cleaned)
    绘制核对图(args.output / "AP1000_2inch_数据核对图.png", raw, cleaned)

    print(f"整理完成：{args.output.resolve()}")
    print(f"统一验证数据：{len(rows)}行，时间范围0到1900 s，时间间隔5 s")
    print(f"可追溯修正记录：{len(records)}项")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
