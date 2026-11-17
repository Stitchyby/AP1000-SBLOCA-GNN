import math

import pytest
from iapws import IAPWS97

from hf_reference import (
    RELAPHFConfig,
    RELAPHFTwoPhaseResult,
    RELAPHenryFauskeSolver,
    RELAPHenryFauskeSubcooledSolver,
    RELAPHenryFauskeTwoPhaseSolver,
)


def saturated_enthalpy(pressure_mpa: float, quality: float) -> float:
    """返回给定压力和干度的饱和混合物比焓，单位 J/kg。"""
    liquid = IAPWS97(P=pressure_mpa, x=0)
    vapor = IAPWS97(P=pressure_mpa, x=1)
    return (liquid.h + quality * (vapor.h - liquid.h)) * 1.0e3


@pytest.fixture(scope="module")
def solver():
    return RELAPHenryFauskeTwoPhaseSolver(
        RELAPHFConfig(scan_points=160, derivative_step_fraction=1.0e-4)
    )


@pytest.mark.parametrize("quality", [0.0, 0.01, 0.1, 0.5, 1.0])
def test_saturated_two_phase_range_returns_finite_solution(solver, quality):
    p_up = 7.0e6
    result = solver.solve(
        p_up,
        saturated_enthalpy(7.0, quality),
        101325.0,
        0.0508,
    )
    assert result.converged
    assert result.choked
    assert result.inlet_quality == pytest.approx(quality, abs=1.0e-12)
    assert result.p_down < result.critical_pressure < result.p_up
    assert 0.0 < result.equilibrium_quality_c <= 1.0
    assert 0.0 < result.nonequilibrium_factor_c <= 1.0
    assert result.polytropic_exponent > 1.0
    assert result.vapor_heat_capacity_ratio > 1.0
    assert result.vapor_specific_volume_c > 0.0
    assert result.Gc > 0.0
    assert result.m_flow > 0.0
    assert result.critical_residual < 2.0e-5


def test_saturated_liquid_limit_is_continuous_with_subcooled_branch():
    # 连续性检查必须让饱和线两侧使用同一个CNE；默认分状态推荐值本来就会
    # 在饱和边界改变经验参数，因此不属于纯公式连续性检查。
    config = RELAPHFConfig(
        scan_points=180,
        nonequilibrium_constant=0.14,
        two_phase_nonequilibrium_constant=0.14,
    )
    subcooled = RELAPHenryFauskeSubcooledSolver(config)
    two_phase = RELAPHenryFauskeTwoPhaseSolver(config)
    p_up = 7.0e6
    h_f = saturated_enthalpy(7.0, 0.0)

    # 20 J/kg 只相当于约 0.005 K 的过冷，用于检查饱和线两侧的连续性。
    liquid_side = subcooled.solve(p_up, h_f - 20.0, 101325.0, 0.0508)
    saturated_side = two_phase.solve(p_up, h_f, 101325.0, 0.0508)
    assert saturated_side.Gc == pytest.approx(liquid_side.Gc, rel=2.0e-3)
    assert saturated_side.critical_pressure == pytest.approx(
        liquid_side.critical_pressure, rel=2.0e-3
    )


def test_diameter_only_changes_area_and_mass_flow(solver):
    h_up = saturated_enthalpy(7.0, 0.1)
    small = solver.solve(7.0e6, h_up, 101325.0, 0.0508)
    large = solver.solve(7.0e6, h_up, 101325.0, 0.1016)
    assert large.Gc == pytest.approx(small.Gc, rel=1.0e-12)
    assert large.m_flow / small.m_flow == pytest.approx(4.0, rel=1.0e-12)


def test_discharge_coefficient_does_not_move_critical_pressure():
    h_up = saturated_enthalpy(7.0, 0.1)
    base = RELAPHenryFauskeTwoPhaseSolver(
        RELAPHFConfig(discharge_coefficient=1.0, scan_points=140)
    ).solve(7.0e6, h_up, 101325.0, 0.0508)
    reduced = RELAPHenryFauskeTwoPhaseSolver(
        RELAPHFConfig(discharge_coefficient=0.8, scan_points=140)
    ).solve(7.0e6, h_up, 101325.0, 0.0508)
    assert reduced.Gc / base.Gc == pytest.approx(0.8, rel=1.0e-12)
    assert reduced.critical_pressure == pytest.approx(
        base.critical_pressure, rel=1.0e-12
    )


def test_general_branch_rejects_subcooled_and_superheated_inputs(solver):
    h_f = saturated_enthalpy(7.0, 0.0)
    h_g = saturated_enthalpy(7.0, 1.0)
    with pytest.raises(ValueError, match="不接受过冷液体"):
        solver.solve(7.0e6, h_f - 100.0, 101325.0, 0.0508)
    with pytest.raises(ValueError, match="不接受过热蒸汽"):
        solver.solve(7.0e6, h_g + 100.0, 101325.0, 0.0508)


def test_automatic_solver_keeps_default_cne_across_phase_boundary():
    solver = RELAPHenryFauskeSolver()
    result = solver.solve(
        7.0e6,
        saturated_enthalpy(7.0, 0.1),
        101325.0,
        0.0508,
    )
    assert isinstance(result, RELAPHFTwoPhaseResult)
    assert result.nonequilibrium_constant_used == pytest.approx(0.14)


@pytest.mark.parametrize(
    "args",
    [
        (7.0e6, saturated_enthalpy(7.0, 0.1), 7.0e6, 0.0508),
        (7.0e6, saturated_enthalpy(7.0, 0.1), -1.0, 0.0508),
        (7.0e6, saturated_enthalpy(7.0, 0.1), 101325.0, 0.0),
        (math.nan, saturated_enthalpy(7.0, 0.1), 101325.0, 0.0508),
    ],
)
def test_invalid_inputs_raise(solver, args):
    with pytest.raises(ValueError):
        solver.solve(*args)


def test_property_derivative_step_has_small_effect():
    h_up = saturated_enthalpy(7.0, 0.1)
    coarse = RELAPHenryFauskeTwoPhaseSolver(
        RELAPHFConfig(derivative_step_fraction=5.0e-4, scan_points=140)
    ).solve(7.0e6, h_up, 101325.0, 0.0508)
    fine = RELAPHenryFauskeTwoPhaseSolver(
        RELAPHFConfig(derivative_step_fraction=5.0e-5, scan_points=140)
    ).solve(7.0e6, h_up, 101325.0, 0.0508)
    assert coarse.Gc == pytest.approx(fine.Gc, rel=3.0e-3)
    assert coarse.critical_pressure == pytest.approx(
        fine.critical_pressure, rel=3.0e-3
    )
