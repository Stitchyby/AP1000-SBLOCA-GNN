from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd


MLP = Path(r"D:\TRANSFORM_Codex\HF\p_tau_decide\MLP")
SOURCE = MLP / "data" / "database_p2_tau2p00_d0p5_10inch_augmented_12500" / "all_attempts.csv"
V3_DATABASE = MLP / "data" / "database_p2_tau2p00_d0p5_10inch_policy_v3_outlet_default" / "database.csv"
OUTPUT = MLP / "data" / "database_p2_tau2p00_d0p5_10inch_policy_v4_knn12_trial"

FIXED_INLET_PROPOSAL_INDICES = frozenset(
    {3, 82, 324, 352, 667, 901, 1033, 1577, 1622, 1666, 1737, 1757, 1861,
     2007, 2608, 2630, 2701, 2743, 2848, 2925, 3139, 3206, 3208, 3344,
     3464, 3487, 3551, 4008, 4119, 6329, 6434, 6754, 7273, 8250, 11337,
     11865}
)
INLET_ANCHOR_U = 0.20
OUTLET_ANCHOR_U = 0.80
FEATURE_LOWER = np.asarray([5.0e6, 0.0, math.log(0.0127), math.log(0.05), 0.0, 0.0])
FEATURE_UPPER = np.asarray([16.0e6, 70.0, math.log(0.254), math.log(1.0), 2.0, 50e-6])


def _candidates(value):
    return json.loads(value) if isinstance(value, str) and value else []


def _feature_matrix(frame):
    raw = np.column_stack([
        frame.P0_Pa.to_numpy(float),
        frame.DeltaT_sub_K.to_numpy(float),
        np.log(frame.D_m.to_numpy(float)),
        np.log(frame.L_m.to_numpy(float)),
        frame.K_entry.to_numpy(float),
        frame.epsilon_m.to_numpy(float),
    ])
    return (raw - FEATURE_LOWER) / (FEATURE_UPPER - FEATURE_LOWER)


def _continuity_score(candidate, anchor, p0, anchor_p0):
    return (
        abs(math.log(float(candidate["G"]) / float(anchor["G"])))
        + abs(float(candidate["Pc"]) / p0 - float(anchor["Pc"]) / anchor_p0)
        + 2.0 * abs(float(candidate["u"]) - float(anchor["u"]))
    )


K_NEIGHBORS = 12
DISTANCE_CHUNK_SIZE = 128
MIN_OUTLET_SUPPORT = 3
AMBIGUITY_MARGIN = 0.08
MAX_COMPONENT_JUMP = 0.25


def _nearest_neighbors(matrix: np.ndarray):
    count = len(matrix)
    k = min(K_NEIGHBORS, max(1, count - 1))
    nearest_distances = np.empty((count, k), dtype=float)
    nearest_indices = np.empty((count, k), dtype=int)
    all_indices = np.arange(count)
    for start in range(0, count, DISTANCE_CHUNK_SIZE):
        stop = min(start + DISTANCE_CHUNK_SIZE, count)
        delta = matrix[start:stop, None, :] - matrix[None, :, :]
        squared = np.einsum("ijk,ijk->ij", delta, delta, optimize=True)
        rows = np.arange(stop - start)
        squared[rows, all_indices[start:stop]] = np.inf
        nearest = np.argpartition(squared, kth=k - 1, axis=1)[:, :k]
        nearest_squared = np.take_along_axis(squared, nearest, axis=1)
        order = np.argsort(nearest_squared, axis=1)
        nearest = np.take_along_axis(nearest, order, axis=1)
        nearest_distances[start:stop] = np.sqrt(
            np.take_along_axis(nearest_squared, order, axis=1)
        )
        nearest_indices[start:stop] = nearest
    return nearest_distances, nearest_indices


def _build_mutual_graph(matrix: np.ndarray, radius: float, nearest=None):
    distances, indices = nearest if nearest is not None else _nearest_neighbors(matrix)
    directed = []
    nearest_sets = []
    for row_index in range(len(matrix)):
        pairs = [(float(d), int(j)) for d, j in zip(distances[row_index], indices[row_index])
                 if int(j) != row_index and float(d) <= radius]
        directed.append(pairs)
        nearest_sets.append({j for _, j in pairs})
    adjacency = [set() for _ in range(len(matrix))]
    for i, pairs in enumerate(directed):
        for distance, j in pairs:
            if i in nearest_sets[j]:
                adjacency[i].add(j)
                adjacency[j].add(i)
    return [sorted(neighbors) for neighbors in adjacency]


