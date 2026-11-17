"""Blind HF1971 V2 baseline on the existing CFT-24 nozzle-inlet dataset."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt


PYTHON_ROOT = Path(__file__).resolve().parents[2]
if str(PYTHON_ROOT) not in sys.path:
    sys.path.insert(0, str(PYTHON_ROOT))
PROJECT_ROOT = Path(__file__).resolve().parents[4]

from hf_reference.circular_break_hf import solve_circular_break


INPUT_PATH = PROJECT_ROOT / "Marviken_CFT/results/CFT24_Modelica_nozzle_inlet.csv"
OUTPUT_DIR = PROJECT_ROOT / "AP1000_test/HF_validation/HF1971_V2"
DIAMETER_M = 0.500
LENGTH_M = 0.166
P_BACK_PA = 101325.0


def load_existing_nozzle_inlet_data() -> list[dict[str, float]]:
    with INPUT_PATH.open("r", encoding="utf-8-sig", newline="") as stream:
        source = list(csv.DictReader(stream))
    required = {"time_s", "p_nozzle_pa", "h_nozzle_j_kg", "m_flow_kg_s"}
    if not source or not required.issubset(source[0]):
        raise ValueError(f"nozzle-inlet source is missing columns: {sorted(required)}")
    rows: list[dict[str, float]] = []
    for raw in source:
        row = {key: float(raw[key]) for key in raw}
        if not all(math.isfinite(row[name]) for name in required):
            raise ValueError("source contains non-finite nozzle-inlet values")
        if row["p_nozzle_pa"] <= P_BACK_PA or row["h_nozzle_j_kg"] <= 0.0:
            raise ValueError("invalid nozzle-inlet pressure or enthalpy")
        if row["m_flow_kg_s"] >= 0.0:
            raise ValueError("expected negative FluidPort discharge sign in source m_flow")
        rows.append(row)
    times = np.asarray([row["time_s"] for row in rows])
    if len(rows) != 53 or times[0] != 2.0 or times[-1] != 54.0:
        raise ValueError("expected the previously processed CFT-24 2-54 s, 53-point dataset")
    if np.any(np.diff(times) <= 0.0):
        raise ValueError("source times must be strictly increasing")
    return rows


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def pearson(x: np.ndarray, y: np.ndarray) -> float | None:
    if len(x) < 3 or np.ptp(x) <= 1e-14 or np.ptp(y) <= 1e-14:
        return None
    return float(np.corrcoef(x, y)[0, 1])


def rank_values(values: np.ndarray) -> np.ndarray:
    order = np.argsort(values, kind="mergesort")
    ranks = np.empty(len(values), dtype=float)
    ranks[order] = np.arange(len(values), dtype=float)
    unique, inverse, counts = np.unique(values, return_inverse=True, return_counts=True)
    if np.any(counts > 1):
        for index in range(len(unique)):
            mask = inverse == index
            ranks[mask] = float(np.mean(ranks[mask]))
    return ranks


def spearman(x: np.ndarray, y: np.ndarray) -> float | None:
    if np.ptp(x) <= 1e-14 or np.ptp(y) <= 1e-14:
        return None
    return pearson(rank_values(x), rank_values(y))


def save_relation_plot(x, y, xlabel, filename, *, note=None):
    fig, ax = plt.subplots(figsize=(6.8, 5.0), constrained_layout=True)
    colors = np.arange(len(y))
    scatter = ax.scatter(x, y, c=colors, cmap="viridis", s=34)
    ax.axhline(1.0, color="black", linestyle="--", linewidth=1.0)
    ax.set(xlabel=xlabel, ylabel="F_exp = G_exp / G_HF")
    if note:
        ax.set_title(note)
    ax.grid(alpha=0.25)
    fig.colorbar(scatter, ax=ax, label="time-point order")
    fig.savefig(OUTPUT_DIR / filename, dpi=190)
    plt.close(fig)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    source_rows = load_existing_nozzle_inlet_data()
    area = math.pi * DIAMETER_M**2 / 4.0
    result_rows: list[dict[str, object]] = []
    for raw in source_rows:
        p_up = raw["p_nozzle_pa"]
        h_up = raw["h_nozzle_j_kg"]
        measured_flow = -raw["m_flow_kg_s"]
        g_exp = measured_flow / area
        result = solve_circular_break(
            p_up, h_up, P_BACK_PA, DIAMETER_M, LENGTH_M,
            geometry_mode="unity_baseline",
        )
        relative_error = (result.Gc_hf - g_exp) / g_exp
        result_rows.append({
            "test_id": f"CFT24_t{int(raw['time_s']):03d}",
            "time_s": raw["time_s"],
            "P0_Pa": p_up,
            "h0_J_kg": h_up,
            "input_pressure_field": "p_nozzle_pa",
            "input_enthalpy_field": "h_nozzle_j_kg",
            "explicitly_not_used": "p_bottom_pa|h_bottom_j_kg",
            "D_m": DIAMETER_M,
            "L_m": LENGTH_M,
            "L_over_D": LENGTH_M / DIAMETER_M,
            "area_m2": area,
            "measured_outflow_kg_s": measured_flow,
            "upstream_regime": result.upstream_regime,
            "x0": result.x0,
            "Pc_hf_Pa": result.critical_pressure,
            "xE_c": result.equilibrium_quality_c,
            "N_c": result.nonequilibrium_factor_c,
            "Gc_hf_kg_m2_s": result.Gc_hf,
            "Gc_exp_kg_m2_s": g_exp,
            "relative_error": relative_error,
            "abs_relative_error": abs(relative_error),
            "F_exp": g_exp / result.Gc_hf,
            "F_geo_used": result.geometry_factor,
            "m_flow_hf_kg_s": result.m_flow,
            "is_choked": result.is_choked,
            "hf_branch": result.hf_branch,
            "converged": result.converged,
            "root_residual": result.root_residual,
            "iterations": result.iterations,
        })
    output_csv = OUTPUT_DIR / "marviken_short_hf1971_baseline.csv"
    write_csv(output_csv, result_rows)

    def values(name: str) -> np.ndarray:
        return np.asarray([float(row[name]) for row in result_rows])

    p0 = values("P0_Pa")
    h0 = values("h0_J_kg")
    x_e = values("xE_c")
    g_hf = values("Gc_hf_kg_m2_s")
    g_exp = values("Gc_exp_kg_m2_s")
    f_exp = values("F_exp")
    relative = values("relative_error")
    regimes = [str(row["upstream_regime"]) for row in result_rows]
    regime_counts = {name: regimes.count(name) for name in sorted(set(regimes))}

    correlations = {
        "P0": {"pearson": pearson(p0, f_exp), "spearman": spearman(p0, f_exp)},
        "h0": {"pearson": pearson(h0, f_exp), "spearman": spearman(h0, f_exp)},
        "xE_c": {"pearson": pearson(x_e, f_exp), "spearman": spearman(x_e, f_exp)},
        "L_over_D": {"pearson": None, "spearman": None},
    }
    f_cv = float(np.std(f_exp, ddof=1) / np.mean(f_exp))
    # Only one geometry is available, and its nozzle-inlet state was reconstructed
    # by a discharge line driven by measured flow.  State correlations are useful
    # diagnostics but cannot identify a transferable geometry/state law.
    classification = "E. insufficient data"

    save_relation_plot(
        np.full_like(f_exp, LENGTH_M / DIAMETER_M), f_exp, "L/D",
        "F_exp_vs_L_over_D.png",
        note="CFT-24 only: one L/D value, no L/D dependence identifiable",
    )
    save_relation_plot(p0 / 1e6, f_exp, "Nozzle-upstream pressure P0 (MPa)", "F_exp_vs_P0.png")
    save_relation_plot(h0 / 1e3, f_exp, "Nozzle-upstream enthalpy h0 (kJ/kg)", "F_exp_vs_h0.png")
    save_relation_plot(x_e, f_exp, "HF1971 throat equilibrium quality xE,c", "F_exp_vs_xE_c.png")

    times = values("time_s")
    fig, ax = plt.subplots(figsize=(8.2, 4.8), constrained_layout=True)
    ax.plot(times, g_exp / 1e3, "k-", linewidth=2.2, label="CFT-24 measured")
    ax.plot(times, g_hf / 1e3, color="#D55E00", linewidth=2.0, label="HF1971, F_geo=1")
    ax.set(xlabel="Time (s)", ylabel="Mass flux (10^3 kg m^-2 s^-1)")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.savefig(OUTPUT_DIR / "Gc_time_baseline_vs_experiment.png", dpi=190)
    plt.close(fig)

    legacy_hashes = {}
    for filename in ("solver.py", "relap_hf.py", "extended_hf_kim2015.py"):
        path = PYTHON_ROOT / "hf_reference" / filename
        legacy_hashes[filename] = hashlib.sha256(path.read_bytes()).hexdigest()

    metrics = {
        "dataset": "Marviken CFT-24 existing nozzle-inlet reconstruction, 2-54 s",
        "input_path": str(INPUT_PATH),
        "point_count": len(result_rows),
        "input_boundary": {
            "pressure": "p_nozzle_pa",
            "enthalpy": "h_nozzle_j_kg",
            "vessel_bottom_fields_used": False,
        },
        "geometry": {"D_m": DIAMETER_M, "L_m": LENGTH_M, "L_over_D": LENGTH_M / DIAMETER_M},
        "fixed_model": {"CNE_relation": "min(1,xE/0.14)", "F_geo": 1.0, "Cd_0p84_used": False},
        "regime_counts": regime_counts,
        "MAPE_G": float(np.mean(np.abs(relative))),
        "MRE_G": float(np.mean(relative)),
        "F_exp": {
            "mean": float(np.mean(f_exp)),
            "median": float(np.median(f_exp)),
            "min": float(np.min(f_exp)),
            "max": float(np.max(f_exp)),
            "std": float(np.std(f_exp, ddof=1)),
            "coefficient_of_variation": f_cv,
        },
        "F_exp_correlations": correlations,
        "Q5_classification": classification,
        "all_converged": all(bool(row["converged"]) for row in result_rows),
        "all_choked": all(bool(row["is_choked"]) for row in result_rows),
        "max_root_residual": max(float(row["root_residual"]) for row in result_rows),
        "legacy_source_sha256": legacy_hashes,
        "identifiability_limit": (
            "Only CFT-24 (one L/D) has an existing nozzle-inlet reconstruction, and that reconstruction "
            "was generated by a discharge-line model driven by measured mass flow. Correlations do not "
            "identify a transferable geometry or thermodynamic correction."
        ),
    }
    (OUTPUT_DIR / "HF1971_V2_summary.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    c_p = correlations["P0"]["pearson"]
    c_h = correlations["h0"]["pearson"]
    c_x = correlations["xE_c"]["pearson"]
    report = f"""# HF1971 圆形短破口基础模型 V2 报告

