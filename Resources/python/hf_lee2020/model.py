"""The explicitly printed parameter relations of Lee et al. (2020)."""

from __future__ import annotations

import math


def eq1_nonequilibrium_factor(x_eq: float, C_N: float) -> float:
    """Paper Eq. (1), literally N=x_eq/C_N (before physical capping)."""
    if not math.isfinite(x_eq) or x_eq <= 0:
        raise ValueError("Eq. (1) requires positive equilibrium quality")
    if not math.isfinite(C_N) or C_N <= 0:
        raise ValueError("C_N must be positive and finite")
    return x_eq / C_N


def eq2_length_factor(L_over_D: float) -> float:
    """Paper Eq. (2) geometry factor, 1-exp(-1.63 L/D)."""
    if not math.isfinite(L_over_D) or L_over_D < 0:
        raise ValueError("L/D must be nonnegative and finite")
    return -math.expm1(-1.63 * L_over_D)


def eq2_throat_quality(x_eq: float, N: float, L_over_D: float) -> float:
    """Paper Eq. (2), x_t=N*x_eq*[1-exp(-1.63 L/D)]."""
    if not math.isfinite(x_eq) or x_eq < 0:
        raise ValueError("x_eq must be nonnegative and finite")
    if not math.isfinite(N) or N < 0:
        raise ValueError("N must be nonnegative and finite")
    return N * x_eq * eq2_length_factor(L_over_D)
