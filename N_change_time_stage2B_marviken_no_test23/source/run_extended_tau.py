"""Marviken p=2 extended tau* scan after excluding the four Test23 points.

The original Stage2B frozen inputs and outputs are read-only.  This script writes a
separate derived analysis so the exclusion remains explicit and auditable.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


HF_ROOT = Path(r"D:\TRANSFORM_Codex\HF")
BASE_ROOT = HF_ROOT / "N_change_time_stage2B"
BASE_SOURCE = BASE_ROOT / "source"
sys.path.insert(0, str(BASE_SOURCE))

from run_stage2b import SUCCESS, attach_baseline_ratios, root_audit, solve_grid  # noqa: E402


ROOT = Path(r"D:\TRANSFORM_Codex\TRANSFORM\N_change_time_stage2B_marviken_no_test23")
DATA = ROOT / "data"
OUT = ROOT / "outputs"
SOURCE_INPUT = BASE_ROOT / "data" / "frozen_inputs_670.csv"
SOURCE_RESULTS = BASE_ROOT / "outputs" / "Stage2B_all_points.csv"

P = 2.0
BASE_TAUS = (0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0)
MAX_TAU_MS = 15.0
COARSE_TAUS = (6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0)
REFINE_STEP_MS = 0.25


def metrics(frame: pd.DataFrame, scope: str) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for tau, group in frame.groupby("tau_star_ms", sort=True):
        valid = group[
            group["input_applicable"].eq(True)
            & group["status"].isin(SUCCESS)
            & group["relative_error_pct"].notna()
        ]
        error = valid["relative_error_pct"].astype(float)
        rows.append(
            {
                "scope": scope,
                "p": P,
                "tau_star_ms": float(tau),
                "n_total": int(len(group)),
                "n_success": int(len(valid)),
                "success_rate_pct": 100.0 * len(valid) / max(1, len(group)),
                "MAPE_pct": float(error.abs().mean()) if len(error) else math.nan,
                "Bias_pct": float(error.mean()) if len(error) else math.nan,
                "Median_error_pct": float(error.median()) if len(error) else math.nan,
                "P90_absolute_error_pct": float(error.abs().quantile(0.90)) if len(error) else math.nan,
                "RMSE_relative_pct": float(np.sqrt(np.mean(error**2))) if len(error) else math.nan,
            }
        )
    return pd.DataFrame(rows)


def seed_inputs(inputs: pd.DataFrame, solutions: pd.DataFrame, tau: float) -> pd.DataFrame:
    seed = solutions[solutions["tau_star_ms"].eq(tau)][["point_key", "G", "Pc"]].copy()
    if len(seed) != len(inputs) or seed["point_key"].nunique() != len(inputs):
        raise RuntimeError(f"Incomplete seed solution at tau*={tau:g} ms")
    seeded = inputs.merge(seed, on="point_key", how="left", validate="one_to_one")
    seeded["old_SEG_G"] = seeded["G"]
    seeded["old_SEG_Pc"] = seeded["Pc"]
    return seeded.drop(columns=["G", "Pc"])


def prepare() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    DATA.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    frozen = pd.read_csv(SOURCE_INPUT)
    marviken = frozen[frozen["facility"].eq("Marviken")].copy()
    removed = marviken[marviken["experiment_id"].eq("Test23")].copy()
    kept = marviken[~marviken["experiment_id"].eq("Test23")].copy()
    if len(marviken) != 546 or len(removed) != 4 or len(kept) != 542:
        raise RuntimeError(
            f"Unexpected Marviken/Test23 counts: all={len(marviken)}, "
            f"removed={len(removed)}, kept={len(kept)}"
        )
    if removed[["L_m", "D_m"]].drop_duplicates().to_numpy().tolist() != [[0.166, 0.5]]:
        raise RuntimeError("Test23 geometry does not match expected L=0.166 m, D=0.5 m")
    kept.to_csv(DATA / "marviken_inputs_no_test23_542.csv", index=False, encoding="utf-8-sig")
    removed.to_csv(DATA / "excluded_test23_4points.csv", index=False, encoding="utf-8-sig")

    existing = pd.read_csv(SOURCE_RESULTS)
    base = existing[
        existing["facility"].eq("Marviken")
        & existing["p"].eq(P)
        & ~existing["experiment_id"].eq("Test23")
        & existing["tau_star_ms"].isin(BASE_TAUS)
    ].copy()
    if len(base) != len(kept) * len(BASE_TAUS):
        raise RuntimeError(f"Unexpected cached base result count: {len(base)}")
    if base.groupby("tau_star_ms")["point_key"].nunique().ne(len(kept)).any():
        raise RuntimeError("Base tau* results do not contain the same 542 unique points")
    return kept, removed, base


def solve_extended(inputs: pd.DataFrame, base: pd.DataFrame) -> pd.DataFrame:
    seeded = seed_inputs(inputs, base, 5.0)
    coarse = solve_grid(
        seeded,
        p=P,
        tau_values_ms=COARSE_TAUS,
        direction="ascending",
        dataset_scope="MARVIKEN_NO_TEST23_EXTENDED_COARSE",
    )
    combined_coarse = pd.concat([base, coarse], ignore_index=True, sort=False)
    coarse_metrics = metrics(combined_coarse, "Marviken excluding Test23")
    full_success = coarse_metrics[coarse_metrics["n_success"].eq(len(inputs))].copy()
    search_grid = sorted(set((5.0, *COARSE_TAUS)))
    eligible = full_success[full_success["tau_star_ms"].isin(search_grid)].sort_values("tau_star_ms")
    if eligible.empty:
        raise RuntimeError("No fully successful extended tau* value")
    best_coarse_tau = float(eligible.loc[eligible["MAPE_pct"].idxmin(), "tau_star_ms"])
    idx = search_grid.index(best_coarse_tau)
    lower = search_grid[max(0, idx - 1)]
    upper = search_grid[min(len(search_grid) - 1, idx + 1)]
    refine_values = tuple(
        float(round(value, 6))
        for value in np.arange(lower, upper + REFINE_STEP_MS / 2.0, REFINE_STEP_MS)
        if not any(math.isclose(value, known, abs_tol=1e-9) for known in search_grid)
    )
    if refine_values:
        seed_tau = max(tau for tau in search_grid if tau <= min(refine_values))
        seeded_refine = seed_inputs(inputs, combined_coarse, seed_tau)
        refined = solve_grid(
            seeded_refine,
            p=P,
            tau_values_ms=refine_values,
            direction="ascending",
            dataset_scope="MARVIKEN_NO_TEST23_EXTENDED_REFINED",
        )
        combined = pd.concat([combined_coarse, refined], ignore_index=True, sort=False)
    else:
        combined = combined_coarse

    ratio_columns = ["G_tau0_kgm2s", "Gc_new_over_Gc_old", "Gc_change_vs_tau0_pct"]
    combined = combined.drop(columns=[c for c in ratio_columns if c in combined.columns])
    combined = attach_baseline_ratios(combined)
    return combined.sort_values(["tau_star_ms", "point_key"]).reset_index(drop=True)


def make_plots(results: pd.DataFrame, overall: pd.DataFrame, best_tau: float) -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "Arial"],
            "axes.unicode_minus": False,
            "font.size": 10.5,
        }
    )
    shown = overall[overall["tau_star_ms"].le(MAX_TAU_MS)].sort_values("tau_star_ms")
    fig, ax = plt.subplots(figsize=(9.2, 5.6), dpi=180)
    ax.plot(shown["tau_star_ms"], shown["MAPE_pct"], marker="o", color="#2563EB", label="MAPE")
    ax.plot(shown["tau_star_ms"], shown["Bias_pct"], marker="s", color="#B45309", label="Bias")
    ax.axhline(0.0, color="#4B5563", linewidth=0.9)
    ax.axvline(best_tau, color="#166534", linestyle="--", linewidth=1.2, label=rf"最低MAPE：$\tau_*$={best_tau:g} ms")
    ax.set(
        xlabel=r"$\tau_*$（ms）",
        ylabel="误差（%）",
        title="Marviken排除Test23后的扩展时间尺度扫描（p=2）",
    )
    ax.grid(alpha=0.25)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "01_Marviken_no_Test23_extended_tau_metrics.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)

    valid = results[
        results["status"].isin(SUCCESS)
        & results["relative_error_pct"].notna()
        & results["tau_star_ms"].le(MAX_TAU_MS)
    ].copy()
    test_metrics = (
        valid.assign(abs_error=lambda x: x["relative_error_pct"].abs())
        .groupby(["experiment_id", "tau_star_ms"], as_index=False)
        .agg(MAPE_pct=("abs_error", "mean"))
    )
    fig, ax = plt.subplots(figsize=(10.4, 6.0), dpi=180)
    for test, group in test_metrics.groupby("experiment_id"):
        ax.plot(group["tau_star_ms"], group["MAPE_pct"], marker="o", markersize=3, linewidth=1.1, label=test)
    ax.axvline(best_tau, color="#374151", linestyle="--", linewidth=1.0)
    ax.set(
        xlabel=r"$\tau_*$（ms）",
        ylabel="MAPE（%）",
        title="Marviken各Test的MAPE随时间尺度变化（已排除Test23）",
    )
    ax.grid(alpha=0.25)
    ax.legend(ncol=2, fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "02_Marviken_no_Test23_testwise_MAPE.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def write_report(
    removed: pd.DataFrame,
    results: pd.DataFrame,
    overall: pd.DataFrame,
    by_test: pd.DataFrame,
    audit: pd.DataFrame,
    best_tau: float,
) -> None:
    base = overall[overall["tau_star_ms"].eq(0.0)].iloc[0]
    tau5 = overall[overall["tau_star_ms"].eq(5.0)].iloc[0]
    best = overall[overall["tau_star_ms"].eq(best_tau)].iloc[0]
    boundary_limited = math.isclose(best_tau, MAX_TAU_MS, abs_tol=1e-9)
    relative_improvement = 100.0 * (float(base.MAPE_pct) - float(best.MAPE_pct)) / float(base.MAPE_pct)
    selected_tests = by_test[by_test["tau_star_ms"].isin([0.0, 5.0, best_tau])].copy()
    pivot = selected_tests.pivot(index="experiment_id", columns="tau_star_ms", values="MAPE_pct")

    lines = [
        "# Marviken排除Test23后的扩展tau_star诊断",
        "",
        "## 数据处理",
        "",
        "- 原始Stage2B冻结数据库和既有结果未修改。",
        "- 本分支仅保留Marviken，并按用户要求排除Test23的4个点。",
        "- Test23几何为L=166 mm、D=500 mm；排除后Marviken由546点变为542点。",
        "- p=2、B=0.0523、每点K、粗糙度和Colebrook摩擦方法保持冻结，不重新拟合。",
        "",
        "排除的点号：",
        "",
        *[f"- `{key}`" for key in removed["point_key"].astype(str)],
        "",
        "## 总体结果",
        "",
        "|方案|tau_star/ms|MAPE/%|Bias/%|成功率/%|",
        "|---|---:|---:|---:|---:|",
        f"|原始时间尺度基准|0|{base.MAPE_pct:.4f}|{base.Bias_pct:.4f}|{base.success_rate_pct:.2f}|",
        f"|此前扫描上限|5|{tau5.MAPE_pct:.4f}|{tau5.Bias_pct:.4f}|{tau5.success_rate_pct:.2f}|",
        f"|本次最低MAPE|{best_tau:g}|{best.MAPE_pct:.4f}|{best.Bias_pct:.4f}|{best.success_rate_pct:.2f}|",
        "",
        f"相对tau_star=0，最低MAPE降低{float(base.MAPE_pct)-float(best.MAPE_pct):.4f}个百分点，"
        f"相对降幅{relative_improvement:.2f}%。相对tau_star=5 ms，继续降低"
        f"{float(tau5.MAPE_pct)-float(best.MAPE_pct):.4f}个百分点。",
        "",
        "## 各Test的MAPE",
        "",
        f"|Test|tau=0 ms|tau=5 ms|tau={best_tau:g} ms|",
        "|---|---:|---:|---:|",
    ]
    for test in sorted(pivot.index, key=lambda x: int(str(x).replace("Test", ""))):
        lines.append(
            f"|{test}|{pivot.loc[test, 0.0]:.3f}|{pivot.loc[test, 5.0]:.3f}|{pivot.loc[test, best_tau]:.3f}|"
        )
    lines.extend(
        [
            "",
            "## 数值稳定性",
            "",
            f"最低点附近反向扫描可能多根记录：{int(audit['possible_multiple_root'].sum())}；"
            f"状态不一致记录：{int(audit['status_mismatch'].sum())}；"
            f"分支不一致记录：{int(audit['branch_mismatch'].sum())}。",
            "",
            "## 解释边界",
            "",
        (
            f"本轮按用户要求只扫描到tau_star={MAX_TAU_MS:g} ms。最低MAPE位于扫描上限，"
            "因此只能称为15 ms范围内的最好结果，不能解释为无界全局最优。"
            if boundary_limited
            else f"本轮按用户要求只扫描到tau_star={MAX_TAU_MS:g} ms；最低MAPE没有落在扫描上限。"
        ),
        "",
            "本结果是排除Test23后的Marviken内部诊断最优值，不是跨设施共同参数结论。"
            "若把该tau_star用于L3-1、Park和Sozzi，仍需重新执行跨设施保护验收。",
            "",
        ]
    )
    (OUT / "Marviken_no_Test23_extended_tau_report_CN.md").write_text(
        "\n".join(lines), encoding="utf-8"
    )


def main() -> None:
    inputs, removed, base = prepare()
    results = solve_extended(inputs, base)
    overall = metrics(results, "Marviken excluding Test23")
    fully_valid = overall[overall["n_success"].eq(len(inputs))]
    best = fully_valid.loc[fully_valid["MAPE_pct"].idxmin()]
    best_tau = float(best["tau_star_ms"])

    by_test_rows: list[pd.DataFrame] = []
    for test, group in results.groupby("experiment_id"):
        part = metrics(group, str(test))
        part["experiment_id"] = test
        by_test_rows.append(part)
    by_test = pd.concat(by_test_rows, ignore_index=True)

    audit_taus = tuple(
        sorted(
            tau
            for tau in results["tau_star_ms"].unique()
            if abs(float(tau) - best_tau) <= REFINE_STEP_MS + 1e-9
        )
    )
    seeded_reverse = seed_inputs(inputs, results, min(audit_taus))
    reverse = solve_grid(
        seeded_reverse,
        p=P,
        tau_values_ms=audit_taus,
        direction="descending",
        dataset_scope="MARVIKEN_NO_TEST23_BEST_REVERSE_AUDIT",
    )
    forward_audit = results[results["tau_star_ms"].isin(audit_taus)].copy()
    audit = root_audit(forward_audit, reverse)

    results.to_csv(OUT / "Marviken_no_Test23_extended_tau_points.csv", index=False, encoding="utf-8-sig")
    overall.to_csv(OUT / "Marviken_no_Test23_extended_tau_metrics.csv", index=False, encoding="utf-8-sig")
    by_test.to_csv(OUT / "Marviken_no_Test23_extended_tau_test_metrics.csv", index=False, encoding="utf-8-sig")
    audit.to_csv(OUT / "Marviken_no_Test23_best_root_audit.csv", index=False, encoding="utf-8-sig")
    make_plots(results, overall, best_tau)
    write_report(removed, results, overall, by_test, audit, best_tau)

    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_input": str(SOURCE_INPUT),
        "source_results": str(SOURCE_RESULTS),
        "excluded_experiment_id": "Test23",
        "excluded_points": removed["point_key"].astype(str).tolist(),
        "n_original_marviken": 546,
        "n_filtered_marviken": 542,
        "p": P,
        "coarse_tau_star_ms": list(COARSE_TAUS),
        "max_tau_star_ms": MAX_TAU_MS,
        "refine_step_ms": REFINE_STEP_MS,
        "best_tau_star_ms": best_tau,
        "best_MAPE_pct": float(best["MAPE_pct"]),
        "best_Bias_pct": float(best["Bias_pct"]),
        "best_success_rate_pct": float(best["success_rate_pct"]),
    }
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
