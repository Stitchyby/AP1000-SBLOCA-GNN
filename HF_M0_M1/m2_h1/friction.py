"""Darcy friction-factor correlations used by M2-H1."""

from __future__ import annotations

import math


def _validate(Re: float, epsilon_over_D: float) -> tuple[float, float]:
    reynolds = float(Re)
    relative_roughness = float(epsilon_over_D)
    if not math.isfinite(reynolds) or reynolds <= 0:
        raise ValueError("Re must be finite and positive")
    if not math.isfinite(relative_roughness) or relative_roughness < 0:
        raise ValueError("epsilon_over_D must be finite and nonnegative")
    return reynolds, relative_roughness


def haaland_friction_factor(Re: float, epsilon_over_D: float) -> float:
    """Haaland explicit Darcy factor, used only as a cross-check."""
    reynolds, rr = _validate(Re, epsilon_over_D)
    return (-1.8 * math.log10((rr / 3.7) ** 1.11 + 6.9 / reynolds)) ** -2


def _colebrook_turbulent(Re: float, epsilon_over_D: float) -> float:
    value = haaland_friction_factor(Re, epsilon_over_D)
    for _ in range(50):
        updated = (
            -2.0
            * math.log10(
                epsilon_over_D / 3.7 + 2.51 / (Re * math.sqrt(value))
            )
        ) ** -2
        if abs(updated - value) <= 1e-13 * max(1.0, value):
            return updated
        value = updated
    return value


def darcy_friction_factor(Re: float, epsilon_over_D: float) -> float:
    """Darcy factor with laminar, smooth transition, and Colebrook regimes."""
    reynolds, rr = _validate(Re, epsilon_over_D)
    laminar = 64.0 / reynolds
    if reynolds <= 2300.0:
        return laminar
    turbulent = _colebrook_turbulent(reynolds, rr)
    if reynolds >= 4000.0:
        return turbulent
    fraction = (reynolds - 2300.0) / 1700.0
    weight = fraction * fraction * (3.0 - 2.0 * fraction)
    return (1.0 - weight) * laminar + weight * turbulent


def fanning_friction_factor(Re: float, epsilon_over_D: float) -> float:
    """Fanning factor corresponding exactly to the M2-H1 Darcy factor."""
    return darcy_friction_factor(Re, epsilon_over_D) / 4.0
