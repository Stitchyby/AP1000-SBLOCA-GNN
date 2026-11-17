"""Refine p=2/3 tau* minima and evaluate the locked candidates on L3-1."""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import run_calibration as cal


def main() -> None:
    out = cal.OUT
    scan = pd.read_csv(out / "calibration_parameter_scan.csv")
    data = pd.read_csv(cal.DATA_CSV)
    training = cal.select_rows(data, cal.TRAIN_GROUPS)
    l31 = cal.select_rows(data, {"L3-1 extrapolation": cal.L31_GROUP})
    expected = training.groupby("calibration_group").size().astype(int).to_dict()
    best_by_p = {}
    for p in (2, 3):
        candidates = scan[(scan.p.eq(p)) & np.isfinite(scan.objective_equal_group_MAPE_pct)]
        best_by_p[p] = float(candidates.loc[candidates.objective_equal_group_MAPE_pct.idxmin(), "tau_star_ms"])

    t0 = time.perf_counter()
    rows, locked = [], []
    with ProcessPoolExecutor(max_workers=6, initializer=cal.worker_init) as pool:
        cal.POOL = pool
        model = cal.load_model()
        for p, center in best_by_p.items():
            taus = sorted(set(round(float(v), 6) for v in np.arange(max(0.0, center - 0.5), min(10.0, center + 0.5) + 1e-9, 0.05)) | {center})
            scores = []
            for tau in taus:
                points = cal.evaluate(training, model, p, tau, "Rational 2B-R; both terms")
                objective, metrics = cal.score(points, expected)
                scores.append((objective, tau, points, metrics))
                rows.append({"p": p, "tau_star_ms": tau, "objective_equal_group_MAPE_pct": objective,
                             **{f"MAPE_{r.calibration_group}_pct": r.MAPE_pct for r in metrics.itertuples()}})
            objective, tau, train_points, train_metrics = min(scores, key=lambda x: (x[0], x[1]))
            l31_points = cal.evaluate(l31, model, p, tau, "Rational 2B-R; both terms")
            ok = l31_points.status.isin(cal.SUCCESS) & l31_points.error_pct.notna()
            l31_record = {
                "p": p, "tau_star_ms": tau, "dataset": "L3-1 extrapolation",
                "n_total": len(l31_points), "n_success": int(ok.sum()),
                "success_rate_pct": 100.0 * float(ok.mean()),
                "MAPE_pct": float(l31_points.loc[ok, "error_pct"].abs().mean()) if ok.any() else math.nan,
                "Bias_pct": float(l31_points.loc[ok, "error_pct"].mean()) if ok.any() else math.nan,
                "P90_abs_error_pct": float(l31_points.loc[ok, "error_pct"].abs().quantile(.9)) if ok.any() else math.nan,
            }
            train_points.to_csv(out / f"p{p}_best_training_predictions.csv", index=False, encoding="utf-8-sig")
            l31_points.to_csv(out / f"p{p}_best_l3_1_predictions.csv", index=False, encoding="utf-8-sig")
            locked.append({"p": p, "tau_star_ms": tau, "objective_equal_group_MAPE_pct": objective,
                           "training_group_metrics": train_metrics.to_dict(orient="records"),
                           "l3_1_extrapolation_metrics": l31_record})
            print(json.dumps(locked[-1], ensure_ascii=False), flush=True)
        cal.POOL = None

    pd.DataFrame(rows).to_csv(out / "p2_p3_local_refinement_scan.csv", index=False, encoding="utf-8-sig")
    (out / "p2_p3_l3_1_comparison.json").write_text(
        json.dumps({"refinement_half_width_ms": 0.5, "refinement_step_ms": 0.05,
                    "results": locked, "elapsed_s": time.perf_counter() - t0}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
