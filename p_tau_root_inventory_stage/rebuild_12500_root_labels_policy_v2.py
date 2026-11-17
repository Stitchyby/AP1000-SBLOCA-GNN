"""Re-select the 12,500-point candidate inventory with the agreed policy v2."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent
SOURCE = Path(
    r"D:\TRANSFORM_Codex\HF\p_tau_decide\MLP\data\database_p2_tau2p00_d0p5_10inch_augmented_12500"
)
OUTPUT = ROOT / "database_augmented_12500_policy_v2_final"
sys.path.insert(0, str(ROOT))
from branch_resolver_policy_v2 import (  # noqa: E402
    FIXED_INLET_PROPOSAL_INDICES,
    resolve_neighbor_branches,
)


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite {OUTPUT}")
    raw = pd.read_csv(SOURCE / "all_attempts.csv", low_memory=False)
    if len(raw) != 12500:
        raise RuntimeError(f"Expected 12,500 candidate rows, got {len(raw)}")

    resolved, summary = resolve_neighbor_branches(raw)
    fixed_path = resolved.loc[
        pd.to_numeric(resolved["proposal_index"], errors="coerce")
        .fillna(-1)
        .astype(int)
        .isin(FIXED_INLET_PROPOSAL_INDICES)
    ]
    fixed_l3 = resolved.loc[
        resolved["augmentation_source"].fillna("").eq("L3_NEIGHBOR_SUPPLEMENT")
    ]
    if len(fixed_path) != 36 or len(fixed_l3) != 300:
        raise RuntimeError(f"Fixed anchors mismatch: path={len(fixed_path)}, L3={len(fixed_l3)}")
    if not fixed_path["branch_selected_regime"].eq("INLET_FLASH_BOUNDARY").all():
        raise RuntimeError("At least one path-confirmed inlet point was relabeled")
    if not fixed_l3["branch_selected_regime"].eq("INLET_FLASH_BOUNDARY").all():
        raise RuntimeError("At least one L3-local inlet point was relabeled")
    if int(resolved["branch_selection_ambiguous"].fillna(True).astype(bool).sum()) != 0:
        raise RuntimeError("Unresolved or ambiguous points remain")

    competition = resolved.loc[
        pd.to_numeric(resolved["candidate_internal_count"], errors="coerce").fillna(0).eq(0)
        & pd.to_numeric(resolved["candidate_inlet_count"], errors="coerce").fillna(0).gt(0)
        & pd.to_numeric(resolved["candidate_outlet_count"], errors="coerce").fillna(0).gt(0)
        & ~resolved["proposal_index"].isin(FIXED_INLET_PROPOSAL_INDICES)
        & ~resolved["augmentation_source"].fillna("").eq("L3_NEIGHBOR_SUPPLEMENT")
    ]
    outlet_gate_violations = competition.loc[
        resolved.loc[competition.index, "branch_selected_regime"].eq("OUTLET_FLASH")
        & pd.to_numeric(resolved.loc[competition.index, "neighbor_outlet_support"], errors="coerce")
        .fillna(0)
        .lt(3)
    ]
    if len(outlet_gate_violations):
        raise RuntimeError(f"Outlet selected below 3-support gate: {len(outlet_gate_violations)}")

    OUTPUT.mkdir(parents=True)
    resolved.to_csv(OUTPUT / "all_attempts.csv", index=False, encoding="utf-8-sig")
    training = resolved.loc[
        resolved["physical_valid"].fillna(False).astype(bool)
        & ~resolved["branch_selection_ambiguous"].fillna(True).astype(bool)
    ].copy()
    audit_columns = [
        "proposal_index", "sampling_category", "P0_Pa", "T0_K", "h0_J_kg",
        "DeltaT_sub_K", "D_m", "L_m", "L_over_D", "K_entry", "epsilon_m",
        "epsilon_over_D", "Gc_kg_m2_s", "Pc_Pa", "solver_status", "regime",
        "trial_l_n_raw", "trial_l_n_over_L", "branch_selection_rule",
        "branch_selection_confidence", "neighbor_inlet_support",
        "neighbor_outlet_support", "candidate_internal_count", "candidate_inlet_count",
        "candidate_outlet_count", "pressure_residual_relative", "critical_residual_log",
        "augmentation_source", "label_selection_policy",
    ]
    training["label_selection_policy"] = "POLICY_V2_PATH_AND_L3_FIXED_INLET_OUTLET_SUPPORT_3"
    training.loc[training["augmentation_source"].eq("ORIGINAL_12000_UNCHANGED"), "label_selection_policy"] = (
        "POLICY_V2_PATH_AND_L3_FIXED_INLET_OUTLET_SUPPORT_3"
    )
    training.loc[:, audit_columns].to_csv(
        OUTPUT / "database.csv", index=False, encoding="utf-8-sig"
    )

    branch_counts = resolved["branch_selected_regime"].value_counts(dropna=False).to_dict()
    metadata = {
        "status": "POLICY_V2_RESELECTED_12500_REVIEW_COPY_FINAL",
        "input_rows": len(raw),
        "training_rows": len(training),
        "fixed_path_inlet_points": len(fixed_path),
        "fixed_l3_neighborhood_inlet_points": len(fixed_l3),
        "fixed_inlet_proposal_indices": sorted(FIXED_INLET_PROPOSAL_INDICES),
        "root_priority": ["INTERNAL_FLASH", "INLET_FLASH_BOUNDARY", "OUTLET_FLASH"],
        "outlet_requires_neighbor_outlet_support": 3,
        "boundary_default_without_neighbor_anchors": "INLET_FLASH_BOUNDARY",
        "internal_multiple_root_policy": "PRESERVE_OLD_NEIGHBOR_CONTINUITY_MAX_G_WITHOUT_ANCHOR",
        "outlet_support_gate_violations": len(outlet_gate_violations),
        "branch_counts": {str(key): int(value) for key, value in branch_counts.items()},
        "branch_resolution_summary": summary,
        "original_candidate_inventory_source": str(SOURCE / "all_attempts.csv"),
        "formal_12000_labels_reselected": True,
        "experimental_L3_outputs_used_as_labels": False,
    }
    (OUTPUT / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
