"""Hydraulic-loss relation used by M1.

M1 is a first-stage effective hydraulic-loss extension.  ``zeta_h`` is a
geometry-level parameter representing the combined upstream-to-critical-
section loss.  It is not yet decomposed into K, f, Reynolds number, or
roughness contributions.
"""

from __future__ import annotations

import math


def validate_zeta_h(zeta_h: float) -> float:
    """Return a finite, nonnegative hydraulic-loss coefficient."""
    value = float(zeta_h)
    if not math.isfinite(value) or value < 0:
        raise ValueError("zeta_h must be finite and nonnegative")
    return value


def liquid_pressure_ratio_rhs(
    *, P0: float, vl0: float, Gc2: float, zeta_h: float
) -> float:
    """M1 pressure relation: Pc/P0 = 1-(1+zeta_h) vl0 Gc^2/(2 P0)."""
    zeta = validate_zeta_h(zeta_h)
    if not all(math.isfinite(v) for v in (P0, vl0, Gc2)):
        raise ValueError("P0, vl0, and Gc2 must be finite")
    if P0 <= 0 or vl0 <= 0 or Gc2 <= 0:
        raise ValueError("P0, vl0, and Gc2 must be positive")
    return 1.0 - (1.0 + zeta) * vl0 * Gc2 / (2.0 * P0)

