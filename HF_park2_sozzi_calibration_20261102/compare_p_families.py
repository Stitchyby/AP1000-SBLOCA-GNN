"""Compare training-optimal rational-response exponents on L3-1 holdout."""

from __future__ import annotations

import json
import math
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import run_calibration as cal


def metric(points: pd.DataFrame) -> dict:
    ok = points.status.isin(cal.SUCCESS) & points.error_pct.notna()
    err = points.loc[ok, "error_pct"].astype(float)
    return {
        "n_total": len(points), "n_success": int(ok.sum()),
        "MAPE_pct": float(err.abs().mean()) if len(err) else math.nan,
        "Bias_pct": float(err.mean()) if len(err) else math.nan,
        "RMSE_pct": float(np.sqrt(np.mean(err**2))) if len(err) else math.nan,
        "P90_abs_error_pct": float(err.abs().quantile(.9)) if len(err) else math.nan,
        "error_min_pct": float(err.min()) if len(err) else math.nan,
        "error_max_pct": float(err.max()) if len(err) else math.nan,
    }


def main() -> None:
    scan = pd.read_csv(cal.OUT / "calibration_parameter_scan.csv")
    scan = scan[np.isfinite(scan.objective_equal_group_MAPE_pct)]
    optima = scan.sort_values(["objective_equal_group_MAPE_pct", "tau_star_ms"]).groupby("p", as_index=False).first()
    data = pd.read_csv(cal.DATA_CSV)
    train = cal.select_rows(data, cal.TRAIN_GROUPS)
    l31 = cal.select_rows(data, {"L3-1 extrapolation": cal.L31_GROUP})
    outputs = []
    with ProcessPoolExecutor(max_workers=6, initializer=cal.worker_init) as pool:
        cal.POOL = pool
        model = cal.load_model()
        for _, row in optima.iterrows():
            p, tau = int(row["p"]), float(row["tau_star_ms"])
            if p == 2:
                path = cal.OUT / "p2_best_l3_1_predictions.csv"
                points = pd.read_csv(path)
                train_points = pd.read_csv(cal.OUT / "p2_best_training_predictions.csv")
            elif p == 3:
                path = cal.OUT / "p3_best_l3_1_predictions.csv"
                points = pd.read_csv(path)
                train_points = pd.read_csv(cal.OUT / "p3_best_training_predictions.csv")
            else:
                points = cal.evaluate(l31, model, p, tau, "Rational 2B-R; both terms")
                points.to_csv(cal.OUT / f"p{p}_training_optimum_l3_1_predictions.csv", index=False, encoding="utf-8-sig")
                train_points = cal.evaluate(train, model, p, tau, "Rational 2B-R; both terms")
                train_points.to_csv(cal.OUT / f"p{p}_training_optimum_training_predictions.csv", index=False, encoding="utf-8-sig")
            group_bias = {}
            for group, subset in train_points.groupby("calibration_group"):
                err = subset.loc[subset.status.isin(cal.SUCCESS) & subset.error_pct.notna(), "error_pct"].astype(float)
                group_bias[group] = float(err.mean()) if len(err) else math.nan
            outputs.append({
                "p": p, "tau_star_ms": tau,
                "training_equal_group_MAPE_pct": float(row["objective_equal_group_MAPE_pct"]),
                "training_MAPE_PARK_D3.4_L100_pct": float(row["MAPE_PARK_D3.4_L100_pct"]),
                "training_MAPE_PARK_D7.1_L100_pct": float(row["MAPE_PARK_D7.1_L100_pct"]),
                "training_MAPE_SOZZI_LD8.5_pct": float(row["MAPE_SOZZI_LD8.5_pct"]),
                "training_bias_by_group_pct": group_bias,
                "training_mean_bias_pct": float(np.mean(list(group_bias.values()))),
                **{"L3_1_" + k: v for k, v in metric(points).items()},
            })
        cal.POOL = None
    pd.DataFrame(outputs).to_csv(cal.OUT / "p_family_training_optima_comparison.csv", index=False, encoding="utf-8-sig")
    (cal.OUT / "p_family_training_optima_comparison.json").write_text(json.dumps(outputs, ensure_ascii=False, indent=2), encoding="utf-8")
    print(pd.DataFrame(outputs).to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
