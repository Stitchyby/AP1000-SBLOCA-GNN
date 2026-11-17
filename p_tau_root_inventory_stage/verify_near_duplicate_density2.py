"""Recheck the eight merged internal candidate pairs at twice the root-grid density."""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from rational_model import RationalDerivativeSolver
from run_selected_database import case_from_row
from scan_park_sozzi import DATA


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan-dir", type=Path, required=True)
    args = ap.parse_args()
    audit = pd.read_csv(args.scan_dir / "collapsed_near_duplicate_roots.csv")
    data = pd.read_csv(DATA)
    rows = []
    for item in audit.itertuples():
        row = data.iloc[int(item.row_index)]
        case = case_from_row(row)
        solver = RationalDerivativeSolver(p=int(item.p), tau_star_s=item.tau_star_ms / 1000)
        selected, inventory = solver.solve_with_inventory(
            case, G_initial=50000, Pc_initial=case.P0 * .7,
            variant="SEG", grid_scale=2)
        rows.append({"row_index": item.row_index, "run_id": item.run_id,
                     "p": item.p, "tau_star_ms": item.tau_star_ms,
                     "status_density2": selected.status,
                     "internal_root_count_density2": len(inventory.internal),
                     "G_kept_density1": item.G_kept,
                     "G_selected_density2": selected.trial.G if selected.trial else float("nan"),
                     "Pc_selected_density2_Pa": selected.trial.Pc if selected.trial else float("nan")})
    result = pd.DataFrame(rows)
    result["relative_G_change_pct"] = 100 * (
        result.G_selected_density2 / result.G_kept_density1 - 1)
    result.to_csv(args.scan_dir / "collapsed_root_density2_check.csv",
                  index=False, encoding="utf-8-sig")
    print(result[["run_id", "p", "tau_star_ms", "status_density2",
                  "internal_root_count_density2", "relative_G_change_pct"]].to_string(index=False))


if __name__ == "__main__":
    main()
