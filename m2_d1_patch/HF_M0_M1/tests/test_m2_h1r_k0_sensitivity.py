from HF_M0_M1.scripts.run_m2_h1r_k0_sensitivity import select_negative_geometry_rows


def test_k0_sensitivity_selects_only_negative_flagged_predictions():
    base = {
        "source": "PARK",
        "M2H1R_status": "OK",
        "evaluation_role": "PREDICTION",
        "K_geometry_flag": "K_GEOMETRY_UNPHYSICAL",
        "K_fixed": "-0.02",
    }
    rows = [
        dict(base, run_id="selected"),
        dict(base, run_id="not_flagged", K_geometry_flag=""),
        dict(base, run_id="positive", K_fixed="0.1"),
        dict(base, run_id="calibration", evaluation_role="CALIBRATION"),
        dict(base, run_id="failed", M2H1R_status="FAILED"),
        dict(base, run_id="other_source", source="MARVIKEN"),
    ]
    selected = select_negative_geometry_rows(rows)
    assert [row["run_id"] for row in selected] == ["selected"]
