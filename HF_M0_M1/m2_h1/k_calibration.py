"""Independent cold-water and highest-subcooling proxy K calibration."""

from __future__ import annotations

from dataclasses import dataclass
import math

from iapws import IAPWS97
from scipy.optimize import brentq

from .friction import darcy_friction_factor
from .solver_hf_m2h1 import HF1971M2H1Solver


@dataclass(frozen=True)
class ColdWaterCalibration:
    rho_kgm3: float
    mu_Pas: float
    Re: float
    f_D: float
    zeta_total: float
    K_entry: float


def calibrate_k_cold_water(
    *, P0: float, Pb: float, T: float, G: float, D: float, L: float, epsilon: float
) -> ColdWaterCalibration:
    if not P0 > Pb > 0 or not G > 0 or not D > 0 or L < 0 or epsilon < 0:
        raise ValueError("invalid cold-water calibration inputs")
    state = IAPWS97(P=P0 * 1e-6, T=T)
    rho = float(state.rho)
    mu = float(state.mu)
    Re = G * D / mu
    f_D = darcy_friction_factor(Re, epsilon / D)
    zeta_total = 2.0 * rho * (P0 - Pb) / (G * G) - 1.0
    K_entry = zeta_total - f_D * L / D
    return ColdWaterCalibration(rho, mu, Re, f_D, zeta_total, K_entry)


def calibrate_k_high_subcooling_proxy(
    solver: HF1971M2H1Solver,
    *,
    P0: float,
    G_exp: float,
    D: float,
    L: float,
    epsilon: float,
    T0: float | None = None,
    h0: float | None = None,
    eta_hint: float | None = None,
) -> float:
    """Find one K matching one selected high-subcooling critical-flow state."""
    def error(K_entry: float) -> float:
        result = solver.solve(
            P0,
            D=D,
            L=L,
            epsilon=epsilon,
            K_entry=K_entry,
            T0=T0,
            h0=h0,
            eta_hint=eta_hint,
        )
        return result.Gc - G_exp

    value_zero = error(0.0)
    if abs(value_zero) <= 1e-8 * G_exp:
        return 0.0
    candidates = (
        [0.0, 0.25, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 200.0]
        if value_zero > 0
        else [0.0, -0.1, -0.25, -0.5, -0.75, -0.9]
    )
    previous = (candidates[0], value_zero)
    for candidate in candidates[1:]:
        value = error(candidate)
        if not math.isfinite(value):
            continue
        if previous[1] * value <= 0:
            a, b = sorted((previous[0], candidate))
            return float(brentq(lambda K: error(K), a, b, xtol=1e-10, rtol=1e-10))
        previous = (candidate, value)
    raise RuntimeError("no K bracket matches the selected calibration mass flux")