## 结论

本轮建立了不含几何变量的 HF1971 热力核心，并以 `F_geo=1.0` 对既有 Marviken CFT-24 喷嘴入口数据进行了 53 点基线验证。没有拟合 CNE、几何因子或 0.84 排放系数。

特别核对：HF 输入使用 `p_nozzle_pa` 与 `h_nozzle_j_kg`；`p_bottom_pa` 和 `h_bottom_j_kg` 没有进入求解器。

## 五个问题

### Q1 新核心与旧实现的差异

- `solver.py` 是沿等熵压力路径构造实际品质并搜索质量通量最大值的参考模型；它不是本轮要求的 HF1971 两方程求交闭合。
- `relap_hf.py` 的液体分支与新核心最接近，但旧文件还承担背压、直径、面积、质量流量和 RELAP 命名。本轮把纯 `(P0,h0)->(Pc,Gc)` 热力核心独立出来。
- 新核心液体分支用 `G_HF^2` 与 `2(P0-Pt)/v_l0` 的交点；两相分支沿用经审计的 HF1971 临界流式与整体动量式联立。核心接口看不到 D、L 或 L/D。

### Q2 CNE=0.025 是否删除

是。新核心没有可调 CNE 参数，也没有 `0.025`。唯一关系固定为 `N=min(1,xE/0.14)`。

