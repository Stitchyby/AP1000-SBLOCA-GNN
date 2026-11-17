"""Checkpointed 0.02 ms local refinement for the three historical geometries."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import time

import numpy as np
import pandas as pd

from scan_park_sozzi import DATA, FIGURE_GEOMETRIES, _case_scan


def aggregate(folder: Path, plan: pd.DataFrame, n_cases: int, grid_scale: int) -> None:
    files = sorted((folder / "cases").glob(f"case_*_p*_g{grid_scale}.csv"))
    points = pd.concat((pd.read_csv(path) for path in files), ignore_index=True)
    expected = n_cases * len(plan)
    if len(points) != expected:
        raise RuntimeError(f"incomplete fine scan: {len(points)}/{expected}")
    points = points.sort_values(["p", "tau_star_ms", "row_index"])
    counts = points.groupby(["p", "tau_star_ms"]).size()
    if not (counts.eq(n_cases).all() and len(counts) == len(plan)):
        raise RuntimeError("fine grid or case counts do not match the plan")
    points.to_csv(folder / "fine_predictions.csv", index=False, encoding="utf-8-sig")

    review_files = sorted((folder / "reviews").glob(f"case_*_p*_g{grid_scale}.csv"))
    reviews = (pd.concat((pd.read_csv(path) for path in review_files), ignore_index=True)
               if review_files else pd.DataFrame(columns=["row_index", "source", "geometry_id",
                                                    "run_id", "p", "tau_star_ms", "root_number"]))
    reviews.to_csv(folder / "multiple_internal_roots_review.csv", index=False, encoding="utf-8-sig")

    out = []
    for (p, tau), group in points.groupby(["p", "tau_star_ms"], sort=True):
        park = group[group.source.eq("PARK")]
        sozzi = group[group.source.eq("SOZZI_SUTHERLAND")]
        valid = group.status.str.startswith("OK").all() and group.error_pct.notna().all()
        row = {"p": p, "tau_star_ms": tau, "n_success": int(group.status.str.startswith("OK").sum()),
               "n_total": len(group),
               "n_multi_internal": int(group.status.eq("REVIEW_MULTIPLE_INTERNAL_ROOTS").sum()),
               "n_failed": int((~group.status.str.startswith("OK") &
                               ~group.status.eq("REVIEW_MULTIPLE_INTERNAL_ROOTS")).sum()),
               "n_park": len(park), "n_sozzi": len(sozzi)}
        if valid:
            pe, se = park.error_pct, sozzi.error_pct
            ge = [subset.error_pct for _, subset in group.groupby("geometry_id")]
            row.update(MAPE_Park=pe.abs().mean(), Bias_Park=pe.mean(),
                       MAPE_Sozzi=se.abs().mean(), Bias_Sozzi=se.mean(),
                       J_Park=pe.abs().mean(), J_Sozzi=se.abs().mean(),
                       J_joint=.5 * (pe.abs().mean() + se.abs().mean()),
                       J_historical_equal_geometry=.5 * (
                           np.mean([e.abs().mean() for e in ge]) +
                           np.mean([abs(e.mean()) for e in ge])),
                       J_historical_pooled=.5 * (
                           group.error_pct.abs().mean() + abs(group.error_pct.mean())),
                       MAPE_pooled=group.error_pct.abs().mean(),
                       Bias_pooled=group.error_pct.mean())
            for geometry, subset in group.groupby("geometry_id"):
                row[f"MAPE_{geometry}"] = subset.error_pct.abs().mean()
                row[f"Bias_{geometry}"] = subset.error_pct.mean()
        out.append(row)
    pd.DataFrame(out).to_csv(folder / "fine_objectives.csv", index=False, encoding="utf-8-sig")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--grid-scale", type=int, choices=(1, 2), default=1)
    args = ap.parse_args()
    plan = pd.read_csv(args.plan)[["p", "tau_star_ms"]].drop_duplicates()
    assert plan.p.isin([2, 3, 4, 5]).all()
    assert ((plan.tau_star_ms >= .2) & (plan.tau_star_ms <= 10.0)).all()
    assert np.allclose(plan.tau_star_ms * 50, np.round(plan.tau_star_ms * 50), atol=1e-8)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    plan.sort_values(["p", "tau_star_ms"]).to_csv(args.output_dir / "fine_plan.csv", index=False)
    data = pd.read_csv(DATA)
    data = data[data.geometry_id.isin(FIGURE_GEOMETRIES)].copy()
    assert len(data) == 47
    (args.output_dir / "cases").mkdir(parents=True, exist_ok=True)
    (args.output_dir / "reviews").mkdir(exist_ok=True)
    tasks = [(int(index), row, int(p), [float(v) for v in subset.tau_star_ms],
              str(args.output_dir), args.grid_scale)
             for p, subset in plan.groupby("p") for index, row in data.to_dict("index").items()]
    start = time.monotonic()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(_case_scan, task): task[:3:2] for task in tasks}
        for i, future in enumerate(as_completed(futures), 1):
            case, p, state, n = future.result()
            print(f"{i}/{len(tasks)} case={case} p={p} {state} n={n} "
                  f"elapsed={time.monotonic()-start:.0f}s", flush=True)
    aggregate(args.output_dir, plan, len(data), args.grid_scale)


if __name__ == "__main__":
    main()
