"""Training-only bias and group-balance diagnostics at each p optimum."""

from __future__ import annotations

import math
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import run_calibration as cal


def main() -> None:
    scan = pd.read_csv(cal.OUT / "calibration_parameter_scan.csv")
    scan = scan[np.isfinite(scan.objective_equal_group_MAPE_pct)]
    optima = scan.sort_values(["objective_equal_group_MAPE_pct", "tau_star_ms"]).groupby("p", as_index=False).first()
    data = pd.read_csv(cal.DATA_CSV)
    train = cal.select_rows(data, cal.TRAIN_GROUPS)
    rows = []
    with ProcessPoolExecutor(max_workers=6, initializer=cal.worker_init) as pool:
        cal.POOL = pool
        model = cal.load_model()
        for _, optimum in optima.iterrows():
            p, tau = int(optimum["p"]), float(optimum["tau_star_ms"])
            if p in (2, 3):
                points = pd.read_csv(cal.OUT / f"p{p}_best_training_predictions.csv")
            else:
                points = cal.evaluate(train, model, p, tau, "Rational 2B-R; both terms")
                points.to_csv(cal.OUT / f"p{p}_training_optimum_training_predictions.csv", index=False, encoding="utf-8-sig")
            group_bias, group_rmse = {}, {}
            for group, subset in points.groupby("calibration_group"):
                err = subset.loc[subset.status.isin(cal.SUCCESS) & subset.error_pct.notna(), "error_pct"].astype(float)
                group_bias[group] = float(err.mean()) if len(err) else math.nan
                group_rmse[group] = float(np.sqrt(np.mean(err**2))) if len(err) else math.nan
            rows.append({
                "p": p, "tau_star_ms": tau,
                "equal_group_MAPE_pct": float(optimum["objective_equal_group_MAPE_pct"]),
                "max_group_MAPE_pct": max(float(optimum[f"MAPE_{g}_pct"]) for g in cal.TRAIN_GROUPS),
                "mean_group_bias_pct": float(np.mean(list(group_bias.values()))),
                "max_abs_group_bias_pct": max(abs(v) for v in group_bias.values()),
                "group_bias_pct": group_bias, "group_RMSE_pct": group_rmse,
            })
        cal.POOL = None
    frame = pd.DataFrame(rows)
    frame.to_csv(cal.OUT / "training_only_p_diagnostics.csv", index=False, encoding="utf-8-sig")
    print(frame.to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
