"""Two-density root inventory versus the original first-success solver."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
import importlib.util
import json
import math
from pathlib import Path
import sys

import pandas as pd

from rational_model import ForwardCase, RationalDerivativeSolver

OLD_MODEL = Path(r"D:\TRANSFORM_Codex\HF\paper_need\code\08_henry1970_hydraulic_flash_onset_time_response_ponset095_rootfix\N_change_time_stage2BER_global_quality_20261022\source\model_both_r.py")
OLD = None


def _init() -> None:
    global OLD
    spec = importlib.util.spec_from_file_location("audit_original_rational", OLD_MODEL)
    if spec is None or spec.loader is None:
        raise ImportError(OLD_MODEL)
    OLD = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = OLD
    spec.loader.exec_module(OLD)


def _case(row: dict) -> ForwardCase:
    pb = pd.to_numeric(row.get("Pb_Pa"), errors="coerce")
    pb = float(pb) if math.isfinite(pb) else 101325.0
    return ForwardCase(float(row["P0_Pa"]), float(row["T0_K"]), pb,
                       float(row["D_m"]), float(row["L_m"]), float(row["L_m"]),
                       float(row["epsilon_m"]), float(row["K_entry"]),
                       "COLEBROOK_FROM_EPSILON", None)


def _same_roots(a, b) -> bool:
    x = sorted((*a.internal, *a.inlet_clamped), key=lambda t: t.G)
    y = sorted((*b.internal, *b.inlet_clamped), key=lambda t: t.G)
    return len(x) == len(y) and all(abs(i.G/j.G-1) < 1e-4 and
                                    abs(i.Pc/j.Pc-1) < 1e-4 for i, j in zip(x, y))


def _run(task: tuple[int, dict, float, float]) -> tuple[dict, list[dict]]:
    index, row, p, tau_ms = task
    case = _case(row)
    new = RationalDerivativeSolver(p=p, tau_star_s=tau_ms/1000)
    coarse = new.enumerate_roots(case, G_initial=50000, Pc_initial=case.P0*0.7,
                                 variant="SEG", grid_scale=1)
    dense = new.enumerate_roots(case, G_initial=50000, Pc_initial=case.P0*0.7,
                                variant="SEG", grid_scale=2)
    old = OLD.RationalDerivativeSolver(p=p, tau_star_s=tau_ms/1000)
    lower = max(case.Pb*1.000001, 701.0)
    upper = min(case.P0*0.999999, OLD.nucleation_onset_pressure(case.T0)*0.999999)
    legacy = None
    for g0, fraction in ((50000., .70), (30000., .82), (80000., .58), (120000., .90)):
        pc0 = lower+fraction*(upper-lower) if lower < upper else max(lower, min(case.P0*.8, upper*.8))
        legacy = old.solve(case, G_initial=g0, Pc_initial=pc0, variant="SEG")
        if legacy.status.startswith("OK") and legacy.trial is not None:
            break
    assert legacy is not None
    t = legacy.trial
    exp = float(row["G_exp_kgm2s"])
    common = {"row_index": index, "source": row.get("source"),
              "geometry_id": row.get("geometry_id"), "run_id": row.get("run_id"),
              "p": p, "tau_star_ms": tau_ms,
              "coarse_internal_count": len(coarse.internal),
              "dense_internal_count": len(dense.internal),
              "coarse_inlet_count": len(coarse.inlet_clamped),
              "dense_inlet_count": len(dense.inlet_clamped),
              "root_inventory_stable": _same_roots(coarse, dense),
              "coarse_near_zero_checks": coarse.near_zero_checks,
              "dense_near_zero_checks": dense.near_zero_checks,
              "coarse_evaluations": coarse.evaluations,
              "dense_evaluations": dense.evaluations,
              "legacy_status": legacy.status, "legacy_warning": legacy.warning,
              "legacy_G": t.G if t else math.nan,
              "legacy_Pc": t.Pc if t else math.nan,
              "legacy_ln_raw": t.l_n_raw if t else math.nan,
              "legacy_error_pct": 100*(t.G/exp-1) if t else math.nan,
              "dense_internal_G_values": json.dumps([r.G for r in dense.internal]),
              "dense_inlet_G_values": json.dumps([r.G for r in dense.inlet_clamped])}
    candidates = []
    for branch, roots in (("INTERNAL_FLASH", dense.internal),
                          ("NEGATIVE_LN_CLAMPED", dense.inlet_clamped)):
        for k, root in enumerate(roots, 1):
            candidate = dict(common, branch=branch, root_index=k,
                             error_pct=100*(root.G/exp-1),
                             onset_balance_error_Pa=root.P_start_effective-root.Pn)
            candidate.update(asdict(root))
            candidates.append(candidate)
    if dense.outlet.trial:
        root = dense.outlet.trial
        candidate = dict(common, branch="OUTLET", root_index=1,
                         error_pct=100*(root.G/exp-1),
                         onset_balance_error_Pa=root.P_start_effective-root.Pn)
        candidate.update(asdict(root))
        candidates.append(candidate)
    matched = [c for c in candidates if t and
               abs(c["G"]/t.G-1) < 1e-4 and abs(c["Pc"]/t.Pc-1) < 1e-4]
    common["legacy_matched_dense_branch"] = matched[0]["branch"] if matched else "NONE"
    common["legacy_matched_dense_root"] = bool(matched)
    common["unique_positive_internal_G"] = dense.internal[0].G if len(dense.internal) == 1 else math.nan
    common["unique_positive_internal_error_pct"] = 100*(dense.internal[0].G/exp-1) if len(dense.internal) == 1 else math.nan
    common["legacy_vs_unique_internal_G_pct"] = 100*(t.G/dense.internal[0].G-1) if t and len(dense.internal) == 1 else math.nan
    return common, candidates


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-csv", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    ap.add_argument("--p", type=float, default=2.0)
    ap.add_argument("--tau-ms", type=float, default=3.25)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--recheck-from", type=Path,
                    help="Recheck rows unstable or unmatched in an earlier points CSV")
    args = ap.parse_args()
    data = pd.read_csv(args.data_csv)
    if args.limit:
        data = data.head(args.limit)
    selected = set(range(len(data)))
    if args.recheck_from:
        previous = pd.read_csv(args.recheck_from)
        selected = set(previous.loc[(~previous.root_inventory_stable) |
                                    (~previous.legacy_matched_dense_root), "row_index"].astype(int))
    tasks = [(i, row, args.p, args.tau_ms) for i, row in enumerate(data.to_dict("records")) if i in selected]
    points, candidates = [], []
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(max_workers=args.workers, initializer=_init) as pool:
        for k, (point, roots) in enumerate(pool.map(_run, tasks, chunksize=2), 1):
            points.append(point)
            candidates.extend(roots)
            if k % 25 == 0 or k == len(tasks):
                print(f"{k}/{len(tasks)}", flush=True)
                pd.DataFrame(points).to_csv(args.output_dir/"density_legacy_points.partial.csv", index=False, encoding="utf-8-sig")
    frame = pd.DataFrame(points)
    frame.to_csv(args.output_dir/"density_legacy_points.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(candidates).to_csv(args.output_dir/"dense_root_candidates.csv", index=False, encoding="utf-8-sig")
    print(frame.groupby("source").agg(n=("row_index", "size"),
          unstable=("root_inventory_stable", lambda x: int((~x).sum())),
          legacy_unmatched=("legacy_matched_dense_root", lambda x: int((~x).sum())),
          legacy_negative_ln=("legacy_ln_raw", lambda x: int((x<0).sum())),
          multi_internal=("dense_internal_count", lambda x: int((x>1).sum()))).to_string())


if __name__ == "__main__":
    main()
