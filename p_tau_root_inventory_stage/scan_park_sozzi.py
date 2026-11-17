"""Checkpointed Park/Sozzi p-tau scan using the audited root priority."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
import math
from pathlib import Path
import time

import numpy as np
import pandas as pd

from rational_model import RationalDerivativeSolver
from run_selected_database import case_from_row

FIGURE_GEOMETRIES = ("PARK_D3.4_L100", "PARK_D7.1_L100",
                     "SOZZI_NOZZLE2_D12.7_LD8.5")
DATA = Path(r"D:\TRANSFORM_Codex\HF\paper_need\data\paper_critical_flow_experimental_database.csv")


def _case_scan(task):
    row_index, row, p, taus, output_dir, grid_scale = task
    file = Path(output_dir)/"cases"/f"case_{row_index:04d}_p{p}_g{grid_scale}.csv"
    review_file = Path(output_dir)/"reviews"/f"case_{row_index:04d}_p{p}_g{grid_scale}.csv"
    if file.exists():
        old = pd.read_csv(file)
        if len(old) == len(taus) and np.allclose(old.tau_star_ms, taus, rtol=0, atol=1e-9):
            return row_index, p, "cached", len(taus)
    case = case_from_row(row)
    records, reviews = [], []
    solver = RationalDerivativeSolver(p=p, tau_star_s=taus[0]/1000)
    for tau_ms in taus:
        # Thermodynamic caches depend on the case, not on tau_star.
        solver.tau_star_s = tau_ms/1000
        selected, inventory = solver.solve_with_inventory(
            case, G_initial=50000., Pc_initial=case.P0*.7,
            variant="SEG", grid_scale=grid_scale)
        trial = selected.trial
        record = {"row_index": row_index, "source": row["source"],
                  "geometry_id": row["geometry_id"], "run_id": row["run_id"],
                  "p": p, "tau_star_ms": tau_ms,
                  "status": selected.status,
                  "internal_root_count": len(inventory.internal),
                  "inlet_root_count": len(inventory.inlet_clamped),
                  "outlet_available": inventory.outlet.trial is not None,
                  "near_zero_checks": inventory.near_zero_checks,
                  "local_candidate_count": inventory.local_candidate_count,
                  "G_exp_kgm2s": float(row["G_exp_kgm2s"]),
                  "G_pred_kgm2s": trial.G if trial else math.nan,
                  "Pc_pred_Pa": trial.Pc if trial else math.nan,
                  "l_n_raw_m": trial.l_n_raw if trial else math.nan,
                  "l_n_used_m": trial.l_n_used if trial else math.nan,
                  "tau_dev_s": (solver.diagnostics(case, trial)["tau_res_s"]
                                 if trial else math.nan),
                  "Phi_R": (solver.diagnostics(case, trial)["Phi_R"]
                            if trial else math.nan),
                  "error_pct": (100*(trial.G/float(row["G_exp_kgm2s"])-1)
                                if trial else math.nan)}
        records.append(record)
        if len(inventory.internal) > 1:
            for root_number, root in enumerate(inventory.internal, 1):
                reviews.append({"row_index": row_index, "source": row["source"],
                                "geometry_id": row["geometry_id"], "run_id": row["run_id"],
                                "p": p, "tau_star_ms": tau_ms, "root_number": root_number,
                                **asdict(root)})
    pd.DataFrame(records).to_csv(file, index=False, encoding="utf-8-sig")
    if reviews:
        pd.DataFrame(reviews).to_csv(review_file, index=False, encoding="utf-8-sig")
    return row_index, p, "computed", len(taus)


def summarize(folder: Path, expected_cases: int, expected_taus: int, grid_scale: int) -> None:
    files = sorted((folder/"cases").glob(f"case_*_p*_g{grid_scale}.csv"))
    points = pd.concat((pd.read_csv(path) for path in files), ignore_index=True)
    points = points.sort_values(["p", "tau_star_ms", "row_index"])
    expected = expected_cases*expected_taus*4
    if len(points) != expected:
        raise RuntimeError(f"incomplete scan: {len(points)}/{expected} rows")
    points.to_csv(folder/"coarse_predictions.csv", index=False, encoding="utf-8-sig")
    review_files = sorted((folder/"reviews").glob(f"case_*_p*_g{grid_scale}.csv"))
    if review_files:
        pd.concat((pd.read_csv(path) for path in review_files), ignore_index=True).to_csv(
            folder/"multiple_internal_roots_review.csv", index=False, encoding="utf-8-sig")
    else:
        pd.DataFrame(columns=["row_index", "source", "geometry_id", "run_id",
                              "p", "tau_star_ms", "root_number", "G", "Pc", "l_n_raw"]).to_csv(
            folder/"multiple_internal_roots_review.csv", index=False, encoding="utf-8-sig")
    summaries = []
    for (p, tau), group in points.groupby(["p", "tau_star_ms"], sort=True):
        park = group[group.source.eq("PARK")]
        sozzi = group[group.source.eq("SOZZI_SUTHERLAND")]
        park_valid = park.status.str.startswith("OK").all() and park.error_pct.notna().all()
        sozzi_valid = sozzi.status.str.startswith("OK").all() and sozzi.error_pct.notna().all()
        row = {"p": p, "tau_star_ms": tau, "n_success": int(group.status.str.startswith("OK").sum()),
               "n_total": len(group), "n_multi_internal": int(group.status.eq("REVIEW_MULTIPLE_INTERNAL_ROOTS").sum()),
               "n_failed": int((~group.status.str.startswith("OK") & ~group.status.eq("REVIEW_MULTIPLE_INTERNAL_ROOTS")).sum()),
               "n_park": len(park), "n_sozzi": len(sozzi)}
        if park_valid:
            pe = park.error_pct
            row.update(MAPE_Park=pe.abs().mean(), Bias_Park=pe.mean(),
                       J_Park=pe.abs().mean())
        if sozzi_valid:
            se = sozzi.error_pct
            row.update(MAPE_Sozzi=se.abs().mean(), Bias_Sozzi=se.mean(),
                       J_Sozzi=se.abs().mean())
        for geometry, subset in group.groupby("geometry_id"):
            if subset.status.str.startswith("OK").all() and subset.error_pct.notna().all():
                row[f"MAPE_{geometry}"] = subset.error_pct.abs().mean()
                row[f"Bias_{geometry}"] = subset.error_pct.mean()
        if park_valid and sozzi_valid:
            row["J_joint"] = .5*(pe.abs().mean()+se.abs().mean())
        summaries.append(row)
    pd.DataFrame(summaries).to_csv(folder/"coarse_objectives.csv", index=False, encoding="utf-8-sig")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output-dir", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--grid-scale", type=int, choices=(1,2), default=1)
    ap.add_argument("--scope", choices=("all", "figure"), default="all")
    ap.add_argument("--limit-cases", type=int, default=0)
    ap.add_argument("--limit-taus", type=int, default=0)
    args = ap.parse_args()
    data = pd.read_csv(DATA)
    if args.scope == "figure":
        data = data[data.geometry_id.isin(FIGURE_GEOMETRIES)].copy()
        assert len(data) == 47 and set(data.geometry_id) == set(FIGURE_GEOMETRIES)
    else:
        data = data[data.source.isin(("PARK", "SOZZI_SUTHERLAND"))].copy()
        assert len(data) == 127 and set(data.source) == {"PARK", "SOZZI_SUTHERLAND"}
    if args.limit_cases:
        data = data.head(args.limit_cases)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir/"cases").mkdir(exist_ok=True)
    (args.output_dir/"reviews").mkdir(exist_ok=True)
    taus = [round(.2*i, 10) for i in range(1,51)]
    if args.limit_taus:
        taus = taus[:args.limit_taus]
    tasks = [(int(index), row, p, taus, str(args.output_dir), args.grid_scale)
             for index, row in data.to_dict("index").items() for p in (2,3,4,5)]
    started = time.perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(_case_scan, task) for task in tasks]
        for n, future in enumerate(as_completed(futures), 1):
            index, p, state, count = future.result()
            print(f"{n}/{len(tasks)} case={index} p={p} {state} elapsed={time.perf_counter()-started:.0f}s", flush=True)
    summarize(args.output_dir, len(data), len(taus), args.grid_scale)


if __name__ == "__main__":
    main()
