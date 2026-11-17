"""Policy-v2 selection for internal, inlet-boundary, and outlet candidates.

Path-confirmed and L3-local inlet rows are immutable inlet labels and serve as
inlet anchors. Other rows preserve the prior internal-root continuity policy.
When no internal root exists, outlet candidates compete only after three
neighboring outlet anchors support them; unsupported boundary competitions
default to inlet.
"""

from __future__ import annotations

import json
import math
from typing import Any

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree


FEATURES = ("P0_Pa", "DeltaT_sub_K", "D_m", "L_m", "K_entry", "epsilon_m")
INLET_ANCHOR_U = 0.20
OUTLET_ANCHOR_U = 0.80
FIXED_INLET_PROPOSAL_INDICES = frozenset(
    {
        3, 82, 324, 352, 667, 901, 1033, 1577, 1622, 1666, 1737, 1757,
        1861, 2007, 2608, 2630, 2701, 2743, 2848, 2925, 3139, 3206, 3208,
        3344, 3464, 3487, 3551, 4008, 4119, 6329, 6434, 6754, 7273, 8250,
        11337, 11865,
    }
)
FEATURE_LOWER = np.asarray([5.0e6, 0.0, math.log(0.0127), math.log(0.05), 0.0, 0.0])
FEATURE_UPPER = np.asarray([16.0e6, 70.0, math.log(0.254), math.log(1.0), 2.0, 50e-6])


def _candidates(value: Any) -> list[dict[str, float | str]]:
    if not isinstance(value, str) or not value:
        return []
    parsed = json.loads(value)
    return [dict(item) for item in parsed]


def _feature_matrix(frame: pd.DataFrame) -> np.ndarray:
    raw = np.column_stack(
        [
            pd.to_numeric(frame["P0_Pa"], errors="raise").to_numpy(float),
            pd.to_numeric(frame["DeltaT_sub_K"], errors="raise").to_numpy(float),
            np.log(pd.to_numeric(frame["D_m"], errors="raise").to_numpy(float)),
            np.log(pd.to_numeric(frame["L_m"], errors="raise").to_numpy(float)),
            pd.to_numeric(frame["K_entry"], errors="raise").to_numpy(float),
            pd.to_numeric(frame["epsilon_m"], errors="raise").to_numpy(float),
        ]
    )
    return (raw - FEATURE_LOWER) / (FEATURE_UPPER - FEATURE_LOWER)


def _continuity_score(candidate: dict[str, Any], anchor: dict[str, Any],
                      p0: float, anchor_p0: float) -> float:
    return (
        abs(math.log(float(candidate["G"]) / float(anchor["G"])))
        + abs(float(candidate["Pc"]) / p0 - float(anchor["Pc"]) / anchor_p0)
        + 2.0 * abs(float(candidate["u"]) - float(anchor["u"]))
    )