### Q3 两个入口分支的 N

是。液体和两相入口都调用同一个 0.14 关系；没有混入 Henry 1970 的 `20*xE`。本次入口分布为：{regime_counts}。

### Q4 CFT-24 误差

- `MAPE_G = {metrics['MAPE_G']:.2%}`
- `MRE_G = {metrics['MRE_G']:.2%}`

正 MRE 表示 HF1971 理想核心总体高估实验质量通量。

### Q5 F_exp 的表现

**{classification}**

`F_exp=G_exp/G_HF`：均值 {metrics['F_exp']['mean']:.4f}，中位数 {metrics['F_exp']['median']:.4f}，范围 {metrics['F_exp']['min']:.4f}–{metrics['F_exp']['max']:.4f}，变异系数 {f_cv:.2%}。

诊断 Pearson 相关系数：P0={c_p:.3f}，h0={c_h:.3f}，xE,c={c_x:.3f}。但这些不能升级为修正关系：当前只有 CFT-24 一个 L/D={LENGTH_M/DIAMETER_M:.3f}，而且喷嘴入口状态来自“实测流量驱动排放管”的单向重构，状态和评分流量并非完全独立。需取得 CFT-21/CFT-15 同样的喷嘴入口重构或直接测点后，才能区分 constant、L/D、thermodynamic 或 coupling。

## 数据与几何

- 时间：2–54 s，每秒一点，共 53 点。
- 圆孔：D={DIAMETER_M:.3f} m，L={LENGTH_M:.3f} m，L/D={LENGTH_M/DIAMETER_M:.3f}。
- 实验质量通量由 `G_exp=(-m_flow_kg_s)/(pi*D^2/4)` 得到；负号只用于转换 TRANSFORM FluidPort 的流出符号约定。
- 所有点均收敛：{metrics['all_converged']}；均为阻塞流：{metrics['all_choked']}；最大根残差 {metrics['max_root_residual']:.3e}。

## 下一步边界

本报告不建议现在拟合 `F_geo`。首先需要把 CFT-21 与 CFT-15 也处理成同口径的喷嘴上游 `(P0,h0)` 数据；否则 `F_exp` 对 L/D 的依赖不可识别。
"""
    (OUTPUT_DIR / "HF1971_V2_REPORT.md").write_text(report, encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
