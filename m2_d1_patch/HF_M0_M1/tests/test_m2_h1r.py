import pytest

from HF_M0_M1.m2_h1.fixed_k import summarize_park_fixed_k


def test_park_fixed_k_uses_untrimmed_geometry_median_and_keeps_negative_values():
    rows = [
        {"geometry_id": "G1", "K_entry": -0.2, "D_m": 0.01, "L_m": 0.1, "run_id": "R1"},
        {"geometry_id": "G1", "K_entry": -0.1, "D_m": 0.01, "L_m": 0.1, "run_id": "R2"},
        {"geometry_id": "G1", "K_entry": 0.8, "D_m": 0.01, "L_m": 0.1, "run_id": "R3"},
        {"geometry_id": "G2", "K_entry": 0.1, "D_m": 0.02, "L_m": 0.2, "run_id": "R4"},
        {"geometry_id": "G2", "K_entry": 0.5, "D_m": 0.02, "L_m": 0.2, "run_id": "R5"},
    ]
    result = {row["geometry_id"]: row for row in summarize_park_fixed_k(rows)}
    assert result["G1"]["K_geom"] == pytest.approx(-0.1)
    assert result["G1"]["negative_K_count"] == 2
    assert result["G1"]["K_geometry_flag"] == "K_GEOMETRY_UNPHYSICAL"
    assert result["G1"]["K_MAD"] == pytest.approx(0.1)
    assert result["G2"]["K_geom"] == pytest.approx(0.3)
    assert result["G2"]["K_geometry_flag"] == ""
