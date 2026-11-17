"""Bounded root solutions of the original Henry--Fauske (1971) equations."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Callable

import numpy as np
from scipy.optimize import brentq

from .model_hf1971 import (
    HFPhysicalError,
    alpha_stagnation,
    alpha_throat,
    beta_hf,
    equilibrium_quality,
    gc2_eq29,
    gc2_liquid,
    hf_N_original,
    mass_flow_from_flux,
    polytropic_exponent_n,
    throat_vapor_volume,
    vapor_entropy_derivative,
)
from .properties import (
    IAPWS97WaterProperties,
    WATER_CRITICAL_PRESSURE_PA,
    WATER_TRIPLE_PRESSURE_PA,
    WaterProperties,
    WaterState,
)


class HFConvergenceError(RuntimeError):
    """No physically admissible HF1971 critical-pressure-ratio root was found."""


@dataclass(frozen=True)
class HF1971Config:
    pressure_floor_pa: float = 700.0
    scan_points: int = 240
    derivative_step_fraction: float = 1e-5
    derivative_sensitivity_tolerance: float = 1e-3
    # Near x_eq=0 the liquid residual is steep; a 1e-7 dimensionless
    # residual corresponds to about 0.2 Pa at P0=2 MPa.
    root_residual_tolerance: float = 1e-7

    def __post_init__(self) -> None:
        if self.pressure_floor_pa <= WATER_TRIPLE_PRESSURE_PA:
            raise ValueError("pressure floor must be above water triple pressure")
        if self.scan_points < 40:
            raise ValueError("scan_points must be at least 40")
        if not 0 < self.derivative_step_fraction < 0.01:
            raise ValueError("invalid saturation-derivative step fraction")


@dataclass(frozen=True)
class HF1971Result:
    branch: str
    geometry: str
    P0: float
    x0: float
    eta_c: float
    Pt: float
    Gc: float
    x_eq_t: float | None
    N: float | None
    n: float | None
    gamma: float | None
    beta: float | None
    alpha0: float | None
    alpha_t: float | None
    vl0: float
    vg0: float | None
    vg_t: float | None
    dsf_dP_t: float | None
    gc2_eq29: float | None
    gc2_beta: float | None
    residual: float
    iterations: int
    root_count: int
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class _Trial:
    eta: float
    Pt: float
    Gc2: float
    x_eq_t: float
    N: float
    dsf_dP: float
    residual: float
    n: float | None = None
    gamma: float | None = None
    beta: float | None = None
    alpha0: float | None = None
    alpha_t: float | None = None
    vg_t: float | None = None
    gc2_beta: float | None = None


class HF1971Solver:
    """Water baseline: nozzle Eq. (33)/(45), optional two-phase Eq. (47).

    Property-evaluation convention: upstream saturated-liquid cp, upstream
    saturated-vapor cp/cv, held fixed during a single root solution. This is
    an explicit numerical convention, not an extra HF1971 equation.
    """

    def __init__(
        self,
        properties: WaterProperties | None = None,
        config: HF1971Config | None = None,
    ) -> None:
        self.properties = properties or IAPWS97WaterProperties()
        self.config = config or HF1971Config()

    def dsf_dP_sat(self, P: float, *, relative_step: float | None = None) -> float:
        """Central difference of s_f(P) along saturation; one-sided at boundary."""
        rel = relative_step or self.config.derivative_step_fraction
        if not 0 < rel < 0.01:
            raise ValueError("invalid relative_step")
        h = max(P * rel, 0.1)
        sat_s = lambda p: self.properties.sat_liquid(p).s
        if P - h <= WATER_TRIPLE_PRESSURE_PA:
            value = (sat_s(P + h) - sat_s(P)) / h
        elif P + h >= WATER_CRITICAL_PRESSURE_PA:
            value = (sat_s(P) - sat_s(P - h)) / h
        else:
            value = (sat_s(P + h) - sat_s(P - h)) / (2 * h)
        if not math.isfinite(value) or value <= 0:
            raise HFPhysicalError("saturation-line liquid entropy slope must be positive")
        return value

    def _derivative_warning(self, P: float) -> str | None:
        slopes = [self.dsf_dP_sat(P, relative_step=r) for r in (1e-4, 1e-5, 1e-6)]
        spread = (max(slopes) - min(slopes)) / abs(slopes[1])
        if spread > self.config.derivative_sensitivity_tolerance:
            return f"s_f(P) derivative varies {spread:.3g} across 1e-4/1e-5/1e-6 steps"
        return None

    @staticmethod
    def _N(x_eq_t: float, override: float | None) -> float:
        # Invalid x_E candidates are rejected even with a diagnostic override.
        hf_N_original(x_eq_t)
        return hf_N_original(x_eq_t) if override is None else override

    def _two_phase_trial(
        self, eta: float, *, P0: float, x0: float, liquid0: WaterState,
        vapor0: WaterState, s0: float, n: float, gamma: float,
        N_override: float | None, C: float,
    ) -> _Trial:
        Pt = eta * P0
        liqE = self.properties.sat_liquid(Pt)
        vapE = self.properties.sat_vapor(Pt)
        x_eq_t = equilibrium_quality(s0, liqE.s, vapE.s)
        N = self._N(x_eq_t, N_override)
        ds = self.dsf_dP_sat(Pt)
        # Eq. (38) uses gamma for the overall expansion; Eq. (18) uses n
        # only for a local throat derivative. They are not interchangeable.
        vgt = throat_vapor_volume(vapor0.v, eta, gamma)
        alpha0 = alpha_stagnation(x0, liquid0.v, vapor0.v)
        alphat = alpha_throat(x0, liquid0.v, vgt)
        kwargs = dict(
            x0=x0, vl0=liquid0.v, vgt=vgt, n=n, N=N, Pt=Pt,
            sgE=vapE.s, slE=liqE.s, dslE_dP=ds,
            cpg=vapor0.cp, gamma=gamma, sg0=vapor0.s, sl0=liquid0.s,
        )
        g2_direct = gc2_eq29(**kwargs)
        beta = beta_hf(**kwargs)
        g2_beta = Pt / (x0 * vgt * beta)
        if abs(g2_direct - g2_beta) / g2_direct >= 1e-10:
            raise ArithmeticError("Eq. (29) and Eq. (35) are not algebraically consistent")
        q = gamma / (gamma - 1)
        numerator = (1 - alpha0) / alpha0 * (1 - eta) + q
        denominator = 1 / (2 * C * C * beta * alphat * alphat) + q
        rhs = (numerator / denominator) ** q
        return _Trial(
            eta=eta, Pt=Pt, Gc2=g2_direct, x_eq_t=x_eq_t, N=N,
            dsf_dP=ds, residual=eta - rhs, n=n, gamma=gamma,
            beta=beta, alpha0=alpha0, alpha_t=alphat, vg_t=vgt,
            gc2_beta=g2_beta,
        )

    def residual_eta_two_phase(self, eta: float, *, P0: float, x0: float,
                               N_override: float | None = None) -> float:
        """Eq. (33) residual for a saturated upstream two-phase mixture."""
        self._validate_two_phase(P0, x0)
        liquid0, vapor0, s0, n, gamma = self._upstream_two_phase(P0, x0)
        return self._two_phase_trial(
            eta, P0=P0, x0=x0, liquid0=liquid0, vapor0=vapor0,
            s0=s0, n=n, gamma=gamma, N_override=N_override, C=1.0,
        ).residual

    def residual_eta_orifice(self, eta: float, *, P0: float, x0: float,
                             N_override: float | None = None) -> float:
        """Eq. (47) residual, only for upstream two-phase mixtures, C=0.84."""
        self._validate_two_phase(P0, x0)
        liquid0, vapor0, s0, n, gamma = self._upstream_two_phase(P0, x0)
        return self._two_phase_trial(
            eta, P0=P0, x0=x0, liquid0=liquid0, vapor0=vapor0,
            s0=s0, n=n, gamma=gamma, N_override=N_override, C=0.84,
        ).residual

    def _liquid_trial(
        self, eta: float, *, P0: float, liquid0: WaterState,
        N_override: float | None,
    ) -> _Trial:
        Pt = eta * P0
        liqE = self.properties.sat_liquid(Pt)
        vapE = self.properties.sat_vapor(Pt)
        x_eq_t = equilibrium_quality(liquid0.s, liqE.s, vapE.s)
        N = self._N(x_eq_t, N_override)
        ds = self.dsf_dP_sat(Pt)
        g2 = gc2_liquid(
            vgE=vapE.v, vl0=liquid0.v, N=N,
            sgE=vapE.s, slE=liqE.s, dslE_dP=ds,
        )
        # Eq. (46), not the two-phase Eq. (33); no x0 epsilon is used.
        rhs = 1 - liquid0.v * g2 / (2 * P0)
        return _Trial(eta=eta, Pt=Pt, Gc2=g2, x_eq_t=x_eq_t,
                      N=N, dsf_dP=ds, residual=eta - rhs)

    def residual_eta_liquid(self, eta: float, *, P0: float,
                            T0: float | None = None, h0: float | None = None,
                            N_override: float | None = None) -> float:
        """Eq. (45)-(46) residual for saturated or subcooled liquid."""
        state0 = self._upstream_liquid(P0, T0, h0)
        return self._liquid_trial(
            eta, P0=P0, liquid0=state0, N_override=N_override,
        ).residual

    @staticmethod
    def _validate_two_phase(P0: float, x0: float) -> None:
        IAPWS97WaterProperties._check_pressure(P0)
        if not math.isfinite(x0) or not 0 < x0 < 1:
            raise ValueError("two-phase branch requires 0 < x0 < 1")

    def _upstream_two_phase(self, P0: float, x0: float
                            ) -> tuple[WaterState, WaterState, float, float, float]:
        liquid0 = self.properties.sat_liquid(P0)
        vapor0 = self.properties.sat_vapor(P0)
        gamma = vapor0.cp / vapor0.cv
        if not math.isfinite(gamma) or gamma <= 1:
            raise HFPhysicalError("stagnation saturated-vapor cp/cv must exceed one")
        n = polytropic_exponent_n(x0, liquid0.cp, vapor0.cp, gamma)
        s0 = (1 - x0) * liquid0.s + x0 * vapor0.s
        return liquid0, vapor0, s0, n, gamma

    def _upstream_liquid(self, P0: float, T0: float | None,
                         h0: float | None) -> WaterState:
        IAPWS97WaterProperties._check_pressure(P0)
        if T0 is not None and h0 is not None:
            raise ValueError("provide T0 or h0, not both")
        sat_liquid = self.properties.sat_liquid(P0)
        if T0 is not None:
            if T0 > sat_liquid.T + 1e-5:
                raise ValueError("T0 is above saturation; superheated inlet is unsupported")
            state0 = sat_liquid if abs(T0 - sat_liquid.T) <= 1e-5 else self.properties.state_PT(P0, T0)
        elif h0 is not None:
            if h0 > sat_liquid.h + 1:
                raise ValueError("h0 is above saturated-liquid enthalpy")
            state0 = sat_liquid if abs(h0 - sat_liquid.h) <= 1 else self.properties.state_PH(P0, h0)
        else:
            state0 = sat_liquid
        if state0.v <= 0:
            raise HFPhysicalError("liquid specific volume must be positive")
        return state0

    def _liquid_flash_boundary_eta(self, P0: float, liquid0: WaterState) -> float | None:
        """Locate x_eq=0 so the liquid scan can resolve roots near flash onset."""
        floor = self.config.pressure_floor_pa
        floor_entropy = self.properties.sat_liquid(floor).s
        if liquid0.s <= floor_entropy:
            # No admissible flashing state above the configured pressure floor.
            return None
        flash_pressure = brentq(
            lambda pressure: liquid0.s - self.properties.sat_liquid(pressure).s,
            floor, P0, xtol=1e-6, rtol=1e-13,
        )
        return flash_pressure / P0

    def _scan_and_root(self, P0: float, evaluate: Callable[[float], _Trial],
                       *, extra_eta: tuple[float, ...] = ()
                       ) -> tuple[_Trial, int, int]:
        lo = self.config.pressure_floor_pa / P0
        hi = 1 - 1e-9
        if lo >= hi:
            raise ValueError("P0 is too close to the configured pressure floor")
        # Uniform spacing resolves roots near eta=1; geometric spacing probes
        # low-pressure candidates. Invalid candidates break a bracket.
        grid = np.unique(np.concatenate((
            np.linspace(lo, hi, self.config.scan_points),
            np.geomspace(lo, hi, max(40, self.config.scan_points // 3)),
            np.asarray([eta for eta in extra_eta if lo < eta < hi]),
        )))
        brackets: list[tuple[float, float]] = []
        previous: _Trial | None = None
        for eta in grid:
            try:
                trial = evaluate(float(eta))
            except (HFPhysicalError, ValueError, OverflowError, ZeroDivisionError):
                previous = None
                continue
            if previous is not None and previous.residual * trial.residual <= 0:
                brackets.append((previous.eta, trial.eta))
            previous = trial
        if not brackets:
            raise HFConvergenceError("no admissible sign-changing eta bracket found")
        roots: list[tuple[_Trial, int]] = []
        for a, b in brackets:
            try:
                eta_root, info = brentq(
                    lambda eta: evaluate(eta).residual, a, b,
                    xtol=1e-15, rtol=1e-14, maxiter=150, full_output=True,
                )
                root = evaluate(eta_root)
            except (HFPhysicalError, ValueError, OverflowError, ZeroDivisionError):
                continue
            if info.converged and abs(root.residual) < self.config.root_residual_tolerance:
                roots.append((root, info.iterations))
        if not roots:
            raise HFConvergenceError("brackets found but no converged physical root")
        # Highest throat pressure is the first critical point during expansion.
        root, iterations = max(roots, key=lambda pair: pair[0].eta)
        return root, iterations, len(roots)

    def solve(
        self, P0: float, *, x0: float | None = None,
        T0: float | None = None, h0: float | None = None,
        geometry: str = "ideal_nozzle", N_override: float | None = None,
    ) -> HF1971Result:
        """Solve a saturated-mixture or liquid inlet state from stagnation data.

        P0 Pa, T0 K, h0 J/kg, Gc kg/(m2 s).  x0=0 means the dedicated
        liquid equations; x0=1 means the saturated-vapor gas limit.
        """
        IAPWS97WaterProperties._check_pressure(P0)
        if geometry not in ("ideal_nozzle", "orifice_short_tube"):
            raise ValueError("unknown geometry")
        if N_override is not None and (
            not math.isfinite(N_override) or not 0 <= N_override <= 1
        ):
            raise ValueError("N_override must be in [0,1]")
        if x0 is None:
            if T0 is None and h0 is None:
                raise ValueError("provide x0, T0, or h0")
            x0 = 0.0
        if not math.isfinite(x0) or not 0 <= x0 <= 1:
            raise ValueError("x0 must be in [0,1]")
        if geometry == "orifice_short_tube" and not 0 < x0 < 1:
            raise NotImplementedError(
                "HF1971 Eq. (47) requires an upstream two-phase mixture"
            )
        if x0 > 0 and (T0 is not None or h0 is not None):
            raise ValueError("T0/h0 inputs are reserved for the liquid branch")

        warnings: list[str] = []
        if N_override is not None:
            warnings.append("diagnostic N_override; not the default HF1971 N correlation")
        if x0 == 1:
            vapor0 = self.properties.sat_vapor(P0)
            liquid0 = self.properties.sat_liquid(P0)
            gamma = vapor0.cp / vapor0.cv
            if not math.isfinite(gamma) or gamma <= 1:
                raise HFPhysicalError("saturated-vapor cp/cv must exceed one")
            eta = (2 / (gamma + 1)) ** (gamma / (gamma - 1))
            Gc = math.sqrt(gamma * P0 / vapor0.v) * (
                2 / (gamma + 1)
            ) ** ((gamma + 1) / (2 * (gamma - 1)))
            return HF1971Result(
                branch="saturated_vapor_gas_limit", geometry=geometry,
                P0=P0, x0=1.0, eta_c=eta, Pt=eta * P0, Gc=Gc,
                x_eq_t=None, N=None, n=gamma, gamma=gamma, beta=None,
                alpha0=1.0, alpha_t=1.0, vl0=liquid0.v, vg0=vapor0.v,
                vg_t=throat_vapor_volume(vapor0.v, eta, gamma),
                dsf_dP_t=None, gc2_eq29=None, gc2_beta=None,
                residual=0.0, iterations=0, root_count=1,
                warnings=tuple(warnings),
            )

        if x0 == 0:
            liquid0 = self._upstream_liquid(P0, T0, h0)
            evaluate = lambda eta: self._liquid_trial(
                eta, P0=P0, liquid0=liquid0, N_override=N_override,
            )
            flash_eta = self._liquid_flash_boundary_eta(P0, liquid0)
            # As x_eq -> 0+, Eq. (30) makes N -> 0 and the Eq. (46)
            # residual changes rapidly. A fixed grid can step straight from
            # a negative residual to the nonflashing (invalid) side. Probe
            # from the admissible side of the x_eq=0 boundary instead.
            near_flash = (() if flash_eta is None else tuple(
                flash_eta * (1 - 10.0 ** -power) for power in range(1, 12)
            ))
            root, iterations, count = self._scan_and_root(
                P0, evaluate, extra_eta=near_flash,
            )
            sat0 = self.properties.sat_liquid(P0)
            branch = (
                "saturated_liquid" if abs(liquid0.h - sat0.h) <= 1
                else "subcooled_liquid"
            )
            if count > 1:
                warnings.append(f"{count} physical roots; selected highest throat pressure")
            derivative_warning = self._derivative_warning(root.Pt)
            if derivative_warning:
                warnings.append(derivative_warning)
            return HF1971Result(
                branch=branch, geometry=geometry, P0=P0, x0=0.0,
                eta_c=root.eta, Pt=root.Pt, Gc=math.sqrt(root.Gc2),
                x_eq_t=root.x_eq_t, N=root.N, n=None, gamma=None,
                beta=None, alpha0=None, alpha_t=None, vl0=liquid0.v,
                vg0=None, vg_t=None, dsf_dP_t=root.dsf_dP,
                gc2_eq29=None, gc2_beta=None, residual=root.residual,
                iterations=iterations, root_count=count, warnings=tuple(warnings),
            )

        liquid0, vapor0, s0, n, gamma = self._upstream_two_phase(P0, x0)
        C = 1.0 if geometry == "ideal_nozzle" else 0.84
        evaluate = lambda eta: self._two_phase_trial(
            eta, P0=P0, x0=x0, liquid0=liquid0, vapor0=vapor0,
            s0=s0, n=n, gamma=gamma, N_override=N_override, C=C,
        )
        root, iterations, count = self._scan_and_root(P0, evaluate)
        if count > 1:
            warnings.append(f"{count} physical roots; selected highest throat pressure")
        derivative_warning = self._derivative_warning(root.Pt)
        if derivative_warning:
            warnings.append(derivative_warning)
        return HF1971Result(
            branch="two_phase", geometry=geometry, P0=P0, x0=x0,
            eta_c=root.eta, Pt=root.Pt, Gc=math.sqrt(root.Gc2),
            x_eq_t=root.x_eq_t, N=root.N, n=n, gamma=gamma,
            beta=root.beta, alpha0=root.alpha0, alpha_t=root.alpha_t,
            vl0=liquid0.v, vg0=vapor0.v, vg_t=root.vg_t,
            dsf_dP_t=root.dsf_dP, gc2_eq29=root.Gc2,
            gc2_beta=root.gc2_beta, residual=root.residual,
            iterations=iterations, root_count=count, warnings=tuple(warnings),
        )
