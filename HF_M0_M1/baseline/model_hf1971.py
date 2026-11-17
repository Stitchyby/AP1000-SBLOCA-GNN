"""Literal Henry--Fauske (1971) equation functions, in SI units."""

from __future__ import annotations

import math


class HFPhysicalError(ValueError):
    """A trial state violates a model-domain or positivity condition."""


def equilibrium_quality(s0: float, slE: float, sgE: float) -> float:
    """Eq. (23): equilibrium quality at the candidate throat pressure."""
    gap = sgE - slE
    if gap <= 0:
        raise HFPhysicalError("saturated-vapor entropy must exceed saturated-liquid entropy")
    return (s0 - slE) / gap


def hf_N_original(x_eq_t: float) -> float:
    """Eq. (30); negative equilibrium quality is outside the flashing model."""
    if not math.isfinite(x_eq_t) or x_eq_t <= 0:
        raise HFPhysicalError("equilibrium quality must be positive for HF flashing")
    return min(x_eq_t / 0.14, 1.0)


def polytropic_exponent_n(x0: float, cl: float, cpg: float, gamma: float) -> float:
    """Eq. (19): local throat polytropic exponent, not overall gamma."""
    if not (0 < x0 <= 1 and cl > 0 and cpg > 0 and gamma > 1):
        raise HFPhysicalError("invalid inputs to Eq. (19)")
    r = (1 - x0) * cl / cpg
    return (r + 1) / (r + 1 / gamma)


def vapor_entropy_derivative(Pt: float, cpg: float, n: float, gamma: float) -> float:
    """Eq. (28): local vapor entropy derivative, not sat-line derivative."""
    return -cpg / Pt * (1 / n - 1 / gamma)


def throat_vapor_volume(vg0: float, eta: float, gamma: float) -> float:
    """Eq. (38): overall nearly-isentropic vapor expansion uses gamma."""
    if vg0 <= 0 or not 0 < eta < 1 or gamma <= 1:
        raise HFPhysicalError("invalid Eq. (38) state")
    return vg0 * eta ** (-1 / gamma)


def alpha_stagnation(x0: float, vl0: float, vg0: float) -> float:
    """Eq. (36), volumetric void fraction (not mass quality)."""
    return x0 * vg0 / ((1 - x0) * vl0 + x0 * vg0)


def alpha_throat(x0: float, vl0: float, vgt: float) -> float:
    """Eq. (37), with x_t approximately x_0."""
    return x0 * vgt / ((1 - x0) * vl0 + x0 * vgt)


def gc2_eq29(
    *, x0: float, vgt: float, vl0: float, n: float, Pt: float,
    N: float, sgE: float, slE: float, dslE_dP: float,
    cpg: float, gamma: float, sg0: float, sl0: float,
) -> float:
    """Eq. (29) direct critical mass-flux-squared expression."""
    term_vapor = x0 * vgt / (n * Pt)
    term_flash = (1 - x0) * N * dslE_dP / (sgE - slE)
    term_heat = x0 * cpg * (1 / n - 1 / gamma) / (Pt * (sg0 - sl0))
    denominator = term_vapor + (vgt - vl0) * (term_flash - term_heat)
    if not math.isfinite(denominator) or denominator <= 0:
        raise HFPhysicalError("Eq. (29) has nonpositive denominator")
    return 1 / denominator


def beta_hf(
    *, x0: float, vl0: float, vgt: float, n: float, N: float,
    Pt: float, sgE: float, slE: float, dslE_dP: float,
    cpg: float, gamma: float, sg0: float, sl0: float,
) -> float:
    """Eq. (35), algebraically equivalent to Eq. (29)."""
    if x0 <= 0:
        raise HFPhysicalError("Eq. (35) is undefined for x0=0")
    beta = 1 / n + (1 - vl0 / vgt) * (
        (1 - x0) * N * Pt * dslE_dP / (x0 * (sgE - slE))
        - cpg * (1 / n - 1 / gamma) / (sg0 - sl0)
    )
    if not math.isfinite(beta) or beta <= 0:
        raise HFPhysicalError("Eq. (35) beta must be positive")
    return beta


def gc2_liquid(*, vgE: float, vl0: float, N: float,
               sgE: float, slE: float, dslE_dP: float) -> float:
    """Eq. (45); new throat vapor uses local saturated-vapor volume."""
    denominator = (vgE - vl0) * N * dslE_dP / (sgE - slE)
    if not math.isfinite(denominator) or denominator <= 0:
        raise HFPhysicalError("Eq. (45) has nonpositive denominator")
    return 1 / denominator


def mass_flow_from_flux(Gc: float, area: float, Cd: float = 1.0) -> float:
    """Separate engineering wrapper, not part of the HF thermodynamic solver."""
    if not all(math.isfinite(v) for v in (Gc, area, Cd)) or Gc < 0 or area < 0 or not 0 <= Cd <= 1:
        raise ValueError("Gc and area must be nonnegative; 0 <= Cd <= 1")
    return Gc * area * Cd
