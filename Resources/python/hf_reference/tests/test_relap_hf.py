import math

import pytest
from iapws import IAPWS97

from hf_reference import (
    RELAPHFConfig,
    RELAPHenryFauskeSubcooledSolver,
)


@pytest.fixture(scope="module")
def solver():
    return RELAPHenryFauskeSubcooledSolver(
        RELAPHFConfig(scan_points=120, derivative_step_fraction=1.0e-4)
    )


def test_subcooled_state_returns_finite_choked_solution(solver):
    result = solver.solve(15.5e6, 1.20e6, 101325.0, 0.0508)
    assert result.converged
    assert result.choked
    assert result.p_down < result.critical_pressure < result.p_up
    assert 0.0 < result.equilibrium_quality_c <= 1.0
    assert 0.0 < result.nonequilibrium_factor_c <= 1.0
    assert result.dsf_dp_c > 0.0
    assert result.Gc_ideal > 0.0
    assert result.Gc > 0.0
    assert result.m_flow > 0.0
    assert result.critical_residual < 1.0e-5


def test_diameter_changes_area_not_critical_mass_flux(solver):
    common = (15.5e6, 1.20e6, 101325.0)
    small = solver.solve(*common, 0.0508)
    large = solver.solve(*common, 0.1016)
    assert small.Gc == pytest.approx(large.Gc, rel=1.0e-12)
    assert large.m_flow / small.m_flow == pytest.approx(4.0, rel=1.0e-12)


def test_discharge_coefficient_is_only_a_flow_multiplier():
    base = RELAPHenryFauskeSubcooledSolver(
        RELAPHFConfig(discharge_coefficient=1.0, scan_points=100)
    )
    reduced = RELAPHenryFauskeSubcooledSolver(
        RELAPHFConfig(discharge_coefficient=0.8, scan_points=100)
    )
    args = (15.5e6, 1.20e6, 101325.0, 0.0508)
    first = base.solve(*args)
    second = reduced.solve(*args)
    assert second.Gc / first.Gc == pytest.approx(0.8, rel=1.0e-12)
    assert second.critical_pressure == pytest.approx(
        first.critical_pressure, rel=1.0e-12
    )


def test_backpressure_only_reports_whether_critical_capacity_applies(solver):
    low = solver.solve(15.5e6, 1.20e6, 101325.0, 0.0508)
    high_pressure = 0.5 * (low.critical_pressure + low.p_up)
    high = solver.solve(15.5e6, 1.20e6, high_pressure, 0.0508)
    assert not high.choked
    assert high.Gc == pytest.approx(low.Gc, rel=1.0e-12)
    assert high.m_flow == pytest.approx(low.m_flow, rel=1.0e-12)


def test_saturated_or_two_phase_inlet_is_rejected(solver):
    h_f = IAPWS97(P=7.0, x=0).h * 1.0e3
    h_two_phase = IAPWS97(P=7.0, x=0.1).h * 1.0e3
    with pytest.raises(ValueError, match="只实现过冷液体入口"):
        solver.solve(7.0e6, h_f, 101325.0, 0.0508)
    with pytest.raises(ValueError, match="只实现过冷液体入口"):
        solver.solve(7.0e6, h_two_phase, 101325.0, 0.0508)


@pytest.mark.parametrize(
    "args",
    [
        (15.5e6, 1.20e6, 15.5e6, 0.0508),
        (15.5e6, 1.20e6, -1.0, 0.0508),
        (15.5e6, 1.20e6, 101325.0, 0.0),
        (math.nan, 1.20e6, 101325.0, 0.0508),
    ],
)
def test_invalid_inputs_raise(solver, args):
    with pytest.raises(ValueError):
        solver.solve(*args)


def test_property_derivative_step_has_small_effect_on_solution():
    coarse = RELAPHenryFauskeSubcooledSolver(
        RELAPHFConfig(derivative_step_fraction=5.0e-4, scan_points=100)
    )
    fine = RELAPHenryFauskeSubcooledSolver(
        RELAPHFConfig(derivative_step_fraction=5.0e-5, scan_points=100)
    )
    args = (15.5e6, 1.20e6, 101325.0, 0.0508)
    coarse_result = coarse.solve(*args)
    fine_result = fine.solve(*args)
    assert coarse_result.Gc == pytest.approx(fine_result.Gc, rel=2.0e-3)
    assert coarse_result.critical_pressure == pytest.approx(
        fine_result.critical_pressure, rel=2.0e-3
    )