def _components(candidate: dict, anchor: dict, p0: float, anchor_p0: float):
    dg = abs(math.log(float(candidate["G"]) / float(anchor["G"])))
    candidate_ratio = float(candidate["Pc"]) / p0
    anchor_ratio = float(anchor["Pc"]) / anchor_p0
    dp = abs(math.log(candidate_ratio / anchor_ratio))
    du = abs(float(candidate["u"]) - float(anchor["u"]))
    return dg, dp, du


def _seed_states(frame: pd.DataFrame, candidate_sets: list[list[dict]], v3: pd.DataFrame):
    ids = pd.to_numeric(frame.proposal_index).astype(int)
    fixed = ids.isin(FIXED_INLET_PROPOSAL_INDICES).to_numpy() | frame.sampling_category.eq(
        "L3_1_LOCAL_SUPPLEMENT"
    ).to_numpy()
    v3_by_id = v3.set_index("proposal_index")
    states: list[dict | None] = [None] * len(frame)
    seed_types = np.full(len(frame), "", dtype=object)
    for i, candidates in enumerate(candidate_sets):
        if fixed[i]:
            selected = next((c for c in candidates if c["regime"] == "INLET_FLASH_BOUNDARY"), None)
            if selected is None:
                raise RuntimeError(f"fixed inlet seed {ids.iloc[i]} has no inlet root")
            states[i] = selected
            seed_types[i] = "FIXED_INLET"
            continue
        internal = [c for c in candidates if c["regime"] == "INTERNAL_FLASH"]
        if internal:
            if len(internal) == 1:
                selected = internal[0]
            else:
                prior = v3_by_id.loc[int(ids.iloc[i])]
                selected = min(internal, key=lambda c: abs(float(c["G"]) - float(prior.Gc_kg_m2_s)))
            states[i] = selected
            seed_types[i] = "INTERNAL_ROOT"
            continue
        outlet = [c for c in candidates if c["regime"] == "OUTLET_FLASH"]
        inlet = [c for c in candidates if c["regime"] == "INLET_FLASH_BOUNDARY"]
        if outlet and not inlet:
            states[i] = outlet[0]
            seed_types[i] = "DIRECT_OUTLET_ONLY"
    return states, seed_types, fixed


def _try_resolve(i: int, anchors: list[tuple[int, float, dict]], candidate_sets, frame):
    candidates = candidate_sets[i]
    inlet = [c for c in candidates if c["regime"] == "INLET_FLASH_BOUNDARY"]
    outlet = [c for c in candidates if c["regime"] == "OUTLET_FLASH"]
    if not anchors or not (inlet or outlet):
        return None

    p0 = float(frame.iloc[i].P0_Pa)
    inlet_support = 0
    outlet_support = 0
    for _, _, anchor in anchors:
        regime = anchor["regime"]
        u = float(anchor["u"])
        if regime == "INLET_FLASH_BOUNDARY" or (regime == "INTERNAL_FLASH" and u <= INLET_ANCHOR_U):
            inlet_support += 1
        if regime == "OUTLET_FLASH" or (regime == "INTERNAL_FLASH" and u >= OUTLET_ANCHOR_U):
            outlet_support += 1

    eligible = []
    if inlet and inlet_support >= 1:
        eligible.extend(inlet)
    if outlet and outlet_support >= MIN_OUTLET_SUPPORT:
        eligible.extend(outlet)
    if not eligible:
        return None

    scored = []
    compatible_count = {}
    for candidate in eligible:
        weighted_score, total_weight, compatible = 0.0, 0.0, 0
        for anchor_index, distance, anchor in anchors:
            anchor_p0 = float(frame.iloc[anchor_index].P0_Pa)
            score = _continuity_score(candidate, anchor, p0, anchor_p0)
            weight = 1.0 / (0.05 + distance)
            weighted_score += weight * score
            total_weight += weight
            dg, dp, du = _components(candidate, anchor, p0, anchor_p0)
            if dg <= MAX_COMPONENT_JUMP and dp <= MAX_COMPONENT_JUMP and du <= MAX_COMPONENT_JUMP:
                compatible += 1
        if compatible:
            scored.append((weighted_score / total_weight, candidate))
            compatible_count[id(candidate)] = compatible
    if not scored:
        return None
    scored.sort(key=lambda item: item[0])
    best_score, selected = scored[0]
    second_score = scored[1][0] if len(scored) > 1 else math.inf
    if math.isfinite(second_score) and second_score - best_score <= AMBIGUITY_MARGIN:
        return None
    selected_support = inlet_support if selected["regime"] == "INLET_FLASH_BOUNDARY" else outlet_support
    return {
        "candidate": selected,
        "inlet_support": inlet_support,
        "outlet_support": outlet_support,
        "anchor_count": len(anchors),
        "compatible_anchor_count": compatible_count[id(selected)],
        "continuity_score": best_score,
        "score_margin": second_score - best_score,
        "selected_support": selected_support,
    }


