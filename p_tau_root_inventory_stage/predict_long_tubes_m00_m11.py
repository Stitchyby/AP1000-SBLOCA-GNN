"""Compare M00 and fixed M11 on all non-short-tube database rows.

M00 mass flux is reused from the matching frozen original-Henry output.
M11 is computed with the current solver and resumable per-row cache.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import math
from pathlib import Path

import pandas as pd

from rational_model import RationalDerivativeSolver
from run_selected_database import case_from_row


SHORT = {
    "L3_1_FORMAL21_D16p191_L54", "PARK_D3.4_L100",
    "PARK_D7.1_L100", "SOZZI_NOZZLE2_D12.7_LD8.5",
}
SOURCE_NAME = {"MARVIKEN": "Marviken", "PARK": "Park",
               "SOZZI_SUTHERLAND": "Sozzi"}


def predict_m11(task: tuple[int, dict]) -> dict:
    index, row = task
    out = {"row_index": index, "source": row["source"],
           "geometry_id": row["geometry_id"], "run_id": row["run_id"],
           "model": "M11", "G_exp_kgm2s": float(row["G_exp_kgm2s"]),
           "G_pred_kgm2s": math.nan, "Pc_pred_Pa": math.nan,
           "status": "FAILED_EXCEPTION", "warning": "",
           "internal_root_count": math.nan, "inlet_root_count": math.nan,
           "outlet_available": False, "internal_candidate_G_kgm2s": "",
           "tau_dev_ms": math.nan, "Phi_R": math.nan,
           "p": 2, "tau_star_ms": 2.0, "prediction_origin": "COMPUTED_CURRENT_GRID2"}
    try:
        case = case_from_row(row)
        solver = RationalDerivativeSolver(p=2, tau_star_s=.002)
        selected, inventory = solver.solve_with_inventory(
            case, G_initial=50000., Pc_initial=case.P0*.7,
            variant="SEG", grid_scale=2)
        out.update(status=selected.status, warning=selected.warning,
                   internal_root_count=len(inventory.internal),
                   inlet_root_count=len(inventory.inlet_clamped),
                   outlet_available=inventory.outlet.trial is not None,
                   internal_candidate_G_kgm2s=";".join(
                       f"{trial.G:.12g}" for trial in inventory.internal))
        if selected.trial is not None:
            diag = solver.diagnostics(case, selected.trial)
            out.update(G_pred_kgm2s=selected.trial.G,
                       Pc_pred_Pa=selected.trial.Pc,
                       tau_dev_ms=1000*diag["tau_res_s"], Phi_R=diag["Phi_R"])
    except Exception as exc:
        out["warning"] = f"{type(exc).__name__}: {exc}"
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-csv", type=Path, required=True)
    ap.add_argument("--m00-csv", type=Path, required=True)
    ap.add_argument("--short-csv", type=Path,
                    help="Previously completed four-short-tube pointwise table")
    ap.add_argument("--output-dir", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0, help="Pilot: only first N long rows")
    args = ap.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    cache = args.output_dir/"m11_case_cache"
    cache.mkdir(exist_ok=True)
    database = pd.read_csv(args.data_csv)
    assert len(database) == 574 and database.geometry_id.isin(SHORT).sum() == 68
    long = database.loc[~database.geometry_id.isin(SHORT)].copy()
    assert long.source.value_counts().to_dict() == {
        "MARVIKEN": 426, "SOZZI_SUTHERLAND": 49, "PARK": 31}
    if args.limit:
        long = long.head(args.limit)

    old = pd.read_csv(args.m00_csv)
    joined = long.reset_index(names="row_index").merge(
        old, on=["source", "geometry_id", "run_id"],
        how="left", validate="one_to_one", suffixes=("", "_old"))
    assert len(joined) == len(long) and joined.success.eq(True).all()
    for field, tolerance in (("P0_Pa", .001), ("T0_K", 1e-6),
                             ("D_m", 1e-12), ("L_m", 1e-12)):
        assert (joined[field]-joined[field+"_old"]).abs().max() <= tolerance, field
    assert (joined.Pb_Pa.fillna(101325.)-joined.Pb_used_Pa).abs().max() < 1e-6
    assert joined.entrance_used.eq("sharp").eq(joined.source.eq("PARK")).all()
    m00 = pd.DataFrame({
        "row_index": joined.row_index, "source": joined.source,
        "geometry_id": joined.geometry_id, "run_id": joined.run_id,
        "model": "M00", "G_exp_kgm2s": joined.G_exp_kgm2s,
        "G_pred_kgm2s": joined.G_pred_kgm2s,
        "Pc_pred_Pa": joined.Pc_pred_Pa, "status": joined.status,
        "warning": joined.warning, "internal_root_count": math.nan,
        "inlet_root_count": math.nan, "outlet_available": math.nan,
        "internal_candidate_G_kgm2s": "", "tau_dev_ms": math.nan,
        "Phi_R": math.nan, "p": math.nan, "tau_star_ms": math.nan,
        "prediction_origin": "REUSED_ORIGINAL_HENRY_CSV"})

    tasks = [(int(i), row) for i, row in long.to_dict("index").items()
             if not (cache/f"row_{i:04d}.csv").exists()]
    if tasks:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(predict_m11, task): task[0] for task in tasks}
            for done, future in enumerate(as_completed(futures), 1):
                record = future.result()
                pd.DataFrame([record]).to_csv(
                    cache/f"row_{record['row_index']:04d}.csv", index=False,
                    encoding="utf-8-sig")
                if done % 25 == 0 or done == len(tasks):
                    print(f"M11 computed {done}/{len(tasks)}", flush=True)
    m11 = pd.concat((pd.read_csv(cache/f"row_{i:04d}.csv") for i in long.index),
                    ignore_index=True)
    points = pd.concat([m00, m11], ignore_index=True)
    points["error_pct"] = 100*(points.G_pred_kgm2s/points.G_exp_kgm2s-1)
    points["APE_pct"] = points.error_pct.abs()
    points["facility"] = points.source.map(SOURCE_NAME)
    points = points.sort_values(["row_index", "model"])
    points.to_csv(args.output_dir/"long_tube_m00_m11_pointwise.csv",
                  index=False, encoding="utf-8-sig")

    reviews = m11[m11.internal_root_count.gt(1)].copy()
    reviews.to_csv(args.output_dir/"multiple_internal_roots_review.csv",
                   index=False, encoding="utf-8-sig")
    summaries = []
    for level, key in (("facility", "facility"), ("geometry", "geometry_id")):
        for (label, model), group in points.groupby([key, "model"], sort=True):
            valid = group.G_pred_kgm2s.notna() & group.status.astype(str).str.startswith("OK")
            selected = group.loc[valid]
            summaries.append({"level": level, "group": label, "model": model,
                              "n_total": len(group), "n_valid": len(selected),
                              "n_failed_or_review": len(group)-len(selected),
                              "MAPE_pct": selected.APE_pct.mean(),
                              "Bias_pct": selected.error_pct.mean(),
                              "n_internal": int(group.status.eq("OK_INTERNAL_FLASH").sum()),
                              "n_inlet": int(group.status.eq("OK_INLET_FLASH_BOUNDARY").sum()),
                              "n_outlet": int(group.status.eq("OK_OUTLET_FLASH_FALLBACK").sum()),
                              "n_multiple_internal": int(group.internal_root_count.gt(1).sum())})
    summary = pd.DataFrame(summaries)
    summary.to_csv(args.output_dir/"long_tube_m00_m11_summary.csv",
                   index=False, encoding="utf-8-sig")
    if args.short_csv and not args.limit:
        short = pd.read_csv(args.short_csv)
        short = short.loc[short.model.isin(["M00", "M11"])
                          & short.group.isin(["Park 3.4/100", "Park 7.1/100",
                                                "Sozzi 12.7/107.95"])].copy()
        assert len(short) == 94 and short.run_id.nunique() == 47
        meta = database.reset_index(names="row_index")[["row_index", "source", "run_id"]]
        short = short.merge(meta, on=["row_index", "run_id"], validate="many_to_one")
        short["facility"] = short.source.map(SOURCE_NAME)
        short["prediction_origin"] = "REUSED_SHORT_TUBE_COMPARISON"
        short["error_pct"] = 100*(short.G_pred_kgm2s/short.G_exp_kgm2s-1)
        short["APE_pct"] = short.error_pct.abs()
        columns = ["row_index", "source", "facility", "geometry_id", "run_id",
                   "model", "G_exp_kgm2s", "G_pred_kgm2s", "Pc_pred_Pa",
                   "status", "error_pct", "APE_pct", "prediction_origin"]
        all_facility = pd.concat([points[columns], short[columns]], ignore_index=True)
        all_facility = all_facility.sort_values(["row_index", "model"])
        assert len(all_facility) == 1106 and all_facility.row_index.nunique() == 553
        all_facility.to_csv(args.output_dir/"facility_m00_m11_pointwise.csv",
                            index=False, encoding="utf-8-sig")
        full = all_facility.groupby(["facility", "model"], sort=True).agg(
            n_total=("run_id", "size"), n_valid=("G_pred_kgm2s", "count"),
            MAPE_pct=("APE_pct", "mean"), Bias_pct=("error_pct", "mean"),
            n_short_reused=("prediction_origin", lambda s:
                            int(s.eq("REUSED_SHORT_TUBE_COMPARISON").sum())),
        ).reset_index()
        full["n_failed_or_review"] = full.n_total-full.n_valid
        full.to_csv(args.output_dir/"facility_m00_m11_summary.csv",
                    index=False, encoding="utf-8-sig")
        print("Full facilities including prior short tubes:")
        print(full.to_string(index=False))
    print(summary[summary.level.eq("facility")].to_string(index=False))
    print("M11 status:", m11.status.value_counts().to_dict())


if __name__ == "__main__":
    main()
