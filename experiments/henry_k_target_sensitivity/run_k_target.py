"""K-entry sensitivity against the current frozen Henry validation table.

This experiment never overwrites the validation database.  It changes only
geometry-level K_entry for explicit Darcy-loss geometries whose current mean
mass-flux error is positive, then reports whether the requested database-level
MAPE targets are reachable.
"""

from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq, minimize_scalar


ROOT = Path(r"D:\TRANSFORM_Codex\TRANSFORM")
HF_PARENT = Path(r"D:\TRANSFORM_Codex\HF")
OUT = ROOT / "experiments" / "henry_k_target_sensitivity"
POINTS = (
    ROOT
    / "AP1000_test"
    / "HF_validation"
    / "Henry1970_hydraulic_comparison_2026-10-12"
    / "henry1970_hydraulic_prediction_points.csv"
)

sys.path.insert(0, str(HF_PARENT))
from HF_M0_M1.m2_ehf_h1 import DarcyHydraulicModel  # noqa: E402
from HF_M0_M1.m2_ehf_henry1970 import Henry1970EHFSolver  # noqa: E402
from HF_M0_M1.baseline.solver_hf1971 import HF1971Config  # noqa: E402


CONFIG = {
    "MARVIKEN_D300_L511": {"K0": 0.304204245816308, "epsilon": 25e-6},
    "MARVIKEN_D300_L1116": {"K0": 1.1145505322492837, "epsilon": 25e-6},
    "MARVIKEN_D500_L730": {"K0": 0.19428347205321855, "epsilon": 25e-6},
}


