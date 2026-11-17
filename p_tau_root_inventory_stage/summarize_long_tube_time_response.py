"""Summarize M11 development time and response factor by long-tube facility/geometry."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def stats(group: pd.DataFrame, level: str, label: str) -> dict:
    outlet = group.status.eq("OK_OUTLET_FLASH_FALLBACK")
    active = group.loc[~outlet]
    assert len(active) > 0
    return {
        "level": level, "group": label, "n_total": len(group),
        "n_flashing": len(active), "n_outlet_fallback": int(outlet.sum()),
        "tau_dev_min_ms": active.tau_dev_ms.min(),
        "tau_dev_median_ms": active.tau_dev_ms.median(),
        "tau_dev_max_ms": active.tau_dev_ms.max(),
        "Phi_R_min": active.Phi_R.min(),
        "Phi_R_median": active.Phi_R.median(),
        "Phi_R_max": active.Phi_R.max(),
        "n_Phi_R_ge_0p9": int(active.Phi_R.ge(.9).sum()),
        "fraction_Phi_R_ge_0p9": active.Phi_R.ge(.9).mean(),
        "n_Phi_R_ge_0p95": int(active.Phi_R.ge(.95).sum()),
        "fraction_Phi_R_ge_0p95": active.Phi_R.ge(.95).mean(),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--long-pointwise-csv", type=Path, required=True)
    ap.add_argument("--short-pointwise-csv", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    args = ap.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    long = pd.read_csv(args.long_pointwise_csv)
    long = long.loc[long.model.eq("M11")].copy()
    assert len(long) == 506 and long.tau_star_ms.eq(2).all() and long.p.eq(2).all()
    assert long.tau_dev_ms.notna().all() and long.Phi_R.notna().all()
    assert (long.Phi_R-long.tau_dev_ms.pow(2)/
            (long.tau_dev_ms.pow(2)+4)).abs().max() < 1e-12
    assert long.internal_root_count.le(1).all()
    short = pd.read_csv(args.short_pointwise_csv)
    l3 = short.loc[short.model.eq("M11") & short.group.eq("L3-1")].copy()
    assert len(l3) == 21 and l3.tau_dev_ms.notna().all() and l3.Phi_R.notna().all()
    assert (l3.Phi_R-l3.tau_dev_ms.pow(2)/
            (l3.tau_dev_ms.pow(2)+4)).abs().max() < 1e-12
    records = [stats(l3, "short_reference", "L3-1")]
    records += [stats(group, "facility", label)
                for label, group in long.groupby("facility", sort=True)]
    records += [stats(group, "geometry", label)
                for label, group in long.groupby("geometry_id", sort=True)]
    result = pd.DataFrame(records)
    result.to_csv(args.output_dir/"m11_tau_dev_phi_R_summary.csv",
                  index=False, encoding="utf-8-sig")
    long[["row_index", "facility", "geometry_id", "run_id", "status",
          "tau_dev_ms", "Phi_R"]].to_csv(
        args.output_dir/"m11_long_tube_tau_dev_phi_R_pointwise.csv",
        index=False, encoding="utf-8-sig")
    print(result.loc[result.level.ne("geometry")].to_string(index=False))


if __name__ == "__main__":
    main()
