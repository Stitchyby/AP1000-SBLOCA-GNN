"""Shared thermodynamic and hydraulic calculations for M2-D1 diagnostics."""

from __future__ import annotations

from dataclasses import dataclass
import math

from HF_M0_M1.baseline.model_hf1971 import equilibrium_quality, hf_N_original
from HF_M0_M1.baseline.properties import WaterState
from HF_M0_M1.m2_h1.friction import darcy_friction_factor
from HF_M0_M1.m2_h1.solver_hf_m2h1 import HF1971M2H1Solver


@dataclass(frozen=True)
class ExperimentalHydraulics:
    Re_exp: float
    f_D_exp: float | None
    zeta_H1_exp: float


@dataclass(frozen=True)
class Eq45State:
    Pc: float
    x_eq: float
    N_HF: float
    A: float
    G_eq45: float
    dsf_dP: float


def experimental_hydraulics(
    *,
    G_exp: float,
    D: float,
    L: float,
    epsilon: float | None,
    K_fixed: float | None,
    mu0: float,
    zeta_H1_override: float | None = None,
) -> ExperimentalHydraulics:
    if not all(math.isfinite(value) for value in (G_exp, D, L, mu0)):
        raise ValueError("experimental hydraulic inputs must be finite")
    if G_exp <= 0.0 or D <= 0.0 or L < 0.0 or mu0 <= 0.0:
        raise ValueError("invalid experimental hydraulic inputs")
    Re_exp = G_exp * D / mu0
    if zeta_H1_override is not None:
        if not math.isfinite(zeta_H1_override) or zeta_H1_override <= -0.99:
            raise ValueError("direct total-loss override must be finite and exceed -0.99")
        return ExperimentalHydraulics(
            Re_exp=Re_exp,
            f_D_exp=None,
            zeta_H1_exp=zeta_H1_override,
        )
    if epsilon is None or K_fixed is None:
        raise ValueError("K and epsilon are required when no direct total loss is supplied")
    if not math.isfinite(epsilon) or not math.isfinite(K_fixed) or epsilon < 0.0:
        raise ValueError("invalid decomposed hydraulic inputs")
    f_D_exp = darcy_friction_factor(Re_exp, epsilon / D)
    return ExperimentalHydraulics(
        Re_exp=Re_exp,
        f_D_exp=f_D_exp,
        zeta_H1_exp=K_fixed + f_D_exp * L / D,
    )


def eq45_state(
    solver: HF1971M2H1Solver,
    *,
    Pc: float,
    liquid0: WaterState,
) -> Eq45State:
    liqE = solver.properties.sat_liquid(Pc)
    vapE = solver.properties.sat_vapor(Pc)
    x_eq = equilibrium_quality(liquid0.s, liqE.s, vapE.s)
    N_HF = hf_N_original(x_eq)
    dsf_dP = solver.dsf_dP_sat(Pc)
    entropy_gap = vapE.s - liqE.s
    A = (vapE.v - liquid0.v) * dsf_dP / entropy_gap
    if not math.isfinite(A) or A <= 0.0:
        raise ValueError("Eq. (45) coefficient A must be finite and positive")
    G_eq45 = math.sqrt(1.0 / (A * N_HF))
    return Eq45State(
        Pc=Pc,
        x_eq=x_eq,
        N_HF=N_HF,
        A=A,
        G_eq45=G_eq45,
        dsf_dP=dsf_dP,
    )


def pressure_lower_bound(
    solver: HF1971M2H1Solver,
    *,
    Pb: float | None,
    Pb_basis: str = "BACKPRESSURE_INPUT",
) -> tuple[float, str, str]:
    if Pb is not None and math.isfinite(Pb) and Pb > 0.0:
        lower = max(float(Pb), solver.config.pressure_floor_pa)
        return lower, Pb_basis, ""
    return (
        solver.config.pressure_floor_pa,
        "MODEL_PRESSURE_FLOOR_NO_PB",
        "BACKPRESSURE_UNAVAILABLE_USED_MODEL_PRESSURE_FLOOR",
    )
