"""Regression anchors copied from existing Park M0 prediction outputs."""

from __future__ import annotations

import pytest

from HF_M0_M1.baseline import HF1971Solver


CASES = [
    # P0 (Pa), T0 (K), Gc, Pc, xeq, N, eta
    (503000.0, 424.95, 12140.440788943746, 422487.05038998666, 0.01245331730580526, 0.08895226647003757, 0.839934493817071),
    (1998000.0, 471.45, 33556.15739126516, 1348640.150499405, 0.011060317853274574, 0.07900227038053266, 0.6749950703200227),
    (513000.0, 425.04999999999995, 12543.12555556075, 427049.0467023178, 0.011878248910069104, 0.08484463507192216, 0.832454282070795),
    (1500000.0, 288.15, 54734.36682286646, 1704.0199205647627, 3.87210138496837e-08, 2.765786703548835e-07, 0.0011360132803765086),
    (1492000.0, 467.84999999999997, 23743.37606630845, 1168325.8019645298, 0.017495646969398027, 0.12496890692427161, 0.7830601889842693),
]


@pytest.mark.parametrize("P0,T0,Gc,Pc,xeq,N,eta", CASES)
def test_frozen_m0_matches_existing_reference(P0, T0, Gc, Pc, xeq, N, eta):
    result = HF1971Solver().solve(P0, T0=T0, geometry="ideal_nozzle")
    assert result.Gc == pytest.approx(Gc, rel=1e-10)
    assert result.Pt == pytest.approx(Pc, rel=1e-10)
    assert result.x_eq_t == pytest.approx(xeq, rel=1e-10)
    assert result.N == pytest.approx(N, rel=1e-10)
    assert result.eta_c == pytest.approx(eta, rel=1e-10)
