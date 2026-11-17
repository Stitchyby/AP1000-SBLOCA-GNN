import math

import pytest

from HF_M0_M1.baseline import HF1971Solver
from HF_M0_M1.m1_hydraulic import HF1971M1Solver
from HF_M0_M1.m2_h1 import (
    HF1971M2H1Solver,
    calibrate_k_cold_water,
    darcy_friction_factor,
    fanning_friction_factor,
)


def test_darcy_fanning_conversion():
    for reynolds in (1000.0, 3000.0, 1e5, 1e6):
        darcy = darcy_friction_factor(reynolds, 1e-4)
        assert darcy == pytest.approx(4.0 * fanning_friction_factor(reynolds, 1e-4), rel=1e-14)


def test_transition_is_continuous():
    for boundary in (2300.0, 4000.0):
        below = darcy_friction_factor(boundary * (1 - 1e-8), 0.0)
        above = darcy_friction_factor(boundary * (1 + 1e-8), 0.0)
        assert below == pytest.approx(above, rel=1e-6)


def test_k_zero_l_zero_recovers_m0():
    P0 = 2.0e6
    T0 = 430.0
    m0 = HF1971Solver().solve(P0, x0=0.0, T0=T0)
    m2 = HF1971M2H1Solver().solve(
        P0, T0=T0, D=0.01, L=0.0, epsilon=0.0, K_entry=0.0, eta_hint=m0.eta_c
    )
    assert m2.Pt == pytest.approx(m0.Pt, rel=1e-10)
    assert m2.Gc == pytest.approx(m0.Gc, rel=1e-10)
    assert m2.N == pytest.approx(m0.N, rel=1e-10)


def test_l_zero_matches_m1_constant_zeta():
    P0 = 2.0e6
    T0 = 430.0
    zeta = 1.25
    m0 = HF1971Solver().solve(P0, x0=0.0, T0=T0)
    m1 = HF1971M1Solver().solve(P0, T0=T0, zeta_h=zeta, eta_hint=m0.eta_c)
    m2 = HF1971M2H1Solver().solve(
        P0, T0=T0, D=0.01, L=0.0, epsilon=0.0, K_entry=zeta, eta_hint=m0.eta_c
    )
    assert m2.Pt == pytest.approx(m1.Pt, rel=1e-10)
    assert m2.Gc == pytest.approx(m1.Gc, rel=1e-10)
    assert m2.zeta_H1 == pytest.approx(zeta, rel=1e-14)


def test_cold_water_calibration_reconstructs_mass_flux():
    inputs = dict(P0=1.5e6, Pb=101325.0, T=293.15, G=40000.0, D=0.0071, L=0.1, epsilon=0.0)
    result = calibrate_k_cold_water(**inputs)
    reconstructed = math.sqrt(
        2.0 * result.rho_kgm3 * (inputs["P0"] - inputs["Pb"])
        / (1.0 + result.K_entry + result.f_D * inputs["L"] / inputs["D"])
    )
    assert reconstructed == pytest.approx(inputs["G"], rel=1e-12)
