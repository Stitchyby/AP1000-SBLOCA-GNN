"""List every bracketed candidate for the frozen 2B-R model; select none.

Example: python inventory.py --data-csv database.csv --p 2 --tau-ms 2 --limit 3
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
import math
from pathlib import Path

import pandas as pd

from rational_model import ForwardCase, RationalDerivativeSolver, nucleation_onset_pressure


def enumerate_record(row: dict, solver: RationalDerivativeSolver) -> list[dict]:
    pb_raw = pd.to_numeric(row.get("Pb_Pa"), errors="coerce")
    pb = float(pb_raw) if math.isfinite(pb_raw) else 101325.0
    case = ForwardCase(P0=float(row["P0_Pa"]), T0=float(row["T0_K"]), Pb=pb,
                       D=float(row["D_m"]), L_channel=float(row["L_m"]),
                       L_hydraulic=float(row["L_m"]), epsilon=float(row["epsilon_m"]),
                       K_entry=float(row["K_entry"]),
                       friction_mode="COLEBROOK_FROM_EPSILON", f_D_fixed=None)
    inventory = solver.enumerate_roots(case, G_initial=50000.0,
                                       Pc_initial=max(pb*1.1, case.P0*0.7), variant="SEG")
    common = {"source": row.get("source"), "geometry_id": row.get("geometry_id"),
              "run_id": row.get("run_id"), "p": solver.p,
              "tau_star_ms": solver.tau_star_s*1000, "Pb_used_Pa": pb,
              "Pn_Pa": nucleation_onset_pressure(case.T0),
              "internal_root_count": len(inventory.internal),
              "inlet_clamped_root_count": len(inventory.inlet_clamped),
              "outlet_status": inventory.outlet.status,
              "outlet_eligible_after_internal_scan": not inventory.internal,
              "scan_evaluations": inventory.evaluations,
              "near_zero_checks": inventory.near_zero_checks,
              "local_candidate_count": inventory.local_candidate_count,
              "scan_warning": inventory.warning}
    records = []
    for kind, roots in (("INTERNAL_FLASH", inventory.internal),
                        ("NEGATIVE_LN_CLAMPED", inventory.inlet_clamped)):
        for index, trial in enumerate(roots, 1):
            rec = dict(common, branch=kind, branch_root_index=index,
                       candidate_status="OK", selected=False,
                       residual_norm=max(abs(math.log(trial.G*trial.G*trial.Acrit)),
                                         abs(trial.pressure_residual/case.P0)))
            rec.update(asdict(trial))
            rec["onset_balance_error_Pa"] = trial.P_start_effective-trial.Pn
            rec.update({f"diag_{key}": value for key, value in solver.diagnostics(case, trial).items()})
            rec["error_pct"] = 100.0*(trial.G/float(row["G_exp_kgm2s"])-1.0)
            records.append(rec)
    outlet = inventory.outlet
    rec = dict(common, branch="OUTLET_FLASH" if case.Pb < common["Pn_Pa"] else "SINGLE_PHASE_OUTLET",
               branch_root_index=1, candidate_status=outlet.status,
               selected=False, residual_norm=outlet.residual_norm,
               warning=outlet.warning)
    if outlet.trial is not None:
        rec.update(asdict(outlet.trial))
        rec["error_pct"] = 100.0*(outlet.trial.G/float(row["G_exp_kgm2s"])-1.0)
    records.append(rec)
    return records


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-csv", type=Path, required=True)
    parser.add_argument("--output-csv", type=Path, default=Path("root_inventory.csv"))
    parser.add_argument("--p", type=float, default=2.0)
    parser.add_argument("--tau-ms", type=float, default=2.0)
    parser.add_argument("--limit", type=int, default=0, help="First N rows for a smoke run; 0 means all")
    args = parser.parse_args()
    data = pd.read_csv(args.data_csv)
    if args.limit > 0:
        data = data.head(args.limit)
    solver = RationalDerivativeSolver(p=args.p, tau_star_s=args.tau_ms/1000)
    records: list[dict] = []
    for n, row in enumerate(data.to_dict("records"), 1):
        records.extend(enumerate_record(row, solver))
        print(f"{n}/{len(data)}: {len(records)} candidate rows", flush=True)
    args.output_csv.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(records).to_csv(args.output_csv, index=False, encoding="utf-8-sig")
    print(args.output_csv)


if __name__ == "__main__":
    main()
