from __future__ import annotations

import json
import runpy
from pathlib import Path

import numpy as np
import pandas as pd


MLP = Path(r"D:\TRANSFORM_Codex\HF\p_tau_decide\MLP")
DATA = MLP / "data"
SOURCE = DATA / "database_p2_tau2p00_d0p5_10inch_augmented_12500" / "all_attempts.csv"
KNN_TRIAL = DATA / "database_p2_tau2p00_d0p5_10inch_policy_v4_knn12_trial"
V3 = DATA / "database_p2_tau2p00_d0p5_10inch_policy_v3_outlet_default" / "database.csv"
OUTPUT = DATA / "database_p2_tau2p00_d0p5_10inch_policy_v4_knn12_inlet_tie_trial"


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    helpers = runpy.run_path(str(Path(__file__).with_name(".policy_v4_wave_trial.py")))
    frame = pd.read_csv(SOURCE, low_memory=False)
    result = pd.read_csv(KNN_TRIAL / "anchor_wave_knn12.csv")
    result = result.set_index("proposal_index", drop=False)
    candidates = [helpers["_candidates"](value) for value in frame.branch_candidates_json]
    dual_inlet_count = 0
    outlet_only_count = 0

    for i, row in frame.iterrows():
        proposal_id = int(row.proposal_index)
        internal = [c for c in candidates[i] if c["regime"] == "INTERNAL_FLASH"]
        inlet = [c for c in candidates[i] if c["regime"] == "INLET_FLASH_BOUNDARY"]
        outlet = [c for c in candidates[i] if c["regime"] == "OUTLET_FLASH"]
        if internal:
            continue
        if inlet and outlet:
            chosen = inlet[0]
            rule = "INLET_DEFAULT_DUAL_CANDIDATE"
            dual_inlet_count += 1
        elif outlet and not inlet:
            chosen = outlet[0]
            rule = "ONLY_OUTLET_CANDIDATE"
            outlet_only_count += 1
        else:
            continue
        result.loc[proposal_id, "regime"] = chosen["regime"]
        result.loc[proposal_id, "Gc_kg_m2_s"] = float(chosen["G"])
        result.loc[proposal_id, "Pc_Pa"] = float(chosen["Pc"])
        result.loc[proposal_id, "u"] = float(chosen["u"])
        result.loc[proposal_id, "selection_rule"] = rule
        result.loc[proposal_id, "confidence"] = "DIRECT_RULE"
        if rule == "INLET_DEFAULT_DUAL_CANDIDATE":
            result.loc[proposal_id, "propagation_layer"] = 0

    result = result.reset_index(drop=True)
    matrix = helpers["_feature_matrix"](frame)
    directed, _, adjacency, distances = helpers["_build_knn_graph"](matrix)
    v3 = pd.read_csv(V3).set_index("proposal_index")
    rows = []
    for i, neighbors in enumerate(adjacency):
        for j in neighbors:
            if j <= i:
                continue
            a, b = result.iloc[i], result.iloc[j]
            ga, gb = float(a.Gc_kg_m2_s), float(b.Gc_kg_m2_s)
            old_a, old_b = v3.loc[int(a.proposal_index)], v3.loc[int(b.proposal_index)]
            old_ga, old_gb = float(old_a.Gc_kg_m2_s), float(old_b.Gc_kg_m2_s)
            rows.append({
                "proposal_index_a": int(a.proposal_index),
                "proposal_index_b": int(b.proposal_index),
                "distance_6d": float(np.linalg.norm(matrix[i] - matrix[j])),
                "regime_a": str(a.regime),
                "regime_b": str(b.regime),
                "Gc_a_kg_m2_s": ga,
                "Gc_b_kg_m2_s": gb,
                "relative_jump": abs(ga - gb) / max(abs(ga), abs(gb), 1e-30),
                "v3_regime_a": str(old_a.regime),
                "v3_regime_b": str(old_b.regime),
                "v3_relative_jump": abs(old_ga - old_gb) / max(abs(old_ga), abs(old_gb), 1e-30),
            })
    pairs = pd.DataFrame(rows)
    large = pairs[pairs.relative_jump.gt(0.25)].sort_values("relative_jump", ascending=False)
    result.to_csv(OUTPUT / "anchor_wave_knn12_inlet_tie.csv", index=False, encoding="utf-8-sig")
    large.to_csv(OUTPUT / "all_jump_pairs_over_25pct.csv", index=False, encoding="utf-8-sig")

    thresholds = {}
    for threshold in (0.05, 0.10, 0.15, 0.20, float("inf")):
        close = pairs[pairs.distance_6d.le(threshold)]
        thresholds["all" if not np.isfinite(threshold) else str(threshold)] = {
            "neighbor_pairs": int(len(close)),
            "jump_over_25pct": int(close.relative_jump.gt(0.25).sum()),
            "jump_over_50pct": int(close.relative_jump.gt(0.50).sum()),
            "max_jump": None if close.empty else float(close.relative_jump.max()),
            "v3_jump_over_25pct": int(close.v3_relative_jump.gt(0.25).sum()),
            "v3_jump_over_50pct": int(close.v3_relative_jump.gt(0.50).sum()),
        }
    jump_counts_by_regime_pair = {}
    for (a, b), count in large.groupby(["regime_a", "regime_b"]).size().items():
        key = "|".join(sorted((str(a), str(b))))
        jump_counts_by_regime_pair[key] = jump_counts_by_regime_pair.get(key, 0) + int(count)
    summary = {
        "status": "KNN12_INLET_ON_DUAL_CANDIDATE_TRIAL",
        "rows": int(len(result)),
        "neighbor_rule": "each row compares against its directed 12 nearest points in six-dimensional normalized input space; audit edges are the undirected union",
        "distance_cutoff": None,
        "dual_candidate_points_forced_to_inlet": dual_inlet_count,
        "outlet_only_points_selected_as_outlet": outlet_only_count,
        "resolved_count": int(result.regime.ne("UNRESOLVED").sum()),
        "unresolved_count": int(result.regime.eq("UNRESOLVED").sum()),
        "regime_counts": {str(k): int(v) for k, v in result.regime.value_counts().items()},
        "knn_union_edges": int(len(pairs)),
        "jump_pairs_over_25pct_all_edges": int(len(large)),
        "jump_pairs_over_50pct_all_edges": int(large.relative_jump.gt(0.50).sum()),
        "largest_jump_all_edges": None if pairs.empty else float(pairs.relative_jump.max()),
        "jump_counts_by_regime_pair": jump_counts_by_regime_pair,
        "distance_thresholds": thresholds,
        "unresolved_proposal_indices": result.loc[result.regime.eq("UNRESOLVED"), "proposal_index"].astype(int).tolist(),
        "jump_pair_file": str(OUTPUT / "all_jump_pairs_over_25pct.csv"),
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
