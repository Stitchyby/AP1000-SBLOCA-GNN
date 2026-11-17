"""HF1971 liquid solver driven by a directly calibrated total loss."""

from __future__ import annotations

from dataclasses import dataclass
import math

from ..baseline.model_hf1971 import equilibrium_quality, gc2_liquid
from ..baseline.properties import IAPWS97WaterProperties, WaterState
from ..baseline.solver_hf1971 import HF1971Result
from .solver_hf_m2h1 import HF1971M2H1Solver
from .total_cold_loss import ParkTotalLossModel


@dataclass(frozen=True)
class _TotalLossTrial:
    eta: float
    Pt: float
    Gc2: float
    x_eq_t: float
    N: float
    dsf_dP: float
    residual: float
    Re: float
    zeta_H1: float


@dataclass(frozen=True)
class HF1971TotalLossResult(HF1971Result):
    mu0_Pas: float = 0.0
    Re: float = 0.0
    zeta_H1: float = 0.0
    hydraulic_model_kind: str = ""


class HF1971TotalLossSolver(HF1971M2H1Solver):
    """Apply Park's cold-water total loss without assuming roughness or K."""

    def _liquid_trial_total_loss(
        self,
        eta: float,
        *,
        P0: float,
        liquid0: WaterState,
        mu0: float,
        D: float,
        model: ParkTotalLossModel,
        N_override: float | None,
    ) -> _TotalLossTrial:
        Pt = eta * P0
        liqE = self.properties.sat_liquid(Pt)
        vapE = self.properties.sat_vapor(Pt)
        x_eq_t = equilibrium_quality(liquid0.s, liqE.s, vapE.s)
        N = self._N(x_eq_t, N_override)
        ds = self.dsf_dP_sat(Pt)
        g2 = gc2_liquid(
            vgE=vapE.v,
            vl0=liquid0.v,
            N=N,
            sgE=vapE.s,
            slE=liqE.s,
            dslE_dP=ds,
        )
        reynolds = math.sqrt(g2) * D / mu0
        zeta = model.evaluate(reynolds)
        rhs = 1.0 - (1.0 + zeta) * liquid0.v * g2 / (2.0 * P0)
        return _TotalLossTrial(eta, Pt, g2, x_eq_t, N, ds, eta - rhs, reynolds, zeta)

    def solve(
        self,
        P0: float,
        *,
        D: float,
        model: ParkTotalLossModel,
        x0: float | None = 0.0,
        T0: float | None = None,
        h0: float | None = None,
        geometry: str = "m2_h1r_total_cold_loss",
        N_override: float | None = None,
        eta_hint: float | None = None,
    ) -> HF1971TotalLossResult:
        if not math.isfinite(D) or D <= 0.0:
            raise ValueError("D must be finite and positive")
        IAPWS97WaterProperties._check_pressure(P0)
        if x0 is None:
            x0 = 0.0
        if not math.isfinite(x0) or x0 != 0.0:
            raise NotImplementedError("M2-H1R applies only to the HF liquid branch")
        liquid0 = self._upstream_liquid(P0, T0, h0)
        mu0 = self._viscosity_from_state(P0, liquid0)
        evaluate = lambda eta: self._liquid_trial_total_loss(
            eta,
            P0=P0,
            liquid0=liquid0,
            mu0=mu0,
            D=D,
            model=model,
            N_override=N_override,
        )
        flash_eta = self._liquid_flash_boundary_eta(P0, liquid0)
        near_flash = (() if flash_eta is None else tuple(
            flash_eta * (1.0 - 10.0 ** -power) for power in range(1, 12)
        ))
        if eta_hint is None:
            root, iterations, count = self._scan_and_root(P0, evaluate, extra_eta=near_flash)
        else:
            try:
                root, iterations, count = self._root_below_m0_hint(P0, evaluate, eta_hint)
            except (ValueError, OverflowError, ZeroDivisionError):
                root, iterations, count = self._scan_and_root(P0, evaluate, extra_eta=near_flash)
        warnings: list[str] = []
        if model.is_extrapolation(root.Re):
            warnings.append("PARK_TOTAL_LOSS_RE_EXTRAPOLATION")
        if count > 1:
            warnings.append(f"{count} physical roots; selected highest throat pressure")
        derivative_warning = self._derivative_warning(root.Pt)
        if derivative_warning:
            warnings.append(derivative_warning)
        sat0 = self.properties.sat_liquid(P0)
        branch = "saturated_liquid" if abs(liquid0.h - sat0.h) <= 1 else "subcooled_liquid"
        return HF1971TotalLossResult(
            branch=branch,
            geometry=geometry,
            P0=P0,
            x0=0.0,
            eta_c=root.eta,
            Pt=root.Pt,
            Gc=math.sqrt(root.Gc2),
            x_eq_t=root.x_eq_t,
            N=root.N,
            n=None,
            gamma=None,
            beta=None,
            alpha0=None,
            alpha_t=None,
            vl0=liquid0.v,
            vg0=None,
            vg_t=None,
            dsf_dP_t=root.dsf_dP,
            gc2_eq29=None,
            gc2_beta=None,
            residual=root.residual,
            iterations=iterations,
            root_count=count,
            warnings=tuple(warnings),
            mu0_Pas=mu0,
            Re=root.Re,
            zeta_H1=root.zeta_H1,
            hydraulic_model_kind=model.kind,
        )
