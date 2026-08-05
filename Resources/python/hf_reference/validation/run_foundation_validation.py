"""执行Henry--Fauske参考求解器前三层基础验证。

本脚本只检查方程、单位、数值收敛和基本物理性质，不使用Marviken
试验数据，也不调整任何模型参数。这样可以避免用试验结果掩盖程序本身的错误。
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import time

from iapws import IAPWS97

from hf_reference import HFConfig, HenryFauskeSolver


上游压力 = 15.5e6
上游比焓 = 1.20e6
大气背压 = 101325.0
二英寸直径 = 0.0508


def 相对差(数值: float, 参考值: float) -> float:
    """返回无量纲相对差；参考值为零时返回绝对差。"""
    if 参考值 == 0.0:
        return abs(数值)
    return abs(数值 - 参考值) / abs(参考值)


def 写入_csv(路径: Path, 行数据: list[dict]) -> None:
    """把字典列表写入UTF-8 CSV，便于Excel直接读取。"""
    if not 行数据:
        return
    路径.parent.mkdir(parents=True, exist_ok=True)
    with 路径.open("w", encoding="utf-8-sig", newline="") as 文件:
        writer = csv.DictWriter(文件, fieldnames=list(行数据[0]))
        writer.writeheader()
        writer.writerows(行数据)


def 方程与单位检查() -> tuple[list[dict], bool]:
    """检查程序中关键方程的单位闭合和代数恒等式。"""
    solver = HenryFauskeSolver(HFConfig(quadrature_order=32, scan_points=48))
    result = solver.solve(上游压力, 上游比焓, 大气背压, 二英寸直径)
    面积理论值 = math.pi * 二英寸直径**2 / 4.0
    流量重构值 = result.Gc * result.area
    速度重构值 = result.Gc / result.rho_m
    检查项 = [
        {
            "检查项": "圆形破口面积 A=πd²/4",
            "数值": result.area,
            "参考值": 面积理论值,
            "相对误差": 相对差(result.area, 面积理论值),
            "限值": 1.0e-12,
            "单位": "m²",
        },
        {
            "检查项": "质量流量 m_dot=G×A",
            "数值": result.m_flow,
            "参考值": 流量重构值,
            "相对误差": 相对差(result.m_flow, 流量重构值),
            "限值": 1.0e-12,
            "单位": "kg/s",
        },
        {
            "检查项": "速度 u=G/ρ",
            "数值": result.velocity_c,
            "参考值": 速度重构值,
            "相对误差": 相对差(result.velocity_c, 速度重构值),
            "限值": 1.0e-12,
            "单位": "m/s",
        },
        {
            "检查项": "机械能积分 0.5u²=∫vdp",
            "数值": result.mechanical_energy_residual,
            "参考值": 0.0,
            "相对误差": abs(result.mechanical_energy_residual),
            "限值": 1.0e-7,
            "单位": "J/kg",
        },
        {
            "检查项": "绝热总能量 h_up=h_c+0.5u²",
            "数值": result.energy_residual,
            "参考值": 0.0,
            "相对误差": abs(result.energy_residual),
            "限值": 1.0e-7,
            "单位": "J/kg",
        },
    ]
    for item in 检查项:
        item["通过"] = item["相对误差"] <= item["限值"]
    return 检查项, all(item["通过"] for item in 检查项)


def 积分与压力搜索收敛() -> tuple[list[dict], bool]:
    """改变积分阶数和扫描点数，检查结果是否趋于稳定。"""
    网格 = [(16, 24), (24, 36), (32, 48), (48, 80), (64, 120)]
    行数据: list[dict] = []
    for 积分阶数, 扫描点数 in 网格:
        solver = HenryFauskeSolver(
            HFConfig(quadrature_order=积分阶数, scan_points=扫描点数)
        )
        开始 = time.perf_counter()
        result = solver.solve(上游压力, 上游比焓, 大气背压, 二英寸直径)
        行数据.append(
            {
                "积分阶数": 积分阶数,
                "扫描点数": 扫描点数,
                "临界压力_Pa": result.critical_pressure,
                "质量通量_kg_m2_s": result.Gc,
                "质量流量_kg_s": result.m_flow,
                "临界残差": result.critical_residual,
                "迭代次数": result.iterations,
                "搜索收敛": result.converged,
                "计算时间_s": time.perf_counter() - 开始,
            }
        )
    参考 = 行数据[-1]
    for item in 行数据:
        item["临界压力相对参考误差"] = 相对差(
            item["临界压力_Pa"], 参考["临界压力_Pa"]
        )
        item["质量通量相对参考误差"] = 相对差(
            item["质量通量_kg_m2_s"], 参考["质量通量_kg_m2_s"]
        )
    # 工程默认配置为48阶、80点；要求相对最细网格的误差小于0.2%。
    默认 = 行数据[-2]
    通过 = bool(
        默认["搜索收敛"]
        and 默认["临界压力相对参考误差"] < 2.0e-3
        and 默认["质量通量相对参考误差"] < 2.0e-3
        and 默认["临界残差"] < 5.0e-4
    )
    return 行数据, 通过


def 背压平台检查() -> tuple[list[dict], bool]:
    """检查低背压阻塞平台以及高背压非阻塞段。"""
    solver = HenryFauskeSolver()
    基准 = solver.solve(上游压力, 上游比焓, 大气背压, 二英寸直径)
    临界压力 = 基准.critical_pressure
    比值列表 = [0.02, 0.25, 0.50, 0.80, 1.00, 1.05, 1.20, 1.50, 2.00]
    行数据 = []
    for 比值 in 比值列表:
        背压 = min(比值 * 临界压力, 0.999 * 上游压力)
        result = solver.solve(上游压力, 上游比焓, 背压, 二英寸直径)
        行数据.append(
            {
                "背压临界压力比": 背压 / 临界压力,
                "背压_Pa": 背压,
                "是否阻塞": result.choked,
                "实际出口压力_Pa": result.Pc,
                "质量通量_kg_m2_s": result.Gc,
                "相对平台值": result.Gc / 基准.Gc,
            }
        )
    平台 = [item["质量通量_kg_m2_s"] for item in 行数据 if item["背压临界压力比"] <= 1.0]
    高背压段 = [item["质量通量_kg_m2_s"] for item in 行数据 if item["背压临界压力比"] > 1.0]
    平台偏差 = (max(平台) - min(平台)) / 基准.Gc
    高背压单调下降 = all(a >= b for a, b in zip(高背压段, 高背压段[1:]))
    return 行数据, 平台偏差 < 5.0e-5 and 高背压单调下降


def 面积缩放检查() -> tuple[list[dict], bool]:
    """检查相同上游状态下2、4、6英寸破口的面积缩放。"""
    solver = HenryFauskeSolver()
    行数据 = []
    for 名称, 直径 in [("2英寸", 0.0508), ("4英寸", 0.1016), ("6英寸", 0.1524)]:
        result = solver.solve(上游压力, 上游比焓, 大气背压, 直径)
        行数据.append(
            {
                "破口": 名称,
                "直径_m": 直径,
                "面积_m2": result.area,
                "质量通量_kg_m2_s": result.Gc,
                "质量流量_kg_s": result.m_flow,
            }
        )
    基准 = 行数据[0]
    for item in 行数据:
        item["面积比"] = item["面积_m2"] / 基准["面积_m2"]
        item["流量比"] = item["质量流量_kg_s"] / 基准["质量流量_kg_s"]
        item["质量通量相对差"] = 相对差(
            item["质量通量_kg_m2_s"], 基准["质量通量_kg_m2_s"]
        )
    通过 = all(
        相对差(item["面积比"], item["流量比"]) < 1.0e-12
        and item["质量通量相对差"] < 1.0e-12
        for item in 行数据
    )
    return 行数据, 通过


def 跨相态连续性检查() -> tuple[list[dict], dict, bool]:
    """扫描过冷液体、两相和蒸汽入口，检查饱和边界两侧是否跳变。"""
    压力 = 7.0e6
    饱和液体焓 = IAPWS97(P=压力 * 1.0e-6, x=0).h * 1.0e3
    饱和蒸汽焓 = IAPWS97(P=压力 * 1.0e-6, x=1).h * 1.0e3
    焓列表 = [
        饱和液体焓 - 2.0e5,
        饱和液体焓 - 5.0e4,
        饱和液体焓 - 1.0e3,
        饱和液体焓 - 10.0,
        饱和液体焓,
        饱和液体焓 + 10.0,
        饱和液体焓 + 1.0e3,
        饱和液体焓 + 0.10 * (饱和蒸汽焓 - 饱和液体焓),
        饱和液体焓 + 0.50 * (饱和蒸汽焓 - 饱和液体焓),
        饱和液体焓 + 0.90 * (饱和蒸汽焓 - 饱和液体焓),
        饱和蒸汽焓 - 1.0e3,
        饱和蒸汽焓 - 10.0,
        饱和蒸汽焓,
        饱和蒸汽焓 + 10.0,
        饱和蒸汽焓 + 1.0e3,
        饱和蒸汽焓 + 5.0e4,
    ]
    solver = HenryFauskeSolver(HFConfig(quadrature_order=32, scan_points=48))
    行数据 = []
    通量映射: dict[float, float] = {}
    for 焓 in 焓列表:
        result = solver.solve(压力, 焓, 大气背压, 二英寸直径)
        通量映射[焓] = result.Gc
        行数据.append(
            {
                "上游比焓_J_kg": 焓,
                "相对饱和液体焓_J_kg": 焓 - 饱和液体焓,
                "相对饱和蒸汽焓_J_kg": 焓 - 饱和蒸汽焓,
                "流动相区": result.regime,
                "临界压力_Pa": result.critical_pressure,
                "质量通量_kg_m2_s": result.Gc,
                "喉部干度": result.xc,
                "搜索收敛": result.converged,
            }
        )

    液体左 = 通量映射[饱和液体焓 - 10.0]
    液体右 = 通量映射[饱和液体焓 + 10.0]
    蒸汽左 = 通量映射[饱和蒸汽焓 - 10.0]
    蒸汽右 = 通量映射[饱和蒸汽焓 + 10.0]
    指标 = {
        "压力_Pa": 压力,
        "饱和液体焓_J_kg": 饱和液体焓,
        "饱和蒸汽焓_J_kg": 饱和蒸汽焓,
        "饱和液体边界相对跳变": abs(液体右 - 液体左) / ((液体右 + 液体左) / 2.0),
        "饱和蒸汽边界相对跳变": abs(蒸汽右 - 蒸汽左) / ((蒸汽右 + 蒸汽左) / 2.0),
        "验收限值": 1.0e-2,
    }
    # ±10 J/kg已足够接近边界；质量通量跳变要求小于1%。
    通过 = bool(
        指标["饱和液体边界相对跳变"] < 指标["验收限值"]
        and 指标["饱和蒸汽边界相对跳变"] < 指标["验收限值"]
        and all(item["搜索收敛"] for item in 行数据)
    )
    return 行数据, 指标, 通过


def main() -> int:
    parser = argparse.ArgumentParser(description="运行Henry--Fauske前三层基础验证")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("AP1000_test/HF_validation/foundation"),
        help="验证结果输出目录",
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    单位数据, 单位通过 = 方程与单位检查()
    收敛数据, 收敛通过 = 积分与压力搜索收敛()
    背压数据, 背压通过 = 背压平台检查()
    面积数据, 面积通过 = 面积缩放检查()
    相态数据, 相态指标, 相态通过 = 跨相态连续性检查()

    写入_csv(args.output / "01_方程与单位检查.csv", 单位数据)
    写入_csv(args.output / "02_积分与压力搜索收敛.csv", 收敛数据)
    写入_csv(args.output / "03_背压平台.csv", 背压数据)
    写入_csv(args.output / "04_面积缩放.csv", 面积数据)
    写入_csv(args.output / "05_跨相态连续性.csv", 相态数据)

    总结 = {
        "方程与单位检查": 单位通过,
        "数值积分与压力搜索收敛": 收敛通过,
        "背压平台": 背压通过,
        "面积缩放": 面积通过,
        "跨相态连续性": 相态通过,
        "跨相态连续性指标": 相态指标,
        "全部通过": all([单位通过, 收敛通过, 背压通过, 面积通过, 相态通过]),
    }
    (args.output / "验证总结.json").write_text(
        json.dumps(总结, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(总结, ensure_ascii=False, indent=2))
    return 0 if 总结["全部通过"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
