import pytest

from HF_M0_M1.baseline import HF1971Solver
from HF_M0_M1.m2_tp_hydraulic import (
    HF1971TwoPhaseHydraulicSolver,
    equivalent_zeta_from_C,
)


P0 = 6.942962e6
X0 = 0.002
D = 0.0127


def test_fixed_equivalent_zeta_recovers_original_C084_relation():
    original = HF1971Solver().solve(P0, x0=X0, geometry="orifice_short_tube")
    explicit = HF1971TwoPhaseHydraulicSolver().solve(
        P0,
        x0=X0,
        D=D,
        L=0.0,
        epsilon=0.0,
        K_entry=equivalent_zeta_from_C(0.84),
    )
    assert explicit.Pt == pytest.approx(original.Pt, rel=1e-10)
    assert explicit.Gc == pytest.approx(original.Gc, rel=1e-10)
    assert explicit.N == pytest.approx(original.N, rel=1e-10)


def test_zero_loss_recovers_original_C1_relation():
    original = HF1971Solver().solve(P0, x0=X0, geometry="ideal_nozzle")
    explicit = HF1971TwoPhaseHydraulicSolver().solve(
        P0, x0=X0, D=D, L=0.0, epsilon=0.0, K_entry=0.0
    )
    assert explicit.Pt == pytest.approx(original.Pt, rel=1e-10)
    assert explicit.Gc == pytest.approx(original.Gc, rel=1e-10)


def test_trial_wise_hydraulic_fields_are_self_consistent():
    result = HF1971TwoPhaseHydraulicSolver().solve(
        P0, x0=X0, D=D, L=0.5127, epsilon=10.16e-6, K_entry=0.4
    )
    assert result.Re == pytest.approx(result.Gc * D / result.mu0_Pas, rel=1e-12)
    assert result.zeta_h == pytest.approx(
        result.K_entry + result.f_D * 0.5127 / D, rel=1e-12
    )
    assert result.zeta_h > 0.0


@pytest.mark.parametrize("x0", [0.0, 1.0, -0.01, 1.01])
def test_solver_rejects_non_two_phase_boundary(x0):
    with pytest.raises(ValueError):
        HF1971TwoPhaseHydraulicSolver().solve(
            P0, x0=x0, D=D, L=0.5127, epsilon=10.16e-6, K_entry=0.4
        )
