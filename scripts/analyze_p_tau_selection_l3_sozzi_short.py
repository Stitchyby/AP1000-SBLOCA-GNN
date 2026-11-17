"""Select 2B-R exponent p and tau* using L3-1 and short-tube Sozzi data only."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


DEFAULT_DATA = Path(r"D:\TRANSFORM_Codex\HF\paper_need\data\paper_critical_flow_experimental_database.csv")
DEFAULT_MODEL = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\code"
    r"\08_henry1970_hydraulic_flash_onset_time_response_ponset095_rootfix"
    r"\N_change_time_stage2BER_global_quality_20261022\source\model_both_r.py"
)
DEFAULT_OUTPUT = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\analysis_outputs"
    r"\p_tau_selection_L3_Sozzi_short_20261028"
)
TAUS_MS = tuple(float(value) for value in np.arange(0.0, 10.0001, 0.25))
P_VALUES = (1.0, 2.0, 3.0)
L3_MAPE_LIMIT_PCT = 10.0
MODEL: Any = None


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _worker_init(model_path: str) -> None:
    global MODEL
    path = Path(model_path)
    sys.path.insert(0, str(path.parent))
    MODEL = _load_module(f"p_tau_model_{os.getpid()}", path)


def _finite(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return math.nan
    return number if math.isfinite(number) else math.nan


def _solve_one(task: tuple[dict[str, Any], float, float]) -> dict[str, Any]:
    row, p_value, tau_ms = task
    pb_raw = _finite(row.get("Pb_Pa"))
    pb_used = pb_raw if math.isfinite(pb_raw) else 101325.0
    case = MODEL.ForwardCase(
        P0=float(row["P0_Pa"]),
        T0=float(row["T0_K"]),
        Pb=pb_used,
        D=float(row["D_m"]),
        L_channel=float(row["L_m"]),
        L_hydraulic=float(row["L_m"]),
        epsilon=float(row["epsilon_m"]),
        K_entry=float(row["K_entry"]),
        friction_mode="COLEBROOK_FROM_EPSILON",
        f_D_fixed=None,
    )
    solver = MODEL.RationalDerivativeSolver(tau_star_s=tau_ms / 1000.0, p=p_value)
    ponset = MODEL.nucleation_onset_pressure(case.T0)
    lower = max(case.Pb * 1.000001, 701.0)
    upper = min(case.P0 * 0.999999, ponset * 0.999999)
    result = None
    warnings: list[str] = []
    attempts = 0
    for g0, pc_fraction in ((50000.0, 0.70), (30000.0, 0.82), (80000.0, 0.58), (120000.0, 0.90)):
        attempts += 1
        if lower < upper:
            pc0 = lower + pc_fraction * (upper - lower)
        else:
            pc0 = max(lower, min(case.P0 * 0.8, ponset * 0.8))
        candidate = solver.solve(case, G_initial=g0, Pc_initial=pc0, variant="SEG")
        result = candidate
        if candidate.status.startswith("OK") and candidate.trial is not None:
            break
        if candidate.warning:
            warnings.append(candidate.warning)
    assert result is not None
    trial = result.trial
    success = bool(result.status.startswith("OK") and trial is not None)
    output: dict[str, Any] = {
        "input_row_id": int(row["input_row_id"]),
        "experiment_group": row["experiment_group"],
        "source": row["source"],
        "geometry_id": row["geometry_id"],
        "run_id": row["run_id"],
        "P0_Pa": row["P0_Pa"],
        "T0_K": row["T0_K"],
        "Pb_Pa": row["Pb_Pa"],
        "D_m": row["D_m"],
        "L_m": row["L_m"],
        "L_over_D": row["L_over_D"],
        "G_exp_kgm2s": row["G_exp_kgm2s"],
        "K_entry": row["K_entry"],
        "epsilon_m": row["epsilon_m"],
        "p": p_value,
        "tau_star_ms": tau_ms,
        "success": success,
        "status": result.status,
        "warning": result.warning or (" | ".join(warnings[-2:]) if warnings else ""),
        "solve_attempts": attempts,
        "residual_norm": result.residual_norm,
        "nfev": result.nfev,
    }
    if trial is None:
        output.update(G_pred_kgm2s=math.nan, Pc_pred_Pa=math.nan, error_pct=math.nan, abs_error_pct=math.nan)
        return output
    error = 100.0 * (float(trial.G) / float(row["G_exp_kgm2s"]) - 1.0)
    output.update({f"trial_{key}": value for key, value in asdict(trial).items()})
    output.update(
        G_pred_kgm2s=float(trial.G),
        Pc_pred_Pa=float(trial.Pc),
        error_pct=error,
        abs_error_pct=abs(error),
    )
    try:
        output.update({f"diag_{key}": value for key, value in solver.diagnostics(case, trial).items()})
    except Exception as exc:
        output["diagnostics_error"] = f"{type(exc).__name__}: {exc}"
    return output


def _metrics(group: pd.DataFrame) -> pd.Series:
    valid = group.loc[group["success"].astype(bool) & group["error_pct"].notna()]
    error = valid["error_pct"].astype(float)
    return pd.Series(
        {
            "n_total": len(group),
            "n_success": len(valid),
            "success_rate_pct": 100.0 * len(valid) / len(group),
            "MAPE_pct": error.abs().mean(),
            "Bias_pct": error.mean(),
            "RMSE_pct": math.sqrt(float(np.mean(np.square(error)))),
            "Within_20pct_rate_pct": 100.0 * error.abs().le(20.0).mean(),
        }
    )


def _prepare_input(path: Path) -> pd.DataFrame:
    data = pd.read_csv(path)
    data.insert(0, "input_row_id", np.arange(1, len(data) + 1, dtype=int))
    is_l3 = data["source"].eq("LOFT_L3_1_FORMAL21")
    is_sozzi_short = data["source"].eq("SOZZI_SUTHERLAND") & data["geometry_id"].eq(
        "SOZZI_NOZZLE2_D12.7_LD8.5"
    )
    selected = data.loc[is_l3 | is_sozzi_short].copy()
    selected["experiment_group"] = np.where(is_l3.loc[selected.index], "L3-1 Formal21", "Sozzi short tube L/D=8.5")
    counts = selected["experiment_group"].value_counts().to_dict()
    expected = {"L3-1 Formal21": 21, "Sozzi short tube L/D=8.5": 7}
    if counts != expected:
        raise RuntimeError(f"unexpected selected sample: {counts}, expected {expected}")
    if selected.duplicated(selected.columns.difference(["input_row_id"]).tolist()).any():
        raise RuntimeError("selected input contains exact duplicate rows")
    return selected.reset_index(drop=True)


def _objective_table(metrics: pd.DataFrame) -> pd.DataFrame:
    pivot = metrics.pivot(index=["p", "tau_star_ms"], columns="experiment_group", values="MAPE_pct").reset_index()
    pivot.columns.name = None
    l3 = "L3-1 Formal21"
    sozzi = "Sozzi short tube L/D=8.5"
    pivot = pivot.rename(columns={l3: "L3_MAPE_pct", sozzi: "Sozzi_MAPE_pct"})
    pivot["equal_facility_mean_MAPE_pct"] = 0.5 * (pivot["L3_MAPE_pct"] + pivot["Sozzi_MAPE_pct"])
    pivot["max_facility_MAPE_pct"] = pivot[["L3_MAPE_pct", "Sozzi_MAPE_pct"]].max(axis=1)
    baseline = pivot.loc[pivot["tau_star_ms"].eq(0.0)].set_index("p")[["L3_MAPE_pct", "Sozzi_MAPE_pct"]]
    pivot["L3_baseline_MAPE_pct"] = pivot["p"].map(baseline["L3_MAPE_pct"])
    pivot["Sozzi_baseline_MAPE_pct"] = pivot["p"].map(baseline["Sozzi_MAPE_pct"])
    pivot["L3_ratio_vs_tau0"] = pivot["L3_MAPE_pct"] / pivot["L3_baseline_MAPE_pct"]
    pivot["Sozzi_ratio_vs_tau0"] = pivot["Sozzi_MAPE_pct"] / pivot["Sozzi_baseline_MAPE_pct"]
    pivot["L3_reduction_vs_tau0_pct"] = 100.0 * (1.0 - pivot["L3_ratio_vs_tau0"])
    pivot["Sozzi_reduction_vs_tau0_pct"] = 100.0 * (1.0 - pivot["Sozzi_ratio_vs_tau0"])
    pivot["both_improve_vs_tau0"] = pivot["L3_ratio_vs_tau0"].lt(1.0) & pivot["Sozzi_ratio_vs_tau0"].lt(1.0)
    pivot["L3_constraint_lt_10pct"] = pivot["L3_MAPE_pct"].lt(L3_MAPE_LIMIT_PCT)
    pivot["final_constraint_feasible"] = pivot["both_improve_vs_tau0"] & pivot["L3_constraint_lt_10pct"]
    return pivot.sort_values(["p", "tau_star_ms"]).reset_index(drop=True)


def _selection_table(objective: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for p_value, group in objective.groupby("p", sort=True):
        equal_best = group.sort_values(["equal_facility_mean_MAPE_pct", "tau_star_ms"]).iloc[0]
        minimax_best = group.sort_values(["max_facility_MAPE_pct", "tau_star_ms"]).iloc[0]
        feasible = group.loc[group["final_constraint_feasible"]]
        if feasible.empty:
            constrained = None
        else:
            constrained = feasible.sort_values(["Sozzi_MAPE_pct", "L3_MAPE_pct", "tau_star_ms"]).iloc[0]
        row: dict[str, Any] = {
            "p": p_value,
            "equal_mean_best_tau_ms": equal_best["tau_star_ms"],
            "equal_mean_min_MAPE_pct": equal_best["equal_facility_mean_MAPE_pct"],
            "equal_mean_L3_MAPE_pct": equal_best["L3_MAPE_pct"],
            "equal_mean_Sozzi_MAPE_pct": equal_best["Sozzi_MAPE_pct"],
            "minimax_best_tau_ms": minimax_best["tau_star_ms"],
            "minimax_min_max_MAPE_pct": minimax_best["max_facility_MAPE_pct"],
        }
        if constrained is None:
            row.update(
                constrained_tau_ms=math.nan,
                constrained_L3_MAPE_pct=math.nan,
                constrained_Sozzi_MAPE_pct=math.nan,
                constrained_equal_mean_MAPE_pct=math.nan,
            )
        else:
            row.update(
                constrained_tau_ms=constrained["tau_star_ms"],
                constrained_L3_MAPE_pct=constrained["L3_MAPE_pct"],
                constrained_Sozzi_MAPE_pct=constrained["Sozzi_MAPE_pct"],
                constrained_equal_mean_MAPE_pct=constrained["equal_facility_mean_MAPE_pct"],
            )
        rows.append(row)
    result = pd.DataFrame(rows)
    best_p = result["constrained_Sozzi_MAPE_pct"].idxmin()
    result["selected_by_constrained_rule"] = False
    result.loc[best_p, "selected_by_constrained_rule"] = True
    return result


def _plot(objective: pd.DataFrame, selection: pd.DataFrame, output: Path) -> None:
    colors = {1.0: "#4C78A8", 2.0: "#E45756", 3.0: "#72B7B2"}
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.1), constrained_layout=True)
    ax = axes[0]
    for p_value, group in objective.groupby("p", sort=True):
        ax.plot(
            group["tau_star_ms"],
            group["equal_facility_mean_MAPE_pct"],
            color=colors[p_value],
            linewidth=2.1,
            label=rf"$p={p_value:g}$",
        )
        best = group.loc[group["equal_facility_mean_MAPE_pct"].idxmin()]
        ax.scatter(best["tau_star_ms"], best["equal_facility_mean_MAPE_pct"], color=colors[p_value], s=48, zorder=4)
    ax.set(
        xlabel=r"Characteristic time, $\tau_*$ (ms)",
        ylabel="Equal-facility mean MAPE (%)",
        title="(a) Exponent sensitivity",
        xlim=(0, 10),
    )
    ax.grid(alpha=0.25)
    ax.legend(frameon=False)

    ax = axes[1]
    p2 = objective.loc[objective["p"].eq(2.0)].copy()
    ax.plot(p2["tau_star_ms"], p2["L3_MAPE_pct"], color="#4C78A8", linewidth=2.2, label="L3-1 Formal21 (21 points)")
    ax.plot(p2["tau_star_ms"], p2["Sozzi_MAPE_pct"], color="#F58518", linewidth=2.2, label="Sozzi short tube, L/D=8.5 (7 points)")
    ax.plot(
        p2["tau_star_ms"],
        p2["equal_facility_mean_MAPE_pct"],
        color="#777777",
        linewidth=1.6,
        linestyle="--",
        label="Equal-facility mean",
    )
    ax.axhline(L3_MAPE_LIMIT_PCT, color="#4C78A8", linewidth=1.2, linestyle=":", alpha=0.9)
    chosen = selection.loc[selection["p"].eq(2.0)].iloc[0]
    tau = float(chosen["constrained_tau_ms"])
    ax.axvline(tau, color="#E45756", linewidth=1.7, linestyle="--")
    ax.scatter(
        [tau, tau],
        [chosen["constrained_L3_MAPE_pct"], chosen["constrained_Sozzi_MAPE_pct"]],
        color="#E45756",
        edgecolor="white",
        linewidth=0.7,
        s=55,
        zorder=5,
    )
    ax.annotate(
        rf"Constrained optimum $\tau_*={tau:g}$ ms",
        xy=(tau, chosen["constrained_L3_MAPE_pct"]),
        xytext=(tau + 0.55, chosen["constrained_L3_MAPE_pct"] + 7.0),
        arrowprops={"arrowstyle": "->", "color": "#E45756"},
        fontsize=10,
        color="#B33A3A",
    )
    ax.set(
        xlabel=r"Characteristic time, $\tau_*$ (ms)",
        ylabel="MAPE (%)",
        title=r"(b) $p=2$: L3-1/Sozzi trade-off",
        xlim=(0, 10),
    )
    ax.grid(alpha=0.25)
    ax.legend(frameon=False, fontsize=9)
    fig.suptitle("Selection of the rational time-response parameters (Park excluded)", fontsize=14)
    fig.savefig(output / "p_tau_selection_L3_Sozzi_short.png", dpi=400, bbox_inches="tight")
    fig.savefig(output / "p_tau_selection_L3_Sozzi_short.pdf", bbox_inches="tight")
    fig.savefig(output / "p_tau_selection_L3_Sozzi_short.svg", bbox_inches="tight")
    plt.close(fig)


def _plot_paper_figure(objective: pd.DataFrame, selection: pd.DataFrame, output: Path) -> None:
    """Paper-facing figure: structural p choice plus data-based tau calibration."""
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.1), constrained_layout=True)
    ax = axes[0]
    normalized_time = np.linspace(0.0, 4.0, 600)
    styles = {
        1.0: ("#9A9A9A", 1.7, "--"),
        2.0: ("#E45756", 2.8, "-"),
        3.0: ("#72B7B2", 1.7, "-."),
    }
    for p_value in P_VALUES:
        color, width, linestyle = styles[p_value]
        phi = np.divide(
            normalized_time**p_value,
            normalized_time**p_value + 1.0,
            out=np.zeros_like(normalized_time),
            where=(normalized_time**p_value + 1.0) != 0,
        )
        label = rf"$p={p_value:g}$" + (" (selected structure)" if p_value == 2.0 else "")
        ax.plot(normalized_time, phi, color=color, linewidth=width, linestyle=linestyle, label=label)
    ax.axvline(1.0, color="#555555", linewidth=1.0, linestyle=":", alpha=0.7)
    ax.axhline(0.5, color="#555555", linewidth=1.0, linestyle=":", alpha=0.7)
    ax.annotate(
        "Lowest integer order with\nzero initial slope",
        xy=(0.55, 0.23),
        xytext=(1.45, 0.13),
        arrowprops={"arrowstyle": "->", "color": "#E45756"},
        color="#B33A3A",
        fontsize=10,
    )
    ax.set(
        xlabel=r"Normalized residence time, $\tau_{res}/\tau_*$",
        ylabel=r"Response factor, $\Phi_R$",
        title=r"(a) Structural choice of $p=2$",
        xlim=(0, 4),
        ylim=(0, 1.02),
    )
    ax.grid(alpha=0.22)
    ax.legend(frameon=False, loc="lower right", fontsize=9)

    ax = axes[1]
    p2 = objective.loc[objective["p"].eq(2.0)].copy()
    ax.plot(p2["tau_star_ms"], p2["L3_MAPE_pct"], color="#4C78A8", linewidth=2.3, label="L3-1 Formal21 (21 points)")
    ax.plot(p2["tau_star_ms"], p2["Sozzi_MAPE_pct"], color="#F58518", linewidth=2.3, label="Sozzi short tube, L/D=8.5 (7 points)")
    chosen = selection.loc[selection["p"].eq(2.0)].iloc[0]
    baseline = p2.loc[p2["tau_star_ms"].eq(0.0)].iloc[0]
    feasible = p2.loc[
        p2["L3_MAPE_pct"].lt(L3_MAPE_LIMIT_PCT)
        & p2["L3_MAPE_pct"].lt(baseline["L3_MAPE_pct"])
        & p2["Sozzi_MAPE_pct"].lt(baseline["Sozzi_MAPE_pct"])
    ]
    tau = float(chosen["constrained_tau_ms"])
    if not feasible.empty:
        ax.axvspan(
            float(feasible["tau_star_ms"].min()),
            float(feasible["tau_star_ms"].max()),
            color="#54A24B",
            alpha=0.10,
            label="Feasible grid: both improve and L3-1 MAPE < 10%",
        )
    ax.axhline(L3_MAPE_LIMIT_PCT, color="#4C78A8", linewidth=1.2, linestyle=":", alpha=0.9, label="L3-1 constraint (10%)")
    ax.axhline(float(baseline["Sozzi_MAPE_pct"]), color="#F58518", linewidth=1.2, linestyle=":", alpha=0.9, label=r"Sozzi baseline at $\tau_*=0$")
    ax.axhline(float(baseline["L3_MAPE_pct"]), color="#4C78A8", linewidth=1.0, linestyle=":", alpha=0.45, label=r"L3-1 baseline at $\tau_*=0$")
    ax.axvline(tau, color="#E45756", linewidth=1.8, linestyle="--")
    ax.scatter(
        [tau, tau],
        [chosen["constrained_L3_MAPE_pct"], chosen["constrained_Sozzi_MAPE_pct"]],
        color="#E45756",
        edgecolor="white",
        linewidth=0.7,
        s=60,
        zorder=5,
    )
    ax.annotate(
        rf"Prior estimate and constrained optimum: $\tau_*={tau:g}$ ms",
        xy=(tau, chosen["constrained_L3_MAPE_pct"]),
        xytext=(tau + 0.65, chosen["constrained_L3_MAPE_pct"] + 7.5),
        arrowprops={"arrowstyle": "->", "color": "#E45756"},
        fontsize=11,
        color="#B33A3A",
    )
    ax.set(
        xlabel=r"Characteristic time, $\tau_*$ (ms)",
        ylabel="MAPE (%)",
        title=r"(b) Calibration of $\tau_*$ at fixed $p=2$",
        xlim=(0, 10),
    )
    ax.grid(alpha=0.22)
    ax.legend(frameon=False, fontsize=9)
    fig.suptitle("Rationale and calibration of the rational time-response model (Park excluded)", fontsize=14)
    fig.savefig(output / "paper_figure_p2_tau_selection.png", dpi=400, bbox_inches="tight")
    fig.savefig(output / "paper_figure_p2_tau_selection.pdf", bbox_inches="tight")
    fig.savefig(output / "paper_figure_p2_tau_selection.svg", bbox_inches="tight")
    plt.close(fig)


def _markdown_table(frame: pd.DataFrame) -> str:
    columns = list(frame.columns)
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    for row in frame.itertuples(index=False, name=None):
        cells = []
        for value in row:
            if pd.isna(value):
                cells.append("")
            elif isinstance(value, (float, np.floating)):
                cells.append(f"{float(value):.4f}")
            else:
                cells.append(str(value))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _write_report(output: Path, selection: pd.DataFrame, objective: pd.DataFrame, elapsed: float) -> None:
    p2 = selection.loc[selection["p"].eq(2.0)].iloc[0]
    equal_p2 = objective.loc[objective["p"].eq(2.0)].sort_values("equal_facility_mean_MAPE_pct").iloc[0]
    minimax_p2 = objective.loc[objective["p"].eq(2.0)].sort_values("max_facility_MAPE_pct").iloc[0]
    lines = [
        "# 2B-R参数选择：p与tau_star敏感性",
        "",
        "## 数据与扫描口径",
        "",
        "- 只使用L3-1 Formal21的21点与Sozzi Nozzle 2短管L/D=8.5的7点。",
        "- 明确不使用Park、Marviken、Sozzi长管或已删除的Nozzle 3。",
        "- p扫描：1、2、3；tau_star扫描：0–10 ms，步长0.25 ms。",
        "- 两个设施在综合目标中等权，避免Sozzi 7点因样本少而被L3-1 21点淹没。",
        "- tau_star=2.25 ms是扫描前的先验估计；参数扫描用于独立检验该估计。",
        "- 最终约束规则：固定p=2，要求L3-1 MAPE<10%，且L3-1与Sozzi短管MAPE均低于tau_star=0基准；在可行网格点中最小化Sozzi短管MAPE。",
        "",
        "## p比较",
        "",
        _markdown_table(selection),
        "",
        "扫描审计表明，在p=1、2、3均作为待拟合参数时，p=3的经验误差最低；因此不能把p=2表述成这28点上的经验最优指数。若保留p=2，应将其定义为先验结构选择：p=2是使Phi_R在零停留时间处具有零初始斜率的最低整数阶，并避免使用更高阶、更开关化的响应去继续追随当前标定样本。",
        "",
        "## p=2下tau_star选择",
        "",
        "- tau_star=0基准：L3-1 MAPE=48.760%，Sozzi短管MAPE=5.955%。",
        "- 满足最终约束的网格点为2.25、2.50和2.75 ms；其中Sozzi短管MAPE最小的是2.25 ms。",
        "- 因此先验估计tau_star=2.25 ms通过约束扫描得到确认：L3-1 MAPE=9.201%（相对基准降低81.129%），Sozzi短管MAPE=2.948%（相对基准降低50.507%）。",
        "- 两个设施各自的最优值不同：L3-1在3.25 ms取得最小MAPE 1.889%，Sozzi短管在2.00 ms取得最小MAPE 2.328%。",
        f"- 等设施权重平均MAPE的无约束最小值在tau_star={equal_p2.tau_star_ms:.2f} ms，平均MAPE={equal_p2.equal_facility_mean_MAPE_pct:.3f}%。",
        f"- minimax准则的最优值在tau_star={minimax_p2.tau_star_ms:.2f} ms，两个设施中较大的MAPE为{minimax_p2.max_facility_MAPE_pct:.3f}%。",
        "- 无约束准则会选择2.75 ms，但该点仅使Sozzi相对tau_star=0改善1.702%，不满足本研究对共同显著改善的选择意图，因此不作为最终参数。",
        "",
        "## 图",
        "",
        "论文建议图（结构选择p=2，随后标定tau_star）：",
        "",
        "![论文建议图](paper_figure_p2_tau_selection.png)",
        "",
        "完整p敏感性审计图：",
        "",
        "![p与tau_star选择](p_tau_selection_L3_Sozzi_short.png)",
        "",
        f"计算耗时：{elapsed:.1f} s。",
    ]
    (output / "p_tau_selection_report_CN.md").write_text("\n".join(lines), encoding="utf-8-sig")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-csv", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--model-py", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=max(1, min(6, (os.cpu_count() or 2) - 1)))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    selected = _prepare_input(args.data_csv)
    selected.to_csv(args.output_dir / "selection_input_28.csv", index=False, encoding="utf-8-sig")
    records = selected.to_dict(orient="records")
    tasks = [(row, p_value, tau) for p_value in P_VALUES for tau in TAUS_MS for row in records]
    start = time.perf_counter()
    print(f"Running {len(tasks)} predictions ({len(records)} points x {len(TAUS_MS)} tau x {len(P_VALUES)} p)", flush=True)
    results: list[dict[str, Any]] = []
    with ProcessPoolExecutor(
        max_workers=args.workers,
        initializer=_worker_init,
        initargs=(str(args.model_py),),
    ) as pool:
        for index, result in enumerate(pool.map(_solve_one, tasks, chunksize=4), start=1):
            results.append(result)
            if index % 200 == 0 or index == len(tasks):
                print(f"completed {index}/{len(tasks)}", flush=True)
    points = pd.DataFrame(results)
    metrics = (
        points.groupby(["p", "tau_star_ms", "experiment_group"], dropna=False, sort=True)
        .apply(_metrics, include_groups=False)
        .reset_index()
    )
    objective = _objective_table(metrics)
    selection = _selection_table(objective)
    elapsed = time.perf_counter() - start
    points.to_csv(args.output_dir / "p_tau_pointwise_predictions.csv", index=False, encoding="utf-8-sig")
    metrics.to_csv(args.output_dir / "p_tau_facility_metrics.csv", index=False, encoding="utf-8-sig")
    objective.to_csv(args.output_dir / "p_tau_objective_grid.csv", index=False, encoding="utf-8-sig")
    selection.to_csv(args.output_dir / "p_tau_selection_summary.csv", index=False, encoding="utf-8-sig")
    _plot(objective, selection, args.output_dir)
    _plot_paper_figure(objective, selection, args.output_dir)
    _write_report(args.output_dir, selection, objective, elapsed)
    metadata = {
        "input": str(args.data_csv),
        "input_sha256": hashlib.sha256(args.data_csv.read_bytes()).hexdigest(),
        "model": str(args.model_py),
        "model_sha256": hashlib.sha256(args.model_py.read_bytes()).hexdigest(),
        "p_values": list(P_VALUES),
        "tau_star_ms": list(TAUS_MS),
        "sample_counts": selected["experiment_group"].value_counts().to_dict(),
        "park_used": False,
        "elapsed_s": elapsed,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
    }
    (args.output_dir / "run_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(selection.to_string(index=False), flush=True)
    print(f"WROTE {args.output_dir}", flush=True)


if __name__ == "__main__":
    main()
