"""用较高数值精度复核CFT-24统一校准参数，并输出逐点曲线。"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from hf_reference import HFConfig, HenryFauskeSolver


def main() -> int:
    input_path = Path("AP1000_test/HF_validation/CFT24_results/CFT24逐点验证结果.csv")
    output_dir = Path("AP1000_test/HF_validation/CFT24_uniform_calibration")
    summary_path = output_dir / "统一参数搜索总结.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    c_ne = float(summary["最优候选"]["C_ne"])
    cd = float(summary["最优候选"]["Cd_采用值"])

    with input_path.open("r", encoding="utf-8-sig", newline="") as file:
        source_rows = list(csv.DictReader(file))

    solver = HenryFauskeSolver(
        HFConfig(
            nonequilibrium_constant=c_ne,
            discharge_coefficient=cd,
            quadrature_order=24,
            scan_points=36,
        )
    )
    rows: list[dict] = []
    for source in source_rows:
        result = solver.solve(
            float(source["实测压力_Pa"]),
            float(source["入口比焓_J_kg"]),
            101325.0,
            0.500,
        )
        measured = float(source["实测质量流量_kg_s"])
        rows.append(
            {
                "时间_s": float(source["时间_s"]),
                "实测质量流量_kg_s": measured,
                "校准模型质量流量_kg_s": result.m_flow,
                "误差_kg_s": result.m_flow - measured,
                "临界压力_Pa": result.critical_pressure,
                "喉部干度": result.xc,
                "是否阻塞": result.choked,
            }
        )

    with (output_dir / "CFT24校准参数逐点结果.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    time_values = np.asarray([row["时间_s"] for row in rows])
    measured = np.asarray([row["实测质量流量_kg_s"] for row in rows])
    calculated = np.asarray([row["校准模型质量流量_kg_s"] for row in rows])
    error = calculated - measured
    rmse = float(np.sqrt(np.mean(error**2)))
    measured_mass = float(np.trapezoid(measured, time_values))
    calculated_mass = float(np.trapezoid(calculated, time_values))
    verification = {
        "固定参数": {"C_ne": c_ne, "Cd": cd},
        "数值设置": {"积分阶数": 24, "压力扫描点": 36},
        "时间点数": len(rows),
        "均方根误差_kg_s": rmse,
        "NRMSE_按实测均值归一": rmse / float(np.mean(measured)),
        "平均相对偏差": float(np.mean(error) / np.mean(measured)),
        "平均绝对相对误差": float(np.mean(np.abs(error) / measured)),
        "累计排放质量相对误差": (calculated_mass - measured_mass) / measured_mass,
        "全部时刻均为阻塞流": all(row["是否阻塞"] for row in rows),
        "结果性质": "CFT-24统一校准后的训练集复核，不是独立验证",
    }
    (output_dir / "CFT24校准参数高精度复核.json").write_text(
        json.dumps(verification, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(verification, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