def _build_knn_graph(matrix: np.ndarray, nearest=None):
    distances, indices = nearest if nearest is not None else _nearest_neighbors(matrix)
    directed = [list(map(int, row)) for row in indices]
    incoming = [[] for _ in range(len(matrix))]
    undirected = [set() for _ in range(len(matrix))]
    for i, neighbors in enumerate(directed):
        for j in neighbors:
            incoming[j].append(i)
            undirected[i].add(j)
            undirected[j].add(i)
    return directed, incoming, [sorted(neighbors) for neighbors in undirected], distances


def _propagate(frame: pd.DataFrame, candidate_sets, seed_states, seed_types,
               directed_neighbors, incoming_neighbors, audit_adjacency, matrix):
    states = list(seed_states)
    layer = np.full(len(frame), -1, dtype=int)
    confidence = np.full(len(frame), "UNRESOLVED", dtype=object)
    rules = np.full(len(frame), "NO_SEED_PATH", dtype=object)
    inlet_support = np.zeros(len(frame), dtype=int)
    outlet_support = np.zeros(len(frame), dtype=int)
    anchor_count = np.zeros(len(frame), dtype=int)
    compatible_count = np.zeros(len(frame), dtype=int)
    continuity_score = np.full(len(frame), np.nan)
    score_margin = np.full(len(frame), np.nan)
    for i, state in enumerate(states):
        if state is not None:
            layer[i] = 0
            if seed_types[i] == "DIRECT_OUTLET_ONLY":
                confidence[i] = "DIRECT"
                rules[i] = "ONLY_OUTLET_CANDIDATE"
            else:
                confidence[i] = "FIXED" if seed_types[i] == "FIXED_INLET" else "SEED"
                rules[i] = f"SEED_{seed_types[i]}"

    frontier = {i for i, state in enumerate(states)
                if state is not None and seed_types[i] != "DIRECT_OUTLET_ONLY"}
    anchor_states = {i for i, state in enumerate(states)
                     if state is not None and seed_types[i] != "DIRECT_OUTLET_ONLY"}
    wave = 0
    while frontier:
        touched = set()
        for j in frontier:
            touched.update(incoming_neighbors[j])
        touched = {i for i in touched if states[i] is None}
        proposals = {}
        for i in touched:
            neighbors = [j for j in directed_neighbors[i] if j in anchor_states]
            anchors = [(j, float(np.linalg.norm(matrix[i] - matrix[j])), states[j])
                       for j in neighbors]
            decision = _try_resolve(i, anchors, candidate_sets, frame)
            if decision is not None:
                proposals[i] = decision
        if not proposals:
            break
        wave += 1
        for i, decision in proposals.items():
            states[i] = decision["candidate"]
            anchor_states.add(i)
            layer[i] = wave
            confidence[i] = "HIGH"
            rules[i] = "ANCHOR_WAVE_CONTINUITY"
            inlet_support[i] = decision["inlet_support"]
            outlet_support[i] = decision["outlet_support"]
            anchor_count[i] = decision["anchor_count"]
            compatible_count[i] = decision["compatible_anchor_count"]
            continuity_score[i] = decision["continuity_score"]
            score_margin[i] = decision["score_margin"]
        frontier = set(proposals)

    regime = np.full(len(frame), "UNRESOLVED", dtype=object)
    gc = np.full(len(frame), np.nan)
    pc = np.full(len(frame), np.nan)
    u = np.full(len(frame), np.nan)
    for i, state in enumerate(states):
        if state is not None:
            regime[i] = str(state["regime"])
            gc[i], pc[i], u[i] = float(state["G"]), float(state["Pc"]), float(state["u"])
    result = pd.DataFrame({
        "proposal_index": pd.to_numeric(frame.proposal_index).astype(int),
        "sampling_category": frame.sampling_category.astype(str),
        "regime": regime,
        "Gc_kg_m2_s": gc,
        "Pc_Pa": pc,
        "u": u,
        "propagation_layer": layer,
        "confidence": confidence,
        "selection_rule": rules,
        "inlet_support": inlet_support,
        "outlet_support": outlet_support,
        "resolved_anchor_count": anchor_count,
        "compatible_anchor_count": compatible_count,
        "continuity_score": continuity_score,
        "score_margin": score_margin,
        "candidate_internal_count": frame.candidate_internal_count.to_numpy(int),
        "candidate_inlet_count": frame.candidate_inlet_count.to_numpy(int),
        "candidate_outlet_count": frame.candidate_outlet_count.to_numpy(int),
        "P0_Pa": frame.P0_Pa.to_numpy(float),
        "DeltaT_sub_K": frame.DeltaT_sub_K.to_numpy(float),
        "D_m": frame.D_m.to_numpy(float),
        "L_m": frame.L_m.to_numpy(float),
        "K_entry": frame.K_entry.to_numpy(float),
        "epsilon_m": frame.epsilon_m.to_numpy(float),
    })
    summary = {
        "neighbor_graph_max_edge_distance": float(max(
            np.linalg.norm(matrix[i] - matrix[j])
            for i, neighbors in enumerate(audit_adjacency) for j in neighbors
        )) if any(audit_adjacency) else 0.0,
        "waves": wave,
        "seed_count": int(sum(seed_types[i] in {"FIXED_INLET", "INTERNAL_ROOT"} for i in range(len(seed_types)))),
        "seed_counts": pd.Series(seed_types[np.isin(seed_types, ["FIXED_INLET", "INTERNAL_ROOT"])]).value_counts().to_dict(),
        "resolved_count": int(result.regime.ne("UNRESOLVED").sum()),
        "unresolved_count": int(result.regime.eq("UNRESOLVED").sum()),
        "resolved_regime_counts": result.loc[result.regime.ne("UNRESOLVED"), "regime"].value_counts().to_dict(),
        "unresolved_candidate_counts": {
            str(key): int(value)
            for key, value in result.loc[result.regime.eq("UNRESOLVED"), [
                "candidate_internal_count", "candidate_inlet_count", "candidate_outlet_count"
            ]].value_counts().to_dict().items()
        },
        "selection_rule_counts": pd.Series(rules).value_counts().to_dict(),
        "graph_edges": int(sum(len(neighbors) for neighbors in audit_adjacency) // 2),
        "isolates": int(sum(not neighbors for neighbors in audit_adjacency)),
    }
    return result, summary


def _boundary_jump_audit(result: pd.DataFrame, adjacency, matrix: np.ndarray,
                         v3: pd.DataFrame):
    rows = []
    v3 = v3.set_index("proposal_index").loc[result.proposal_index].reset_index()
    for i, neighbors in enumerate(adjacency):
        for j in neighbors:
            if j <= i:
                continue
            a, b = result.iloc[i], result.iloc[j]
            d = float(np.linalg.norm(matrix[i] - matrix[j]))
            if a.regime == "UNRESOLVED" or b.regime == "UNRESOLVED":
                continue
            jump = abs(float(a.Gc_kg_m2_s) - float(b.Gc_kg_m2_s)) / max(
                abs(float(a.Gc_kg_m2_s)), abs(float(b.Gc_kg_m2_s)), 1e-30
            )
            old_a, old_b = v3.iloc[i], v3.iloc[j]
            old_jump = abs(float(old_a.Gc_kg_m2_s) - float(old_b.Gc_kg_m2_s)) / max(
                abs(float(old_a.Gc_kg_m2_s)), abs(float(old_b.Gc_kg_m2_s)), 1e-30
            )
            boundary_pair = {str(a.regime), str(b.regime)} == {
                "INLET_FLASH_BOUNDARY", "OUTLET_FLASH"
            }
            rows.append({
                "source_id": int(a.proposal_index),
                "neighbor_id": int(b.proposal_index),
                "distance": d,
                "source_regime": str(a.regime),
                "neighbor_regime": str(b.regime),
                "Gc_source": float(a.Gc_kg_m2_s),
                "Gc_neighbor": float(b.Gc_kg_m2_s),
                "relative_jump": jump,
                "v3_source_regime": str(old_a.regime),
                "v3_neighbor_regime": str(old_b.regime),
                "v3_relative_jump": old_jump,
                "boundary_pair": boundary_pair,
            })
    pairs = pd.DataFrame(rows)
    if pairs.empty:
        return pairs, {"resolved_edges": 0, "thresholds": {}}
    stats = {"resolved_edges": int(len(pairs)), "thresholds": {}}
    for threshold in (0.05, 0.10, 0.15, 0.20, 1.0):
        close = pairs[pairs.distance.le(threshold)]
        boundary = close[close.boundary_pair]
        stats["thresholds"][str(threshold)] = {
            "resolved_edges": int(len(close)),
            "jump_over_25pct": int(close.relative_jump.gt(0.25).sum()),
            "jump_over_50pct": int(close.relative_jump.gt(0.50).sum()),
            "max_jump": None if close.empty else float(close.relative_jump.max()),
            "inlet_outlet_edges": int(len(boundary)),
            "inlet_outlet_jump_over_25pct": int(boundary.relative_jump.gt(0.25).sum()),
            "inlet_outlet_max_jump": None if boundary.empty else float(boundary.relative_jump.max()),
            "v3_jump_over_25pct": int(close.v3_relative_jump.gt(0.25).sum()),
            "v3_jump_over_50pct": int(close.v3_relative_jump.gt(0.50).sum()),
            "v3_max_jump": None if close.empty else float(close.v3_relative_jump.max()),
        }
    return pairs, stats


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    frame = pd.read_csv(SOURCE, low_memory=False)
    v3 = pd.read_csv(V3_DATABASE, low_memory=False)
    candidate_sets = [_candidates(value) for value in frame.branch_candidates_json]
    seed_states, seed_types, fixed = _seed_states(frame, candidate_sets, v3)
    matrix = _feature_matrix(frame)
    nearest = _nearest_neighbors(matrix)
    all_results = {}
    seed_summary = {
        "fixed_inlet": int(fixed.sum()),
        "internal_root": int(np.count_nonzero(seed_types == "INTERNAL_ROOT")),
        "direct_outlet_only": int(np.count_nonzero(seed_types == "DIRECT_OUTLET_ONLY")),
        "outlet_candidate_only_seed": 0,
    }
    directed, incoming, adjacency, nearest_distances = _build_knn_graph(matrix, nearest)
    result, summary = _propagate(
        frame, candidate_sets, seed_states, seed_types,
        directed, incoming, adjacency, matrix
    )
    summary["neighbor_count_per_point"] = K_NEIGHBORS
    summary["distance_cutoff"] = None
    summary["neighbor_distance_quantiles"] = {
        str(q): float(value)
        for q, value in zip((0.0, 0.25, 0.5, 0.75, 0.9, 1.0),
                            np.quantile(nearest_distances[:, -1], (0.0, 0.25, 0.5, 0.75, 0.9, 1.0)))
    }
    pairs, jump_stats = _boundary_jump_audit(result, adjacency, matrix, v3)
    summary["boundary_jump_audit"] = jump_stats
    summary["label_changes_vs_v3_on_resolved"] = int(
        (result.loc[result.regime.ne("UNRESOLVED"), "regime"].to_numpy()
         != v3.set_index("proposal_index").loc[
             result.loc[result.regime.ne("UNRESOLVED"), "proposal_index"], "regime"
         ].astype(str).to_numpy()).sum()
    )
    result.to_csv(OUTPUT / "anchor_wave_knn12.csv", index=False, encoding="utf-8-sig")
    pairs.to_csv(OUTPUT / "neighbor_pairs_knn12.csv", index=False, encoding="utf-8-sig")
    all_results["knn12"] = summary
    print(json.dumps({"neighbor_rule": "directed_12_nearest_no_distance_cutoff", **summary}, ensure_ascii=False), flush=True)
    summary = {
        "status": "ANCHOR_WAVE_SENSITIVITY_TRIAL",
        "source_database": str(SOURCE),
        "rows": len(frame),
        "neighbor_metric": "six-dimensional selector coordinates: scaled P0, DeltaT_sub, log(D), log(L), K_entry, epsilon; Euclidean distance",
        "neighbor_graph": "each point uses its own 12 nearest neighbors; no distance cutoff; graph edges are unioned for jump auditing",
        "seeds": seed_summary,
        "outlet_only_points_are_seeds": False,
        "outlet_only_points_are_direct_labels": True,
        "propagation_rules": {
            "minimum_outlet_side_support": MIN_OUTLET_SUPPORT,
            "root_component_limits": {
                "abs_delta_log_G": MAX_COMPONENT_JUMP,
                "abs_delta_log_Pc_over_P0": MAX_COMPONENT_JUMP,
                "abs_delta_u": MAX_COMPONENT_JUMP,
            },
            "ambiguity_margin": AMBIGUITY_MARGIN,
            "no_anchor_fallback": "UNRESOLVED",
            "round_updates": "simultaneous; newly resolved points join the next wave",
        },
        "transition_sweep": json.loads((MLP / "data" / "pilot_p2_tau2p00_d0p5_10inch" / "transition_summary.json").read_text(encoding="utf-8")),
        "radii": all_results,
    }
    (OUTPUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"output": str(OUTPUT), "knn12": {
        "resolved": all_results["knn12"]["resolved_count"],
        "unresolved": all_results["knn12"]["unresolved_count"],
        "waves": all_results["knn12"]["waves"],
        "jump_audit": all_results["knn12"]["boundary_jump_audit"]
    }}, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
