from __future__ import annotations

import math

import pytest

from HF_M0_M1.m2_ehf_h1 import DarcyHydraulicModel
from HF_M0_M1.m2_ehf_h1.model_ehf_h1 import extended_hf_N

from experiments.henry_h1_derivative_ab.model_h1 import (
    actual_quality_pressure_derivative_h1,
    finite_length_factor,
    h1_critical_terms,
)
from experiments.henry_h1_derivative_ab.solver_h1 import HenryDerivativeConsistentSolver


def _actual_quality_from_x(x_eq: float, L_over_D: float, entrance: str) -> float:
    return extended_hf_N(x_eq) * x_eq * finite_length_factor(L_over_D, entrance=entrance)


@pytest.mark.parametrize("x_eq", [0.004, 0.02, 0.049, 0.051, 0.12])
@pytest.mark.parametrize("entrance,L_over_D", [("smooth", 3.335), ("sharp", 29.4)])
def test_analytic_derivative_matches_quality_function_difference(x_eq, entrance, L_over_D):
    step = min(1e-7, x_eq * 1e-4, abs(x_eq - 0.05) * 0.1)
    numerical = (
        _actual_quality_from_x(x_eq + step, L_over_D, entrance)
        - _actual_quality_from_x(x_eq - step, L_over_D, entrance)
    ) / (2.0 * step)
    analytic, _, _ = actual_quality_pressure_derivative_h1(
        x_eq=x_eq,
        N=extended_hf_N(x_eq),
        dxE_dPt=1.0,
        L_over_D=L_over_D,
        entrance=entrance,
    )
    assert analytic == pytest.approx(numerical, rel=2e-8)


def test_finite_difference_step_stability_away_from_branch():
    x_eq = 0.02
    expected, _, _ = actual_quality_pressure_derivative_h1(
        x_eq=x_eq,
        N=extended_hf_N(x_eq),
        dxE_dPt=1.0,
        L_over_D=3.335,
        entrance="smooth",
    )
    estimates = []
    for step in (1e-4, 1e-5, 1e-6, 1e-7):
        estimates.append(
            (_actual_quality_from_x(x_eq + step, 3.335, "smooth")
             - _actual_quality_from_x(x_eq - step, 3.335, "smooth")) / (2.0 * step)
        )
    assert max(abs(value - expected) for value in estimates) < 1e-10


def test_branch_one_sided_derivatives_at_xeq_005():
    x0 = 0.05
    factor = finite_length_factor(3.335, entrance="smooth")
    step = 1e-8
    center = _actual_quality_from_x(x0, 3.335, "smooth")
    left = (center - _actual_quality_from_x(x0 - step, 3.335, "smooth")) / step
    right = (_actual_quality_from_x(x0 + step, 3.335, "smooth") - center) / step
    assert left == pytest.approx(2.0 * factor, rel=3e-7)
    assert right == pytest.approx(factor, rel=3e-7)
    exact_branch, _, dN = actual_quality_pressure_derivative_h1(
        x_eq=x0,
        N=extended_hf_N(x0),
        dxE_dPt=1.0,
        L_over_D=3.335,
        entrance="smooth",
    )
    assert dN == 0.0
    assert exact_branch == pytest.approx(factor)


def test_no_duplicate_equilibrium_derivative_multiplier():
    x_eq = 0.02
    dxE_dPt = -3.2e-9
    derivative, factor, _ = actual_quality_pressure_derivative_h1(
        x_eq=x_eq,
        N=extended_hf_N(x_eq),
        dxE_dPt=dxE_dPt,
        L_over_D=3.335,
        entrance="smooth",
    )
    assert derivative == pytest.approx(40.0 * factor * x_eq * dxE_dPt)
    assert derivative / (extended_hf_N(x_eq) * dxE_dPt) == pytest.approx(2.0 * factor)


def test_critical_denominator_validation():
    gc2, a1, a2, acrit = h1_critical_terms(
        Pt=5e6,
        x_t=0.01,
        vg_t=0.04,
        vl0=0.0012,
        dx_actual_dPt=-2e-9,
    )
    assert all(math.isfinite(value) for value in (gc2, a1, a2, acrit))
    assert gc2 > 0.0 and acrit > 0.0 and a2 > 0.0
    with pytest.raises(ValueError, match="not positive"):
        h1_critical_terms(Pt=5e6, x_t=0.0, vg_t=0.04, vl0=0.0012, dx_actual_dPt=1e-9)


def test_full_solver_returns_physical_fully_coupled_solution():
    solver = HenryDerivativeConsistentSolver()
    result = solver.solve(
        2.0e6,
        Pb=101325.0,
        D=0.0034,
        L=0.10,
        entrance="smooth",
        T0=470.0,
        hydraulic_model=DarcyHydraulicModel(D=0.0034, L=0.10, epsilon=0.0, K_entry=0.4),
    )
    assert result.Pb < result.Pt < result.P0
    assert result.Gc > 0.0 and result.Acrit > 0.0
    assert 0.0 < result.x_t < 1.0
    assert math.isfinite(result.dx_actual_dPt)
    assert abs(result.residual) < 1e-7
    assert result.root_count >= 1 and result.iterations >= 1
