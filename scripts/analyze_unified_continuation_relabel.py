"""Audit a unified, non-circular boundary selector against stored candidates."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree


LOWER = np.asarray([5.0e6, 0.0, math.log(0.0127), math.log(0.05), 0.0, 0.0])
UPPER = np.asarray([16.0e6, 70.0, math.log(0.254), math.log(1.0), 2.0, 50e-6])


def feature_matrix(frame: pd.DataFrame) -> np.ndarray:
    raw = np.column_stack((
        frame["P0_Pa"], frame["DeltaT_sub_K"], np.log(frame["D_m"]),
        np.log(frame["L_m"]), frame["K_entry"], frame["epsilon_m"],
    ))
    return (raw - LOWER) / (UPPER - LOWER)


def continuity(candidate: dict, anchor: dict, p0: float, anchor_p0: float) -> float:
    return (
        abs(math.log(float(candidate["G"]) / float(anchor["G"])))
        + abs(float(candidate["Pc"]) / p0 - float(anchor["Pc"]) / anchor_p0)
        + 2.0 * abs(float(candidate["u"]) - float(anchor["u"]))
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--attempts", type=Path, required=True)
    parser.add_argument("--neighbors", type=int, default=12)
    args = parser.parse_args()
    frame = pd.read_csv(args.attempts, low_memory=False)
    matrix = feature_matrix(frame)
    candidate_sets = [json.loads(value) for value in frame["branch_candidates_json"]]

    anchor_rows: list[int] = []
    anchors: list[dict] = []
    inlet_anchor_rows: list[int] = []
    inlet_anchors: list[dict] = []
    outlet_anchor_rows: list[int] = []
    outlet_anchors: list[dict] = []
    for row_index, candidates in enumerate(candidate_sets):
        inlet = [item for item in candidates if item["regime"] == "INLET_FLASH_BOUNDARY"]
        outlet = [item for item in candidates if item["regime"] == "OUTLET_FLASH"]
        for candidate in candidates:
            if candidate["regime"] == "INTERNAL_FLASH":
                anchor_rows.append(row_index)
                anchors.append(candidate)
                if float(candidate["u"]) <= 0.20:
                    inlet_anchor_rows.append(row_index)
                    inlet_anchors.append(candidate)
                if float(candidate["u"]) >= 0.80:
                    outlet_anchor_rows.append(row_index)
                    outlet_anchors.append(candidate)
        if inlet and frame.at[row_index, "solver_status"] == "OK_INLET_FLASH_BOUNDARY":
            inlet_anchor_rows.append(row_index)
            inlet_anchors.append(inlet[0])
        if outlet and not inlet:
            outlet_anchor_rows.append(row_index)
            outlet_anchors.append(outlet[0])
    anchor_rows_array = np.asarray(anchor_rows, dtype=int)
    tree = cKDTree(matrix[anchor_rows_array])
    inlet_anchor_rows_array = np.asarray(inlet_anchor_rows, dtype=int)
    outlet_anchor_rows_array = np.asarray(outlet_anchor_rows, dtype=int)
    inlet_tree = cKDTree(matrix[inlet_anchor_rows_array])
    outlet_tree = cKDTree(matrix[outlet_anchor_rows_array])

    selected: list[dict] = []
    margins = np.full(len(frame), np.nan)
    for row_index, candidates in enumerate(candidate_sets):
        internal = [item for item in candidates if item["regime"] == "INTERNAL_FLASH"]
        inlet = [item for item in candidates if item["regime"] == "INLET_FLASH_BOUNDARY"]
        outlet = [item for item in candidates if item["regime"] == "OUTLET_FLASH"]
        if internal:
            selected.append(max(internal, key=lambda item: float(item["G"])))
            continue
        if inlet and outlet:
            distances, indices = tree.query(matrix[row_index], k=min(args.neighbors, len(anchors)))
            distances = np.atleast_1d(distances)
            indices = np.atleast_1d(indices)
            weights = 1.0 / (0.05 + distances)
            scores = []
            for candidate in (inlet[0], outlet[0]):
                costs = [
                    continuity(
                        candidate, anchors[int(anchor_index)], float(frame.at[row_index, "P0_Pa"]),
                        float(frame.at[anchor_rows[int(anchor_index)], "P0_Pa"]),
                    )
                    for anchor_index in indices
                ]
                scores.append(float(np.average(costs, weights=weights)))
            margins[row_index] = abs(scores[0] - scores[1])
            selected.append(inlet[0] if scores[0] < scores[1] else outlet[0])
            continue
        if outlet:
            selected.append(outlet[0])
            continue
        if inlet:
            selected.append(inlet[0])
            continue
        raise RuntimeError(f"no candidate at row {row_index}")

    new_regime = pd.Series([item["regime"] for item in selected])
    old_regime = frame["regime"].replace({
        "INLET_FLASH_BOUNDARY": "INLET_FLASH_BOUNDARY",
        "INTERNAL_FLASH": "INTERNAL_FLASH",
        "OUTLET_FLASH_FALLBACK": "OUTLET_FLASH",
    })
    boundary = frame["candidate_inlet_count"].gt(0) & frame["candidate_outlet_count"].gt(0)
    summary = {
        "points": len(frame),
        "internal_anchor_count": len(anchors),
        "old_counts": old_regime.value_counts().to_dict(),
        "new_counts": new_regime.value_counts().to_dict(),
        "changed_points": int(new_regime.ne(old_regime).sum()),
        "boundary_points": int(boundary.sum()),
        "boundary_margin_quantiles": {
            str(q): float(np.nanquantile(margins[boundary], q))
            for q in (0.0, 0.01, 0.05, 0.10, 0.50, 0.95, 1.0)
        },
        "ambiguous_by_margin": {
            str(value): int(np.nansum(boundary & (margins <= value)))
            for value in (0.02, 0.05, 0.08, 0.10, 0.20)
        },
    }
    endpoint_results = {}
    for distance_penalty in (0.0, 0.5, 1.0, 2.0):
        endpoint_selected = []
        endpoint_margins = []
        for row_index, candidates in enumerate(candidate_sets):
            internal = [item for item in candidates if item["regime"] == "INTERNAL_FLASH"]
            inlet = [item for item in candidates if item["regime"] == "INLET_FLASH_BOUNDARY"]
            outlet = [item for item in candidates if item["regime"] == "OUTLET_FLASH"]
            if internal:
                endpoint_selected.append("INTERNAL_FLASH")
            elif inlet and outlet:
                branch_scores = []
                for candidate, branch_tree, branch_anchors, branch_rows in (
                    (inlet[0], inlet_tree, inlet_anchors, inlet_anchor_rows),
                    (outlet[0], outlet_tree, outlet_anchors, outlet_anchor_rows),
                ):
                    distances, indices = branch_tree.query(
                        matrix[row_index], k=min(args.neighbors, len(branch_anchors))
                    )
                    distances = np.atleast_1d(distances)
                    indices = np.atleast_1d(indices)
                    weights = 1.0 / (0.05 + distances)
                    costs = [
                        continuity(
                            candidate, branch_anchors[int(anchor_index)],
                            float(frame.at[row_index, "P0_Pa"]),
                            float(frame.at[branch_rows[int(anchor_index)], "P0_Pa"]),
                        )
                        for anchor_index in indices
                    ]
                    branch_scores.append(
                        float(np.average(costs, weights=weights))
                        + distance_penalty * float(np.min(distances))
                    )
                endpoint_selected.append(
                    "INLET_FLASH_BOUNDARY" if branch_scores[0] < branch_scores[1] else "OUTLET_FLASH"
                )
                endpoint_margins.append(abs(branch_scores[0] - branch_scores[1]))
            elif inlet:
                endpoint_selected.append("INLET_FLASH_BOUNDARY")
            else:
                endpoint_selected.append("OUTLET_FLASH")
        endpoint_series = pd.Series(endpoint_selected)
        endpoint_results[str(distance_penalty)] = {
            "counts": endpoint_series.value_counts().to_dict(),
            "changed_points": int(endpoint_series.ne(old_regime).sum()),
            "margin_quantiles": {
                str(q): float(np.quantile(endpoint_margins, q))
                for q in (0.0, 0.01, 0.05, 0.10, 0.50, 0.95, 1.0)
            },
        }
    summary["endpoint_anchor_method"] = {
        "inlet_anchors": len(inlet_anchors),
        "outlet_anchors": len(outlet_anchors),
        "penalty_results": endpoint_results,
    }
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
