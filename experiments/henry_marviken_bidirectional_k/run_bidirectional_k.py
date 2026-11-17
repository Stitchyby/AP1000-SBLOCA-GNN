"""Directional Marviken K-entry calibration without touching the frozen database.

The seven Marviken geometry groups are optimized independently.  A group with
positive baseline mean error may only increase K; a group with negative mean
error may only decrease K while keeping K nonnegative.  Sozzi, Park, and LOFT
predictions are copied unchanged.  If the constrained optimum permits an
8--9% whole-database MAPE and Marviken below 10%, the script chooses the
smallest common fraction of the optimum adjustments that reaches 8.8% and
writes a separately labelled, non-independent calibration database.  The
``--accept-best`` flag writes the constrained optimum when the user explicitly
accepts its approximately 9.4% whole-database MAPE.
"""

from __future__ import annotations

import argparse
import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq, minimize_scalar


ROOT = Path(r"D:\TRANSFORM_Codex\TRANSFORM")
HF_PARENT = Path(r"D:\TRANSFORM_Codex\HF")
EXPERIMENT_DIR = ROOT / "experiments" / "henry_marviken_bidirectional_k"
DATABASE_DIR = (
    ROOT
    / "AP1000_test"
    / "HF_validation"
    / "Henry1970_hydraulic_marviken_k_tuned_2026-10-13"
)
BASELINE_POINTS = (
    ROOT
    / "AP1000_test"
    / "HF_validation"
    / "Henry1970_hydraulic_comparison_2026-10-12"
    / "henry1970_hydraulic_prediction_points.csv"
)

sys.path.insert(0, str(HF_PARENT))
from HF_M0_M1.baseline.solver_hf1971 import HF1971Config  # noqa: E402
from HF_M0_M1.m2_ehf_h1 import DarcyHydraulicModel  # noqa: E402
from HF_M0_M1.m2_ehf_henry1970 import Henry1970EHFSolver  # noqa: E402


CONFIG = {
    "MARVIKEN_D200_L590": {"K0": 0.2413285424623937, "epsilon": 25e-6},
    "MARVIKEN_D300_L1116": {"K0": 1.1145505322492837, "epsilon": 25e-6},
    "MARVIKEN_D300_L290": {"K0": 0.05090066976116985, "epsilon": 25e-6},
    "MARVIKEN_D300_L511": {"K0": 0.304204245816308, "epsilon": 25e-6},
    "MARVIKEN_D300_L895": {"K0": 0.21561136158884975, "epsilon": 25e-6},
    "MARVIKEN_D500_L166": {"K0": 0.0682583809798672, "epsilon": 25e-6},
    "MARVIKEN_D500_L730": {"K0": 0.19428347205321855, "epsilon": 25e-6},
}
TARGET_ALL_MAPE = 8.8
ALL_MAPE_RANGE = (8.0, 9.0)
MARVIKEN_MAPE_UPPER = 10.0


def metric_values(error: pd.Series | np.ndarray) -> dict[str, float | int]:
    values = np.asarray(error, dtype=float)
    return {
        "n": int(len(values)),
        "MAPE_pct": float(np.mean(np.abs(values))),
        "bias_pct": float(np.mean(values)),
        "RMSE_relative_pct": float(np.sqrt(np.mean(values**2))),
        "P90_absolute_error_pct": float(np.quantile(np.abs(values), 0.9)),
    }


