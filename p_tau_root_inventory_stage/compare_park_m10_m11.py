"""Compare M10 and fixed p=2, tau*=2 ms M11 on 40 Park short-tube rows."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


GEOMETRIES = ("PARK_D3.4_L100", "PARK_D7.1_L100")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--m10-csv", type=Path, required=True)
    ap.add_argument("--m11-csv", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    args = ap.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    m10 = pd.read_csv(args.m10_csv)
    m11 = pd.read_csv(args.m11_csv)
    m10 = m10[m10.geometry_id.isin(GEOMETRIES)].copy()
    m11 = m11[m11.geometry_id.isin(GEOMETRIES)].copy()
    assert len(m10) == len(m11) == 40
    a = m10[["geometry_id", "run_id", "G_exp_kgm2s", "status",
             "G_M10_kgm2s", "Pc_M10_Pa", "tau_dev_M10_ms", "L_dev_m",
             "l_n_raw_m", "l_n_used_m", "error_M10_pct"]].rename(columns={
        "status": "status_M10", "L_dev_m": "L_dev_M10_m",
        "l_n_raw_m": "l_n_raw_M10_m", "l_n_used_m": "l_n_used_M10_m",
    })
    b = m11[["geometry_id", "run_id", "G_exp_kgm2s", "status",
             "G_pred_kgm2s", "tau_dev_ms", "l_n_raw_mm", "l_n_used_mm",
             "L_dev_mm", "signed_error_pct"]].rename(columns={
        "status": "status_M11", "G_pred_kgm2s": "G_M11_kgm2s",
        "G_exp_kgm2s": "G_exp_M11_kgm2s", "tau_dev_ms": "tau_dev_M11_ms",
        "signed_error_pct": "error_M11_pct", "l_n_raw_mm": "l_n_raw_M11_mm",
        "l_n_used_mm": "l_n_used_M11_mm", "L_dev_mm": "L_dev_M11_mm",
    })
    paired = a.merge(b, on=["geometry_id", "run_id"], validate="one_to_one")
    assert len(paired) == 40
    assert np.allclose(paired.G_exp_kgm2s, paired.G_exp_M11_kgm2s)
    assert np.allclose(100*(paired.G_M10_kgm2s/paired.G_exp_kgm2s-1), paired.error_M10_pct)
    assert np.allclose(100*(paired.G_M11_kgm2s/paired.G_exp_kgm2s-1), paired.error_M11_pct)
    paired["APE_M10_pct"] = paired.error_M10_pct.abs()
    paired["APE_M11_pct"] = paired.error_M11_pct.abs()
    paired["APE_improvement_pp"] = paired.APE_M10_pct - paired.APE_M11_pct
    paired["signed_error_change_pp"] = paired.error_M11_pct - paired.error_M10_pct
    paired["branch_changed"] = paired.status_M10.ne(paired.status_M11)
    paired = paired.drop(columns=["G_exp_M11_kgm2s"])
    paired = paired.sort_values(["geometry_id", "run_id"])
    paired.to_csv(args.output_dir/"park_40_m10_m11_pointwise.csv", index=False,
                  encoding="utf-8-sig")

    result = []
    for label, group in list(paired.groupby("geometry_id", sort=True)) + [("PARK_ALL", paired)]:
        result.append({
            "group": label, "n": len(group),
            "MAPE_M10_pct": group.APE_M10_pct.mean(),
            "Bias_M10_pct": group.error_M10_pct.mean(),
            "MAPE_M11_pct": group.APE_M11_pct.mean(),
            "Bias_M11_pct": group.error_M11_pct.mean(),
            "MAPE_improvement_pp": group.APE_improvement_pp.mean(),
            "n_improved": int(group.APE_improvement_pp.gt(1e-10).sum()),
            "n_worsened": int(group.APE_improvement_pp.lt(-1e-10).sum()),
            "n_branch_changed": int(group.branch_changed.sum()),
            "Spearman_tauM10_APE_M10": group.tau_dev_M10_ms.corr(group.APE_M10_pct, method="spearman"),
            "Spearman_tauM10_APE_M11": group.tau_dev_M10_ms.corr(group.APE_M11_pct, method="spearman"),
            "Spearman_tauM10_APE_improvement": group.tau_dev_M10_ms.corr(group.APE_improvement_pp, method="spearman"),
        })
    summary = pd.DataFrame(result)
    summary.to_csv(args.output_dir/"park_40_m10_m11_summary.csv", index=False,
                   encoding="utf-8-sig")
    print(summary.to_string(index=False))
    print(paired.groupby(["status_M10", "status_M11"]).size().to_string())
    print(paired.nlargest(5, "APE_improvement_pp")[["run_id", "tau_dev_M10_ms",
        "APE_M10_pct", "APE_M11_pct", "APE_improvement_pp"]].to_string(index=False))
    print(paired.nsmallest(5, "APE_improvement_pp")[["run_id", "tau_dev_M10_ms",
        "APE_M10_pct", "APE_M11_pct", "APE_improvement_pp"]].to_string(index=False))


if __name__ == "__main__":
    main()
