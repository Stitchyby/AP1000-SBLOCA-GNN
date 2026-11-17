import math

import pytest

from HF_M0_M1.m1_hydraulic.solver_hf_m1 import HF1971M1Solver
from HF_M0_M1.m2_h1.solver_hf_total_loss import HF1971TotalLossSolver
from HF_M0_M1.m2_h1.total_cold_loss import ParkTotalLossModel, summarize_park_total_loss


def test_all_park_geometries_use_cold_water_median_even_when_cv_is_high():
    rows = [
        {"geometry_id": "constant", "D_m": 0.01, "L_m": 0.1, "run_id": "a", "Re_cal": 1e5, "zeta_total_cal": 1.0},
        {"geometry_id": "constant", "D_m": 0.01, "L_m": 0.1, "run_id": "b", "Re_cal": 2e5, "zeta_total_cal": 1.1},
        {"geometry_id": "variable", "D_m": 0.01, "L_m": 0.1, "run_id": "c", "Re_cal": 1e5, "zeta_total_cal": 0.1},
        {"geometry_id": "variable", "D_m": 0.01, "L_m": 0.1, "run_id": "d", "Re_cal": 2e5, "zeta_total_cal": 0.4},
    ]
    result = {row["geometry_id"]: row for row in summarize_park_total_loss(rows)}
    assert result["constant"]["model_kind"] == "CONSTANT_MEDIAN"
    assert result["variable"]["model_kind"] == "CONSTANT_MEDIAN"
    assert result["variable"]["model_intercept_a"] == pytest.approx(0.25)
    assert result["variable"]["model_slope_b_log10_Re"] == 0.0
    assert result["variable"]["zeta_CV_population"] > result["variable"]["CV_threshold"]
    assert result["variable"]["selection_rule"] == "CONSTANT_MEDIAN_ALL_PARK_GEOMETRIES_PROJECT_DECISION"


def test_constant_total_loss_matches_m1_constant_zeta():
    P0 = 1.5e6
    T0 = 390.0
    zeta = 1.25
    model = ParkTotalLossModel(
        kind="CONSTANT_MEDIAN",
        intercept=zeta,
        slope_log10_re=0.0,
        cv_zeta=0.05,
        calibration_re_min=1e4,
        calibration_re_max=1e7,
    )
    m1 = HF1971M1Solver().solve(P0, T0=T0, zeta_h=zeta)
    total = HF1971TotalLossSolver().solve(P0, T0=T0, D=0.01, model=model)
    assert total.Gc == pytest.approx(m1.Gc, rel=1e-11)
    assert total.Pt == pytest.approx(m1.Pt, rel=1e-11)
    assert total.zeta_H1 == pytest.approx(zeta)
    assert math.isfinite(total.Re)
