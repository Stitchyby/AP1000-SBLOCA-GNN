"""HF1971 liquid solver with predictive K + f_D L/D hydraulics."""

from __future__ import annotations

from dataclasses import dataclass
import math

from iapws import IAPWS97

from ..baseline.model_hf1971 import equilibrium_quality, gc2_liquid
from ..baseline.properties import IAPWS97WaterProperties, WaterState
from ..baseline.solver_hf1971 import HF1971Result
from ..m1_hydraulic.solver_hf_m1 import HF1971M1Solver
from .friction import darcy_friction_factor


@dataclass(frozen=True)
class _M2Trial:
    eta: float
    Pt: float
    Gc2: float
    x_eq_t: float
    N: float
    dsf_dP: float
    residual: float
    Re: float
    f_D: float
    zeta_friction: float
    zeta_H1: float


@dataclass(frozen=True)
class HF1971M2H1Result(HF1971Result):
    epsilon_m: float = 0.0
    K_entry: float = 0.0
    mu0_Pas: float = 0.0
    Re: float = 0.0
    f_D: float = 0.0
    zeta_entry: float = 0.0
    zeta_friction: float = 0.0
    zeta_H1: float = 0.0


class HF1971M2H1Solver(HF1971M1Solver):
    """Original HF thermodynamics with trial-wise Darcy hydraulics."""

    @staticmethod
    def _validate_geometry(D: float, L: float, epsilon: float, K_entry: float) -> None:
        if not all(math.isfinite(value) for value in (D, L, epsilon, K_entry)):
            raise ValueError("D, L, epsilon, and K_entry must be finite")
        if D <= 0 or L < 0 or epsilon < 0:
            raise ValueError("D must be positive; L and epsilon must be nonnegative")
        if K_entry <= -0.99:
            raise ValueError("K_entry must exceed -0.99")

    @staticmethod
    def _viscosity_from_state(P0: float, liquid0: WaterState) -> float:
        state = IAPWS97(P=P0 * 1e-6, h=liquid0.h * 1e-3)
        mu = float(state.mu)
        if not math.isfinite(mu) or mu <= 0:
            raise ValueError("upstream liquid viscosity must be positive")
        return mu

    def _liquid_trial_m2h1(
        self,
        eta: float,
        *,
        P0: float,
        liquid0: WaterState,
        mu0: float,
        D: float,
        L: float,
        epsilon: float,
        K_entry: float,
        N_override: float | None,
    ) -> _M2Trial:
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
        Gc = math.sqrt(g2)
        Re = Gc * D / mu0
        f_D = darcy_friction_factor(Re, epsilon / D)
        zeta_friction = f_D * L / D
        zeta_H1 = K_entry + zeta_friction
        if 1.0 + zeta_H1 <= 0:
            raise ValueError("1 + K + f_D L/D must be positive")
        rhs = 1.0 - (1.0 + zeta_H1) * liquid0.v * g2 / (2.0 * P0)
        return _M2Trial(
            eta=eta,
            Pt=Pt,
            Gc2=g2,
            x_eq_t=x_eq_t,
            N=N,
            dsf_dP=ds,
            residual=eta - rhs,
            Re=Re,
            f_D=f_D,
            zeta_friction=zeta_friction,
            zeta_H1=zeta_H1,
        )

    def solve(
        self,
        P0: float,
        *,
        D: float,
        L: float,
        epsilon: float,
        K_entry: float,
        x0: float | None = 0.0,
        T0: float | None = None,
        h0: float | None = None,
        geometry: str = "m2_h1",
        N_override: float | None = None,
        eta_hint: float | None = None,
    ) -> HF1971M2H1Result:
        self._validate_geometry(D, L, epsilon, K_entry)
        IAPWS97WaterProperties._check_pressure(P0)
        if x0 is None:
            x0 = 0.0
        if not math.isfinite(x0) or x0 != 0.0:
            raise NotImplementedError("M2-H1 applies only to the HF liquid branch")
        liquid0 = self._upstream_liquid(P0, T0, h0)
        mu0 = self._viscosity_from_state(P0, liquid0)
        evaluate = lambda eta: self._liquid_trial_m2h1(
            eta,
            P0=P0,
            liquid0=liquid0,
            mu0=mu0,
            D=D,
            L=L,
            epsilon=epsilon,
            K_entry=K_entry,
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
        if K_entry < 0:
            warnings.append("NEGATIVE_EFFECTIVE_K_FROM_CALIBRATION")
        if count > 1:
            warnings.append(f"{count} physical roots; selected highest throat pressure")
        derivative_warning = self._derivative_warning(root.Pt)
        if derivative_warning:
            warnings.append(derivative_warning)
        sat0 = self.properties.sat_liquid(P0)
        branch = "saturated_liquid" if abs(liquid0.h - sat0.h) <= 1 else "subcooled_liquid"
        return HF1971M2H1Result(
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
            epsilon_m=epsilon,
            K_entry=K_entry,
            mu0_Pas=mu0,
            Re=root.Re,
            f_D=root.f_D,
            zeta_entry=K_entry,
            zeta_friction=root.zeta_friction,
            zeta_H1=root.zeta_H1,
        )
