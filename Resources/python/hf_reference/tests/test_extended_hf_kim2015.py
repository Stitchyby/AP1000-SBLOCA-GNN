import inspect
import math

import pytest
from iapws import IAPWS97

from hf_reference import (
    Kim2015Config,
    Kim2015ExtendedHFSolver,
    RELAPHenryFauskeSolver,
)


@pytest.fixture(scope="module")
def solver():
    return Kim2015ExtendedHFSolver(Kim2015Config(scan_points=180))


def test_length_and_l_over_d_are_not_solver_inputs(solver):
    parameters = inspect.signature(solver.solve).parameters
    assert "length" not in parameters
    assert "L" not in parameters
    assert "L_over_D" not in parameters
    a = solver.solve(6.556859e6, 1.122217e6, 101325.0, 0.0127)
    for unused_length in (0.04445, 0.5127, 1.778):
        b = solver.solve(6.556859e6, 1.122217e6, 101325.0, 0.0127)
        assert b.Gc == pytest.approx(a.Gc, rel=1e-13)


def test_diameter_changes_only_area_and_mass_flow(solver):
    small = solver.solve(6.556859e6, 1.122217e6, 101325.0, 0.010)
    large = solver.solve(6.556859e6, 1.122217e6, 101325.0, 0.020)
    assert large.Pc == pytest.approx(small.Pc, rel=1e-13)
    assert large.xc == pytest.approx(small.xc, rel=1e-13)
    assert large.Gc == pytest.approx(small.Gc, rel=1e-13)
    assert large.m_flow / small.m_flow == pytest.approx(4.0, rel=1e-13)


def test_branch_specific_nonequilibrium_thresholds(solver):
    assert solver.liquid_nonequilibrium_factor(0.025) == pytest.approx(0.5)
    assert solver.liquid_nonequilibrium_factor(0.05) == pytest.approx(1.0)
    assert solver.two_phase_nonequilibrium_factor(0.07) == pytest.approx(0.5)
    assert solver.two_phase_nonequilibrium_factor(0.14) == pytest.approx(1.0)


@pytest.mark.parametrize(
    "p,h",
    [(6.556859e6, 1.122217e6), (6.942962e6, 1.267347e6)],
)
def test_solution_bounds_flux_and_root_residual(solver, p, h):
    result = solver.solve(p, h, 101325.0, 0.0127)
    assert 0.0 < result.Pc < p
    assert 0.0 <= result.xc <= 1.0
    assert math.isfinite(result.Gc) and result.Gc > 0.0
    assert result.converged
    assert result.root_residual < 1.0e-6
    assert result.number_of_roots >= 1


def test_strict_mode_is_blocked_by_formula_ambiguity():
    with pytest.raises(RuntimeError, match="S_t"):
        Kim2015Config(strict_mode=True)


def test_iapws_unit_conversions_are_explicit_and_consistent():
    p_pa = 7.0e6
    h_j_kg = IAPWS97(P=7.0, x=0).h * 1.0e3
    state = IAPWS97(P=p_pa * 1.0e-6, h=h_j_kg * 1.0e-3)
    assert state.P == pytest.approx(7.0)
    assert state.h * 1.0e3 == pytest.approx(h_j_kg)
    assert state.s * 1.0e3 > 0.0


def test_existing_relap_baseline_numerics_are_unchanged():
    baseline = RELAPHenryFauskeSolver()
    liquid = baseline.solve(6.556859e6, 1.122217e6, 101325.0, 0.0127)
    two_phase = baseline.solve(6.942962e6, 1.267347e6, 101325.0, 0.0127)
    assert liquid.critical_pressure == pytest.approx(4019355.813653247, rel=2e-12)
    assert liquid.Gc == pytest.approx(63321.80250934441, rel=2e-12)
    assert two_phase.critical_pressure == pytest.approx(5374293.633599056, rel=2e-12)
    assert two_phase.Gc == pytest.approx(47052.610791640924, rel=2e-12)
