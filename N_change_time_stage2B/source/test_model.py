import math

import pytest

from model import ForwardCase, TimeScaleNSolver, time_scale_phi


def test_phi_boundaries_and_monotonicity():
    assert time_scale_phi(0.001, 0.0, 2.0) == 1.0
    assert time_scale_phi(0.001, 0.001, 2.0) == pytest.approx(0.5)
    assert time_scale_phi(0.002, 0.001, 2.0) > time_scale_phi(0.001, 0.001, 2.0)
    with pytest.raises(ValueError):
        time_scale_phi(0.0, 0.001, 2.0)


def test_time_scale_uses_predicted_G():
    case = ForwardCase(
        P0=8.0e6,
        T0=550.0,
        Pb=0.15e6,
        D=0.016,
        L_channel=0.054,
        L_hydraulic=0.054,
        epsilon=math.nan,
        K_entry=0.5,
        friction_mode="FIXED_DARCY",
        f_D_fixed=0.015,
    )
    solver = TimeScaleNSolver(tau_star_s=0.001, p=2.0)
    liquid = solver.properties.state_PT(case.P0, case.T0)
    tau1, phi1 = solver.time_scale(case, 50_000.0, liquid)
    tau2, phi2 = solver.time_scale(case, 100_000.0, liquid)
    assert tau2 == pytest.approx(0.5 * tau1)
    assert phi2 < phi1


def test_tau_zero_reproduces_stage2a_unscaled_quality():
    case = ForwardCase(
        P0=8.0e6,
        T0=550.0,
        Pb=0.15e6,
        D=0.016,
        L_channel=0.054,
        L_hydraulic=0.054,
        epsilon=math.nan,
        K_entry=0.5,
        friction_mode="FIXED_DARCY",
        f_D_fixed=0.015,
    )
    solver = TimeScaleNSolver(tau_star_s=0.0, p=2.0)
    state = solver.properties.state_PT(case.P0, case.T0)
    _, phi = solver.time_scale(case, 70_000.0, state)
    assert phi == 1.0

