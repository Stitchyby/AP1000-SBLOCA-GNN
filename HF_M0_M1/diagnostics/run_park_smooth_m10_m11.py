"""Predict all Park cases with fixed smooth-pipe hydraulic parameters.

This runner imports the p-tau implementation from an explicitly supplied code
directory.  It does not modify the source database or model implementation.
M10 uses tau*=0; M11 uses p=2 and tau*=2 ms.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
import math
from pathlib import Path
import sys
from typing import Any

import pandas as pd


SMOOTH_K_BY_GEOMETRY = {
    "PARK_D3.4_L100": 0.086043484,
    "PARK_D7.1_L100": 0.0,
    "PARK_D7.15_L200": 0.744798667,
    "PARK_D7.15_L400": 1.592843934,
}

MODEL_CONFIGS = (
    ("M10_HYDRAULIC_FLASH_ONSET", 0.0),
    ("M11_TIME_CORRECTED", 0.002),
)


def _finite(value: Any) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return math.nan
    return result if math.isfinite(result) else math.nan


def predict_one(task: tuple[str, dict[str, Any], str, float, int]) -> dict[str, Any]:
    code_dir, original_row, model_name, tau_star_s, grid_scale = task
    if code_dir not in sys.path:
        sys.path.insert(0, code_dir)

    from rational_model import RationalDerivativeSolver  # type: ignore
    from run_selected_database import case_from_row  # type: ignore

    row = dict(original_row)
    geometry = str(row["geometry_id"])
    row["epsilon_m"] = 0.0
    row["K_entry"] = SMOOTH_K_BY_GEOMETRY[geometry]
    case = case_from_row(row)
    solver = RationalDerivativeSolver(p=2.0, tau_star_s=tau_star_s)

    result, inventory = solver.solve_with_inventory(
        case,
        G_initial=50000.0,
        Pc_initial=case.P0 * 0.7,
        variant="SEG",
        grid_scale=grid_scale,
    )
    trial = result.trial
    diagnostics = solver.diagnostics(case, trial) if trial else {}
    g_exp = float(row["G_exp_kgm2s"])
    g_pred = trial.G if trial else math.nan
    signed_error = 100.0 * (g_pred / g_exp - 1.0) if trial else math.nan

    prediction = {
        "source_row_index": int(row["source_row_index"]),
        "source": row["source"],
        "geometry_id": geometry,
        "run_id": row["run_id"],
        "D_m": float(row["D_m"]),
        "L_m": float(row["L_m"]),
        "P0_Pa": float(row["P0_Pa"]),
        "T0_K": float(row["T0_K"]),
        "subcooling_K": _finite(row.get("subcooling_K")),
        "G_exp_kgm2s": g_exp,
        "epsilon_m_used": 0.0,
        "K_entry_used": SMOOTH_K_BY_GEOMETRY[geometry],
        "model": model_name,
        "p": 2.0,
        "tau_star_ms": tau_star_s * 1000.0,
        "grid_scale": grid_scale,
        "status": result.status,
        "warning": result.warning,
        "internal_root_count": len(inventory.internal),
        "inlet_root_count": len(inventory.inlet_clamped),
        "G_pred_kgm2s": g_pred,
        "Pc_pred_Pa": trial.Pc if trial else math.nan,
        "l_n_raw_m": trial.l_n_raw if trial else math.nan,
        "l_n_used_m": trial.l_n_used if trial else math.nan,
        "L_dev_m": trial.L_dev if trial else math.nan,
        "tau_dev_ms": diagnostics.get("tau_res_s", math.nan) * 1000.0,
        "Phi_R": diagnostics.get("Phi_R", math.nan),
        "signed_error_pct": signed_error,
        "APE_pct": abs(signed_error) if trial else math.nan,
    }
    reviews = []
    if len(inventory.internal) > 1:
        for root_index, root in enumerate(inventory.internal, 1):
            reviews.append(
                {
                    "source_row_index": int(row["source_row_index"]),
                    "geometry_id": geometry,
                    "run_id": row["run_id"],
                    "model": model_name,
                    "root_index": root_index,
                    **asdict(root),
                }
            )
    return {"prediction": prediction, "reviews": reviews}


def build_summary(predictions: pd.DataFrame) -> pd.DataFrame:
    records: list[dict[str, Any]] = []
    groupings = list(predictions.groupby(["geometry_id", "model"], sort=True))
    groupings += [
        (("PARK_ALL", model), group)
        for model, group in predictions.groupby("model", sort=True)
    ]
    for (geometry, model), group in groupings:
        valid = group["G_pred_kgm2s"].notna()
        evaluated = group.loc[valid]
        records.append(
            {
                "geometry_id": geometry,
                "model": model,
                "n_total": len(group),
                "n_predicted": int(valid.sum()),
                "n_unresolved": int((~valid).sum()),
                "MAPE_pct": evaluated["APE_pct"].mean(),
                "Bias_pct": evaluated["signed_error_pct"].mean(),
                "RMSE_G_kgm2s": math.sqrt(
                    ((evaluated["G_pred_kgm2s"] - evaluated["G_exp_kgm2s"]) ** 2).mean()
                ),
                "mean_Phi_R": evaluated["Phi_R"].mean(),
                "mean_tau_dev_ms": evaluated["tau_dev_ms"].mean(),
            }
        )
    return pd.DataFrame(records)


def build_comparison(predictions: pd.DataFrame) -> pd.DataFrame:
    keys = [
        "source_row_index",
        "source",
        "geometry_id",
        "run_id",
        "D_m",
        "L_m",
        "P0_Pa",
        "T0_K",
        "subcooling_K",
        "G_exp_kgm2s",
        "epsilon_m_used",
        "K_entry_used",
    ]
    value_columns = [
        "status",
        "warning",
        "internal_root_count",
        "inlet_root_count",
        "G_pred_kgm2s",
        "Pc_pred_Pa",
        "l_n_raw_m",
        "l_n_used_m",
        "L_dev_m",
        "tau_dev_ms",
        "Phi_R",
        "signed_error_pct",
        "APE_pct",
    ]
    pieces = []
    for model, suffix in (
        ("M10_HYDRAULIC_FLASH_ONSET", "M10"),
        ("M11_TIME_CORRECTED", "M11"),
    ):
        piece = predictions.loc[predictions["model"].eq(model), keys + value_columns].copy()
        piece = piece.rename(columns={name: f"{name}_{suffix}" for name in value_columns})
        pieces.append(piece)
    comparison = pieces[0].merge(pieces[1], on=keys, how="outer", validate="one_to_one")
    comparison["APE_change_M11_minus_M10_pp"] = (
        comparison["APE_pct_M11"] - comparison["APE_pct_M10"]
    )
    comparison["G_change_M11_minus_M10_kgm2s"] = (
        comparison["G_pred_kgm2s_M11"] - comparison["G_pred_kgm2s_M10"]
    )
    return comparison.sort_values("source_row_index")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-csv", type=Path, required=True)
    parser.add_argument("--model-code-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--grid-scale", type=int, default=2)
    args = parser.parse_args()

    data = pd.read_csv(args.data_csv)
    data = data.loc[data["source"].eq("PARK")].copy()
    data.insert(0, "source_row_index", data.index.astype(int))
    unknown = sorted(set(data["geometry_id"]) - set(SMOOTH_K_BY_GEOMETRY))
    if unknown:
        raise ValueError(f"missing smooth-pipe K for geometries: {unknown}")
    if data.empty:
        raise ValueError("no PARK rows found")

    tasks = []
    for row in data.to_dict("records"):
        for model_name, tau_star_s in MODEL_CONFIGS:
            tasks.append(
                (str(args.model_code_dir), row, model_name, tau_star_s, args.grid_scale)
            )

    predictions: list[dict[str, Any]] = []
    reviews: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(predict_one, task) for task in tasks]
        for completed, future in enumerate(as_completed(futures), 1):
            payload = future.result()
            predictions.append(payload["prediction"])
            reviews.extend(payload["reviews"])
            if completed % 20 == 0 or completed == len(futures):
                print(f"{completed}/{len(futures)} predictions complete", flush=True)

    result = pd.DataFrame(predictions).sort_values(["source_row_index", "model"])
    summary = build_summary(result)
    comparison = build_comparison(result)
    parameters = pd.DataFrame(
        [
            {
                "geometry_id": geometry,
                "epsilon_m": 0.0,
                "K_entry": k_entry,
                "K_constraint": "MAX_0_OF_COMMON_COLD_WATER_MEAN",
            }
            for geometry, k_entry in SMOOTH_K_BY_GEOMETRY.items()
        ]
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    result.to_csv(
        args.output_dir / "park_smooth_m10_m11_predictions.csv",
        index=False,
        encoding="utf-8-sig",
    )
    comparison.to_csv(
        args.output_dir / "park_smooth_m10_m11_comparison.csv",
        index=False,
        encoding="utf-8-sig",
    )
    summary.to_csv(
        args.output_dir / "park_smooth_m10_m11_summary.csv",
        index=False,
        encoding="utf-8-sig",
    )
    parameters.to_csv(
        args.output_dir / "park_smooth_hydraulic_parameters.csv",
        index=False,
        encoding="utf-8-sig",
    )
    review_frame = pd.DataFrame(reviews)
    if review_frame.empty:
        review_frame = pd.DataFrame(
            columns=[
                "source_row_index",
                "geometry_id",
                "run_id",
                "model",
                "root_index",
            ]
        )
    review_frame.to_csv(
        args.output_dir / "park_smooth_multiple_internal_roots_review.csv",
        index=False,
        encoding="utf-8-sig",
    )

    print(summary.to_string(index=False))
    print("\nStatus counts:")
    print(result.groupby(["model", "status"]).size().to_string())


if __name__ == "__main__":
    main()
