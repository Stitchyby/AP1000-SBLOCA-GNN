import math

import pytest

from hf_reference import HFConfig, HenryFauskeSolver


@pytest.fixture(scope="module")
def solver():
    return HenryFauskeSolver(HFConfig(quadrature_order=24, scan_points=36))


def test_ap1000_subcooled_state_is_finite_and_choked(solver):
    result = solver.solve(15.5e6, 1.20e6, 101325.0, 0.0508)
    assert result.converged
    assert result.choked
    assert result.p_down < result.Pc < result.p_up
    assert 0.0 <= result.xc <= result.equilibrium_quality_c <= 1.0
    assert result.rho_m > 0.0
    assert result.Gc > 0.0
    assert result.m_flow > 0.0
    assert abs(result.energy_residual) < 1.0e-7
    assert abs(result.mechanical_energy_residual) < 1.0e-7
    assert result.critical_residual < 2.0e-4


def test_break_size_changes_area_not_mass_flux(solver):
    common = (15.5e6, 1.20e6, 101325.0)
    r2 = solver.solve(*common, 0.0508)
    r4 = solver.solve(*common, 0.1016)
    r6 = solver.solve(*common, 0.1524)
    assert r2.Gc == pytest.approx(r4.Gc, rel=1.0e-12)
    assert r2.Gc == pytest.approx(r6.Gc, rel=1.0e-12)
    assert r4.m_flow / r2.m_flow == pytest.approx(4.0, rel=1.0e-12)
    assert r6.m_flow / r2.m_flow == pytest.approx(9.0, rel=1.0e-12)


def test_low_backpressure_does_not_change_choked_flux(solver):
    a = solver.solve(15.5e6, 1.20e6, 101325.0, 0.0508)
    b = solver.solve(15.5e6, 1.20e6, 0.5 * a.critical_pressure, 0.0508)
    assert a.choked and b.choked
    assert a.Gc == pytest.approx(b.Gc, rel=2.0e-6)


def test_high_backpressure_selects_unchoked_boundary(solver):
    critical = solver.solve(15.5e6, 1.20e6, 101325.0, 0.0508)
    p_down = 0.5 * (critical.critical_pressure + critical.p_up)
    result = solver.solve(15.5e6, 1.20e6, p_down, 0.0508)
    assert not result.choked
    assert result.Pc == pytest.approx(p_down)
    assert result.Gc < critical.Gc


def test_discharge_coefficient_is_a_single_global_multiplier():
    base = HenryFauskeSolver(HFConfig(quadrature_order=20, scan_points=30))
    reduced = HenryFauskeSolver(
        HFConfig(discharge_coefficient=0.8, quadrature_order=20, scan_points=30)
    )
    args = (7.0e6, 1.50e6, 101325.0, 0.0508)
    r1, r2 = base.solve(*args), reduced.solve(*args)
    assert r2.Gc / r1.Gc == pytest.approx(0.8, rel=1.0e-12)
    assert r2.Pc == pytest.approx(r1.Pc, rel=1.0e-10)


def test_two_phase_and_vapor_inlet_branches(solver):
    from iapws import IAPWS97

    two_phase_h = IAPWS97(P=7.0, x=0.1).h * 1.0e3
    two_phase = solver.solve(7.0e6, two_phase_h, 101325.0, 0.0508)
    vapor = solver.solve(1.0e6, 3.0e6, 101325.0, 0.0508)
    assert two_phase.regime == "two_phase"
    assert 0.1 < two_phase.xc < 1.0
    assert vapor.regime == "vapor"
    assert vapor.xc == pytest.approx(1.0)
    assert two_phase.converged and vapor.converged


def test_mass_flux_is_continuous_at_saturation_boundaries(solver):
    """入口焓跨过饱和液体和饱和蒸汽边界时不应出现人为分支跳变。"""
    from iapws import IAPWS97

    pressure = 7.0e6
    h_f = IAPWS97(P=7.0, x=0).h * 1.0e3
    h_g = IAPWS97(P=7.0, x=1).h * 1.0e3

    def flux(enthalpy):
        return solver.solve(pressure, enthalpy, 101325.0, 0.0508).Gc

    for boundary in (h_f, h_g):
        left = flux(boundary - 10.0)
        right = flux(boundary + 10.0)
        relative_jump = abs(right - left) / (0.5 * (right + left))
        assert relative_jump < 1.0e-2


@pytest.mark.parametrize(
    "args",
    [
        (1.0e5, 1.0e6, 1.0e5, 0.05),
        (1.0e5, 1.0e6, -1.0, 0.05),
        (1.0e5, 1.0e6, 5.0e4, 0.0),
        (math.nan, 1.0e6, 5.0e4, 0.05),
    ],
)
def test_invalid_inputs_raise(solver, args):
    with pytest.raises(ValueError):
        solver.solve(*args)