def _anchor_candidates(
    candidates: list[dict[str, Any]],
    *,
    fixed_inlet: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    internal = [item for item in candidates if item["regime"] == "INTERNAL_FLASH"]
    inlet = [item for item in candidates if item["regime"] == "INLET_FLASH_BOUNDARY"]
    outlet = [item for item in candidates if item["regime"] == "OUTLET_FLASH"]
    if fixed_inlet:
        if not inlet:
            raise ValueError("fixed inlet anchor has no inlet-boundary candidate")
        return [inlet[0]], [], [inlet[0]]
    inlet_anchors = [item for item in internal if float(item["u"]) <= INLET_ANCHOR_U]
    outlet_anchors = [item for item in internal if float(item["u"]) >= OUTLET_ANCHOR_U]
    # Every admissible positive-length internal root participates in branch
    # continuity, including roots in the middle of the pipe.  For a neighbor
    # with multiple internal roots, the current candidate is compared with
    # each branch and uses the nearest one from that neighbor.
    continuity_anchors = list(internal)
    if not internal and not inlet and outlet:
        outlet_anchors.extend(outlet)
        continuity_anchors.extend(outlet)
    if not internal and inlet and not outlet:
        inlet_anchors.extend(inlet)
        continuity_anchors.extend(inlet)
    return inlet_anchors, outlet_anchors, continuity_anchors


def resolve_neighbor_branches(
    frame: pd.DataFrame,
    *,
    k_neighbors: int = 12,
    minimum_support: int = 3,
    ambiguity_margin: float = 0.08,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Select roots from a complete candidate inventory using policy v2.

    The result is order-independent: neighbors are defined in normalized input
    space, not by row order. Fixed inlet labels cannot be changed by neighbors.
    """
    if frame.empty:
        return frame.copy(), {"points": 0, "ambiguous": 0, "selection_counts": {}}
    missing = [name for name in (*FEATURES, "branch_candidates_json") if name not in frame]
    if missing:
        raise ValueError(f"branch resolver missing columns: {missing}")

    result = frame.copy().reset_index(drop=True)
    for name in (
        "Gc_kg_m2_s", "Pc_Pa", "solver_status", "regime",
        "trial_l_n_raw", "trial_l_n_over_L",
    ):
        if name in result and f"pointwise_{name}" not in result:
            result[f"pointwise_{name}"] = result[name]
    candidate_sets = [_candidates(value) for value in result["branch_candidates_json"]]
    proposal_ids = (
        pd.to_numeric(result["proposal_index"], errors="coerce").fillna(-1).astype(int)
        if "proposal_index" in result
        else pd.Series(-1, index=result.index)
    )
    fixed_sources = (
        result["augmentation_source"].fillna("").astype(str).eq("L3_NEIGHBOR_SUPPLEMENT")
        if "augmentation_source" in result
        else pd.Series(False, index=result.index)
    )
    fixed_categories = (
        result["sampling_category"].fillna("").astype(str).eq("L3_1_LOCAL_SUPPLEMENT")
        if "sampling_category" in result
        else pd.Series(False, index=result.index)
    )
    fixed_inlet_rows = proposal_ids.isin(FIXED_INLET_PROPOSAL_INDICES) | fixed_sources | fixed_categories
    matrix = _feature_matrix(result)
    neighbor_count = min(max(1, k_neighbors), max(1, len(result) - 1))
    tree = cKDTree(matrix)
    query_k = min(len(result), neighbor_count + 1)
    distances, indices = tree.query(matrix, k=query_k)
    if query_k == 1:
        distances = distances[:, None]
        indices = indices[:, None]

    anchors = [
        _anchor_candidates(items, fixed_inlet=bool(fixed_inlet_rows.iloc[index]))
        for index, items in enumerate(candidate_sets)
    ]
    selections: list[dict[str, Any]] = []
    for row_index, candidates in enumerate(candidate_sets):
        p0 = float(result.at[row_index, "P0_Pa"])
        internal = [item for item in candidates if item["regime"] == "INTERNAL_FLASH"]
        inlet = [item for item in candidates if item["regime"] == "INLET_FLASH_BOUNDARY"]
        outlet = [item for item in candidates if item["regime"] == "OUTLET_FLASH"]
        neighbor_items: list[tuple[float, int, list[dict[str, Any]]]] = []
        inlet_support = 0
        outlet_support = 0
        for distance, neighbor_index in zip(np.atleast_1d(distances[row_index]), np.atleast_1d(indices[row_index])):
            neighbor_index = int(neighbor_index)
            if neighbor_index == row_index:
                continue
            inlet_anchors, outlet_anchors, continuity_anchors = anchors[neighbor_index]
            if inlet_anchors:
                inlet_support += 1
            if outlet_anchors:
                outlet_support += 1
            if continuity_anchors:
                neighbor_items.append((float(distance), neighbor_index, continuity_anchors))

        # Path-confirmed and L3-local labels are immutable, but still act as
        # inlet anchors for neighboring unresolved boundary competitions.
        if bool(fixed_inlet_rows.iloc[row_index]):
            eligible = list(inlet)
            if not eligible:
                raise ValueError(
                    f"fixed inlet point {int(proposal_ids.iloc[row_index])} has no inlet candidate"
                )
        # A valid 0 < l_n < L root represents the active pipe-internal branch,
        # even when it lies close to an endpoint.  Boundary candidates compete
        # only when no admissible positive-length internal root remains.
        elif internal:
            eligible = list(internal)
        else:
            eligible = list(inlet)
            if outlet and (outlet_support >= minimum_support or not inlet):
                eligible.extend(outlet)

        ambiguous = False
        rule = ""
        confidence = "HIGH"
        if bool(fixed_inlet_rows.iloc[row_index]):
            selected = eligible[0]
            rule = "FIXED_INLET_PATH_OR_L3_ANCHOR"
            confidence = "FIXED"
        elif not eligible:
            selected = None
            ambiguous = True
            rule = "NO_ELIGIBLE_CANDIDATE"
            confidence = "NONE"
        elif not neighbor_items:
            if internal:
                selected = max(internal, key=lambda item: float(item["G"]))
                rule = "MAX_G_INTERNAL_NO_NEIGHBOR_ANCHOR"
                confidence = "MEDIUM"
            elif inlet and outlet:
                selected = inlet[0]
                rule = "INLET_DEFAULT_NO_NEIGHBOR_ANCHOR"
                confidence = "LOW"
            elif len(eligible) == 1:
                selected = eligible[0]
                rule = "ONLY_CANDIDATE_NO_NEIGHBOR_ANCHOR"
                confidence = "MEDIUM"
            else:
                selected = inlet[0] if inlet else eligible[0]
                rule = "INLET_DEFAULT_NO_NEIGHBOR_ANCHOR"
                confidence = "LOW"
        else:
            scored: list[tuple[float, dict[str, Any]]] = []
            for candidate in eligible:
                weighted, total_weight = 0.0, 0.0
                for distance, neighbor_index, neighbor_anchors in neighbor_items:
                    weight = 1.0 / (0.05 + distance)
                    anchor_p0 = float(result.at[neighbor_index, "P0_Pa"])
                    nearest_branch_score = min(
                        _continuity_score(candidate, anchor, p0, anchor_p0)
                        for anchor in neighbor_anchors
                    )
                    weighted += weight * nearest_branch_score
                    total_weight += weight
                scored.append((weighted / total_weight, candidate))
            scored.sort(key=lambda item: item[0])
            best_score, selected = scored[0]
            second_score = scored[1][0] if len(scored) > 1 else math.inf
            conflicting_support = inlet_support >= minimum_support and outlet_support >= minimum_support
            close_scores = math.isfinite(second_score) and second_score - best_score <= ambiguity_margin
            # Competing inlet/outlet support is retained in the dataset.  The
            # point's own admissible internal root wins while present;
            # otherwise the minimum continuity score chooses the boundary.
            ambiguous = False
            rule = (
                "INTERNAL_ROOT_CONTINUATION"
                if internal else "BOUNDARY_NEIGHBOR_MIN_CONTINUITY_SCORE"
            )
            confidence = "LOW" if conflicting_support or close_scores else "HIGH"

        selections.append(
            {
                "candidate": selected,
                "ambiguous": ambiguous,
                "rule": rule,
                "confidence": confidence,
                "competing_support": bool(
                    inlet_support >= minimum_support and outlet_support >= minimum_support
                ),
                "inlet_support": inlet_support,
                "outlet_support": outlet_support,
                "neighbors_used": len(neighbor_items),
            }
        )

    for index, selection in enumerate(selections):
        candidate = selection["candidate"]
        result.at[index, "branch_selection_rule"] = selection["rule"]
        result.at[index, "branch_selection_confidence"] = selection["confidence"]
        result.at[index, "branch_selection_ambiguous"] = bool(selection["ambiguous"])
        result.at[index, "branch_selection_competing_support"] = bool(selection["competing_support"])
        result.at[index, "neighbor_inlet_support"] = int(selection["inlet_support"])
        result.at[index, "neighbor_outlet_support"] = int(selection["outlet_support"])
        result.at[index, "neighbor_count_used"] = int(selection["neighbors_used"])
        if candidate is None:
            result.at[index, "branch_selected_regime"] = "UNRESOLVED"
            continue
        regime = str(candidate["regime"])
        result.at[index, "branch_selected_regime"] = regime
        result.at[index, "Gc_kg_m2_s"] = float(candidate["G"])
        result.at[index, "Pc_Pa"] = float(candidate["Pc"])
        result.at[index, "trial_l_n_raw"] = float(candidate["l_n_raw"])
        result.at[index, "trial_l_n_over_L"] = float(candidate["u"])
        result.at[index, "pressure_residual_relative"] = abs(float(candidate["pressure_residual_relative"]))
        critical = float(candidate["critical_residual_log"])
        result.at[index, "critical_residual_log"] = critical
        status = {
            "INTERNAL_FLASH": "OK_INTERNAL_FLASH",
            "INLET_FLASH_BOUNDARY": "OK_INLET_FLASH_BOUNDARY",
            "OUTLET_FLASH": "OK_OUTLET_FLASH_FALLBACK",
        }[regime]
        result.at[index, "solver_status"] = status
        result.at[index, "regime"] = regime

    ambiguous_count = int(result["branch_selection_ambiguous"].fillna(True).astype(bool).sum())
    counts = result["branch_selected_regime"].fillna("UNRESOLVED").value_counts().to_dict()
    summary = {
        "points": len(result),
        "ambiguous": ambiguous_count,
        "unambiguous": len(result) - ambiguous_count,
        "competing_support_points": int(
            result["branch_selection_competing_support"].fillna(False).astype(bool).sum()
        ),
        "low_confidence_points": int(
            result["branch_selection_confidence"].eq("LOW").sum()
        ),
        "selection_counts": {str(key): int(value) for key, value in counts.items()},
        "k_neighbors": neighbor_count,
        "minimum_support": minimum_support,
        "ambiguity_margin": ambiguity_margin,
        "fixed_inlet_points": int(fixed_inlet_rows.sum()),
        "minimum_outlet_support": minimum_support,
        "boundary_default_without_anchors": "INLET_FLASH_BOUNDARY",
    }
    return result, summary


__all__ = ["resolve_neighbor_branches"]
