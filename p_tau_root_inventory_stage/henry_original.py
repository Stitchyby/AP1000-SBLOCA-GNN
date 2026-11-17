"""Flat, shared-dependency Henry (1970) implementation for the M00 baseline.

Equations and eta-root scan reproduce the frozen original solver.  IF97,
Henry N/length factor and the critical derivative reuse local modules.
No hydraulic, onset-position or finite-time correction is added here.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from iapws import IAPWS97
import numpy as np
from scipy.optimize import brentq

from physics import (EntropyDerivatives, FastIAPWS97WaterProperties,
                     equilibrium_quality_pressure_derivative, extended_hf_gc2)
from seg_model import x_long_tube
from stage2a_model import length_factor


@dataclass(frozen=True)
class OriginalHenryResult:
    G: float
    Pc: float
    eta: float
    x_eq_t: float
    x_t: float
    h0: float
    root_count: int
    iterations: int
    residual_pa: float
    entrance: str
    C: float
    zeta_h: float


@dataclass(frozen=True)
class _Trial:
    eta: float
    Pt: float
    Gc2: float
    x_eq_t: float
    x_t: float
    residual_pa: float
    residual: float


class OriginalHenrySolver:
    """Original fixed-contraction Henry EHF liquid solver, C=1 for smooth."""

    pressure_floor_pa = 700.0
    scan_points = 240
    root_residual_tolerance = 1e-7

    def __init__(self) -> None:
        self.properties = FastIAPWS97WaterProperties()
        self.derivatives = EntropyDerivatives(self.properties)

    def _liquid(self, P0: float, T0: float | None, h0: float | None):
        if T0 is not None and h0 is not None:
            raise ValueError("provide T0 or h0, not both")
        sat = self.properties.sat_liquid(P0)
        if T0 is not None:
            if T0 > sat.T + 1e-5:
                raise ValueError("superheated inlet is unsupported")
            return sat if abs(T0 - sat.T) <= 1e-5 else self.properties.state_PT(P0, T0)
        if h0 is not None:
            if h0 > sat.h + 1.0:
                raise ValueError("inlet enthalpy exceeds saturated liquid")
            return (sat if abs(h0 - sat.h) <= 1.0 else
                    self.properties._convert(IAPWS97(P=P0 * 1e-6, h=h0 * 1e-3)))
        return sat

    def _flash_eta(self, P0: float, s0: float) -> float | None:
        floor = self.pressure_floor_pa
        if s0 <= self.properties.sat_liquid(floor).s:
            return None
        pressure = brentq(lambda p: s0 - self.properties.sat_liquid(p).s,
                          floor, P0, xtol=1e-6, rtol=1e-13)
        return pressure / P0

    def solve(self, P0: float, *, Pb: float, D: float, L: float,
              entrance: str = "smooth", C: float | None = None,
              T0: float | None = None, h0: float | None = None) -> OriginalHenryResult:
        self.properties._check_pressure(P0)
        if not (math.isfinite(Pb) and 0.0 < Pb < P0):
            raise ValueError("invalid backpressure")
        if not (math.isfinite(D) and math.isfinite(L) and D > 0 and L >= 0):
            raise ValueError("invalid geometry")
        if entrance not in ("smooth", "sharp"):
            raise ValueError("entrance must be smooth or sharp")
        if entrance == "sharp" and L / D <= 12.0:
            raise ValueError("original sharp-inlet Henry closure requires L/D > 12")
        contraction = (1.0 if entrance == "smooth" else .61) if C is None else C
        if not (math.isfinite(contraction) and 0.0 < contraction <= 1.0):
            raise ValueError("invalid contraction coefficient")
        zeta_h = 1.0 / (contraction * contraction) - 1.0
        liquid0 = self._liquid(P0, T0, h0)
        vapor0 = self.properties.sat_vapor(P0)
        gamma = vapor0.cp / vapor0.cv
        if not math.isfinite(gamma) or gamma <= 1.0:
            raise ValueError("invalid vapor gamma")
        development_length = L if entrance == "smooth" else L - 12.0 * D

        def evaluate(eta: float) -> _Trial:
            Pt = eta * P0
            if not Pb < Pt < P0:
                raise ValueError("trial pressure outside Pb < Pt < P0")
            liquid_t = self.properties.sat_liquid(Pt)
            vapor_t = self.properties.sat_vapor(Pt)
            x_eq = (liquid0.s - liquid_t.s) / (vapor_t.s - liquid_t.s)
            N, x_lt = x_long_tube(x_eq)
            x_t = x_lt * length_factor(development_length, D)
            dsf, dsg = self.derivatives.saturation_entropy_derivatives(Pt)
            dx = equilibrium_quality_pressure_derivative(
                x_eq=x_eq, sf=liquid_t.s, sg=vapor_t.s,
                dsf_dP=dsf, dsg_dP=dsg)
            gc2, _ = extended_hf_gc2(
                Pt=Pt, x_t=x_t, vg_eq_t=vapor_t.v,
                vf0=liquid0.v, N=N, dxE_dP=dx)
            vg_mom = vapor0.v * eta ** (-1.0 / gamma)
            dp_basic = .5 * gc2 * liquid0.v
            dp_hydraulic = .5 * gc2 * liquid0.v * zeta_h
            dp_flashing = gc2 * x_t * (vg_mom - liquid0.v)
            residual_pa = (P0 - Pt) - (dp_basic + dp_hydraulic + dp_flashing)
            return _Trial(eta, Pt, gc2, x_eq, x_t,
                          residual_pa, residual_pa / P0)

        lo = float(np.nextafter(max(self.pressure_floor_pa, Pb) / P0, 1.0))
        hi = 1.0 - 1e-9
        if lo >= hi:
            raise ValueError("backpressure leaves no pressure-ratio domain")
        flash_eta = self._flash_eta(P0, liquid0.s)
        near_flash = (() if flash_eta is None else tuple(
            flash_eta * (1.0 - 10.0 ** -power) for power in range(1, 12)))
        grid = np.unique(np.concatenate((
            np.linspace(lo, hi, self.scan_points),
            np.geomspace(lo, hi, max(40, self.scan_points // 3)),
            np.asarray([value for value in near_flash if lo < value < hi]),
        )))
        brackets: list[tuple[float, float]] = []
        previous: _Trial | None = None
        for eta in grid:
            try:
                trial = evaluate(float(eta))
            except (ValueError, OverflowError, ZeroDivisionError):
                previous = None
                continue
            if previous is not None and previous.residual * trial.residual <= 0.0:
                brackets.append((previous.eta, trial.eta))
            previous = trial
        if not brackets:
            raise RuntimeError("no admissible sign-changing eta bracket")
        roots: list[tuple[_Trial, int]] = []
        seen: list[float] = []
        for lower, upper in brackets:
            try:
                eta_root, info = brentq(
                    lambda value: evaluate(value).residual,
                    lower, upper, xtol=1e-15, rtol=1e-14,
                    maxiter=150, full_output=True)
                root = evaluate(eta_root)
            except (ValueError, OverflowError, ZeroDivisionError):
                continue
            if (info.converged and abs(root.residual) < self.root_residual_tolerance
                    and all(abs(root.eta - old) > 1e-10 for old in seen)):
                roots.append((root, info.iterations))
                seen.append(root.eta)
        if not roots:
            raise RuntimeError("brackets found but no physical eta root converged")
        root, iterations = max(roots, key=lambda pair: pair[0].eta)
        return OriginalHenryResult(
            G=math.sqrt(root.Gc2), Pc=root.Pt, eta=root.eta,
            x_eq_t=root.x_eq_t, x_t=root.x_t, h0=liquid0.h,
            root_count=len(roots), iterations=iterations,
            residual_pa=root.residual_pa, entrance=entrance,
            C=contraction, zeta_h=zeta_h)
