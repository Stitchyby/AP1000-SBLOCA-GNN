"""M1 limit and domain tests."""

from __future__ import annotations

import math

import pytest

from HF_M0_M1.baseline import HF1971Solver
from HF_M0_M1.m1_hydraulic import HF1971M1Solver


CASES = [
    (503000.0, {"T0": 424.95}),
    (1998000.0, {"T0": 471.45}),
    (513000.0, {"T0": 425.05}),
    (1500000.0, {"T0": 288.15}),
    (1492000.0, {"T0": 467.85}),
    (6556859.0, {"h0": 1122217.0}),
    (6453439.0, {"h0": 1141754.0}),
    (6343124.0, {"h0": 1158267.0}),
    (6232809.0, {"h0": 1175013.0}),
    (6060441.0, {"h0": 1196876.0}),
]


@pytest.mark.parametrize("P0,inputs", CASES)
def test_zeta_zero_recovers_m0(P0, inputs):
    m0 = HF1971Solver().solve(P0, x0=0.0, **inputs)
    m1 = HF1971M1Solver().solve(P0, x0=0.0, zeta_h=0.0, **inputs)
    assert m1.Pt == pytest.approx(m0.Pt, rel=1e-10)
    assert m1.Gc == pytest.approx(m0.Gc, rel=1e-10)
    assert m1.x_eq_t == pytest.approx(m0.x_eq_t, rel=1e-10)
    assert m1.N == pytest.approx(m0.N, rel=1e-10)
    assert m1.residual == pytest.approx(m0.residual, abs=1e-12)


@pytest.mark.parametrize("zeta_h", [0.0, 0.1, 0.5, 1.0, 2.0, 5.0])
def test_m1_trial_series_remains_physical(zeta_h):
    P0 = 6556859.0
    result = HF1971M1Solver().solve(P0, h0=1122217.0, zeta_h=zeta_h)
    assert 0.0 < result.Pt < P0
    assert result.Gc > 0.0
    assert math.isfinite(result.x_eq_t)
    assert 0.0 < result.N <= 1.0


@pytest.mark.parametrize("zeta_h", [-1.0, float("nan"), float("inf")])
def test_invalid_zeta_is_rejected(zeta_h):
    with pytest.raises(ValueError):
        HF1971M1Solver().solve(1e6, T0=400.0, zeta_h=zeta_h)


def test_two_phase_is_not_applied_in_m1():
    with pytest.raises(NotImplementedError):
        HF1971M1Solver().solve(1e6, x0=0.01, zeta_h=1.0)


@pytest.mark.parametrize("P0,inputs", CASES[::4])
def test_m0_hint_matches_full_scan(P0, inputs):
    baseline = HF1971Solver().solve(P0, x0=0.0, **inputs)
    solver = HF1971M1Solver()
    full = solver.solve(P0, x0=0.0, zeta_h=2.0, **inputs)
    hinted = solver.solve(
        P0, x0=0.0, zeta_h=2.0, eta_hint=baseline.eta_c, **inputs
    )
    # Different valid Brent brackets can end at slightly different property-
    # library roundoff points while satisfying the same residual tolerance.
    assert hinted.Pt == pytest.approx(full.Pt, rel=1e-8)
    assert hinted.Gc == pytest.approx(full.Gc, rel=1e-8)
    assert hinted.x_eq_t == pytest.approx(full.x_eq_t, rel=1e-8)
    assert hinted.N == pytest.approx(full.N, rel=1e-8)
