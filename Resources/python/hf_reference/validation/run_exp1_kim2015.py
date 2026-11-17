"""Experiment 1: existing relap_hf.py versus Kim 2015 diagnostic HF."""

from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

import matplotlib
import numpy as np
from iapws import IAPWS97

matplotlib.use("Agg")
import matplotlib.pyplot as plt


PYTHON_ROOT = Path(__file__).resolve().parents[2]
if str(PYTHON_ROOT) not in sys.path:
    sys.path.insert(0, str(PYTHON_ROOT))
PROJECT_ROOT = Path(__file__).resolve().parents[4]

from hf_reference import (
    HFConfig,
    HenryFauskeSolver,
    Kim2015ExtendedHFSolver,
    RELAPHenryFauskeSolver,
)


DATA_PATH = PROJECT_ROOT / "AP1000_test/HF_validation/references/Sozzi_Sutherland_Table_A1_24points.csv"
OUTPUT_DIR = PROJECT_ROOT / "AP1000_test/HF_validation/EXP1_Kim2015"
D_M = 0.0127
L_M = 0.5127
L_OVER_D = L_M / D_M
P_BACK = 101325.0


def load_rows() -> list[dict[str, str]]:
    with DATA_PATH.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 24:
        raise ValueError(f"应读取24个既有 Sozzi 点，实际为{len(rows)}")
    return rows


def relative_metrics(predicted: np.ndarray, measured: np.ndarray) -> tuple[float, float]:
    rel = (predicted - measured) / measured
    return float(np.mean(np.abs(rel))), float(np.mean(rel))


def absolute_metrics(predicted: np.ndarray, measured: np.ndarray) -> tuple[float, float]:
    error = predicted - measured
    return float(np.mean(np.abs(error))), float(np.mean(error))


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def paired_scatter(measured, baseline, kim, xlabel, ylabel, filename):
    low = float(min(np.min(measured), np.min(baseline), np.min(kim)))
    high = float(max(np.max(measured), np.max(baseline), np.max(kim)))
    fig, ax = plt.subplots(figsize=(6.4, 5.2), constrained_layout=True)
    ax.plot([low, high], [low, high], "k--", label="1:1")
    ax.scatter(measured, baseline, marker="s", label="Prior 27% HF baseline")
    ax.scatter(measured, kim, marker="o", facecolors="none", edgecolors="C3", label="Kim diagnostic")
    ax.set(xlabel=xlabel, ylabel=ylabel)
    ax.grid(alpha=0.25)
    ax.legend()
    fig.savefig(OUTPUT_DIR / filename, dpi=180)
    plt.close(fig)


