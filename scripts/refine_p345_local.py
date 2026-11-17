"""Fine local tau* scan for p=3, 4, and 5 on L3-1 and Sozzi short-tube data."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import os
import time
from typing import Any

import numpy as np
import pandas as pd

from scripts import analyze_p_tau_selection_l3_sozzi_short as base


DEFAULT_OUTPUT = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\analysis_outputs"
    r"\p_tau_selection_p1_p5_L3_Sozzi_short_20261028"
)
LOCAL_GRIDS = {
    3.0: tuple(np.round(np.arange(1.50, 2.0001, 0.01), 2)),
    4.0: tuple(np.round(np.arange(1.00, 1.5001, 0.01), 2)),
    5.0: tuple(np.round(np.arange(0.75, 1.2501, 0.01), 2)),
}


def _summary(objective: pd.DataFrame, metrics: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for p_value, group in objective.groupby("p", sort=True):
        best = group.sort_values(["equal_facility_mean_MAPE_pct", "tau_star_ms"]).iloc[0]
        tau = float(best["tau_star_ms"])
        at_best = metrics.loc[metrics["p"].eq(p_value) & metrics["tau_star_ms"].eq(tau)].set_index(
            "experiment_group"
        )
        l3 = at_best.loc["L3-1 Formal21"]
        sozzi = at_best.loc["Sozzi short tube L/D=8.5"]
        rows.append(
            {
                "p": p_value,
                "fine_best_tau_ms": tau,
                "fine_equal_mean_MAPE_pct": float(best["equal_facility_mean_MAPE_pct"]),
                "L3_MAPE_pct": float(l3["MAPE_pct"]),
                "L3_Bias_pct": float(l3["Bias_pct"]),
                "L3_RMSE_pct": float(l3["RMSE_pct"]),
                "Sozzi_MAPE_pct": float(sozzi["MAPE_pct"]),
                "Sozzi_Bias_pct": float(sozzi["Bias_pct"]),
                "Sozzi_RMSE_pct": float(sozzi["RMSE_pct"]),
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-csv", type=Path, default=base.DEFAULT_DATA)
    parser.add_argument("--model-py", type=Path, default=base.DEFAULT_MODEL)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=max(1, min(6, (os.cpu_count() or 2) - 1)))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    selected = base._prepare_input(args.data_csv)
    records = selected.to_dict(orient="records")
    tasks = [
        (row, p_value, float(tau))
        for p_value, taus in LOCAL_GRIDS.items()
        for tau in taus
        for row in records
    ]
    start = time.perf_counter()
    print(f"Running {len(tasks)} fine-grid predictions", flush=True)
    results: list[dict[str, Any]] = []
    with ProcessPoolExecutor(
        max_workers=args.workers,
        initializer=base._worker_init,
        initargs=(str(args.model_py),),
    ) as pool:
        for index, result in enumerate(pool.map(base._solve_one, tasks, chunksize=4), start=1):
            results.append(result)
            if index % 300 == 0 or index == len(tasks):
                print(f"completed {index}/{len(tasks)}", flush=True)

    points = pd.DataFrame(results)
    if not points["success"].astype(bool).all():
        failures = int((~points["success"].astype(bool)).sum())
        raise RuntimeError(f"{failures} of {len(points)} fine-grid predictions failed")
    metrics = (
        points.groupby(["p", "tau_star_ms", "experiment_group"], dropna=False, sort=True)
        .apply(base._metrics, include_groups=False)
        .reset_index()
    )
    objective = base._objective_table(metrics)
    summary = _summary(objective, metrics)
    points.to_csv(args.output_dir / "p345_fine_pointwise_predictions.csv", index=False, encoding="utf-8-sig")
    metrics.to_csv(args.output_dir / "p345_fine_facility_metrics.csv", index=False, encoding="utf-8-sig")
    objective.to_csv(args.output_dir / "p345_fine_objective_grid.csv", index=False, encoding="utf-8-sig")
    summary.to_csv(args.output_dir / "p345_fine_best_summary.csv", index=False, encoding="utf-8-sig")
    print(summary.to_string(index=False), flush=True)
    print(f"elapsed_s={time.perf_counter() - start:.1f}", flush=True)


if __name__ == "__main__":
    main()
