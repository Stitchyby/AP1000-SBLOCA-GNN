"""Fully coupled H1 solver for the Henry derivative-consistency experiment."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math

from HF_M0_M1.baseline.model_hf1971 import equilibrium_quality
from HF_M0_M1.baseline.properties import WaterState
from HF_M0_M1.m2_ehf_h1.model_ehf_h1 import (
    InvalidExtendedHFTrial,
    equilibrium_quality_pressure_derivative,
    extended_hf_N,
    momentum_pressure_terms,
)
from HF_M0_M1.m2_ehf_h1.solver_ehf_h1 import HydraulicModel, _EHFTrial
from HF_M0_M1.m2_ehf_henry1970.model_henry1970 import henry_actual_quality
from HF_M0_M1.m2_ehf_henry1970.solver_henry1970 import (
    Henry1970EHFResult,
    Henry1970EHFSolver,
)

from .model_h1 import actual_quality_pressure_derivative_h1, h1_critical_terms


@dataclass(frozen=True)
class HenryDerivativeConsistentResult(Henry1970EHFResult):
    """H1 result with explicit critical-term diagnostics."""

    F_H: float = 0.0
    dN_dxE: float = 0.0
    dx_actual_dPt: float = 0.0
    dx_original_dPt: float = 0.0
    derivative_ratio_H1_over_H0: float = math.nan
    A1: float = 0.0
    A2: float = 0.0
    A2_fraction: float = 0.0


class HenryDerivativeConsistentSolver(Henry1970EHFSolver):
    """Change only the Henry critical response derivative and re-solve Pt/Gc."""

    def _trial_henry(
        self,
        eta: float,
        *,
        P0: float,
        Pb: float,
        liquid0: WaterState,
        vapor0: WaterState,
        gamma: float,
        mu0: float,
        D: float,
        L_over_D: float,
        entrance: str,
        hydraulic_model: HydraulicModel,
    ) -> _EHFTrial:
        Pt = eta * P0
        if not Pb < Pt < P0:
            raise InvalidExtendedHFTrial("trial pressure is outside Pb < Pt < P0")
        liquid_t = self.properties.sat_liquid(Pt)
        vapor_t = self.properties.sat_vapor(Pt)
        x_eq_t = equilibrium_quality(liquid0.s, liquid_t.s, vapor_t.s)
        N = extended_hf_N(x_eq_t)
        x_t = henry_actual_quality(x_eq_t, N, L_over_D, entrance=entrance)
        dsf_dP, dsg_dP = self.saturation_entropy_derivatives(Pt)
        dxE_dP = equilibrium_quality_pressure_derivative(
            x_eq=x_eq_t,
            sf=liquid_t.s,
            sg=vapor_t.s,
            dsf_dP=dsf_dP,
            dsg_dP=dsg_dP,
        )
        dx_actual_dPt, _, _ = actual_quality_pressure_derivative_h1(
            x_eq=x_eq_t,
            N=N,
            dxE_dPt=dxE_dP,
            L_over_D=L_over_D,
            entrance=entrance,
        )
        Gc2, _, _, Acrit = h1_critical_terms(
            Pt=Pt,
            x_t=x_t,
            vg_t=vapor_t.v,
            vl0=liquid0.v,
            dx_actual_dPt=dx_actual_dPt,
        )
        Gc = math.sqrt(Gc2)
        reynolds = Gc * D / mu0
        hydraulic = hydraulic_model.evaluate(reynolds)
        vg_mom_t = vapor0.v * eta ** (-1.0 / gamma)
        dp_basic, dp_hydraulic, dp_flashing = momentum_pressure_terms(
            Gc2=Gc2,
            vf0=liquid0.v,
            zeta_h=hydraulic.zeta_h,
            x_t=x_t,
            vg_mom_t=vg_mom_t,
        )
        residual_pa = (P0 - Pt) - (dp_basic + dp_hydraulic + dp_flashing)
        return _EHFTrial(
            eta,
            Pt,
            Gc2,
            x_eq_t,
            N,
            x_t,
            liquid_t.s,
            vapor_t.s,
            vapor_t.v,
            vg_mom_t,
            dsf_dP,
            dsg_dP,
            dxE_dP,
            Acrit,
            reynolds,
            hydraulic,
            dp_basic,
            dp_hydraulic,
            dp_flashing,
            residual_pa,
            residual_pa / P0,
        )

    def solve(self, *args, **kwargs) -> HenryDerivativeConsistentResult:
        base = super().solve(*args, **kwargs)
        dx_actual, factor, dN_dxE = actual_quality_pressure_derivative_h1(
            x_eq=base.x_eq_t,
            N=base.N,
            dxE_dPt=base.dxE_dP_t,
            L_over_D=base.L_over_D,
            entrance=base.entrance,
        )
        _, A1, A2, Acrit = h1_critical_terms(
            Pt=base.Pt,
            x_t=base.x_t,
            vg_t=base.vg_eq_t,
            vl0=base.vf0,
            dx_actual_dPt=dx_actual,
        )
        dx_original = base.N * base.dxE_dP_t
        ratio = dx_actual / dx_original if dx_original != 0.0 else math.nan
        return HenryDerivativeConsistentResult(
            **asdict(base),
            F_H=factor,
            dN_dxE=dN_dxE,
            dx_actual_dPt=dx_actual,
            dx_original_dPt=dx_original,
            derivative_ratio_H1_over_H0=ratio,
            A1=A1,
            A2=A2,
            A2_fraction=A2 / Acrit,
        )