def point_error_plot(point_ids, baseline, kim, ylabel, filename):
    x = np.arange(1, len(point_ids) + 1)
    fig, ax = plt.subplots(figsize=(8.5, 4.6), constrained_layout=True)
    ax.axhline(0.0, color="black", linewidth=0.8)
    ax.plot(x, baseline, "s-", label="Prior 27% HF baseline", ms=4)
    ax.plot(x, kim, "o-", label="Kim diagnostic", ms=4)
    ax.set(xlabel="Sozzi point index", ylabel=ylabel, xticks=x)
    ax.tick_params(axis="x", labelrotation=60, labelsize=7)
    ax.grid(alpha=0.25)
    ax.legend()
    fig.savefig(OUTPUT_DIR / filename, dpi=180)
    plt.close(fig)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = load_rows()
    # 这是此前产生约27% Gc MAPE 的同一基线配置。旧验证脚本实际调用
    # solver.py，而不是指导书文字中误写的 relap_hf.py。
    baseline_solver = HenryFauskeSolver(HFConfig(
        nonequilibrium_constant=0.025,
        discharge_coefficient=1.0,
        quadrature_order=24,
        scan_points=36,
    ))
    relap_audit_solver = RELAPHenryFauskeSolver()
    kim_solver = Kim2015ExtendedHFSolver()

    audit_rows: list[dict] = []
    ab_rows: list[dict] = []
    for row in rows:
        p0 = float(row["p0_kPa"]) * 1.0e3
        h0 = float(row["h0_kJ_kg"]) * 1.0e3
        pc_exp = float(row["pt_kPa"]) * 1.0e3
        xc_exp = float(row["xt"])
        gc_exp = float(row["g_exp_kg_m2_s"])
        liquid = IAPWS97(P=p0 * 1e-6, x=0)
        vapor = IAPWS97(P=p0 * 1e-6, x=1)
        hf, hg = float(liquid.h) * 1e3, float(vapor.h) * 1e3
        regime, x0_iapws = kim_solver.classify_inlet(p0, h0)
        audit_rows.append({
            "test_id": row["point_id"], "P0_Pa": p0, "h0_J_kg": h0,
            "Pc_exp_Pa": pc_exp, "xc_exp": xc_exp, "Gc_exp_kg_m2_s": gc_exp,
            "D_m": D_M, "L_m": L_M, "L_over_D": L_OVER_D,
            "geometry_solver_rule": "DO NOT FEED INTO HF SOLVER",
            "hf_sat_J_kg": hf, "hg_sat_J_kg": hg,
            "x0_table": float(row["x0"]), "x0_iapws": x0_iapws,
            "inlet_regime": regime,
        })

        base = baseline_solver.solve(p0, h0, P_BACK, D_M)
        relap = relap_audit_solver.solve(p0, h0, P_BACK, D_M)
        kim = kim_solver.solve(p0, h0, P_BACK, D_M)
        pc_base = float(base.critical_pressure)
        xc_base = float(base.xc)
        gc_base = float(base.Gc)
        ab_rows.append({
            "test_id": row["point_id"], "P0_Pa": p0, "h0_J_kg": h0,
            "D_m": D_M, "L_m": L_M, "L_over_D": L_OVER_D,
            "geometry_used_by_solver": False,
            "Pc_exp_Pa": pc_exp, "xc_exp": xc_exp, "Gc_exp_kg_m2_s": gc_exp,
            "Pc_baseline_Pa": pc_base, "xc_baseline": xc_base, "Gc_baseline_kg_m2_s": gc_base,
            "Pc_relap_hf_audit_Pa": float(relap.critical_pressure),
            "xc_relap_hf_audit": float(relap.equilibrium_quality_c),
            "Gc_relap_hf_audit_kg_m2_s": float(relap.Gc),
            "Pc_kim_Pa": kim.Pc, "xc_kim": kim.xc, "Gc_kim_kg_m2_s": kim.Gc,
            "err_Pc_baseline": (pc_base-pc_exp)/pc_exp,
            "err_Pc_kim": (kim.Pc-pc_exp)/pc_exp,
            "err_xc_baseline": xc_base-xc_exp,
            "err_xc_kim": kim.xc-xc_exp,
            "err_Gc_baseline": (gc_base-gc_exp)/gc_exp,
            "err_Gc_kim": (kim.Gc-gc_exp)/gc_exp,
            "kim_branch": kim.formula_branch, "kim_converged": kim.converged,
            "kim_strict_reproduction": kim.strict_reproduction,
            "kim_root_residual": kim.root_residual, "kim_iterations": kim.iterations,
            "kim_number_of_roots": kim.number_of_roots, "kim_selected_root": kim.selected_root,
            "kim_C": kim.contraction_coefficient, "kim_Cd": kim.discharge_coefficient,
            "kim_source_assumptions": kim.source_assumptions,
        })

    write_csv(OUTPUT_DIR / "inlet_regime_audit.csv", audit_rows)
    write_csv(OUTPUT_DIR / "sozzi_ab.csv", ab_rows)

    def arr(name):
        return np.asarray([float(row[name]) for row in ab_rows])
    pc_e, pc_a, pc_b = arr("Pc_exp_Pa"), arr("Pc_baseline_Pa"), arr("Pc_kim_Pa")
    xc_e, xc_a, xc_b = arr("xc_exp"), arr("xc_baseline"), arr("xc_kim")
    gc_e, gc_a, gc_b = arr("Gc_exp_kg_m2_s"), arr("Gc_baseline_kg_m2_s"), arr("Gc_kim_kg_m2_s")
    pc_r, xc_r, gc_r = arr("Pc_relap_hf_audit_Pa"), arr("xc_relap_hf_audit"), arr("Gc_relap_hf_audit_kg_m2_s")
    pc_a_mape, pc_a_mre = relative_metrics(pc_a, pc_e)
    pc_b_mape, pc_b_mre = relative_metrics(pc_b, pc_e)
    gc_a_mape, gc_a_mre = relative_metrics(gc_a, gc_e)
    gc_b_mape, gc_b_mre = relative_metrics(gc_b, gc_e)
    xc_a_mae, xc_a_bias = absolute_metrics(xc_a, xc_e)
    xc_b_mae, xc_b_bias = absolute_metrics(xc_b, xc_e)
    pc_r_mape, pc_r_mre = relative_metrics(pc_r, pc_e)
    gc_r_mape, gc_r_mre = relative_metrics(gc_r, gc_e)
    xc_r_mae, xc_r_bias = absolute_metrics(xc_r, xc_e)
    metric_rows = [
        {"quantity":"Pc", "model":"baseline_prior_solver_CNE_0p025", "primary_metric":"MAPE", "primary_value":pc_a_mape, "signed_metric":"MRE", "signed_value":pc_a_mre},
        {"quantity":"Pc", "model":"kim2015_diagnostic", "primary_metric":"MAPE", "primary_value":pc_b_mape, "signed_metric":"MRE", "signed_value":pc_b_mre},
        {"quantity":"Pc", "model":"relap_hf_py_audit", "primary_metric":"MAPE", "primary_value":pc_r_mape, "signed_metric":"MRE", "signed_value":pc_r_mre},
        {"quantity":"Gc", "model":"baseline_prior_solver_CNE_0p025", "primary_metric":"MAPE", "primary_value":gc_a_mape, "signed_metric":"MRE", "signed_value":gc_a_mre},
        {"quantity":"Gc", "model":"kim2015_diagnostic", "primary_metric":"MAPE", "primary_value":gc_b_mape, "signed_metric":"MRE", "signed_value":gc_b_mre},
        {"quantity":"Gc", "model":"relap_hf_py_audit", "primary_metric":"MAPE", "primary_value":gc_r_mape, "signed_metric":"MRE", "signed_value":gc_r_mre},
        {"quantity":"xc", "model":"baseline_prior_solver_CNE_0p025", "primary_metric":"MAE", "primary_value":xc_a_mae, "signed_metric":"Bias", "signed_value":xc_a_bias},
        {"quantity":"xc", "model":"kim2015_diagnostic", "primary_metric":"MAE", "primary_value":xc_b_mae, "signed_metric":"Bias", "signed_value":xc_b_bias},
        {"quantity":"xc", "model":"relap_hf_py_audit", "primary_metric":"MAE", "primary_value":xc_r_mae, "signed_metric":"Bias", "signed_value":xc_r_bias},
    ]
    write_csv(OUTPUT_DIR / "metrics_summary.csv", metric_rows)

    ids = [row["test_id"] for row in ab_rows]
    paired_scatter(pc_e/1e6, pc_a/1e6, pc_b/1e6, "Experimental Pc (MPa)", "Predicted Pc (MPa)", "Pc_pred_vs_exp.png")
    paired_scatter(gc_e/1e3, gc_a/1e3, gc_b/1e3, "Experimental Gc (10^3 kg m^-2 s^-1)", "Predicted Gc (10^3 kg m^-2 s^-1)", "Gc_pred_vs_exp.png")
    paired_scatter(xc_e, xc_a, xc_b, "Experimental xc", "Predicted xc", "xc_pred_vs_exp.png")
    point_error_plot(ids, 100*(pc_a-pc_e)/pc_e, 100*(pc_b-pc_e)/pc_e, "Pc relative error (%)", "Pc_relative_error.png")
    point_error_plot(ids, 100*(gc_a-gc_e)/gc_e, 100*(gc_b-gc_e)/gc_e, "Gc relative error (%)", "Gc_relative_error.png")
    point_error_plot(ids, xc_a-xc_e, xc_b-xc_e, "xc absolute error", "xc_absolute_error.png")

    fig, ax = plt.subplots(figsize=(6.4, 4.8), constrained_layout=True)
    ax.scatter(np.full_like(gc_b, L_OVER_D), 100*(gc_b-gc_e)/gc_e, facecolors="none", edgecolors="C3")
    ax.axhline(0, color="black", linewidth=0.8)
    ax.set(xlabel="L/D (metadata only)", ylabel="Kim Gc relative error (%)",
           title="Diagnostic only: one available L/D, no trend identifiable")
    ax.grid(alpha=0.25)
    fig.savefig(OUTPUT_DIR / "Gc_error_vs_L_over_D_DIAGNOSTIC_ONLY.png", dpi=180)
    plt.close(fig)

    counts: dict[str, int] = {}
    for row in audit_rows:
        counts[row["inlet_regime"]] = counts.get(row["inlet_regime"], 0) + 1
    improvement = {
        "Pc": pc_a_mape-pc_b_mape,
        "Gc": gc_a_mape-gc_b_mape,
        "xc": xc_a_mae-xc_b_mae,
    }
    largest = max(improvement, key=lambda key: improvement[key])
    report = f"""# Experiment 1 报告：Kim 2015 Extended HF A/B

## 最终结论

**D. STRICT KIM REPRODUCTION BLOCKED BY FORMULA AMBIGUITY**

本次仍完成了可复现的诊断 A/B，但 Model B 不能称为 exact reproduction：Kim 2015 Eq. (8) / An 2020 Eq. (A7) 中无量纲 `S_t` 未定义，诊断模式暂按 `x_t` 处理。`C=1.0` 与 `Cd=1.0`，均未校准。

## 七个问题的回答

1. **公式差异。** 指导书把此前约27%的基线写成了 `relap_hf.py`，但旧验证脚本实际使用 `solver.py` 的压力路径最大流量模型（`CNE=0.025`）。`relap_hf.py` 的过冷分支才使用 RELAP-style `N=min(1,xE/0.14)` 并与冻结液体 `2(P0-Pt)/vf0` 闭合；Kim 诊断液体分支使用 0.05 阈值、Eq. (8) 的品质导数项及 Eq. (9) contraction 动量式。当前 `relap_hf.py` 两相分支本来就接近 Kim Eq. (3)+(4)。
2. **`S_t` 是否查明。** 尚未由 Henry 1970 原始公式页唯一查明。Kim 与 An 都未定义；量纲排除 entropy，二手技术综述支持它是实际出口/喉部品质，但证据只足以支持诊断假设 `S_t=x_t`。
3. **入口状态。** {counts}。判定使用 IAPWS97 同压饱和焓界限，细节见 `inlet_regime_audit.csv`。
4. **Baseline 误差。** 对“此前约27%”的同一 `solver.py` 基线：Pc MAPE={pc_a_mape:.2%}、MRE={pc_a_mre:.2%}；Gc MAPE={gc_a_mape:.2%}、MRE={gc_a_mre:.2%}；xc MAE={xc_a_mae:.5f}、Bias={xc_a_bias:.5f}。作为附加审计，当前 `relap_hf.py` 为 Pc MAPE={pc_r_mape:.2%}、Gc MAPE={gc_r_mape:.2%}、xc MAE={xc_r_mae:.5f}。
5. **Kim 诊断误差。** Pc MAPE={pc_b_mape:.2%}、MRE={pc_b_mre:.2%}；Gc MAPE={gc_b_mape:.2%}、MRE={gc_b_mre:.2%}；xc MAE={xc_b_mae:.5f}、Bias={xc_b_bias:.5f}。
6. **最大改善。** 按各自主要指标的绝对降幅，最大的是 `{largest}`；降幅为 {improvement[largest]:.5f}。由于 Model B 不是严格复现，这只能作为方向性证据。
7. **剩余误差与 L/D。** 当前 24 点全部是 Nozzle 3：D=12.7 mm、L=512.7 mm、L/D={L_OVER_D:.2f}。只有一个 L/D 水平，统计上无法判断依赖关系；诊断图只展示同一竖线上的误差分布，不拟合、不作趋势结论。

## 数据与比较口径

- 输入直接读取既有 `Sozzi_Sutherland_Table_A1_24points.csv`，未重新手抄。
- `D/L/L_over_D` 只写入输出元数据；求解器没有长度或 L/D 参数。
- 核心 Baseline 使用此前 27% 验证的 `solver.py` 输出，其结果类直接提供实际 `xc`。额外的 `relap_hf.py` 审计列只能使用该结果类提供的 `equilibrium_quality_c`，两种品质定义没有混为同一列。
- 所有内部量使用 SI，IAPWS97 调用处显式执行 Pa↔MPa、J/kg↔kJ/kg、J/(kg K)↔kJ/(kg K) 转换。
- 根通过压力扫描、符号变化区间和二分法求解；根数、选根序号、残差和迭代次数逐点保存。

## 科研边界

本实验没有加入摩阻、L/D 修正、RBF/ANN、残差拟合或经验倍率。当前结果可判断“液体分支公式结构改变会产生多大数值影响”，但在 `S_t` 原始定义未查明前，不能用它宣布 Kim 2015 已被严格复现。
"""
    (OUTPUT_DIR / "EXP1_REPORT.md").write_text(report, encoding="utf-8")
    print(f"Experiment 1 outputs written to: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
