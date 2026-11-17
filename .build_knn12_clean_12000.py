from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd


MLP_DATA = Path(r"D:\TRANSFORM_Codex\HF\p_tau_decide\MLP\data")
BASE_DATABASE = MLP_DATA / "database_p2_tau2p00_d0p5_10inch_policy_v3_outlet_default" / "database.csv"
ALL_ATTEMPTS = MLP_DATA / "database_p2_tau2p00_d0p5_10inch_augmented_12500" / "all_attempts.csv"
SELECTION = MLP_DATA / "database_p2_tau2p00_d0p5_10inch_policy_v4_knn12_inlet_tie_trial" / "anchor_wave_knn12_inlet_tie.csv"
JUMP_PAIRS = MLP_DATA / "database_p2_tau2p00_d0p5_10inch_policy_v4_knn12_inlet_tie_trial" / "all_jump_pairs_over_25pct.csv"
OUTPUT = MLP_DATA / "database_p2_tau2p00_d0p5_10inch_policy_v4_knn12_inlet_12000"

KEEP_LOWEST_OUTLET_IDS = {544, 2150, 9785, 11621, 2699}
OUTLET_OUTLET_GT50_PAIRS = [(1808, 5537), (1724, 3801), (58, 4198)]
MINIMUM_VERTEX_COVER = [1808, 1724, 58]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {OUTPUT}")
    OUTPUT.mkdir(parents=True)

    database = pd.read_csv(BASE_DATABASE, low_memory=False)
    attempts = pd.read_csv(ALL_ATTEMPTS, low_memory=False)
    selected = pd.read_csv(SELECTION, low_memory=False).set_index("proposal_index")
    pairs = pd.read_csv(JUMP_PAIRS, low_memory=False)

    inlet_outlet = (
        ((pairs.regime_a == "INLET_FLASH_BOUNDARY") & (pairs.regime_b == "OUTLET_FLASH"))
        | ((pairs.regime_a == "OUTLET_FLASH") & (pairs.regime_b == "INLET_FLASH_BOUNDARY"))
    ) & pairs.relative_jump.gt(0.25)
    qualified = pairs.loc[inlet_outlet].copy()
    qualified["outlet_id"] = qualified.proposal_index_a.where(
        qualified.regime_a.eq("OUTLET_FLASH"), qualified.proposal_index_b
    ).astype(int)
    outlet_severity = qualified.groupby("outlet_id").relative_jump.max().sort_values()
    candidate_outlet_ids = set(map(int, outlet_severity.index))
    if len(candidate_outlet_ids) != 505 or not KEEP_LOWEST_OUTLET_IDS.issubset(candidate_outlet_ids):
        raise RuntimeError("Outlet-candidate set differs from the reviewed 505-point selection")

    delete_outlet_ids = candidate_outlet_ids - KEEP_LOWEST_OUTLET_IDS
    all_ids = set(pd.to_numeric(database.proposal_index).astype(int))
    kept_ids = all_ids - delete_outlet_ids
    if len(delete_outlet_ids) != 500 or len(kept_ids) != 12000:
        raise RuntimeError(f"Unexpected final row count: {len(kept_ids)}")

    attempts_by_id = attempts.set_index("proposal_index")
    for row_index, row in database.iterrows():
        proposal_id = int(row.proposal_index)
        chosen = selected.loc[proposal_id]
        if chosen.regime == "UNRESOLVED":
            raise RuntimeError(f"Unresolved selected root for proposal {proposal_id}")
        raw_candidates = attempts_by_id.loc[proposal_id, "branch_candidates_json"]
        candidate_list = json.loads(raw_candidates) if isinstance(raw_candidates, str) else []
        matching = [candidate for candidate in candidate_list if candidate["regime"] == chosen.regime]
        if not matching:
            raise RuntimeError(f"Selected regime has no source candidate for proposal {proposal_id}")
        root = min(
            matching,
            key=lambda candidate: abs(float(candidate["G"]) - float(chosen.Gc_kg_m2_s))
            + abs(float(candidate["Pc"]) - float(chosen.Pc_Pa)) / max(abs(float(chosen.Pc_Pa)), 1.0),
        )
        database.at[row_index, "Gc_kg_m2_s"] = float(root["G"])
        database.at[row_index, "Pc_Pa"] = float(root["Pc"])
        database.at[row_index, "regime"] = str(root["regime"])
        database.at[row_index, "solver_status"] = {
            "INTERNAL_FLASH": "OK_INTERNAL_FLASH",
            "INLET_FLASH_BOUNDARY": "OK_INLET_FLASH_BOUNDARY",
            "OUTLET_FLASH": "OK_OUTLET_FLASH_FALLBACK",
        }[str(root["regime"])]
        database.at[row_index, "trial_l_n_raw"] = float(root["l_n_raw"])
        database.at[row_index, "trial_l_n_over_L"] = float(root["u"])
        database.at[row_index, "branch_selection_rule"] = str(chosen.selection_rule)
        database.at[row_index, "branch_selection_confidence"] = str(chosen.confidence)
        database.at[row_index, "neighbor_inlet_support"] = int(chosen.inlet_support)
        database.at[row_index, "neighbor_outlet_support"] = int(chosen.outlet_support)
        database.at[row_index, "candidate_internal_count"] = int(chosen.candidate_internal_count)
        database.at[row_index, "candidate_inlet_count"] = int(chosen.candidate_inlet_count)
        database.at[row_index, "candidate_outlet_count"] = int(chosen.candidate_outlet_count)
        database.at[row_index, "pressure_residual_relative"] = abs(float(root["pressure_residual_relative"]))
        critical = root.get("critical_residual_log")
        database.at[row_index, "critical_residual_log"] = float(critical) if critical is not None else float("nan")
        database.at[row_index, "label_selection_policy"] = "POLICY_V4_KNN12_INLET_DUAL_CANDIDATE"

    removed = database[database.proposal_index.astype(int).isin(delete_outlet_ids)].copy()
    final_database = database[database.proposal_index.astype(int).isin(kept_ids)].copy()
    if len(final_database) != 12000:
        raise RuntimeError("Final database row count validation failed")

    pair_endpoints = {item for pair in OUTLET_OUTLET_GT50_PAIRS for item in pair}
    if not pair_endpoints.issubset(delete_outlet_ids):
        raise RuntimeError("Some >50% outlet-outlet pair endpoints are not removed")
    if not set(MINIMUM_VERTEX_COVER).issubset(delete_outlet_ids):
        raise RuntimeError("The selected 3-point vertex cover is not in the deletion set")

    final_database.to_csv(OUTPUT / "database.csv", index=False, encoding="utf-8-sig")
    removed.sort_values("proposal_index").to_csv(OUTPUT / "deleted_outlet_points.csv", index=False, encoding="utf-8-sig")
    qualified.loc[qualified.outlet_id.isin(KEEP_LOWEST_OUTLET_IDS)].sort_values(
        ["outlet_id", "relative_jump"], ascending=[True, False]
    ).to_csv(OUTPUT / "retained_low_jump_outlet_points.csv", index=False, encoding="utf-8-sig")

    manifest = {
        "status": "CLEANED_TRIAL_DATABASE_READY",
        "source_database": str(BASE_DATABASE),
        "source_rows": int(len(database)),
        "source_sha256": sha256(BASE_DATABASE),
        "output_rows": int(len(final_database)),
        "removed_rows": int(len(removed)),
        "removed_rule": "remove unique outlet-side proposal IDs participating in inlet-outlet neighbor pairs with relative Gc jump >25%, except the 5 reviewed lowest-severity outlet points",
        "retained_low_jump_outlet_ids": sorted(KEEP_LOWEST_OUTLET_IDS),
        "retained_low_jump_max_jump_by_id": {
            str(proposal_id): float(outlet_severity.loc[proposal_id])
            for proposal_id in sorted(KEEP_LOWEST_OUTLET_IDS)
        },
        "outlet_outlet_jump_pairs_over_50pct": [list(pair) for pair in OUTLET_OUTLET_GT50_PAIRS],
        "minimum_vertex_cover_selected": MINIMUM_VERTEX_COVER,
        "all_six_endpoints_removed_by_inlet_outlet_filter": sorted(pair_endpoints),
        "all_dual_inlet_outlet_candidates_selected_as_inlet": int(
            selected.loc[selected.candidate_inlet_count.gt(0) & selected.candidate_outlet_count.gt(0)].shape[0]
        ),
        "selection_source": str(SELECTION),
        "output_database": str(OUTPUT / "database.csv"),
    }
    (OUTPUT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(manifest, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
