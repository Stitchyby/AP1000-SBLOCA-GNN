"""Find best p=2/3 candidates satisfying baseline-improvement and 10% limits."""

from __future__ import annotations

import json
import math
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import run_calibration as cal


def mape(points: pd.DataFrame) -> tuple[float, int]:
    ok = points.status.isin(cal.SUCCESS) & points.error_pct.notna()
    return (float(points.loc[ok, "error_pct"].abs().mean()) if ok.any() else math.nan, int(ok.sum()))


def main() -> None:
    data = pd.read_csv(cal.DATA_CSV)
    train = cal.select_rows(data, cal.TRAIN_GROUPS)
    l31 = cal.select_rows(data, {"L3-1 extrapolation": cal.L31_GROUP})
    expected = train.groupby("calibration_group").size().astype(int).to_dict()
    zero_scan = pd.read_csv(cal.OUT / "calibration_parameter_scan.csv")
    zero_train = zero_scan[(zero_scan.tau_star_ms.eq(0.0))].iloc[0]
    l31_baseline = float(pd.read_csv(cal.OUT / "p2_l3_1_candidate_check.csv").query("tau_star_ms == 0").MAPE_pct.iloc[0])
    baselines = {
        2: {"PARK_D3.4_L100": zero_train["MAPE_PARK_D3.4_L100_pct"],
            "PARK_D7.1_L100": zero_train["MAPE_PARK_D7.1_L100_pct"],
            "SOZZI_LD8.5": zero_train["MAPE_SOZZI_LD8.5_pct"], "L3-1": l31_baseline},
        3: {"PARK_D3.4_L100": zero_train["MAPE_PARK_D3.4_L100_pct"],
            "PARK_D7.1_L100": zero_train["MAPE_PARK_D7.1_L100_pct"],
            "SOZZI_LD8.5": zero_train["MAPE_SOZZI_LD8.5_pct"], "L3-1": l31_baseline},
    }
    results = []
    p2_taus = np.round(np.arange(2.1, 2.3001, 0.01), 6)
    candidates = [(2, float(t)) for t in p2_taus] + [(3, 2.0)]
    with ProcessPoolExecutor(max_workers=6, initializer=cal.worker_init) as pool:
        cal.POOL = pool
        model = cal.load_model()
        for p, tau in candidates:
            tp = cal.evaluate(train, model, p, tau, "Rational 2B-R; both terms")
            _, gm = cal.score(tp, expected)
            ep = cal.evaluate(l31, model, p, tau, "Rational 2B-R; both terms")
            e_mape, e_n = mape(ep)
            row = {"p": p, "tau_star_ms": tau, "joint_equal_group_MAPE_pct": float(gm.MAPE_pct.mean()),
                   "L3_1_MAPE_pct": e_mape, "L3_1_n_success": e_n}
            for m in gm.itertuples():
                row[f"MAPE_{m.calibration_group}_pct"] = m.MAPE_pct
            results.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
        cal.POOL = None
    frame = pd.DataFrame(results)
    qualifies = []
    for _, r in frame.iterrows():
        base = baselines[int(r.p)]
        train_cols = ["PARK_D3.4_L100", "PARK_D7.1_L100", "SOZZI_LD8.5"]
        train_vals = [r[f"MAPE_{name}_pct"] for name in train_cols]
        train_ok = all(v < base[name] and v < 10.0 for name, v in zip(train_cols, train_vals))
        extrap_ok = r.L3_1_MAPE_pct < base["L3-1"] and r.L3_1_MAPE_pct < 10.0 and r.L3_1_n_success == len(l31)
        qualifies.append(train_ok and extrap_ok)
    frame["all_constraints_pass"] = qualifies
    frame.to_csv(cal.OUT / "p2_p3_constrained_scan.csv", index=False, encoding="utf-8-sig")
    frame[frame.all_constraints_pass].to_csv(cal.OUT / "p2_p3_constrained_candidates.csv", index=False, encoding="utf-8-sig")
    summaries = []
    for p in (2, 3):
        subset = frame[(frame.p.eq(p)) & frame.all_constraints_pass].sort_values(["joint_equal_group_MAPE_pct", "tau_star_ms"])
        summaries.append({"p": p, "tau_star0_baseline_MAPE_pct": baselines[p],
                          "best_feasible": subset.iloc[0].to_dict() if not subset.empty else None,
                          "feasible_candidate_count": len(subset)})
    (cal.OUT / "constrained_p2_p3_summary.json").write_text(json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summaries, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