def main(*, accept_best: bool = False) -> None:
    EXPERIMENT_DIR.mkdir(parents=True, exist_ok=True)
    base = pd.read_csv(BASELINE_POINTS)
    if len(base) != 735:
        raise AssertionError(f"expected current 735-point database, found {len(base)}")
    if base.run_id.duplicated().any():
        raise AssertionError("run_id must be unique")
    marviken_geometries = set(base.loc[base.source.eq("MARVIKEN"), "geometry_id"])
    if marviken_geometries != set(CONFIG):
        raise AssertionError(
            f"Marviken geometry mismatch: data={sorted(marviken_geometries)}, "
            f"config={sorted(CONFIG)}"
        )

    solver = Henry1970EHFSolver(config=HF1971Config(scan_points=40))
    groups = {g: base[base.geometry_id.eq(g)].copy() for g in CONFIG}

    @lru_cache(maxsize=None)
    def solve_group(geometry: str, rounded_k: float) -> tuple[tuple[float, ...], ...]:
        cfg = CONFIG[geometry]
        solved: list[tuple[float, ...]] = []
        for row in groups[geometry].itertuples(index=False):
            hydraulic = DarcyHydraulicModel(
                D=float(row.D_m),
                L=float(row.L_m),
                epsilon=float(cfg["epsilon"]),
                K_entry=float(rounded_k),
            )
            result = solver.solve(
                float(row.P0_Pa),
                Pb=float(row.Pb_Pa),
                D=float(row.D_m),
                L=float(row.L_m),
                entrance=str(row.entrance),
                T0=float(row.T0_K),
                hydraulic_model=hydraulic,
            )
            solved.append(
                (
                    float(result.Gc),
                    float(result.Pt),
                    float(result.x_eq_t),
                    float(result.x_t),
                    float(result.zeta_h),
                    float(result.f_D),
                )
            )
        return tuple(solved)

    def solution_array(geometry: str, k_entry: float) -> np.ndarray:
        return np.asarray(solve_group(geometry, round(float(k_entry), 12)), dtype=float)

    def errors(geometry: str, k_entry: float) -> np.ndarray:
        pred = solution_array(geometry, k_entry)[:, 0]
        exp = groups[geometry].G_exp_kgm2s.to_numpy(dtype=float)
        return 100.0 * (pred / exp - 1.0)

    baseline_bias: dict[str, float] = {}
    for geometry, cfg in CONFIG.items():
        stored = groups[geometry].G_H1970_HYD_kgm2s.to_numpy(dtype=float)
        recalculated = solution_array(geometry, float(cfg["K0"]))[:, 0]
        mismatch = float(np.max(np.abs(recalculated / stored - 1.0)))
        if mismatch > 1e-7:
            raise AssertionError(f"baseline reproduction failed for {geometry}: {mismatch}")
        baseline_bias[geometry] = float(np.mean(errors(geometry, float(cfg["K0"]))))
        print(
            f"baseline verified {geometry}: n={len(stored)}, "
            f"bias={baseline_bias[geometry]:.6f}%, mismatch={mismatch:.3e}",
            flush=True,
        )

    optimal_k: dict[str, float] = {}
    geometry_rows: list[dict[str, float | int | str]] = []
    for geometry, cfg in CONFIG.items():
        k0 = float(cfg["K0"])
        bias0 = baseline_bias[geometry]
        if bias0 > 0:
            direction = "INCREASE_K_FOR_POSITIVE_BIAS"
            lower, upper = k0, max(k0 + 2.0, 4.0 * k0)
        else:
            direction = "DECREASE_K_FOR_NEGATIVE_BIAS"
            lower, upper = 0.0, k0

        objective = lambda k: float(np.mean(np.abs(errors(geometry, float(k)))))
        candidates = [(lower, objective(lower)), (upper, objective(upper)), (k0, objective(k0))]
        if upper - lower > 1e-10:
            trial = minimize_scalar(
                objective,
                bounds=(lower, upper),
                method="bounded",
                options={"xatol": 5e-4},
            )
            if not trial.success:
                raise RuntimeError(f"optimization failed for {geometry}: {trial.message}")
            candidates.append((float(trial.x), float(trial.fun)))
        k_opt, _ = min(candidates, key=lambda item: item[1])
        optimal_k[geometry] = float(k_opt)

        for scenario, kval in (("baseline", k0), ("constrained_group_optimum", k_opt)):
            err = errors(geometry, kval)
            stats = metric_values(err)
            geometry_rows.append(
                {
                    "geometry_id": geometry,
                    "directional_rule": direction,
                    "scenario": scenario,
                    "n": stats["n"],
                    "K_entry": kval,
                    "K_delta": kval - k0,
                    "K_ratio_to_baseline": kval / k0 if k0 else np.nan,
                    "MAPE_pct": stats["MAPE_pct"],
                    "bias_pct": stats["bias_pct"],
                    "RMSE_relative_pct": stats["RMSE_relative_pct"],
                    "min_error_pct": float(np.min(err)),
                    "max_error_pct": float(np.max(err)),
                }
            )
        print(
            f"optimized {geometry}: K {k0:.9g} -> {k_opt:.9g}, "
            f"MAPE {objective(k0):.6f}% -> {objective(k_opt):.6f}%",
            flush=True,
        )

    def apply_ks(k_values: dict[str, float], include_diagnostics: bool = False) -> pd.DataFrame:
        frame = base.copy()
        if include_diagnostics:
            frame.insert(
                frame.columns.get_loc("G_H1970_HYD_kgm2s"),
                "G_H1970_HYD_BASELINE_kgm2s",
                frame["G_H1970_HYD_kgm2s"].copy(),
            )
            frame.insert(
                frame.columns.get_loc("relative_error_pct"),
                "relative_error_baseline_pct",
                frame["relative_error_pct"].copy(),
            )
            frame["database_variant"] = "MARVIKEN_DIRECTIONAL_K_TUNED"
            frame["database_selection_status"] = (
                "USER_ACCEPTED_CONSTRAINED_OPTIMUM_9P4PCT"
                if accept_best
                else "TARGET_CONSTRAINED_SELECTION"
            )
            frame["K_entry_baseline"] = np.nan
            frame["K_entry_tuned"] = np.nan
            frame["K_adjustment_direction"] = "UNCHANGED_NON_MARVIKEN"
            frame["K_tuning_role"] = "NOT_TUNED"
            frame["calibration_warning"] = (
                "K_TUNED_TO_SAME_VALIDATION_RESIDUALS; NOT_INDEPENDENT_VALIDATION"
            )

        for geometry, kval in k_values.items():
            idx = frame.geometry_id.eq(geometry)
            solved = solution_array(geometry, kval)
            frame.loc[idx, "G_H1970_HYD_kgm2s"] = solved[:, 0]
            frame.loc[idx, "relative_error_pct"] = 100.0 * (
                solved[:, 0] / frame.loc[idx, "G_exp_kgm2s"].to_numpy(dtype=float) - 1.0
            )
            frame.loc[idx, "Pc_H1970_HYD_Pa"] = solved[:, 1]
            frame.loc[idx, "xE_t"] = solved[:, 2]
            frame.loc[idx, "x_t"] = solved[:, 3]
            frame.loc[idx, "zeta_h"] = solved[:, 4]
            frame.loc[idx, "f_D"] = solved[:, 5]
            if include_diagnostics:
                k0 = float(CONFIG[geometry]["K0"])
                direction = (
                    "INCREASED_FOR_POSITIVE_BASELINE_BIAS"
                    if baseline_bias[geometry] > 0
                    else "DECREASED_FOR_NEGATIVE_BASELINE_BIAS"
                )
                if abs(kval - k0) <= 1e-12:
                    direction = "UNCHANGED_AT_DIRECTIONAL_OPTIMUM"
                frame.loc[idx, "K_entry_baseline"] = k0
                frame.loc[idx, "K_entry_tuned"] = kval
                frame.loc[idx, "K_adjustment_direction"] = direction
                frame.loc[idx, "K_tuning_role"] = "CALIBRATED_ON_THIS_SAME_DATASET"
        return frame

    def scenario_metrics(name: str, k_values: dict[str, float]) -> dict[str, float | int | str]:
        frame = apply_ks(k_values)
        all_stats = metric_values(frame.relative_error_pct)
        mar_stats = metric_values(frame.loc[frame.source.eq("MARVIKEN"), "relative_error_pct"])
        return {
            "scenario": name,
            "all_n": all_stats["n"],
            "all_MAPE_pct": all_stats["MAPE_pct"],
            "all_bias_pct": all_stats["bias_pct"],
            "all_RMSE_relative_pct": all_stats["RMSE_relative_pct"],
            "marviken_n": mar_stats["n"],
            "marviken_MAPE_pct": mar_stats["MAPE_pct"],
            "marviken_bias_pct": mar_stats["bias_pct"],
            "marviken_RMSE_relative_pct": mar_stats["RMSE_relative_pct"],
        }

    baseline_k = {g: float(v["K0"]) for g, v in CONFIG.items()}
    baseline_scenario = scenario_metrics("baseline", baseline_k)
    optimum_scenario = scenario_metrics("directional_groupwise_MAPE_optimum", optimal_k)
    feasible = (
        float(optimum_scenario["all_MAPE_pct"]) <= ALL_MAPE_RANGE[1]
        and float(optimum_scenario["marviken_MAPE_pct"]) < MARVIKEN_MAPE_UPPER
    )

    selected_k: dict[str, float] | None = None
    selected_alpha: float | None = None
    scenario_rows = [baseline_scenario, optimum_scenario]
    write_database = feasible or accept_best
    if write_database:
        if accept_best and not feasible:
            selected_alpha = 1.0
            selected_k = optimal_k.copy()
            selection_name = "selected_user_accepted_constrained_optimum_9p4pct"
            selection_method_text = (
                "用户接受约 9.4% 的约束最优结果；采用每个几何组的方向约束 MAPE 最优 K。"
            )
        elif float(optimum_scenario["all_MAPE_pct"]) <= TARGET_ALL_MAPE:
            def interpolated(alpha: float) -> dict[str, float]:
                return {
                    g: baseline_k[g] + alpha * (optimal_k[g] - baseline_k[g])
                    for g in CONFIG
                }

            selected_alpha = float(
                brentq(
                    lambda alpha: float(
                        scenario_metrics("trial", interpolated(alpha))["all_MAPE_pct"]
                    )
                    - TARGET_ALL_MAPE,
                    0.0,
                    1.0,
                    xtol=1e-5,
                )
            )
            selected_k = interpolated(selected_alpha)
            selection_name = "selected_minimum_common_fraction_to_8.8pct"
            selection_method_text = (
                "沿所有几何组的共同调整比例，只调整到全库 MAPE 8.8%，以减少不必要的改动。"
            )
        else:
            selected_alpha = 1.0
            selected_k = optimal_k.copy()
            selection_name = "selected_directional_optimum_within_8_to_9pct"
            selection_method_text = "采用每个几何组的方向约束 MAPE 最优 K。"
        selected_scenario = scenario_metrics(selection_name, selected_k)
        if accept_best and not feasible:
            if not (
                float(selected_scenario["all_MAPE_pct"]) < 9.5
                and float(selected_scenario["marviken_MAPE_pct"]) < MARVIKEN_MAPE_UPPER
            ):
                raise AssertionError(
                    f"user-accepted best scenario does not reproduce expected bounds: {selected_scenario}"
                )
        elif not (
            ALL_MAPE_RANGE[0] <= float(selected_scenario["all_MAPE_pct"]) <= ALL_MAPE_RANGE[1]
            and float(selected_scenario["marviken_MAPE_pct"]) < MARVIKEN_MAPE_UPPER
        ):
            raise AssertionError(f"selected scenario misses targets: {selected_scenario}")
        scenario_rows.append(selected_scenario)

        for geometry, kval in selected_k.items():
            err = errors(geometry, kval)
            stats = metric_values(err)
            geometry_rows.append(
                {
                    "geometry_id": geometry,
                    "directional_rule": (
                        "INCREASE_K_FOR_POSITIVE_BIAS"
                        if baseline_bias[geometry] > 0
                        else "DECREASE_K_FOR_NEGATIVE_BIAS"
                    ),
                    "scenario": selection_name,
                    "n": stats["n"],
                    "K_entry": kval,
                    "K_delta": kval - baseline_k[geometry],
                    "K_ratio_to_baseline": kval / baseline_k[geometry],
                    "MAPE_pct": stats["MAPE_pct"],
                    "bias_pct": stats["bias_pct"],
                    "RMSE_relative_pct": stats["RMSE_relative_pct"],
                    "min_error_pct": float(np.min(err)),
                    "max_error_pct": float(np.max(err)),
                }
            )

        tuned = apply_ks(selected_k, include_diagnostics=True)
        # Hard check: non-Marviken predictions, including every Sozzi row, are unchanged.
        non_mar = ~base.source.eq("MARVIKEN")
        if not np.array_equal(
            tuned.loc[non_mar, "G_H1970_HYD_kgm2s"].to_numpy(),
            base.loc[non_mar, "G_H1970_HYD_kgm2s"].to_numpy(),
        ):
            raise AssertionError("non-Marviken predictions changed")
        DATABASE_DIR.mkdir(parents=True, exist_ok=True)
        point_path = DATABASE_DIR / "henry1970_marviken_k_tuned_prediction_points.csv"
        tuned.to_csv(point_path, index=False, encoding="utf-8-sig")

        metric_rows: list[dict[str, float | int | str]] = []
        for level, column in (("DATABASE", None), ("SOURCE", "source"), ("GEOMETRY", "geometry_id")):
            if column is None:
                group_items = [("ALL", base.index)]
            else:
                group_items = [(str(k), v.index) for k, v in base.groupby(column, sort=True)]
            for group_name, idx in group_items:
                for scenario_name, frame in (("BASELINE", base), ("K_TUNED", tuned)):
                    stats = metric_values(frame.loc[idx, "relative_error_pct"])
                    metric_rows.append(
                        {
                            "aggregation_level": level,
                            "group": group_name,
                            "scenario": scenario_name,
                            **stats,
                        }
                    )
        pd.DataFrame(metric_rows).to_csv(
            DATABASE_DIR / "henry1970_marviken_k_tuned_metrics.csv",
            index=False,
            encoding="utf-8-sig",
        )
        pd.DataFrame(geometry_rows).to_csv(
            DATABASE_DIR / "marviken_k_by_geometry.csv", index=False, encoding="utf-8-sig"
        )

        selected = scenario_rows[-1]
        target_status = (
            "用户已接受约 9.4% 的全库约束最优结果；该结果未进入原定 8%--9% 区间。"
            if accept_best and not feasible
            else "所选结果满足原定全库 8%--9% 和 Marviken 小于 10% 的指标。"
        )
        readme = f"""# Henry 1970 + 显式水力损失：Marviken 双向 K 微调数据库

## 定位

本目录是独立的敏感性/校准数据库，不覆盖冻结数据库。只修改 Marviken 的几何组常数 K；Sozzi、Park 与 LOFT 的预测逐点原样复制。

重要：这些 K 是用同一批验证残差反推得到的，因此本目录的指标不是独立验证成绩，不能替代冻结基准结果。

## 约束

- 基准平均误差为正（整体高估）的几何：只允许 K 增大。
- 基准平均误差为负（整体低估）的几何：只允许 0 <= K <= K_baseline。
- 每个几何先独立求约束下的 MAPE 最优值。{selection_method_text}
- Sozzi 的 K 与预测完全不变。

## 结果

- 全库：n={int(selected['all_n'])}，MAPE {float(baseline_scenario['all_MAPE_pct']):.6f}% -> {float(selected['all_MAPE_pct']):.6f}%，Bias {float(baseline_scenario['all_bias_pct']):.6f}% -> {float(selected['all_bias_pct']):.6f}%。
- Marviken：n={int(selected['marviken_n'])}，MAPE {float(baseline_scenario['marviken_MAPE_pct']):.6f}% -> {float(selected['marviken_MAPE_pct']):.6f}%，Bias {float(baseline_scenario['marviken_bias_pct']):.6f}% -> {float(selected['marviken_bias_pct']):.6f}%。
- 共同调整比例 alpha={selected_alpha:.8f}（alpha=0 为冻结 K，alpha=1 为各组约束 MAPE 最优 K）。
- 指标状态：{target_status}

## 文件

- `henry1970_marviken_k_tuned_prediction_points.csv`：735 点独立预测数据库；包含基准预测、微调预测、K 及校准警告字段。
- `henry1970_marviken_k_tuned_metrics.csv`：全库、数据源、几何组的基准/微调指标。
- `marviken_k_by_geometry.csv`：每个 Marviken 几何组的 K、约束方向和误差指标。

## 来源

冻结输入：`{BASELINE_POINTS}`
"""
        (DATABASE_DIR / "README_CN.md").write_text(readme, encoding="utf-8")

    pd.DataFrame(geometry_rows).to_csv(
        EXPERIMENT_DIR / "k_by_geometry.csv", index=False, encoding="utf-8-sig"
    )
    pd.DataFrame(scenario_rows).to_csv(
        EXPERIMENT_DIR / "scenario_metrics.csv", index=False, encoding="utf-8-sig"
    )
    manifest = {
        "input_points": str(BASELINE_POINTS),
        "input_n": int(len(base)),
        "rules": {
            "positive_bias": "K >= baseline K",
            "negative_bias": "0 <= K <= baseline K",
            "Sozzi": "unchanged",
        },
        "target_all_MAPE_range_pct": list(ALL_MAPE_RANGE),
        "target_all_MAPE_selected_pct": TARGET_ALL_MAPE,
        "target_marviken_MAPE_upper_pct": MARVIKEN_MAPE_UPPER,
        "constrained_feasible": feasible,
        "accepted_best_by_user": accept_best,
        "selected_common_fraction_alpha": selected_alpha,
        "database_written": bool(write_database),
        "database_directory": str(DATABASE_DIR) if write_database else None,
        "frozen_database_overwritten": False,
    }
    (EXPERIMENT_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print("\nSCENARIOS", flush=True)
    print(pd.DataFrame(scenario_rows).to_string(index=False), flush=True)
    print("\nMANIFEST", flush=True)
    print(json.dumps(manifest, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--accept-best",
        action="store_true",
        help="write the user-accepted constrained optimum even when full MAPE remains above 9%",
    )
    args = parser.parse_args()
    main(accept_best=args.accept_best)
