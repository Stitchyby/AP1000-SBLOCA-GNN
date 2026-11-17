"""Recompute fixed p=2, tau*=2 ms M11 on the 40 Park short-tube cases."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from rational_model import RationalDerivativeSolver
from run_selected_database import case_from_row
from scan_park_sozzi import DATA

GEOMETRIES = ("PARK_D3.4_L100", "PARK_D7.1_L100")


def predict_one(task):
    index, row = task
    solver = RationalDerivativeSolver(p=2, tau_star_s=.002)
    case = case_from_row(row)
    result, inventory = solver.solve_with_inventory(
        case, G_initial=50000., Pc_initial=case.P0*.7,
        variant="SEG", grid_scale=2)
    trial = result.trial
    diagnostics = solver.diagnostics(case, trial) if trial else None
    return {
        "row_index": index, "geometry_id": row["geometry_id"],
        "run_id": row["run_id"], "G_exp_kgm2s": row["G_exp_kgm2s"],
        "status": result.status, "internal_root_count": len(inventory.internal),
        "inlet_root_count": len(inventory.inlet_clamped),
        "G_pred_kgm2s": trial.G if trial else float("nan"),
        "Pc_pred_Pa": trial.Pc if trial else float("nan"),
        "l_n_raw_mm": trial.l_n_raw*1000 if trial else float("nan"),
        "l_n_used_mm": trial.l_n_used*1000 if trial else float("nan"),
        "L_dev_mm": trial.L_dev*1000 if trial else float("nan"),
        "tau_dev_ms": diagnostics["tau_res_s"]*1000 if diagnostics else float("nan"),
        "Phi_R": diagnostics["Phi_R"] if diagnostics else float("nan"),
        "signed_error_pct": 100*(trial.G/row["G_exp_kgm2s"]-1)
        if trial else float("nan"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output-csv", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    data = pd.read_csv(DATA)
    data = data[data.geometry_id.isin(GEOMETRIES)]
    assert len(data) == 40
    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    records = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(predict_one, (int(index), row))
                   for index, row in data.to_dict("index").items()]
        for i, future in enumerate(as_completed(futures), 1):
            records.append(future.result())
            if i % 10 == 0:
                print(f"{i}/40", flush=True)
    output = pd.DataFrame(records).sort_values("row_index")
    output.to_csv(args.output_csv, index=False, encoding="utf-8-sig")
    print(output.status.value_counts().to_string())


if __name__ == "__main__":
    main()
