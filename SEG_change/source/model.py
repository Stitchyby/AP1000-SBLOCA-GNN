"""Independent derivative A/B experiment built on the frozen SEG hydraulics.

The original implementation under ``D:\\TRANSFORM_Codex\\HF`` is loaded
read-only and subclassed.  Only the critical-quality pressure derivative is
changed; the nucleation location, hydraulic pressure losses, axial quality
profile, and no-internal-flash branch remain exactly those of the frozen SEG
model.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path
import sys
from typing import Literal


HF_ROOT = Path(r"D:\TRANSFORM_Codex\HF")
if str(HF_ROOT) not in sys.path:
    sys.path.insert(0, str(HF_ROOT))

_BASE_PATH = HF_ROOT / "H_HYD_ZU_SEG_20261019" / "source" / "model.py"
_SPEC = importlib.util.spec_from_file_location("frozen_seg_model_20261019", _BASE_PATH)
if _SPEC is None or _SPEC.loader is None:
    raise ImportError(f"cannot load frozen SEG model: {_BASE_PATH}")
_BASE = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _BASE
_SPEC.loader.exec_module(_BASE)


B_HENRY = _BASE.B_HENRY
CaseInput = _BASE.CaseInput
SatState = _BASE.SatState
Trial = _BASE.Trial
SolveResult = _BASE.SolveResult
sat_state = _BASE.sat_state
saturation_pressure = _BASE.saturation_pressure
henry_N = _BASE.henry_N
x_long_tube = _BASE.x_long_tube
local_quality = _BASE.local_quality

DerivativeScheme = Literal["SEG-0", "SEG-A", "SEG-B"]


def length_factor(L_dev: float, D: float) -> float:
    """Return F_L = 1-exp(-B L_dev/D)."""
    if not (math.isfinite(L_dev) and math.isfinite(D)) or L_dev < 0.0 or D <= 0.0:
        raise ValueError("invalid development length or diameter")
    return 1.0 - math.exp(-B_HENRY * L_dev / D)


def quality_derivative_multiplier(
    scheme: DerivativeScheme, *, xE: float, N: float, F_L: float
) -> float:
    """Multiplier M in dx/dPc = M * dx_E/dPc.

    SEG-B is the requested fixed-l_n local partial derivative.  It does not
    contain dl_n/dPc.
    """
    if scheme == "SEG-0":
        return N
    if scheme == "SEG-A":
        return F_L * N
    if scheme == "SEG-B":
        dN_dxE = 20.0 if xE < 0.05 else 0.0
        return F_L * (N + xE * dN_dxE)
    raise ValueError(f"unknown derivative scheme: {scheme}")


class UnifiedDerivativeSolver(_BASE.ZUSegSolver):
    """Frozen SEG solver with selectable critical-quality derivative."""

    def __init__(self, scheme: DerivativeScheme) -> None:
        super().__init__()
        if scheme not in {"SEG-0", "SEG-A", "SEG-B"}:
            raise ValueError(f"unknown derivative scheme: {scheme}")
        self.scheme = scheme

    def _quality_and_critical(self, case, G, Pc, liquid0, mu0):
        core = super()._quality_and_critical(case, G, Pc, liquid0, mu0)
        F_L = length_factor(core["L_dev"], case.D)
        multiplier = quality_derivative_multiplier(
            self.scheme, xE=core["xE"], N=core["N"], F_L=F_L
        )
        dx_quality_dP = multiplier * core["dx"]
        term_quality = core["x_c"] * core["sat_c"].vg / Pc
        term_derivative = -(core["sat_c"].vg - liquid0.v) * dx_quality_dP
        Acrit = term_quality + term_derivative
        if not math.isfinite(Acrit) or Acrit <= 0.0:
            raise ValueError("unified critical denominator is not positive")
        core.update(
            {
                "F_L": F_L,
                "derivative_multiplier": multiplier,
                "dx_quality_dP": dx_quality_dP,
                "term_quality": term_quality,
                "term_derivative": term_derivative,
                "Acrit": Acrit,
                "gc2_target": 1.0 / Acrit,
            }
        )
        return core

    def critical_diagnostics(self, case: CaseInput, trial: Trial) -> dict[str, float]:
        """Return the two terms in the critical denominator for a solved point."""
        if not math.isfinite(trial.xE_c):
            return {
                "F_L": math.nan,
                "derivative_multiplier": math.nan,
                "dx_quality_dP": math.nan,
                "critical_term_quality": math.nan,
                "critical_term_derivative": math.nan,
                "critical_share_quality": math.nan,
                "critical_share_derivative": math.nan,
                "critical_residual_log": math.nan,
            }
        F_L = length_factor(trial.L_dev, case.D)
        multiplier = quality_derivative_multiplier(
            self.scheme, xE=trial.xE_c, N=trial.N_c, F_L=F_L
        )
        dx_quality_dP = multiplier * trial.dxE_dP_c
        sat_c = sat_state(trial.Pc)
        liquid0 = self.properties.state_PT(case.P0, case.T0)
        term_quality = trial.x_c * sat_c.vg / trial.Pc
        term_derivative = -(sat_c.vg - liquid0.v) * dx_quality_dP
        denominator = term_quality + term_derivative
        return {
            "F_L": F_L,
            "derivative_multiplier": multiplier,
            "dx_quality_dP": dx_quality_dP,
            "critical_term_quality": term_quality,
            "critical_term_derivative": term_derivative,
            "critical_share_quality": term_quality / denominator,
            "critical_share_derivative": term_derivative / denominator,
            "critical_residual_log": math.log(trial.G * trial.G * denominator),
        }


__all__ = [
    "B_HENRY",
    "CaseInput",
    "DerivativeScheme",
    "SolveResult",
    "Trial",
    "UnifiedDerivativeSolver",
    "henry_N",
    "length_factor",
    "local_quality",
    "quality_derivative_multiplier",
    "sat_state",
    "saturation_pressure",
    "x_long_tube",
]
