from __future__ import annotations

import json

import pandas as pd

from sampling.branch_resolver import resolve_neighbor_branches


def candidate(regime: str, *, g: float, pc: float, u: float) -> dict[str, float | str]:
    return {
        "regime": regime,
        "G": g,
        "Pc": pc,
        "u": u,
        "l_n_raw": u * 0.1,
        "pressure_residual_relative": 0.0,
        "critical_residual_log": 0.0,
    }


def row(index: int, candidates: list[dict[str, float | str]], **extra: object) -> dict[str, object]:
    return {
        "proposal_index": index,
        "P0_Pa": 8.0e6 + index * 100.0,
        "DeltaT_sub_K": 6.0,
        "D_m": 0.016,
        "L_m": 0.054,
        "K_entry": 0.23,
        "epsilon_m": 25e-6,
        "branch_candidates_json": json.dumps(candidates),
        **extra,
    }


def _competing() -> list[dict[str, float | str]]:
    return [
        candidate("INLET_FLASH_BOUNDARY", g=90_000.0, pc=1.0e6, u=0.0),
        candidate("OUTLET_FLASH", g=50_000.0, pc=6.0e6, u=1.0),
    ]


def test_fixed_path_and_l3_points_ignore_neighbor_vote_counts() -> None:
    outlet_neighbors = [
        row(i + 10000, [candidate("INTERNAL_FLASH", g=50_000.0, pc=6.0e6, u=0.95)])
        for i in range(3)
    ]
    fixed_path = row(3, _competing())
    fixed_l3 = row(
        12301,
        _competing(),
        sampling_category="L3_1_LOCAL_SUPPLEMENT",
        augmentation_source="L3_NEIGHBOR_SUPPLEMENT",
    )
    resolved, _ = resolve_neighbor_branches(pd.DataFrame([fixed_path, fixed_l3, *outlet_neighbors]))
    assert resolved.iloc[0]["branch_selected_regime"] == "INLET_FLASH_BOUNDARY"
    assert resolved.iloc[1]["branch_selected_regime"] == "INLET_FLASH_BOUNDARY"
    assert resolved.iloc[0]["branch_selection_rule"] == "FIXED_INLET_PATH_OR_L3_ANCHOR"
    assert resolved.iloc[1]["branch_selection_rule"] == "FIXED_INLET_PATH_OR_L3_ANCHOR"


def test_outlet_requires_three_neighbors_and_fixed_inlets_count_as_anchors() -> None:
    fixed_inlet = row(
        12301,
        _competing(),
        sampling_category="L3_1_LOCAL_SUPPLEMENT",
        augmentation_source="L3_NEIGHBOR_SUPPLEMENT",
    )
    outlet_anchors = [
        row(i + 10000, [candidate("INTERNAL_FLASH", g=50_000.0, pc=6.0e6, u=0.95)])
        for i in range(2)
    ]
    target = row(20000, _competing())
    resolved, _ = resolve_neighbor_branches(
        pd.DataFrame([fixed_inlet, *outlet_anchors, target]),
        k_neighbors=3,
        minimum_support=3,
    )
    selected = resolved.iloc[-1]
    assert selected["branch_selected_regime"] == "INLET_FLASH_BOUNDARY"
    assert int(selected["neighbor_inlet_support"]) == 1
    assert int(selected["neighbor_outlet_support"]) == 2


def test_three_outlet_anchors_allow_boundary_competition() -> None:
    anchors = [
        row(i + 10000, [candidate("INTERNAL_FLASH", g=50_000.0, pc=6.0e6, u=0.95)])
        for i in range(3)
    ]
    target = row(20000, _competing())
    resolved, _ = resolve_neighbor_branches(
        pd.DataFrame([*anchors, target]),
        k_neighbors=3,
        minimum_support=3,
    )
    assert int(resolved.iloc[-1]["neighbor_outlet_support"]) == 3
    assert resolved.iloc[-1]["branch_selected_regime"] == "OUTLET_FLASH"


def test_no_neighbor_anchors_defaults_to_inlet() -> None:
    resolved, _ = resolve_neighbor_branches(pd.DataFrame([row(20000, _competing())]))
    assert resolved.iloc[0]["branch_selected_regime"] == "INLET_FLASH_BOUNDARY"
    assert resolved.iloc[0]["branch_selection_rule"] == "INLET_DEFAULT_NO_NEIGHBOR_ANCHOR"
