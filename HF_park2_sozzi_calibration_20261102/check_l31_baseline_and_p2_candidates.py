"""Check the tau*=0 L3-1 baseline and potentially feasible p=2 candidates."""

from __future__ import annotations

import json
import math
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

import run_calibration as cal


def main() -> None:
    data = pd.read_csv(cal.DATA_CSV)
    l31 = cal.select_rows(data, {"L3-1 extrapolation": cal.L31_GROUP})
    candidates = [(2, tau) for tau in (0.0, 1.0, 1.5, 2.0, 2.5, 3.0)]
    rows = []
    with ProcessPoolExecutor(max_workers=6, initializer=cal.worker_init) as pool:
        cal.POOL = pool
        model = cal.load_model()
        for p, tau in candidates:
            points = cal.evaluate(l31, model, p, tau, "Rational 2B-R; both terms")
            ok = points.status.isin(cal.SUCCESS) & points.error_pct.notna()
            rows.append({
                "p": p, "tau_star_ms": tau, "n_total": len(points), "n_success": int(ok.sum()),
                "MAPE_pct": float(points.loc[ok, "error_pct"].abs().mean()) if ok.any() else math.nan,
                "Bias_pct": float(points.loc[ok, "error_pct"].mean()) if ok.any() else math.nan,
                "P90_abs_error_pct": float(points.loc[ok, "error_pct"].abs().quantile(.9)) if ok.any() else math.nan,
            })
            points.to_csv(cal.OUT / f"p{p}_tau{tau:g}_l3_1_check.csv", index=False, encoding="utf-8-sig")
            print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
        cal.POOL = None
    pd.DataFrame(rows).to_csv(cal.OUT / "p2_l3_1_candidate_check.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
