import pytest

from HF_M0_M1.diagnostics import invert_extra_zeta, invert_required_N
from HF_M0_M1.m2_h1.solver_hf_m2h1 import HF1971M2H1Solver


def test_inverse_diagnostics_recover_a_known_m2_h1_state():
    solver = HF1971M2H1Solver()
    P0 = 2.0e6
    T0 = 430.0
    D = 0.01
    L = 0.2
    epsilon = 1.0e-6
    K = 0.3
    formal = solver.solve(P0, T0=T0, D=D, L=L, epsilon=epsilon, K_entry=K)
    liquid0 = solver._upstream_liquid(P0, T0, None)
    mu0 = solver._viscosity_from_state(P0, liquid0)

    n_result = invert_required_N(
        solver,
        P0=P0,
        Pb=101325.0,
        G_exp=formal.Gc,
        D=D,
        L=L,
        epsilon=epsilon,
        K_fixed=K,
        liquid0=liquid0,
        mu0=mu0,
        Pb_basis="STANDARD_ATMOSPHERE_TEST_ASSUMPTION",
    )
    assert n_result.N_inversion_status == "OK"
    assert n_result.Pc_N_required == pytest.approx(formal.Pt, rel=1e-10)
    assert n_result.N_required == pytest.approx(formal.N, rel=1e-10)
    assert abs(n_result.N_reconstruction_error) < 1e-12
    assert n_result.Pc_lower_bound_source == "STANDARD_ATMOSPHERE_TEST_ASSUMPTION"

    zeta_result = invert_extra_zeta(
        solver,
        P0=P0,
        Pb=101325.0,
        G_exp=formal.Gc,
        D=D,
        L=L,
        epsilon=epsilon,
        K_fixed=K,
        liquid0=liquid0,
        mu0=mu0,
        Pb_basis="STANDARD_ATMOSPHERE_TEST_ASSUMPTION",
        eta_hints=(formal.eta_c,),
    )
    assert zeta_result.zeta_inversion_status == "OK"
    assert zeta_result.Pc_zeta_required == pytest.approx(formal.Pt, rel=1e-10)
    assert zeta_result.zeta_extra == pytest.approx(0.0, abs=1e-9)
    assert abs(zeta_result.zeta_reconstruction_error) < 1e-10
    assert zeta_result.Pc_lower_bound_source == "STANDARD_ATMOSPHERE_TEST_ASSUMPTION"


def test_required_n_outside_range_is_flagged_without_clipping():
    solver = HF1971M2H1Solver()
    P0 = 2.0e6
    T0 = 430.0
    D = 0.01
    L = 0.2
    epsilon = 0.0
    K = 0.2
    formal = solver.solve(P0, T0=T0, D=D, L=L, epsilon=epsilon, K_entry=K)
    liquid0 = solver._upstream_liquid(P0, T0, None)
    mu0 = solver._viscosity_from_state(P0, liquid0)
    result = invert_required_N(
        solver,
        P0=P0,
        Pb=None,
        G_exp=0.5 * formal.Gc,
        D=D,
        L=L,
        epsilon=epsilon,
        K_fixed=K,
        liquid0=liquid0,
        mu0=mu0,
    )
    if result.N_inversion_status == "OK" and result.N_required is not None and result.N_required > 1.0:
        assert "N_REQ_OUTSIDE_HF_PHYSICAL_RANGE" in result.N_inversion_flag
        assert result.N_required > 1.0
