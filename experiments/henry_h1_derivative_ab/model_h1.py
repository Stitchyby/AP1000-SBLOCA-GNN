"""H1-only equations for the Henry finite-length derivative experiment.

This module deliberately does not modify the frozen Henry (1970) H0 code.
The only H0/H1 difference is the derivative used by the critical condition.
"""

from __future__ import annotations

import math

HENRY_RELAXATION_B = 0.0523


def finite_length_factor(L_over_D: float, *, entrance: str) -> float:
    """Return the Henry Eqs. (16)/(19) finite-length multiplier F_H."""
    if not math.isfinite(L_over_D) or L_over_D < 0.0:
        raise ValueError("L/D must be finite and nonnegative")
    if entrance == "smooth":
        distance = L_over_D
    elif entrance == "sharp":
        if L_over_D <= 12.0:
            raise ValueError("Henry sharp-inlet long-tube equations require L/D > 12")
        distance = L_over_D - 12.0
    else:
        raise ValueError("entrance must be 'sharp' or 'smooth'")
    return 1.0 - math.exp(-HENRY_RELAXATION_B * distance)


def henry_N_derivative(x_eq: float) -> float:
    """Piecewise derivative dN/dx_E for N=20*x_E below 0.05, else N=1."""
    if not math.isfinite(x_eq) or x_eq <= 0.0:
        raise ValueError("x_E must be finite and positive")
    return 20.0 if x_eq < 0.05 else 0.0


def actual_quality_pressure_derivative_h1(
    *,
    x_eq: float,
    N: float,
    dxE_dPt: float,
    L_over_D: float,
    entrance: str,
) -> tuple[float, float, float]:
    """Return (dx_t/dPt, F_H, dN/dx_E) for the H1 candidate closure."""
    values = (x_eq, N, dxE_dPt)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("non-finite H1 derivative input")
    if x_eq <= 0.0 or not 0.0 < N <= 1.0:
        raise ValueError("x_E must be positive and N must lie in (0, 1]")
    factor = finite_length_factor(L_over_D, entrance=entrance)
    dN_dxE = henry_N_derivative(x_eq)
    derivative = factor * (N + x_eq * dN_dxE) * dxE_dPt
    if not math.isfinite(derivative):
        raise ValueError("non-finite H1 actual-quality derivative")
    return derivative, factor, dN_dxE


def h1_critical_terms(
    *,
    Pt: float,
    x_t: float,
    vg_t: float,
    vl0: float,
    dx_actual_dPt: float,
) -> tuple[float, float, float, float]:
    """Return (Gc^2, A1, A2, Acrit) using an explicit actual-quality derivative."""
    values = (Pt, x_t, vg_t, vl0, dx_actual_dPt)
    if not all(math.isfinite(value) for value in values):
        raise ValueError("non-finite H1 critical-condition input")
    if Pt <= 0.0 or x_t < 0.0 or vg_t <= 0.0 or vl0 <= 0.0:
        raise ValueError("invalid H1 critical-condition input range")
    A1 = x_t * vg_t / Pt
    A2 = -(vg_t - vl0) * dx_actual_dPt
    Acrit = A1 + A2
    if not math.isfinite(Acrit) or Acrit <= 0.0:
        raise ValueError("H1 critical-condition denominator is not positive")
    return 1.0 / Acrit, A1, A2, Acrit
