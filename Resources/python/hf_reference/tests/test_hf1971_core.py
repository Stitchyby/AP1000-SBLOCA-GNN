import hashlib
import math
from pathlib import Path

import pytest
from iapws import IAPWS97

from hf_reference.circular_break_hf import solve_circular_break
from hf_reference.hf1971_core import HF1971CoreSolver, solve_hf1971_core
from hf_reference.relap_hf import RELAPHenryFauskeSolver


@pytest.fixture(scope="module")
def liquid_state():
    return 4.333757e6, 986147.1875


@pytest.fixture(scope="module")
def two_phase_state():
    return 2.42317575e6, 1.064881125e6


def test_core_interface_is_geometry_free(liquid_state):
    p_up, h_up = liquid_state
    result = solve_hf1971_core(p_up, h_up)
    assert not hasattr(result, "diameter")
    assert not hasattr(result, "length")
    assert not hasattr(result, "L_over_D")


def test_diameter_does_not_change_hf_core_and_mass_flow_scales_with_area(liquid_state):
    p_up, h_up = liquid_state
    small = solve_circular_break(p_up, h_up, 101325.0, 0.25, 0.166)
    large = solve_circular_break(p_up, h_up, 101325.0, 0.50, 0.166)
    assert large.Gc_hf == pytest.approx(small.Gc_hf, rel=1e-13)
    assert large.critical_pressure == pytest.approx(small.critical_pressure, rel=1e-13)
    assert large.m_flow / small.m_flow == pytest.approx(4.0, rel=1e-13)


def test_length_does_not_change_hf_core(liquid_state):
    p_up, h_up = liquid_state
    short = solve_circular_break(p_up, h_up, 101325.0, 0.5, 0.166)
    long = solve_circular_break(p_up, h_up, 101325.0, 0.5, 1.809)
    assert long.Gc_hf == pytest.approx(short.Gc_hf, rel=1e-13)
    assert long.critical_pressure == pytest.approx(short.critical_pressure, rel=1e-13)
    assert long.geometry_factor == short.geometry_factor == 1.0


def test_hf1971_nonequilibrium_relation_is_fixed_at_0p14():
    solver = HF1971CoreSolver()
    assert solver.nonequilibrium_factor(0.07) == pytest.approx(0.5)
    assert solver.nonequilibrium_factor(0.14) == pytest.approx(1.0)
    assert solver.nonequilibrium_factor(0.30) == pytest.approx(1.0)


def test_liquid_and_two_phase_use_correct_branches(liquid_state, two_phase_state):
    liquid = solve_hf1971_core(*liquid_state)
    two_phase = solve_hf1971_core(*two_phase_state)
    assert liquid.upstream_regime == "SUBCOOLED_LIQUID"
    assert "LIQUID" in liquid.hf_branch
    assert two_phase.upstream_regime == "TWO_PHASE"
    assert "TWO_PHASE" in two_phase.hf_branch


@pytest.mark.parametrize(
    "state",
    [(4.333757e6, 986147.1875), (2.42317575e6, 1.064881125e6)],
)
def test_solution_is_physical_and_converged(state):
    result = solve_hf1971_core(*state)
    assert 0.0 < result.critical_pressure < result.p_up
    assert math.isfinite(result.Gc_hf) and result.Gc_hf > 0.0
    assert 0.0 < result.equilibrium_quality_c <= 1.0
    assert 0.0 < result.nonequilibrium_factor_c <= 1.0
    assert result.converged
    assert result.root_residual < 1.0e-6


def test_vapor_state_is_not_forced_into_liquid_formula():
    vapor_h = IAPWS97(P=3.0, x=1).h * 1.0e3 + 1000.0
    with pytest.raises(NotImplementedError, match="vapor"):
        solve_hf1971_core(3.0e6, vapor_h)


def test_subcritical_wrapper_does_not_report_hf_capacity_as_actual_flow(liquid_state):
    p_up, h_up = liquid_state
    critical = solve_circular_break(p_up, h_up, 101325.0, 0.5, 0.166)
    result = solve_circular_break(
        p_up, h_up, 0.5 * (critical.critical_pressure + p_up), 0.5, 0.166
    )
    assert not result.is_choked
    assert result.flow_status == "SUBCRITICAL_MODEL_NOT_IMPLEMENTED"
    assert math.isnan(result.Gc_break)
    assert math.isnan(result.m_flow)


def test_legacy_0p84_mode_is_restricted_to_two_phase(liquid_state, two_phase_state):
    with pytest.raises(ValueError, match="TWO_PHASE"):
        solve_circular_break(*liquid_state, 101325.0, 0.5, 0.166,
                             geometry_mode="hf1971_two_phase_orifice_legacy")
    result = solve_circular_break(*two_phase_state, 101325.0, 0.5, 0.166,
                                  geometry_mode="hf1971_two_phase_orifice_legacy")
    assert result.geometry_factor == pytest.approx(0.84)


def test_iapws_units_are_explicit_and_consistent():
    p_pa = 4.0e6
    h_j_kg = IAPWS97(P=4.0, x=0).h * 1.0e3
    state = IAPWS97(P=p_pa * 1.0e-6, h=h_j_kg * 1.0e-3)
    assert state.P == pytest.approx(4.0)
    assert state.h * 1.0e3 == pytest.approx(h_j_kg)
    assert state.s * 1.0e3 > 0.0


def test_legacy_relap_numeric_result_is_unchanged():
    result = RELAPHenryFauskeSolver().solve(
        6.556859e6, 1.122217e6, 101325.0, 0.0127
    )
    assert result.critical_pressure == pytest.approx(4019355.813653247, rel=2e-12)
    assert result.Gc == pytest.approx(63321.80250934441, rel=2e-12)


def test_legacy_sources_have_recordable_sha256():
    root = Path(__file__).resolve().parents[1]
    for filename in ("solver.py", "relap_hf.py", "extended_hf_kim2015.py"):
        digest = hashlib.sha256((root / filename).read_bytes()).hexdigest()
        assert len(digest) == 64
