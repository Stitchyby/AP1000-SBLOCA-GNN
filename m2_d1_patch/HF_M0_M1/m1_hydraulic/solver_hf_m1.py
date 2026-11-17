"""M1 liquid-branch solver with one geometry-level hydraulic loss.

The thermodynamic critical-flux equation and Original HF1971 N(x_E)
correlation are unchanged.  M1 modifies only the liquid pressure relation:

    P0 - Pc = (1 + zeta_h) * vl0 * Gc**2 / 2

M1 is intentionally limited to saturated-liquid and subcooled-liquid inlet
states.  Two-phase and vapor inlet states remain outside this stage.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np
from scipy.optimize import brentq

from ..baseline.model_hf1971 import equilibrium_quality, gc2_liquid
from ..baseline.properties import IAPWS97WaterProperties, WaterState
from ..baseline.solver_hf1971 import (
    HF1971Result,
    HF1971Solver,
    _Trial,
)
from .hydraulics import liquid_pressure_ratio_rhs, validate_zeta_h


@dataclass(frozen=True)
class HF1971M1Result(HF1971Result):
    """HF1971 liquid result with the applied geometry-level loss."""

    zeta_h: float = 0.0


class HF1971M1Solver(HF1971Solver):
    """Original HF1971 liquid solver plus effective hydraulic loss."""

    def _liquid_trial_m1(
        self,
        eta: float,
        *,
        P0: float,
        liquid0: WaterState,
        zeta_h: float,
        N_override: float | None,
    ) -> _Trial:
        Pt = eta * P0
        liqE = self.properties.sat_liquid(Pt)
        vapE = self.properties.sat_vapor(Pt)
        x_eq_t = equilibrium_quality(liquid0.s, liqE.s, vapE.s)
        # Recompute x_E and N at every M1 trial pressure.  Never reuse N_M0.
        N = self._N(x_eq_t, N_override)
        ds = self.dsf_dP_sat(Pt)
        # Original HF1971 Eq. (45), unchanged.
        g2 = gc2_liquid(
            vgE=vapE.v,
            vl0=liquid0.v,
            N=N,
            sgE=vapE.s,
            slE=liqE.s,
            dslE_dP=ds,
        )
        rhs = liquid_pressure_ratio_rhs(
            P0=P0, vl0=liquid0.v, Gc2=g2, zeta_h=zeta_h
        )
        return _Trial(
            eta=eta,
            Pt=Pt,
            Gc2=g2,
            x_eq_t=x_eq_t,
            N=N,
            dsf_dP=ds,
            residual=eta - rhs,
        )

    def residual_eta_liquid_m1(
        self,
        eta: float,
        *,
        P0: float,
        zeta_h: float,
        T0: float | None = None,
        h0: float | None = None,
        N_override: float | None = None,
    ) -> float:
        zeta = validate_zeta_h(zeta_h)
        liquid0 = self._upstream_liquid(P0, T0, h0)
        return self._liquid_trial_m1(
            eta,
            P0=P0,
            liquid0=liquid0,
            zeta_h=zeta,
            N_override=N_override,
        ).residual

    def _root_below_m0_hint(
        self,
        P0: float,
        evaluate,
        eta_hint: float,
    ) -> tuple[_Trial, int, int]:
        """Find the highest M1 root below a known M0 liquid root.

        For nonnegative zeta_h, the M0 root provides a high-pressure search
        anchor.  The search walks downward with fine spacing near that anchor
        and returns the first sign-changing bracket.  If the hint is invalid
        or no bracket is found, the caller uses the original full scan.
        """
        lo = self.config.pressure_floor_pa / P0
        hi = min(float(eta_hint), 1.0 - 1e-9)
        if not math.isfinite(hi) or not lo < hi:
            raise ValueError("invalid M0 eta hint")
        previous = evaluate(hi)
        if abs(previous.residual) < self.config.root_residual_tolerance:
            return previous, 0, 1
        if previous.residual < 0:
            raise ValueError("M0 eta hint is below the M1 root")

        # Geometric distance from the M0 root resolves small-zeta shifts while
        # still reaching the configured pressure floor in a bounded scan.
        distances = np.geomspace(max((hi - lo) * 1e-10, 1e-14), hi - lo, 40)
        for distance in distances:
            eta = hi - float(distance)
            try:
                trial = evaluate(eta)
            except (ValueError, OverflowError, ZeroDivisionError):
                continue
            if trial.residual <= 0 <= previous.residual:
                eta_root, info = brentq(
                    lambda value: evaluate(value).residual,
                    trial.eta,
                    previous.eta,
                    xtol=1e-15,
                    rtol=1e-14,
                    maxiter=150,
                    full_output=True,
                )
                root = evaluate(eta_root)
                if info.converged and abs(root.residual) < self.config.root_residual_tolerance:
                    return root, info.iterations, 1
            previous = trial
        raise ValueError("no M1 root bracket below M0 eta hint")

    def solve(
        self,
        P0: float,
        *,
        zeta_h: float,
        x0: float | None = 0.0,
        T0: float | None = None,
        h0: float | None = None,
        geometry: str = "hydraulic_loss_nozzle",
        N_override: float | None = None,
        eta_hint: float | None = None,
    ) -> HF1971M1Result:
        """Solve M1 for a saturated or subcooled liquid inlet state."""
        zeta = validate_zeta_h(zeta_h)
        IAPWS97WaterProperties._check_pressure(P0)
        if x0 is None:
            x0 = 0.0
        if not math.isfinite(x0) or x0 != 0.0:
            raise NotImplementedError(
                "M1 currently applies only to saturated/subcooled liquid inlet states"
            )
        if N_override is not None and (
            not math.isfinite(N_override) or not 0 <= N_override <= 1
        ):
            raise ValueError("N_override must be in [0,1]")

        liquid0 = self._upstream_liquid(P0, T0, h0)
        evaluate = lambda eta: self._liquid_trial_m1(
            eta,
            P0=P0,
            liquid0=liquid0,
            zeta_h=zeta,
            N_override=N_override,
        )
        flash_eta = self._liquid_flash_boundary_eta(P0, liquid0)
        near_flash = (() if flash_eta is None else tuple(
            flash_eta * (1 - 10.0 ** -power) for power in range(1, 12)
        ))
        if eta_hint is None:
            root, iterations, count = self._scan_and_root(
                P0, evaluate, extra_eta=near_flash
            )
        else:
            try:
                root, iterations, count = self._root_below_m0_hint(
                    P0, evaluate, eta_hint
                )
            except (ValueError, OverflowError, ZeroDivisionError):
                root, iterations, count = self._scan_and_root(
                    P0, evaluate, extra_eta=near_flash
                )

        warnings: list[str] = []
        if N_override is not None:
            warnings.append(
                "diagnostic N_override; not the default HF1971 N correlation"
            )
        if count > 1:
            warnings.append(
                f"{count} physical roots; selected highest throat pressure"
            )
        derivative_warning = self._derivative_warning(root.Pt)
        if derivative_warning:
            warnings.append(derivative_warning)

        sat0 = self.properties.sat_liquid(P0)
        branch = (
            "saturated_liquid"
            if abs(liquid0.h - sat0.h) <= 1
            else "subcooled_liquid"
        )
        return HF1971M1Result(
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
            zeta_h=zeta,
        )
