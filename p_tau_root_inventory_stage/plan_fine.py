"""Select local 0.02 ms windows from coarse Park, Sozzi and joint basins."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--coarse", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    args = ap.parse_args()
    data = pd.read_csv(args.coarse)
    centers = []
    fields = ("J_Park", "J_Sozzi", "J_joint", "J_historical_equal_geometry")
    for p, group in data.groupby("p"):
        group = group.sort_values("tau_star_ms").reset_index(drop=True)
        for field in fields:
            valid = group[group[field].notna()]
            best = valid.loc[valid[field].idxmin()]
            centers.append({"p": p, "tau_center_ms": best.tau_star_ms,
                            "reason": f"per_p_min_{field}", "coarse_value_pct": best[field]})
        # Preserve a second separated near-optimal joint basin when present.
        values = group.J_joint.to_numpy(float)
        finite = np.isfinite(values)
        if finite.any():
            threshold = np.nanmin(values) * 1.05
            local = [i for i, v in enumerate(values) if np.isfinite(v) and v <= threshold
                     and (i == 0 or not np.isfinite(values[i-1]) or v <= values[i-1])
                     and (i == len(values)-1 or not np.isfinite(values[i+1]) or v <= values[i+1])]
            local.sort(key=lambda i: values[i])
            existing = [r["tau_center_ms"] for r in centers if r["p"] == p]
            for i in local:
                tau = float(group.loc[i, "tau_star_ms"])
                if all(abs(tau - old) >= .4 for old in existing):
                    centers.append({"p": p, "tau_center_ms": tau,
                                    "reason": "separate_joint_local_minimum",
                                    "coarse_value_pct": values[i]})
                    existing.append(tau)
                if sum(r["reason"] == "separate_joint_local_minimum" and r["p"] == p
                       for r in centers) >= 2:
                    break
    centers_frame = pd.DataFrame(centers).sort_values(["p", "tau_center_ms", "reason"])
    plan = sorted({(int(row.p), round(float(row.tau_center_ms) + .02 * offset, 10))
                   for row in centers_frame.itertuples() for offset in range(-4, 5)
                   if .2 <= float(row.tau_center_ms) + .02 * offset <= 10.0})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(plan, columns=["p", "tau_star_ms"]).to_csv(args.output, index=False)
    centers_frame.to_csv(args.output.with_name("fine_centers.csv"), index=False)
    print(f"fine parameter points: {len(plan)}; centers: {len(centers_frame)}")


if __name__ == "__main__":
    main()
