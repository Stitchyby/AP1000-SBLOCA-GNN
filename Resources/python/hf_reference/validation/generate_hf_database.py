"""生成面向AP1000小破口事故的Henry-Fauske物理数据库。

数据库固定采用大气背压，不依赖RELAP5。参考求解器只对每个热力状态计算一次
临界质量通量，随后利用面积关系直接展开2、4、6英寸破口流量，避免重复计算。

程序支持：
1. Windows多进程并行；
2. 中断后从检查点继续；
3. 自动划分训练集和测试集；
4. 保存失败点和全部残差，便于追溯。
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from iapws import IAPWS97

PYTHON_ROOT = Path(__file__).resolve().parents[2]
if str(PYTHON_ROOT) not in sys.path:
    sys.path.insert(0, str(PYTHON_ROOT))

from hf_reference import HFConfig, HenryFauskeSolver


# 这些参数来自前面的统一标定，生成数据库后不再针对不同破口尺寸调整。
C_NE = 0.025
CD_REFERENCE = 1.10
P_DOWN_PA = 101325.0
REFERENCE_DIAMETER_M = 0.0508

# 低压区适当加密，用于覆盖上游压力接近大气压时的非阻塞过渡。
PRESSURE_MPA = [
    0.12,
    0.13,
    0.15,
    0.18,
    0.22,
    0.30,
    0.40,
    0.50,
    0.70,
    1.00,
    1.50,
    2.00,
    3.00,
    4.00,
    5.00,
    6.00,
    7.50,
    9.00,
    10.50,
    12.00,
    13.50,
    14.50,
    15.50,
    16.00,
]

# 过冷区采用饱和温度以下的温差；靠近饱和线的位置加密。
SUBCOOLING_K = [200.0, 150.0, 100.0, 70.0, 50.0, 30.0, 20.0, 10.0, 5.0, 2.0]

# 两相区在0和1附近加密，支持后续连续相态预测模型训练。
TWO_PHASE_QUALITY = [0.0, 0.01, 0.02, 0.05, 0.10, 0.20, 0.40, 0.60, 0.80, 0.95, 0.98, 0.99, 1.0]

# 过热区采用饱和温度以上的温差。
SUPERHEAT_K = [2.0, 5.0, 10.0, 20.0, 50.0, 100.0]

DIAMETERS = {
    "2inch": 0.0508,
    "4inch": 0.1016,
    "6inch": 0.1524,
}

STATE_FIELDS = [
    "state_id",
    "split",
    "pressure_index",
    "state_index",
    "p_up_Pa",
    "p_up_MPa",
    "p_down_Pa",
    "pressure_ratio",
    "temperature_K",
    "h_up_J_kg",
    "enthalpy_coordinate",
    "upstream_regime",
    "sampling_label",
    "critical_pressure_Pa",
    "exit_pressure_Pa",
    "critical_pressure_ratio",
    "throat_quality",
    "equilibrium_quality_c",
    "mixture_density_kg_m3",
    "critical_enthalpy_J_kg",
    "throat_velocity_m_s",
    "ideal_mass_flux_kg_m2_s",
    "calibrated_mass_flux_kg_m2_s",
    "choked",
    "solver_regime",
    "nonequilibrium_factor_c",
    "energy_residual_J_kg",
    "mechanical_energy_residual_J_kg",
    "critical_residual",
    "iterations",
    "converged",
    "calculation_time_ms",
    "error_message",
    "quality_flag",
]


def 建立热力状态网格() -> list[dict[str, Any]]:
    """在各压力下分别建立过冷、两相和过热状态点。"""
    samples: list[dict[str, Any]] = []
    state_id = 0

    for pressure_index, p_mpa in enumerate(PRESSURE_MPA):
        saturated_liquid = IAPWS97(P=p_mpa, x=0)
        saturated_vapor = IAPWS97(P=p_mpa, x=1)
        saturation_temperature = saturated_liquid.T
        h_fg = saturated_vapor.h - saturated_liquid.h
        pressure_samples: list[dict[str, Any]] = []

        # IF97最低温度约为273.15 K。低压下多个大过冷温差可能落到同一最低温度，
        # 后面会按焓去重，避免数据库出现重复输入点。
        for requested_subcooling in SUBCOOLING_K:
            temperature = max(273.16, saturation_temperature - requested_subcooling)
            state = IAPWS97(P=p_mpa, T=temperature)
            theta_h = (state.h - saturated_liquid.h) / h_fg
            pressure_samples.append(
                {
                    "temperature_K": state.T,
                    "h_up_J_kg": state.h * 1.0e3,
                    "enthalpy_coordinate": theta_h,
                    "upstream_regime": "subcooled_liquid",
                    "sampling_label": f"subcooling_{saturation_temperature - state.T:.3f}_K",
                }
            )

        for quality in TWO_PHASE_QUALITY:
            state = IAPWS97(P=p_mpa, x=quality)
            pressure_samples.append(
                {
                    "temperature_K": state.T,
                    "h_up_J_kg": state.h * 1.0e3,
                    "enthalpy_coordinate": quality,
                    "upstream_regime": "two_phase",
                    "sampling_label": f"equilibrium_quality_{quality:.3f}",
                }
            )

        for superheat in SUPERHEAT_K:
            temperature = saturation_temperature + superheat
            state = IAPWS97(P=p_mpa, T=temperature)
            theta_h = (state.h - saturated_liquid.h) / h_fg
            pressure_samples.append(
                {
                    "temperature_K": state.T,
                    "h_up_J_kg": state.h * 1.0e3,
                    "enthalpy_coordinate": theta_h,
                    "upstream_regime": "superheated_vapor",
                    "sampling_label": f"superheat_{superheat:.3f}_K",
                }
            )

        unique_samples: list[dict[str, Any]] = []
        seen_enthalpy: set[int] = set()
        for sample in pressure_samples:
            enthalpy_key = round(float(sample["h_up_J_kg"]))
            if enthalpy_key in seen_enthalpy:
                continue
            seen_enthalpy.add(enthalpy_key)
            unique_samples.append(sample)

        unique_samples.sort(key=lambda item: float(item["h_up_J_kg"]))
        for state_index, sample in enumerate(unique_samples):
            # 使用确定性划分，保证重新生成数据库时训练/测试身份不改变。
            split = "test" if (pressure_index * 37 + state_index * 17) % 5 == 0 else "train"
            samples.append(
                {
                    "state_id": f"HF{state_id:06d}",
                    "split": split,
                    "pressure_index": pressure_index,
                    "state_index": state_index,
                    "p_up_Pa": p_mpa * 1.0e6,
                    "p_up_MPa": p_mpa,
                    "p_down_Pa": P_DOWN_PA,
                    "pressure_ratio": P_DOWN_PA / (p_mpa * 1.0e6),
                    **sample,
                }
            )
            state_id += 1
    return samples


_WORKER_SOLVER: HenryFauskeSolver | None = None


def 初始化工作进程() -> None:
    global _WORKER_SOLVER
    _WORKER_SOLVER = HenryFauskeSolver(
        HFConfig(
            nonequilibrium_constant=C_NE,
            discharge_coefficient=CD_REFERENCE,
            quadrature_order=24,
            scan_points=36,
        )
    )


def 计算单个状态(sample: dict[str, Any]) -> dict[str, Any]:
    """工作进程执行的单点参考计算。"""
    if _WORKER_SOLVER is None:
        初始化工作进程()
    assert _WORKER_SOLVER is not None
    start = time.perf_counter()
    try:
        result = _WORKER_SOLVER.solve(
            float(sample["p_up_Pa"]),
            float(sample["h_up_J_kg"]),
            float(sample["p_down_Pa"]),
            REFERENCE_DIAMETER_M,
        )
        return {
            **sample,
            "critical_pressure_Pa": result.critical_pressure,
            "exit_pressure_Pa": result.Pc,
            "critical_pressure_ratio": result.critical_pressure / float(sample["p_up_Pa"]),
            "throat_quality": result.xc,
            "equilibrium_quality_c": result.equilibrium_quality_c,
            "mixture_density_kg_m3": result.rho_m,
            "critical_enthalpy_J_kg": result.hc,
            "throat_velocity_m_s": result.velocity_c,
            "ideal_mass_flux_kg_m2_s": result.Gc / CD_REFERENCE,
            "calibrated_mass_flux_kg_m2_s": result.Gc,
            "choked": result.choked,
            "solver_regime": result.regime,
            "nonequilibrium_factor_c": result.nonequilibrium_factor_c,
            "energy_residual_J_kg": result.energy_residual,
            "mechanical_energy_residual_J_kg": result.mechanical_energy_residual,
            "critical_residual": result.critical_residual,
            "iterations": result.iterations,
            "converged": result.converged,
            "calculation_time_ms": (time.perf_counter() - start) * 1.0e3,
            "error_message": "",
        }
    except Exception as exc:  # 数据库必须保留失败点，不能静默丢弃。
        return {
            **sample,
            **{field: "" for field in STATE_FIELDS if field not in sample},
            "converged": False,
            "calculation_time_ms": (time.perf_counter() - start) * 1.0e3,
            "error_message": f"{type(exc).__name__}: {exc}",
        }


def 读取已有结果(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return {row["state_id"]: row for row in csv.DictReader(file)}


def 写入状态表(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=STATE_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def 生成质量标记(row: dict[str, Any]) -> str:
    """根据收敛状态和临界残差给每个数据库点添加可筛选标记。"""
    if str(row.get("converged", "")).lower() not in {"true", "1"}:
        return "failed"
    if str(row.get("choked", "")).lower() not in {"true", "1"}:
        # 非阻塞点在下游边界求解，出口处质量通量导数本来不要求为零。
        return "valid_unchoked"
    critical_residual = float(row["critical_residual"])
    if critical_residual > 1.0e-3:
        return "review_critical_residual_high"
    if critical_residual > 1.0e-4:
        return "review_critical_residual"
    return "valid_choked"


def 写入尺寸展开表(path: Path, states: list[dict[str, Any]]) -> int:
    fields = [
        "state_id",
        "split",
        "break_size",
        "diameter_m",
        "area_m2",
        "p_up_Pa",
        "h_up_J_kg",
        "p_down_Pa",
        "calibrated_mass_flux_kg_m2_s",
        "mass_flow_kg_s",
        "choked",
        "upstream_regime",
    ]
    count = 0
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for state in states:
            if str(state.get("converged", "")).lower() not in {"true", "1"}:
                continue
            mass_flux = float(state["calibrated_mass_flux_kg_m2_s"])
            for size_name, diameter in DIAMETERS.items():
                area = math.pi * diameter**2 / 4.0
                writer.writerow(
                    {
                        "state_id": state["state_id"],
                        "split": state["split"],
                        "break_size": size_name,
                        "diameter_m": diameter,
                        "area_m2": area,
                        "p_up_Pa": state["p_up_Pa"],
                        "h_up_J_kg": state["h_up_J_kg"],
                        "p_down_Pa": state["p_down_Pa"],
                        "calibrated_mass_flux_kg_m2_s": mass_flux,
                        "mass_flow_kg_s": mass_flux * area,
                        "choked": state["choked"],
                        "upstream_regime": state["upstream_regime"],
                    }
                )
                count += 1
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description="生成AP1000 Henry-Fauske物理数据库")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("AP1000_test/HF_validation/HF_database_v1"),
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=max(1, min(7, (os.cpu_count() or 2) - 1)),
        help="并行工作进程数，默认最多使用7个",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="仅生成前N个状态；0表示生成完整网格，适合快速试运行",
    )
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    samples = 建立热力状态网格()
    if args.limit > 0:
        samples = samples[: args.limit]

    checkpoint = args.output / "HF_state_database_checkpoint.csv"
    final_state_path = args.output / "HF_state_database.csv"
    existing = 读取已有结果(checkpoint if checkpoint.exists() else final_state_path)
    pending = [sample for sample in samples if sample["state_id"] not in existing]

    print(f"状态网格总数：{len(samples)}")
    print(f"已有结果：{len(existing)}，本次待计算：{len(pending)}")
    print(f"固定参数：C_ne={C_NE}，Cd={CD_REFERENCE}，背压={P_DOWN_PA} Pa")
    print(f"并行进程数：{args.workers}")

    start_all = time.perf_counter()
    completed_since_checkpoint = 0
    if pending:
        with ProcessPoolExecutor(max_workers=args.workers, initializer=初始化工作进程) as executor:
            future_map = {executor.submit(计算单个状态, sample): sample["state_id"] for sample in pending}
            for completed_total, future in enumerate(as_completed(future_map), start=1):
                result = future.result()
                existing[result["state_id"]] = result
                completed_since_checkpoint += 1

                if completed_since_checkpoint >= 25 or completed_total == len(pending):
                    ordered_checkpoint = [existing[key] for key in sorted(existing)]
                    写入状态表(checkpoint, ordered_checkpoint)
                    completed_since_checkpoint = 0
                    elapsed = time.perf_counter() - start_all
                    print(f"进度：{completed_total}/{len(pending)}，已用时{elapsed:.1f} s")

    final_rows = [existing[sample["state_id"]] for sample in samples if sample["state_id"] in existing]
    final_rows.sort(key=lambda row: row["state_id"])
    for row in final_rows:
        row["quality_flag"] = 生成质量标记(row)
    写入状态表(final_state_path, final_rows)
    expanded_count = 写入尺寸展开表(args.output / "HF_break_database_2_4_6inch.csv", final_rows)

    successful = [row for row in final_rows if str(row.get("converged", "")).lower() in {"true", "1"}]
    failed = [row for row in final_rows if row not in successful]
    choked_count = sum(str(row.get("choked", "")).lower() in {"true", "1"} for row in successful)
    train_count = sum(row["split"] == "train" for row in successful)
    test_count = sum(row["split"] == "test" for row in successful)
    quality_flag_counts = {
        flag: sum(row["quality_flag"] == flag for row in final_rows)
        for flag in sorted({row["quality_flag"] for row in final_rows})
    }
    elapsed_all = time.perf_counter() - start_all
    metadata = {
        "database_name": "AP1000_HF_database_v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "purpose": "训练和验证物理约束快速临界流预测模型",
        "independent_of_RELAP5": True,
        "fixed_parameters": {
            "C_ne": C_NE,
            "Cd_reference": CD_REFERENCE,
            "p_down_Pa": P_DOWN_PA,
            "quadrature_order": 24,
            "scan_points": 36,
        },
        "sampling": {
            "pressure_MPa": PRESSURE_MPA,
            "subcooling_K": SUBCOOLING_K,
            "two_phase_quality": TWO_PHASE_QUALITY,
            "superheat_K": SUPERHEAT_K,
        },
        "counts": {
            "state_rows": len(final_rows),
            "successful_rows": len(successful),
            "failed_rows": len(failed),
            "train_rows": train_count,
            "test_rows": test_count,
            "choked_rows": choked_count,
            "unchoked_rows": len(successful) - choked_count,
            "expanded_2_4_6_rows": expanded_count,
            "quality_flags": quality_flag_counts,
        },
        "run": {"workers": args.workers, "elapsed_s": elapsed_all},
        "diameter_expansion": {
            name: {"diameter_m": diameter, "area_m2": math.pi * diameter**2 / 4.0}
            for name, diameter in DIAMETERS.items()
        },
        "important_note": "状态表预测质量通量；2/4/6英寸流量由同一质量通量乘破口面积得到，未分别调参。",
    }
    (args.output / "HF_database_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(json.dumps(metadata["counts"], ensure_ascii=False, indent=2))
    print(f"本次总耗时：{elapsed_all:.1f} s")
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
