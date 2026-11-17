"""Reuse audited M10 predictions and assemble long/full-facility M00/M10/M11 tables."""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


SHORT = {"L3_1_FORMAL21_D16p191_L54", "PARK_D3.4_L100",
         "PARK_D7.1_L100", "SOZZI_NOZZLE2_D12.7_LD8.5"}
SOURCES = {"MARVIKEN", "PARK", "SOZZI_SUTHERLAND"}
FIELDS = ["row_index", "source", "facility", "geometry_id", "run_id", "model",
          "G_exp_kgm2s", "G_pred_kgm2s", "Pc_pred_Pa", "status", "warning",
          "internal_root_count", "inlet_root_count", "outlet_available",
          "tau_dev_ms", "Phi_R", "prediction_origin", "error_pct", "APE_pct"]


def summarize(points: pd.DataFrame, *, scope: str) -> pd.DataFrame:
    rows = []
    for level, group_field in (("facility", "facility"), ("geometry", "geometry_id")):
        for (label, model), group in points.groupby([group_field, "model"], sort=True):
            valid = group.G_pred_kgm2s.notna() & group.status.str.startswith("OK")
            subset = group.loc[valid]
            rows.append({"scope": scope, "level": level, "group": label,
                         "model": model, "n_total": len(group), "n_valid": len(subset),
                         "n_failed_or_review": len(group)-len(subset),
                         "MAPE_pct": subset.APE_pct.mean(),
                         "Bias_pct": subset.error_pct.mean(),
                         "n_internal": int(group.status.eq("OK_INTERNAL_FLASH").sum()),
                         "n_inlet": int(group.status.eq("OK_INLET_FLASH_BOUNDARY").sum()),
                         "n_outlet": int(group.status.eq("OK_OUTLET_FLASH_FALLBACK").sum())})
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-csv", type=Path, required=True)
    ap.add_argument("--m10-csv", type=Path, required=True)
    ap.add_argument("--long-m00-m11-csv", type=Path, required=True)
    ap.add_argument("--facility-m00-m11-csv", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    args = ap.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    database = pd.read_csv(args.data_csv).reset_index(names="row_index")
    m10 = pd.read_csv(args.m10_csv)
    assert len(database) == len(m10) == 574
    joined = database.merge(m10, on="row_index", validate="one_to_one",
                            suffixes=("", "_m10"))
    for field in ("source", "geometry_id", "run_id", "P0_Pa", "T0_K",
                  "D_m", "L_m", "G_exp_kgm2s"):
        assert joined[field].eq(joined[field+"_m10"]).all(), field
    assert joined.status.str.startswith("OK").all()
    m10 = m10.loc[m10.source.isin(SOURCES)].copy()
    m10["model"] = "M10"
    m10["G_pred_kgm2s"] = m10.G_M10_kgm2s
    m10["Pc_pred_Pa"] = m10.Pc_M10_Pa
    m10["tau_dev_ms"] = m10.tau_dev_M10_ms
    m10["prediction_origin"] = "REUSED_FULL_DATABASE_M10_GRID2"
    m10["error_pct"] = 100*(m10.G_pred_kgm2s/m10.G_exp_kgm2s-1)
    m10["APE_pct"] = m10.error_pct.abs()
    assert len(m10) == 553 and m10.G_pred_kgm2s.notna().all()
    assert (m10.error_pct-m10.error_M10_pct).abs().max() < 1e-9

    old_long = pd.read_csv(args.long_m00_m11_csv)
    old_full = pd.read_csv(args.facility_m00_m11_csv)
    assert len(old_long) == 1012 and len(old_full) == 1106
    assert set(old_long.model) == set(old_full.model) == {"M00", "M11"}
    long_m10 = m10.loc[~m10.geometry_id.isin(SHORT)]
    assert len(long_m10) == 506
    long = pd.concat([old_long[FIELDS], long_m10[FIELDS]], ignore_index=True)
    full = pd.concat([old_full.reindex(columns=FIELDS), m10[FIELDS]], ignore_index=True)
    for frame, cases in ((long, 506), (full, 553)):
        assert len(frame) == 3*cases and frame.row_index.nunique() == cases
        assert frame.groupby(["row_index", "model"]).size().eq(1).all()
        assert frame.G_pred_kgm2s.notna().all()
        assert frame.status.str.startswith("OK").all()
        frame.sort_values(["row_index", "model"], inplace=True)
    long.to_csv(args.output_dir/"long_tube_three_model_pointwise.csv",
                index=False, encoding="utf-8-sig")
    full.to_csv(args.output_dir/"facility_three_model_pointwise.csv",
                index=False, encoding="utf-8-sig")
    long_summary = summarize(long, scope="LONG_ONLY")
    full_summary = summarize(full, scope="ALL_FACILITY")
    long_summary.to_csv(args.output_dir/"long_tube_three_model_summary.csv",
                        index=False, encoding="utf-8-sig")
    full_summary.to_csv(args.output_dir/"facility_three_model_summary.csv",
                        index=False, encoding="utf-8-sig")
    print("Long only:")
    print(long_summary.loc[long_summary.level.eq("facility")].to_string(index=False))
    print("All facility:")
    print(full_summary.loc[full_summary.level.eq("facility")].to_string(index=False))


if __name__ == "__main__":
    main()
