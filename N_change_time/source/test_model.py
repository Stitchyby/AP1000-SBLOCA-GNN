from __future__ import annotations

import math

from model import B_HENRY, InversionCase, NInversionSolver


def park_case() -> InversionCase:
    return InversionCase(
        P0=503000.0,
        T0=424.95,
        Pb=101325.0,
        D=0.0034,
        L_channel=0.1,
        L_hydraulic=0.1,
        epsilon=0.0,
        K_entry=0.10861704699103847,
        G_exp=7889.0,
    )


def test_fixed_friction_is_used() -> None:
    solver = NInversionSolver()
    case = InversionCase(
        P0=5e6,
        T0=500.0,
        Pb=101325.0,
        D=0.016191,
        L_channel=0.054,
        L_hydraulic=0.054,
        epsilon=math.nan,
        K_entry=0.5,
        G_exp=10000.0,
        friction_mode="FIXED_DARCY",
        f_D_fixed=0.015,
    )
    geo = solver.geometry(case)
    assert geo["f_D"] == 0.015


def test_critical_equation_is_closed_by_analytic_n() -> None:
    solver = NInversionSolver()
    case = park_case()
    geo = solver.geometry(case)
    pc = min(0.8 * geo["P_start"], 0.8 * geo["Pn"])
    trial = solver.trial(case, pc, geo, enforce_N=False)
    assert abs(trial.critical_residual) < 1e-18
    assert math.isclose(trial.F_L, 1.0 - math.exp(-B_HENRY * trial.L_dev / case.D))


def test_exit_quality_matches_requested_definition() -> None:
    solver = NInversionSolver()
    case = park_case()
    geo = solver.geometry(case)
    pc = min(0.8 * geo["P_start"], 0.8 * geo["Pn"])
    trial = solver.trial(case, pc, geo, enforce_N=False)
    assert math.isclose(trial.x_t, trial.F_L * trial.N_req * trial.xE_c, rel_tol=1e-13)


def test_raw_ln_is_not_silently_clipped_in_output() -> None:
    solver = NInversionSolver()
    case = park_case()
    geo = solver.geometry(case)
    assert geo["l_raw"] < 0.0
    assert geo["l_used"] == 0.0

