"""Create a separate, reproducible MLP reference-data supplement near L3-1."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
from iapws import IAPWS97
from scipy.stats import qmc


ROOT = Path(__file__).resolve().parent
MLP_ROOT = Path(r"D:\TRANSFORM_Codex\HF\p_tau_decide\MLP")
L3_INPUTS = Path(r"D:\TRANSFORM_Codex\HF\paper_need\data\paper_critical_flow_experimental_database.csv")
OUTPUT = ROOT / "l3_neighborhood_supplement"
SEED = 20261116
PRIORITY = {"INTERNAL_FLASH": 0, "INLET_FLASH_BOUNDARY": 1, "OUTLET_FLASH": 2}


def _load_l3() -> list[dict[str, str]]:
    with L3_INPUTS.open(newline="", encoding="utf-8-sig") as handle:
        return [row for row in csv.DictReader(handle) if row["source"] == "LOFT_L3_1_FORMAL21"]


def _build_candidates(count: int, anchors: list[dict[str, str]]) -> list[dict[str, Any]]:
    power = math.ceil(math.log2(count))
    units = qmc.Sobol(d=6, scramble=True, seed=SEED).random_base2(power)[:count]
    candidates: list[dict[str, Any]] = []
    for index, u in enumerate(units):
        anchor_index = min(index * len(anchors) // count, len(anchors) - 1)
        anchor = anchors[anchor_index]
        p0 = float(anchor["P0_Pa"]) + (float(u[0]) - 0.5) * 0.24e6
        subcool = float(anchor["subcooling_K"]) + (float(u[1]) - 0.5) * 2.0
        p0 = min(16e6, max(5e6, p0))
        subcool = min(70.0, max(0.2, subcool))

        d_m = float(anchor["D_m"]) * math.exp((float(u[2]) - 0.5) * 0.20)
        length_m = float(anchor["L_m"]) * math.exp((float(u[3]) - 0.5) * 0.20)
        k_entry = float(anchor["K_entry"]) + (float(u[4]) - 0.5) * 0.16
        epsilon_m = float(anchor["epsilon_m"]) + (float(u[5]) - 0.5) * 10e-6
        d_m = min(0.254, max(0.0127, d_m))
        length_m = min(1.0, max(0.05, length_m))
        k_entry = min(2.0, max(0.0, k_entry))
        epsilon_m = min(50e-6, max(0.0, epsilon_m))

        tsat = float(IAPWS97(P=p0 * 1e-6, x=0).T)
        state = IAPWS97(P=p0 * 1e-6, T=tsat - subcool)
        h0 = float(state.h) * 1000.0
        candidates.append(
            {
                "proposal_index": index + 1,
                "sampling_category": "L3_1_LOCAL_SUPPLEMENT",
                "anchor_run_id": anchor["run_id"],
                "P0_Pa": p0,
                "DeltaT_sub_K": subcool,
                "h0_J_kg": h0,
                "D_m": d_m,
                "L_m": length_m,
                "K_entry": k_entry,
                "epsilon_m": epsilon_m,
                "epsilon_sampling_mode": "LOCAL_CONTINUOUS",
                "seed": SEED,
            }
        )
    return candidates


def _solve(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    sys.path.insert(0, str(MLP_ROOT))
    from generate_pilot import _solve_candidate

    attempts = []
    for index, candidate in enumerate(candidates, start=1):
        attempts.append(_solve_candidate(candidate))
        if index % 50 == 0:
            print(f"Solved {index}/{len(candidates)}", flush=True)

    rows: list[dict[str, Any]] = []
    for attempt in attempts:
        candidate_set = json.loads(attempt.get("branch_candidates_json", "[]"))
        candidate_set.sort(key=lambda item: PRIORITY.get(item["regime"], 99))
        selected = candidate_set[0] if candidate_set else {}
        rows.append(
            {
                **{key: attempt.get(key) for key in (
                    "proposal_index", "sampling_category", "anchor_run_id", "seed",
                    "P0_Pa", "DeltaT_sub_K", "h0_J_kg", "D_m", "L_m",
                    "K_entry", "epsilon_m", "solver_ok", "physical_valid",
                    "solver_status", "candidate_internal_count", "candidate_inlet_count",
                    "candidate_outlet_count", "pressure_residual_relative",
                    "critical_residual_log", "branch_candidates_json",
                )},
                "selected_regime_priority": selected.get("regime", "UNRESOLVED"),
                "selected_Gc_kg_m2_s": selected.get("G"),
                "selected_Pc_Pa": selected.get("Pc"),
                "selected_l_n_over_L": selected.get("u"),
            }
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=300)
    args = parser.parse_args()
    if args.count < 1:
        raise ValueError("count must be positive")

    anchors = _load_l3()
    candidates = _build_candidates(args.count, anchors)
    rows = _solve(candidates)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with (OUTPUT / "l3_neighborhood_supplement.csv").open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    input_ranges = {
        key: [min(float(row[key]) for row in rows), max(float(row[key]) for row in rows)]
        for key in ("P0_Pa", "DeltaT_sub_K", "h0_J_kg", "D_m", "L_m", "K_entry", "epsilon_m")
    }
    metadata = {
        "status": "SUPPLEMENT_ONLY_NOT_MERGED_INTO_FORMAL_DATABASE",
        "count": len(rows),
        "seed": SEED,
        "anchor_count": len(anchors),
        "anchor_ids": [row["run_id"] for row in anchors],
        "perturbation_half_widths": {
            "P0_Pa": 0.12e6,
            "DeltaT_sub_K": 1.0,
            "log_D_m": 0.10,
            "log_L_m": 0.10,
            "K_entry": 0.08,
            "epsilon_m": 5e-6,
        },
        "parameter_bounds": {
            "P0_Pa": [5e6, 16e6],
            "h0_J_kg": [830545.9396283481, 1649665.307872322],
            "D_m": [0.0127, 0.254],
            "L_m": [0.05, 1.0],
            "K_entry": [0.0, 2.0],
            "epsilon_m": [0.0, 50e-6],
        },
        "actual_input_ranges": input_ranges,
        "root_priority": ["INTERNAL_FLASH", "INLET_FLASH_BOUNDARY", "OUTLET_FLASH"],
        "experimental_G_labels_included": False,
    }
    (OUTPUT / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(json.dumps({
        "count": len(rows),
        "valid": sum(bool(row["physical_valid"]) for row in rows),
        "selected_regimes": {
            key: sum(row["selected_regime_priority"] == key for row in rows)
            for key in PRIORITY
        },
        "output": str(OUTPUT),
    }, indent=2))


if __name__ == "__main__":
    main()
