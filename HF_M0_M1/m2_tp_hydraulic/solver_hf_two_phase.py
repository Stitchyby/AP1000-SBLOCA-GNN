"""Original HF two-phase physics with the frozen explicit hydraulic loss.

This module deliberately does not import or call the M2-EHF-H1 liquid branch.
The only change relative to the original HF two-phase pressure relation is

    1 / C**2  ->  1 + zeta_h,
    zeta_h = K + f_D(Re, epsilon/D) L/D.

Thus a constant ``zeta_h = 1/C**2 - 1`` reproduces the original constant-C
relation exactly.  The HF critical-flow expression, N correlation, property
convention, and root-selection policy remain unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

from iapws import IAPWS97

from ..baseline.model_hf1971 import (
    alpha_stagnation,
    alpha_throat,
    beta_hf,
    equilibrium_quality,
    gc2_eq29,
    throat_vapor_volume,
)
from ..baseline.properties import IAPWS97WaterProperties, WaterState
from ..baseline.solver_hf1971 import HF1971Result, HF1971Solver
from ..m2_h1.friction import darcy_friction_factor
from ..m2_h1.solver_hf_m2h1 import HF1971M2H1Solver


def equivalent_zeta_from_C(C: float) -> float:
    """Return the fixed pressure-loss equivalent of a constant coefficient C."""
    value = float(C)
    if not math.isfinite(value) or value <= 0.0:
        raise ValueError("C must be finite and positive")
    return 1.0 / (value * value) - 1.0


@dataclass(frozen=True)
class _TwoPhaseHydraulicTrial:
    eta: float
    Pt: float
    Gc2: float
    x_eq_t: float
    N: float
    dsf_dP: float
    residual: float
    n: float
    gamma: float
    beta: float
    alpha0: float
    alpha_t: float
    vg_t: float
    gc2_beta: float
    Re: float
    f_D: float
    zeta_entry: float
    zeta_friction: float
    zeta_h: float


@dataclass(frozen=True)
class HF1971TwoPhaseHydraulicResult(HF1971Result):
    epsilon_m: float = 0.0
    K_entry: float = 0.0
    mu0_Pas: float = 0.0
    Re: float = 0.0
    f_D: float = 0.0
    zeta_entry: float = 0.0
    zeta_friction: float = 0.0
    zeta_h: float = 0.0


class HF1971TwoPhaseHydraulicSolver(HF1971Solver):
    """HF1971 two-phase branch with trial-wise frozen K + Darcy loss."""

    @staticmethod
    def _saturated_liquid_viscosity(P0: float) -> float:
        """Use the liquid side of saturation explicitly for a two-phase inlet.

        Passing the saturated-liquid enthalpy back through a P-h constructor can
        land infinitesimally inside the two-phase region, where IAPWS97 exposes
        no mixture viscosity.  The frozen liquid-stage Reynolds convention uses
        liquid viscosity, so the two-phase branch evaluates the same quantity
        directly with x=0.
        """
        state = IAPWS97(P=P0 * 1e-6, x=0)
        mu = float(state.mu)
        if not math.isfinite(mu) or mu <= 0.0:
            raise ValueError("upstream saturated-liquid viscosity must be positive")
        return mu

    def _trial_explicit_hydraulic(
        self,
        eta: float,
        *,
        P0: float,
        x0: float,
        liquid0: WaterState,
        vapor0: WaterState,
        s0: float,
        n: float,
        gamma: float,
        mu0: float,
        D: float,
        L: float,
        epsilon: float,
        K_entry: float,
        N_override: float | None,
    ) -> _TwoPhaseHydraulicTrial:
        Pt = eta * P0
        liquid_t = self.properties.sat_liquid(Pt)
        vapor_t = self.properties.sat_vapor(Pt)
        x_eq_t = equilibrium_quality(s0, liquid_t.s, vapor_t.s)
        N = self._N(x_eq_t, N_override)
        dsf_dP = self.dsf_dP_sat(Pt)
        vg_t = throat_vapor_volume(vapor0.v, eta, gamma)
        alpha0 = alpha_stagnation(x0, liquid0.v, vapor0.v)
        alpha_t = alpha_throat(x0, liquid0.v, vg_t)
        critical_kwargs = dict(
            x0=x0,
            vl0=liquid0.v,
            vgt=vg_t,
            n=n,
            N=N,
            Pt=Pt,
            sgE=vapor_t.s,
            slE=liquid_t.s,
            dslE_dP=dsf_dP,
            cpg=vapor0.cp,
            gamma=gamma,
            sg0=vapor0.s,
            sl0=liquid0.s,
        )
        Gc2 = gc2_eq29(**critical_kwargs)
        beta = beta_hf(**critical_kwargs)
        gc2_beta = Pt / (x0 * vg_t * beta)
        if abs(Gc2 - gc2_beta) / Gc2 >= 1e-10:
            raise ArithmeticError("Eq. (29) and Eq. (35) are not algebraically consistent")

        Gc = math.sqrt(Gc2)
        reynolds = Gc * D / mu0
        f_D = darcy_friction_factor(reynolds, epsilon / D)
        zeta_friction = f_D * L / D
        zeta_h = K_entry + zeta_friction
        if not math.isfinite(zeta_h) or 1.0 + zeta_h <= 0.0:
            raise ValueError("1 + K + f_D L/D must be positive")

        q = gamma / (gamma - 1.0)
        numerator = (1.0 - alpha0) / alpha0 * (1.0 - eta) + q
        denominator = (1.0 + zeta_h) / (2.0 * beta * alpha_t * alpha_t) + q
        rhs = (numerator / denominator) ** q
        return _TwoPhaseHydraulicTrial(
            eta=eta,
            Pt=Pt,
            Gc2=Gc2,
            x_eq_t=x_eq_t,
            N=N,
            dsf_dP=dsf_dP,
            residual=eta - rhs,
            n=n,
            gamma=gamma,
            beta=beta,
            alpha0=alpha0,
            alpha_t=alpha_t,
            vg_t=vg_t,
            gc2_beta=gc2_beta,
            Re=reynolds,
            f_D=f_D,
            zeta_entry=K_entry,
            zeta_friction=zeta_friction,
            zeta_h=zeta_h,
        )

    def solve(
        self,
        P0: float,
        *,
        x0: float,
        D: float,
        L: float,
        epsilon: float,
        K_entry: float,
        geometry: str = "explicit_hydraulic",
        N_override: float | None = None,
    ) -> HF1971TwoPhaseHydraulicResult:
        """Solve only the strict upstream two-phase domain ``0 < x0 < 1``."""
        self._validate_two_phase(P0, x0)
        HF1971M2H1Solver._validate_geometry(D, L, epsilon, K_entry)
        if N_override is not None and (
            not math.isfinite(N_override) or not 0.0 <= N_override <= 1.0
        ):
            raise ValueError("N_override must be in [0,1]")

        liquid0, vapor0, s0, n, gamma = self._upstream_two_phase(P0, x0)
        mu0 = self._saturated_liquid_viscosity(P0)
        evaluate = lambda eta: self._trial_explicit_hydraulic(
            eta,
            P0=P0,
            x0=x0,
            liquid0=liquid0,
            vapor0=vapor0,
            s0=s0,
            n=n,
            gamma=gamma,
            mu0=mu0,
            D=D,
            L=L,
            epsilon=epsilon,
            K_entry=K_entry,
            N_override=N_override,
        )
        root, iterations, root_count = self._scan_and_root(P0, evaluate)
        warnings: list[str] = []
        if N_override is not None:
            warnings.append("diagnostic N_override; not the default HF1971 N correlation")
        if K_entry < 0.0:
            warnings.append("NEGATIVE_EFFECTIVE_K_FROM_FROZEN_CALIBRATION")
        if root_count > 1:
            warnings.append(f"{root_count} physical roots; selected highest throat pressure")
        derivative_warning = self._derivative_warning(root.Pt)
        if derivative_warning:
            warnings.append(derivative_warning)

        return HF1971TwoPhaseHydraulicResult(
            branch="two_phase",
            geometry=geometry,
            P0=P0,
            x0=x0,
            eta_c=root.eta,
            Pt=root.Pt,
            Gc=math.sqrt(root.Gc2),
            x_eq_t=root.x_eq_t,
            N=root.N,
            n=n,
            gamma=gamma,
            beta=root.beta,
            alpha0=root.alpha0,
            alpha_t=root.alpha_t,
            vl0=liquid0.v,
            vg0=vapor0.v,
            vg_t=root.vg_t,
            dsf_dP_t=root.dsf_dP,
            gc2_eq29=root.Gc2,
            gc2_beta=root.gc2_beta,
            residual=root.residual,
            iterations=iterations,
            root_count=root_count,
            warnings=tuple(warnings),
            epsilon_m=epsilon,
            K_entry=K_entry,
            mu0_Pas=mu0,
            Re=root.Re,
            f_D=root.f_D,
            zeta_entry=root.zeta_entry,
            zeta_friction=root.zeta_friction,
            zeta_h=root.zeta_h,
        )
