from __future__ import annotations

import pytest

from HF_M0_M1.m2_h1.park_d71_abc import (
    HF1971N20TotalLossSolver,
    clipped_log_re_model,
    constant_median_model,
)
from HF_M0_M1.m2_h1.total_cold_loss import ParkTotalLossModel


SUMMARY = {
    "zeta_median": "0.17258029051016632",
    "zeta_CV_population": "0.5550680189405897",
    "cold_Re_min": "194706.99042994063",
    "cold_Re_max": "295271.5873412685",
    "zeta_min": "0.04217050097517272",
    "zeta_max": "0.25123691540596615",
}


def test_n20_relation_is_capped_at_one() -> None:
    solver = HF1971N20TotalLossSolver()
    assert solver._N(0.01, None) == pytest.approx(0.2)
    assert solver._N(0.05, None) == pytest.approx(1.0)
    assert solver._N(0.08, None) == pytest.approx(1.0)


def test_case_b_is_constant_cold_median() -> None:
    model = constant_median_model(SUMMARY)
    assert model.evaluate(2.0e5) == pytest.approx(float(SUMMARY["zeta_median"]))
    assert model.evaluate(8.0e5) == pytest.approx(float(SUMMARY["zeta_median"]))


def test_case_c_clips_both_ends_of_log_re_relation() -> None:
    base = ParkTotalLossModel(
        kind="LINEAR_LOG10_RE",
        intercept=-5.443204517185024,
        slope_log10_re=1.0363453483003309,
        cv_zeta=float(SUMMARY["zeta_CV_population"]),
        calibration_re_min=float(SUMMARY["cold_Re_min"]),
        calibration_re_max=float(SUMMARY["cold_Re_max"]),
    )
    model = clipped_log_re_model(base, SUMMARY)
    assert model.evaluate(1.0e5) == pytest.approx(float(SUMMARY["zeta_min"]))
    assert model.evaluate(2.5e5) == pytest.approx(base.evaluate(2.5e5))
    assert model.evaluate(1.0e6) == pytest.approx(float(SUMMARY["zeta_max"]))
