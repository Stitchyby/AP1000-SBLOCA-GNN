from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import model_both_e as E
import model_both_r as R


DATA = Path(__file__).resolve().parents[1] / "data" / "frozen_inputs_670_unchanged.csv"


def case_and_row(module):
    row = pd.read_csv(DATA).query("run_id == 'L3_1_T026.196s'").iloc[0]
    case = module.ForwardCase(
        P0=row.P0_Pa, T0=row.T0_K, Pb=row.Pb_Pa, D=row.D_m,
        L_channel=row.L_channel_m, L_hydraulic=row.L_hydraulic_m,
        epsilon=row.epsilon_m, K_entry=row.K_entry,
        friction_mode=row.friction_mode, f_D_fixed=None,
    )
    return case, row


@pytest.mark.parametrize(
    "module,solver",
    [(E, E.ExponentialDerivativeSolver(tau_star_s=0.005)),
     (R, R.RationalDerivativeSolver(tau_star_s=0.002, p=2.0))],
)
def test_critical_terms_and_axial_quality_are_scaled(module, solver):
    case, row = case_and_row(module)
    result = solver.solve(case, G_initial=50_000.0, Pc_initial=0.5*row.P0_Pa, variant="SEG")
    assert result.status == "OK_INTERNAL_FLASH"
    t = result.trial
    d = solver.diagnostics(case, t)
    phi = d["Phi_E"] if module is E else d["Phi_R"]
    assert 0 < phi < 1
    assert t.x_LT_c == pytest.approx(phi*d["N_H"]*t.xE_c)
    assert t.x_c == pytest.approx(phi*d["F_L"]*d["N_H"]*t.xE_c)
    assert d["x_t_base"] == pytest.approx(d["F_L"]*d["N_H"]*t.xE_c)
    assert d["x_t_effective"] == pytest.approx(phi*d["x_t_base"])
    assert t.N_c == pytest.approx(phi*d["N_H"])
    assert d["critical_term_first_modified"] == pytest.approx(phi*d["critical_term_first_original"])
    assert d["critical_term_second_modified"] == pytest.approx(phi*d["critical_term_second_original"])


def test_phi_zero_parameter_is_exact_seg_baseline():
    assert E.exponential_phi(0.001, 0.0) == 1.0
    assert R.rational_phi(0.001, 0.0, 2.0) == 1.0


@pytest.mark.parametrize(
    "module,solver",
    [(E, E.ExponentialDerivativeSolver(tau_star_s=0.005)),
     (R, R.RationalDerivativeSolver(tau_star_s=0.002, p=2.0))],
)
def test_axial_quality_uses_the_same_phi(module, solver):
    case, _ = case_and_row(module)
    liquid = solver.properties.state_PT(case.P0, case.T0)
    distance = 0.02
    pressure = 0.8*case.P0
    tau_res = (1.0/liquid.v)*case.L_channel/50_000.0
    phi = (module.exponential_phi(tau_res, solver.tau_star_s)
           if module is E else module.rational_phi(tau_res, solver.tau_star_s, solver.p))
    sat = module.sat_state(pressure)
    xE = (liquid.s-sat.sf)/(sat.sg-sat.sf)
    expected = phi*module.henry_N(xE)*xE*module.length_factor(distance,case.D)
    actual = solver.local_quality_with_phi(
        s0=liquid.s, P=pressure, distance=distance, D=case.D, phi_time=phi
    )
    assert actual == pytest.approx(expected)
