"""Build a separate 12,500-row database from the original and two supplements."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from iapws import IAPWS97
from scipy.stats import qmc


ROOT = Path(__file__).resolve().parent
MLP_ROOT = Path(r"D:\TRANSFORM_Codex\HF\p_tau_decide\MLP")
FORMAL_DIR = MLP_ROOT / "data" / "database_p2_tau2p00_d0p5_10inch"
L3_SUPPLEMENT = MLP_ROOT / "data" / "l3_neighborhood_supplement" / "l3_neighborhood_supplement.csv"
OUTPUT = ROOT / "database_augmented_12500"
EDGE_COUNT = 200
EDGE_SEED = 20261117
PRIORITY = {"INTERNAL_FLASH": 0, "INLET_FLASH_BOUNDARY": 1, "OUTLET_FLASH": 2}
STATUS = {
    "INTERNAL_FLASH": "OK_INTERNAL_FLASH",
    "INLET_FLASH_BOUNDARY": "OK_INLET_FLASH_BOUNDARY",
    "OUTLET_FLASH": "OK_OUTLET_FLASH_FALLBACK",
}
PARAM_BOUNDS = {
    "P0_Pa": (5e6, 16e6),
    "h0_J_kg": (830545.9396283481, 1649665.307872322),
    "D_m": (0.0127, 0.254),
    "L_m": (0.05, 1.0),
    "K_entry": (0.0, 2.0),
    "epsilon_m": (0.0, 50e-6),
}


def _priority_select(attempt: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    candidates = json.loads(attempt.get("branch_candidates_json") or "[]")
    candidates.sort(key=lambda item: PRIORITY.get(item["regime"], 99))
    if not candidates or candidates[0].get("regime") not in PRIORITY:
        raise RuntimeError(f"No selectable root for proposal {attempt.get('proposal_index')}")
    return candidates, candidates[0]


def _boundary_attempts(count: int) -> list[dict[str, Any]]:
    sys.path.insert(0, str(MLP_ROOT))
    from generate_pilot import _solve_candidate
    from sampling.pilot_sampler import _boundary_candidate

    power = math.ceil(math.log2(count))
    units = qmc.Sobol(d=7, scramble=True, seed=EDGE_SEED).random_base2(power)[:count]
    attempts: list[dict[str, Any]] = []
    for index, unit in enumerate(units):
        candidate = _boundary_candidate(unit, index)
        candidate.update(
            proposal_index=12300 + index + 1,
            sampling_category="PARAMETER_EDGE_SUPPLEMENT",
            seed=EDGE_SEED,
        )
        attempts.append(_solve_candidate(candidate))
        if (index + 1) % 50 == 0:
            print(f"Solved edge points {index + 1}/{count}", flush=True)
    return attempts


def _selected_attempt(attempt: dict[str, Any], source: str) -> dict[str, Any]:
    candidates, selected = _priority_select(attempt)
    row = dict(attempt)
    row.update(
        branch_candidates_json=json.dumps(candidates, separators=(",", ":")),
        branch_selected_regime=selected["regime"],
        regime=selected["regime"],
        solver_status=STATUS[selected["regime"]],
        Gc_kg_m2_s=float(selected["G"]),
        Pc_Pa=float(selected["Pc"]),
        trial_l_n_raw=float(selected.get("l_n_raw", math.nan)),
        trial_l_n_over_L=float(selected.get("u", math.nan)),
        pressure_residual_relative=abs(float(selected.get("pressure_residual_relative", math.nan))),
        critical_residual_log=float(selected.get("critical_residual_log", math.nan)),
        branch_selection_rule="PRIORITY_INTERNAL_INLET_OUTLET",
        branch_selection_confidence="EXPLICIT_PRIORITY",
        branch_selection_ambiguous=False,
        neighbor_inlet_support="",
        neighbor_outlet_support="",
        neighbor_count_used="",
        augmentation_source=source,
        label_selection_policy="INTERNAL_FLASH>INLET_FLASH_BOUNDARY>OUTLET_FLASH",
    )
    return row


def _supplement_attempt(row: dict[str, str], source: str) -> dict[str, Any]:
    attempt: dict[str, Any] = dict(row)
    for key in ("P0_Pa", "DeltaT_sub_K", "h0_J_kg", "D_m", "L_m", "K_entry", "epsilon_m"):
        attempt[key] = float(attempt[key])
    attempt["T0_K"] = float(IAPWS97(P=attempt["P0_Pa"] * 1e-6, h=attempt["h0_J_kg"] * 1e-3).T)
    attempt["proposal_index"] = int(attempt["proposal_index"])
    attempt["solver_ok"] = str(attempt.get("solver_ok", "True")).lower() == "true"
    attempt["physical_valid"] = str(attempt.get("physical_valid", "True")).lower() == "true"
    attempt["solver_status"] = attempt.get("solver_status", "")
    attempt["attempt_ok"] = True
    attempt["attempt_source"] = source
    if source == "L3_NEIGHBOR_SUPPLEMENT":
        attempt["proposal_index"] += 12000
    return _selected_attempt(attempt, source)


def _database_row(attempt: dict[str, Any], columns: list[str]) -> dict[str, Any]:
    candidates = json.loads(attempt["branch_candidates_json"])
    selected = next(item for item in candidates if item["regime"] == attempt["branch_selected_regime"])
    d_m = float(attempt["D_m"])
    l_m = float(attempt["L_m"])
    epsilon_m = float(attempt["epsilon_m"])
    p0 = float(attempt["P0_Pa"])
    h0 = float(attempt["h0_J_kg"])
    t0 = float(attempt.get("T0_K") or IAPWS97(P=p0 * 1e-6, h=h0 * 1e-3).T)
    values = {
        "proposal_index": attempt["proposal_index"],
        "sampling_category": attempt.get("sampling_category", ""),
        "P0_Pa": p0,
        "T0_K": t0,
        "h0_J_kg": h0,
        "DeltaT_sub_K": float(attempt["DeltaT_sub_K"]),
        "D_m": d_m,
        "L_m": l_m,
        "L_over_D": l_m / d_m,
        "K_entry": float(attempt["K_entry"]),
        "epsilon_m": epsilon_m,
        "epsilon_over_D": epsilon_m / d_m,
        "Gc_kg_m2_s": float(selected["G"]),
        "Pc_Pa": float(selected["Pc"]),
        "solver_status": STATUS[selected["regime"]],
        "regime": selected["regime"],
        "trial_l_n_raw": float(selected.get("l_n_raw", math.nan)),
        "trial_l_n_over_L": float(selected.get("u", math.nan)),
        "branch_selection_rule": "PRIORITY_INTERNAL_INLET_OUTLET",
        "branch_selection_confidence": "EXPLICIT_PRIORITY",
        "neighbor_inlet_support": "",
        "neighbor_outlet_support": "",
        "candidate_internal_count": int(attempt.get("candidate_internal_count", 0)),
        "candidate_inlet_count": int(attempt.get("candidate_inlet_count", 0)),
        "candidate_outlet_count": int(attempt.get("candidate_outlet_count", 0)),
        "pressure_residual_relative": abs(float(selected.get("pressure_residual_relative", math.nan))),
        "critical_residual_log": float(selected.get("critical_residual_log", math.nan)),
        "augmentation_source": attempt["augmentation_source"],
        "label_selection_policy": attempt["label_selection_policy"],
    }
    return {column: values.get(column, "") for column in columns}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--edge-count", type=int, default=EDGE_COUNT)
    args = parser.parse_args()
    if args.edge_count != EDGE_COUNT:
        raise ValueError("This approved augmentation is defined for exactly 200 edge points")
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUTPUT}")

    formal = pd.read_csv(FORMAL_DIR / "database.csv", low_memory=False)
    formal_attempts = pd.read_csv(FORMAL_DIR / "all_attempts.csv", low_memory=False)
    with L3_SUPPLEMENT.open(newline="", encoding="utf-8-sig") as handle:
        l3_rows = list(csv.DictReader(handle))
    if len(formal) != 12000 or len(formal_attempts) != 12000 or len(l3_rows) != 300:
        raise RuntimeError("Expected exactly 12,000 formal rows and 300 L3 supplement rows")

    l3_attempts = [
        _supplement_attempt(row, "L3_NEIGHBOR_SUPPLEMENT")
        for row in l3_rows
    ]
    edge_attempts = _boundary_attempts(args.edge_count)
    edge_attempts = [
        _selected_attempt(attempt, "PARAMETER_EDGE_SUPPLEMENT")
        for attempt in edge_attempts
    ]
    supplemental = l3_attempts + edge_attempts
    if len(supplemental) != 500:
        raise AssertionError("Expected 500 supplemental rows")
    invalid = [row for row in supplemental if not bool(row.get("physical_valid", False))]
    if invalid:
        raise RuntimeError(f"Invalid supplemental solver rows: {len(invalid)}")

    core_features = ("P0_Pa", "h0_J_kg", "D_m", "L_m", "K_entry", "epsilon_m")
    seen: set[tuple[float, ...]] = set()
    duplicate_count = 0
    for row in formal_attempts.to_dict("records") + supplemental:
        key = tuple(float(row[name]) for name in core_features)
        if key in seen:
            duplicate_count += 1
        seen.add(key)
    if duplicate_count:
        raise RuntimeError(f"Found {duplicate_count} exact duplicate six-input rows")

    db_columns = list(formal.columns) + ["augmentation_source", "label_selection_policy"]
    original_db = formal.copy()
    original_db["augmentation_source"] = "ORIGINAL_12000_UNCHANGED"
    original_db["label_selection_policy"] = "ORIGINAL_DATABASE_SELECTION_PRESERVED"
    appended_db = pd.DataFrame([_database_row(row, db_columns) for row in supplemental])
    combined_db = pd.concat([original_db, appended_db], ignore_index=True)
    if len(combined_db) != 12500:
        raise AssertionError(f"Expected 12,500 rows, got {len(combined_db)}")

    attempt_columns = list(formal_attempts.columns)
    for extra in ("augmentation_source", "label_selection_policy"):
        if extra not in attempt_columns:
            attempt_columns.append(extra)
    original_attempts = formal_attempts.copy()
    original_attempts["augmentation_source"] = "ORIGINAL_12000_UNCHANGED"
    original_attempts["label_selection_policy"] = "ORIGINAL_DATABASE_SELECTION_PRESERVED"
    appended_attempts = pd.DataFrame(
        [{column: row.get(column, "") for column in attempt_columns} for row in supplemental]
    )
    combined_attempts = pd.concat([original_attempts, appended_attempts], ignore_index=True)

    OUTPUT.mkdir(parents=True)
    combined_db.to_csv(OUTPUT / "database.csv", index=False, encoding="utf-8-sig")
    combined_attempts.to_csv(OUTPUT / "all_attempts.csv", index=False, encoding="utf-8-sig")

    regimes = combined_db["regime"].value_counts(dropna=False).to_dict()
    supplement_regimes = pd.DataFrame([_database_row(row, db_columns) for row in supplemental])
    bounds_check = {
        key: bool(
            pd.to_numeric(supplement_df[key], errors="raise").min() >= lower - 1e-9
            and pd.to_numeric(supplement_df[key], errors="raise").max() <= upper + 1e-9
        )
        for key, (lower, upper) in PARAM_BOUNDS.items()
        for supplement_df in [supplement_regimes]
    }
    metadata = {
        "status": "AUGMENTED_12500_REVIEW_COPY_NOT_OVERWRITING_ORIGINAL",
        "formal_rows_preserved_without_reselection": len(formal),
        "l3_neighborhood_rows_added": len(l3_attempts),
        "parameter_edge_rows_added": len(edge_attempts),
        "total_rows": len(combined_db),
        "unique_six_input_points": len(seen),
        "exact_duplicate_points": duplicate_count,
        "edge_sampling_seed": EDGE_SEED,
        "edge_sampler": "existing MLP _boundary_candidate; 15 boundary axes cycled over 200 Sobol proposals",
        "new_row_root_priority": ["INTERNAL_FLASH", "INLET_FLASH_BOUNDARY", "OUTLET_FLASH"],
        "new_row_solver_valid_count": len(supplemental) - len(invalid),
        "new_row_selected_regimes": {
            key: sum(row["branch_selected_regime"] == key for row in supplemental)
            for key in PRIORITY
        },
        "formal_labels": "preserved exactly as originally generated; not reselected",
        "training_parameter_bounds": PARAM_BOUNDS,
        "new_rows_within_bounds": bounds_check,
        "combined_regime_counts": {str(key): int(value) for key, value in regimes.items()},
        "experimental_L3_G_used_as_labels": False,
    }
    (OUTPUT / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