def metrics(frame: pd.DataFrame) -> dict[str, float | int]:
    error = frame["relative_error_pct"].astype(float)
    return {
        "n": int(len(error)),
        "MAPE_pct": float(error.abs().mean()),
        "bias_pct": float(error.mean()),
        "RMSE_relative_pct": float(np.sqrt(np.mean(error**2))),
        "P90_absolute_error_pct": float(error.abs().quantile(0.9)),
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    base = pd.read_csv(POINTS)
    if base.run_id.duplicated().any():
        raise AssertionError("validation run_id values must be unique")
    adjustable = set(CONFIG)
    actual_positive = set(
        base.groupby("geometry_id").relative_error_pct.mean().loc[lambda x: x > 0].index
    )
    missing = adjustable - actual_positive
    if missing:
        raise AssertionError(f"configured geometry is not positive-bias in current database: {missing}")

    solver = Henry1970EHFSolver(config=HF1971Config(scan_points=40))
    groups = {g: base[base.geometry_id.eq(g)].copy() for g in CONFIG}

    @lru_cache(maxsize=None)
    def predict(geometry: str, rounded_k: float) -> tuple[float, ...]:
        K = float(rounded_k)
        cfg = CONFIG[geometry]
        rows = groups[geometry]
        values: list[float] = []
        for row in rows.itertuples(index=False):
            hydraulic_L = float(cfg.get("hydraulic_L", row.L_m))
            hydraulic = DarcyHydraulicModel(
                D=float(row.D_m),
                L=hydraulic_L,
                epsilon=float(cfg["epsilon"]),
                K_entry=K,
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
            values.append(float(result.Gc))
        return tuple(values)

    def errors(geometry: str, K: float) -> np.ndarray:
        rows = groups[geometry]
        pred = np.asarray(predict(geometry, round(float(K), 12)))
        exp = rows.G_exp_kgm2s.to_numpy(dtype=float)
        return 100.0 * (pred / exp - 1.0)

    # Confirm that the reconstructed inputs reproduce the frozen predictions.
    for geometry, cfg in CONFIG.items():
        stored = groups[geometry].G_H1970_HYD_kgm2s.to_numpy(dtype=float)
        recalculated = np.asarray(predict(geometry, round(float(cfg["K0"]), 12)))
        mismatch = np.max(np.abs(recalculated / stored - 1.0))
        if mismatch > 1e-7:
            raise AssertionError(f"baseline reproduction failed for {geometry}: {mismatch}")

    result_rows: list[dict[str, float | int | str]] = []
    selected_k: dict[str, dict[str, float]] = {}
    for geometry, cfg in CONFIG.items():
        K0 = float(cfg["K0"])

        def bias(K: float) -> float:
            return float(errors(geometry, K).mean())

        high = max(K0 + 0.5, 1.0)
        while bias(high) > 0 and high < 64.0:
            high *= 2.0
        if bias(high) > 0:
            raise RuntimeError(f"could not bracket zero bias for {geometry}")
        K_bias0 = float(brentq(bias, K0, high, xtol=1e-4, rtol=1e-8))

        upper = max(high, K_bias0 * 2.0, K0 + 2.0)
        optimum = minimize_scalar(
            lambda K: float(np.mean(np.abs(errors(geometry, K)))),
            bounds=(0.0, upper),
            method="bounded",
            options={"xatol": 5e-4},
        )
        if not optimum.success:
            raise RuntimeError(f"K optimization failed for {geometry}: {optimum.message}")
        K_mape = float(optimum.x)
        baseline_mape = float(np.mean(np.abs(errors(geometry, K0))))
        if baseline_mape <= float(np.mean(np.abs(errors(geometry, K_mape)))):
            K_mape = K0
        selected_k[geometry] = {"baseline": K0, "bias_zero": K_bias0, "mape_opt": K_mape}

        for scenario, K in selected_k[geometry].items():
            err = errors(geometry, K)
            result_rows.append(
                {
                    "geometry_id": geometry,
                    "scenario": scenario,
                    "n": len(err),
                    "K_entry": K,
                    "K_delta_from_baseline": K - K0,
                    "MAPE_pct": float(np.mean(np.abs(err))),
                    "bias_pct": float(np.mean(err)),
                    "RMSE_relative_pct": float(np.sqrt(np.mean(err**2))),
                    "min_error_pct": float(np.min(err)),
                    "max_error_pct": float(np.max(err)),
                }
            )

    group_results = pd.DataFrame(result_rows)

    def apply_ks(ks: dict[str, float]) -> pd.DataFrame:
        frame = base.copy()
        for geometry, K in ks.items():
            idx = frame.geometry_id.eq(geometry)
            pred = np.asarray(predict(geometry, round(float(K), 12)))
            frame.loc[idx, "G_H1970_HYD_kgm2s"] = pred
            frame.loc[idx, "relative_error_pct"] = 100.0 * (
                pred / frame.loc[idx, "G_exp_kgm2s"].to_numpy(dtype=float) - 1.0
            )
        return frame

    def scenario_record(name: str, ks: dict[str, float]) -> dict[str, float | int | str]:
        frame = apply_ks(ks)
        all_m = metrics(frame)
        mar_m = metrics(frame[frame.source.eq("MARVIKEN")])
        return {
            "scenario": name,
            "all_n": all_m["n"],
            "all_MAPE_pct": all_m["MAPE_pct"],
            "all_bias_pct": all_m["bias_pct"],
            "all_RMSE_relative_pct": all_m["RMSE_relative_pct"],
            "marviken_n": mar_m["n"],
            "marviken_MAPE_pct": mar_m["MAPE_pct"],
            "marviken_bias_pct": mar_m["bias_pct"],
            "marviken_RMSE_relative_pct": mar_m["RMSE_relative_pct"],
        }

    baseline_ks = {g: v["baseline"] for g, v in selected_k.items()}
    bias_zero_ks = {g: v["bias_zero"] for g, v in selected_k.items()}
    mape_opt_ks = {g: v["mape_opt"] for g, v in selected_k.items()}
    scenario_rows = [
        scenario_record("baseline", baseline_ks),
        scenario_record("all_positive_groups_bias_zero", bias_zero_ks),
        scenario_record("all_positive_groups_mape_opt", mape_opt_ks),
    ]

    def interpolated_ks(alpha: float) -> dict[str, float]:
        return {
            g: baseline_ks[g] + alpha * (mape_opt_ks[g] - baseline_ks[g])
            for g in CONFIG
        }

    def all_mape_at(alpha: float) -> float:
        return float(scenario_record("trial", interpolated_ks(alpha))["all_MAPE_pct"])

    target_alpha: float | None = None
    if all_mape_at(1.0) <= 8.0 <= all_mape_at(0.0):
        target_alpha = float(brentq(lambda a: all_mape_at(a) - 8.0, 0.0, 1.0, xtol=1e-3))
        target_ks = interpolated_ks(target_alpha)
        scenario_rows.append(scenario_record("common_fraction_to_exact_8pct", target_ks))
        for geometry, K in target_ks.items():
            err = errors(geometry, K)
            result_rows.append(
                {
                    "geometry_id": geometry,
                    "scenario": "common_fraction_to_exact_8pct",
                    "n": len(err),
                    "K_entry": K,
                    "K_delta_from_baseline": K - baseline_ks[geometry],
                    "MAPE_pct": float(np.mean(np.abs(err))),
                    "bias_pct": float(np.mean(err)),
                    "RMSE_relative_pct": float(np.sqrt(np.mean(err**2))),
                    "min_error_pct": float(np.min(err)),
                    "max_error_pct": float(np.max(err)),
                }
            )
        group_results = pd.DataFrame(result_rows)

    scenarios = pd.DataFrame(scenario_rows)
    group_results.to_csv(OUT / "k_by_geometry.csv", index=False, encoding="utf-8-sig")
    scenarios.to_csv(OUT / "scenario_metrics.csv", index=False, encoding="utf-8-sig")

    manifest = {
        "input_points": str(POINTS),
        "input_n": int(len(base)),
        "adjusted_geometries": list(CONFIG),
        "target_all_MAPE_pct": 8.0,
        "target_marviken_MAPE_upper_pct": 10.0,
        "target_alpha": target_alpha,
        "database_overwritten": False,
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print("GROUP RESULTS")
    print(group_results.to_string(index=False))
    print("\nSCENARIOS")
    print(scenarios.to_string(index=False))
    print("\nMANIFEST")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
