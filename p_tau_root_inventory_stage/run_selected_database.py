"""Apply the declared branch priority and report every multiple internal root.

With --root-csv, selection reuses a saved candidate inventory. Without it,
the model enumerates each database row at grid_scale=2.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict, fields
import math
from pathlib import Path

import pandas as pd

from rational_model import ForwardCase, RationalDerivativeSolver
from seg_model import RootInventory, SolveResult, Trial


def case_from_row(row: dict) -> ForwardCase:
    pb = pd.to_numeric(row.get("Pb_Pa"), errors="coerce")
    pb = float(pb) if math.isfinite(pb) else 101325.0
    return ForwardCase(float(row["P0_Pa"]), float(row["T0_K"]), pb,
                       float(row["D_m"]), float(row["L_m"]), float(row["L_m"]),
                       float(row["epsilon_m"]), float(row["K_entry"]),
                       "COLEBROOK_FROM_EPSILON", None)


def restore_inventory(frame: pd.DataFrame) -> RootInventory:
    names = [item.name for item in fields(Trial)]
    def trials(branch: str) -> tuple[Trial, ...]:
        return tuple(Trial(**{key: row[key] for key in names})
                     for row in frame.loc[frame.branch.eq(branch)].to_dict("records"))
    outlet = trials("OUTLET")
    outlet_result = SolveResult("OK_NO_INTERNAL_FLASH" if outlet else "FAILED",
                                "RESTORED_FROM_CANDIDATE_CSV", "SEG",
                                outlet[0] if outlet else None, None, None)
    return RootInventory(trials("INTERNAL_FLASH"), trials("NEGATIVE_LN_CLAMPED"),
                         outlet_result, 0, "RESTORED_FROM_CANDIDATE_CSV")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-csv", type=Path, required=True)
    parser.add_argument("--root-csv", type=Path, help="Existing candidate CSV for selection replay")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--p", type=float, default=2.0)
    parser.add_argument("--tau-ms", type=float, default=3.25)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()
    data = pd.read_csv(args.data_csv)
    if args.limit:
        data = data.head(args.limit)
    saved = pd.read_csv(args.root_csv) if args.root_csv else None
    solver = RationalDerivativeSolver(p=args.p, tau_star_s=args.tau_ms/1000)
    predictions, reviews = [], []
    for index, row in enumerate(data.to_dict("records")):
        case = case_from_row(row)
        if saved is None:
            result, inventory = solver.solve_with_inventory(
                case, G_initial=50000.0, Pc_initial=case.P0*0.7,
                variant="SEG", grid_scale=2)
        else:
            candidate_rows = saved.loc[saved.row_index.eq(index)]
            if candidate_rows.empty:
                raise ValueError(f"no saved candidates for row {index}")
            inventory = restore_inventory(candidate_rows)
            result = solver.select_inventory(case, inventory, variant="SEG")
        if len(inventory.internal) > 1:
            for number, root in enumerate(inventory.internal, 1):
                reviews.append({"row_index": index, "source": row["source"],
                                "geometry_id": row["geometry_id"], "run_id": row["run_id"],
                                "root_index": number, **asdict(root)})
        trial = result.trial
        predictions.append({"row_index": index, "source": row["source"],
                            "geometry_id": row["geometry_id"], "run_id": row["run_id"],
                            "p": args.p, "tau_star_ms": args.tau_ms,
                            "status": result.status, "warning": result.warning,
                            "internal_root_count": len(inventory.internal),
                            "inlet_root_count": len(inventory.inlet_clamped),
                            "G_exp_kgm2s": row["G_exp_kgm2s"],
                            "G_pred_kgm2s": trial.G if trial else math.nan,
                            "Pc_pred_Pa": trial.Pc if trial else math.nan,
                            "l_n_raw_m": trial.l_n_raw if trial else math.nan,
                            "error_pct": 100*(trial.G/float(row["G_exp_kgm2s"])-1)
                            if trial else math.nan})
        if (index+1) % 25 == 0 or index+1 == len(data):
            print(f"{index+1}/{len(data)}", flush=True)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(predictions).to_csv(args.output_dir/"selected_predictions.csv",
                                      index=False, encoding="utf-8-sig")
    review_columns = (["row_index", "source", "geometry_id", "run_id", "root_index"]
                      + [item.name for item in fields(Trial)])
    pd.DataFrame(reviews, columns=review_columns).to_csv(
        args.output_dir/"multiple_internal_roots_review.csv", index=False,
        encoding="utf-8-sig")
    print(pd.DataFrame(predictions).groupby(["source", "status"]).size().to_string())


if __name__ == "__main__":
    main()
