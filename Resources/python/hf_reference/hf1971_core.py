"""Henry--Fauske 1971 thermodynamic critical-flow core.

The public interface sees only upstream pressure and enthalpy.  Geometry,
backpressure, discharge coefficients, and long-tube corrections are excluded.
All public and internal quantities use SI units; IAPWS97 conversions are made
explicitly at each property call.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from typing import Callable

import numpy as np
from iapws import IAPWS97


_P_TRIPLE_PA = 611.657
_P_CRITICAL_PA = 22.064e6


@dataclass(frozen=True)
class HF1971CoreConfig:
    pressure_floor_pa: float = 700.0
    scan_points: int = 220
    max_iterations: int = 120
    relative_pressure_tolerance: float = 2.0e-7
    residual_tolerance: float = 2.0e-7
    derivative_step_fraction: float = 1.0e-4

    def __post_init__(self) -> None:
        if self.pressure_floor_pa < _P_TRIPLE_PA:
            raise ValueError("pressure floor must be above the water triple point")
        if self.scan_points < 40 or self.max_iterations < 20:
            raise ValueError("insufficient pressure scan or root iterations")


@dataclass(frozen=True)
class HF1971CoreResult:
    p_up: float
    h_up: float
    upstream_regime: str
    critical_pressure: float
    Gc_hf: float
    x0: float
    equilibrium_quality_c: float
    nonequilibrium_factor_c: float
    hf_branch: str
    converged: bool
    root_residual: float
    iterations: int
    number_of_roots: int
    selected_root: int

    @property
    def Pc(self) -> float:
        return self.critical_pressure

    @property
    def xE_c(self) -> float:
        return self.equilibrium_quality_c

    @property
    def N_c(self) -> float:
        return self.nonequilibrium_factor_c

    def to_dict(self) -> dict[str, float | int | bool | str]:
        return asdict(self)


@dataclass(frozen=True)
class _Trial:
    pressure: float
    x_e: float
    n_factor: float
    g2_hf: float
    g2_momentum: float
    residual: float


class HF1971CoreSolver:
    """Geometry-free HF1971 liquid and saturated two-phase solver."""

    def __init__(self, config: HF1971CoreConfig | None = None) -> None:
        self.config = config or HF1971CoreConfig()

    @staticmethod
    def nonequilibrium_factor(x_e: float) -> float:
        """HF1971 nozzle relation N=min(1,x_E/0.14)."""
        return min(1.0, max(0.0, x_e / 0.14))

    @staticmethod
    def _sat(pressure_pa: float) -> tuple[IAPWS97, IAPWS97]:
        pressure_mpa = pressure_pa * 1.0e-6
        return IAPWS97(P=pressure_mpa, x=0), IAPWS97(P=pressure_mpa, x=1)

    def classify_upstream(self, p_up: float, h_up: float) -> tuple[str, float]:
        liquid, vapor = self._sat(p_up)
        h_f = float(liquid.h) * 1.0e3
        h_g = float(vapor.h) * 1.0e3
        if h_up < h_f:
            return "SUBCOOLED_LIQUID", 0.0
        if h_up < h_g:
            return "TWO_PHASE", min(1.0, max(0.0, (h_up - h_f) / (h_g - h_f)))
        return "VAPOR_OR_SUPERHEATED", 1.0

    def _sat_entropy_derivative(self, pressure_pa: float) -> float:
        dp = max(10.0, self.config.derivative_step_fraction * pressure_pa)
        lower = max(self.config.pressure_floor_pa, pressure_pa - dp)
        upper = min(_P_CRITICAL_PA * (1.0 - 1.0e-9), pressure_pa + dp)
        lower_liquid, _ = self._sat(lower)
        upper_liquid, _ = self._sat(upper)
        s_lower = float(lower_liquid.s) * 1.0e3
        s_upper = float(upper_liquid.s) * 1.0e3
        return (s_upper - s_lower) / (upper - lower)

    @staticmethod
    def _polytropic_exponent(x0: float, cp_f: float, cp_g: float, gamma: float) -> float:
        ratio = (1.0 - x0) * cp_f / cp_g
        exponent = (ratio + 1.0) / (ratio + 1.0 / gamma)
        if not math.isfinite(exponent) or exponent <= 1.0:
            raise RuntimeError("invalid HF1971 polytropic exponent")
        return exponent

    def _liquid_trial(
        self, pressure_pa: float, *, p_up: float, s0: float, v_l0: float
    ) -> _Trial | None:
        liquid, vapor = self._sat(pressure_pa)
        s_f = float(liquid.s) * 1.0e3
        s_g = float(vapor.s) * 1.0e3
        entropy_gap = s_g - s_f
        if entropy_gap <= 0.0:
            return None
        x_e = (s0 - s_f) / entropy_gap
        if x_e <= 0.0:
            return None
        x_e = min(1.0, x_e)
        n_factor = self.nonequilibrium_factor(x_e)
        dsf_dp = self._sat_entropy_derivative(pressure_pa)
        denominator = (float(vapor.v) - v_l0) * n_factor / entropy_gap * dsf_dp
        g2_momentum = 2.0 * (p_up - pressure_pa) / v_l0
        if denominator <= 0.0 or g2_momentum <= 0.0:
            return None
        g2_hf = 1.0 / denominator
        residual = math.log(g2_hf / g2_momentum)
        return _Trial(pressure_pa, x_e, n_factor, g2_hf, g2_momentum, residual)

    def _two_phase_trial(
        self,
        pressure_pa: float,
        *,
        p_up: float,
        x0: float,
        s0: float,
        v_f0: float,
        v_g0: float,
        s_f0: float,
        s_g0: float,
        cp_g: float,
        gamma: float,
        exponent: float,
    ) -> _Trial | None:
        liquid, vapor = self._sat(pressure_pa)
        s_f = float(liquid.s) * 1.0e3
        s_g = float(vapor.s) * 1.0e3
        entropy_gap = s_g - s_f
        if entropy_gap <= 0.0:
            return None
        x_e = min(1.0, max(0.0, (s0 - s_f) / entropy_gap))
        if x_e <= 0.0:
            return None
        n_factor = self.nonequilibrium_factor(x_e)
        dsf_dp = self._sat_entropy_derivative(pressure_pa)
        if x0 <= 1.0e-12:
            v_gt = float(vapor.v)
        else:
            v_gt = v_g0 * (pressure_pa / p_up) ** (-1.0 / exponent)
        inlet_entropy_gap = s_g0 - s_f0
        denominator = x0 * v_gt / (exponent * pressure_pa)
        denominator += (v_gt - v_f0) * (
            (1.0 - x0) * n_factor * dsf_dp / entropy_gap
            - x0 * cp_g * (1.0 / exponent - 1.0 / gamma)
            / (pressure_pa * inlet_entropy_gap)
        )
        if denominator <= 0.0:
            return None
        liquid_integral = (1.0 - x0) * v_f0 * (p_up - pressure_pa)
        vapor_integral = x0 * exponent / (exponent - 1.0) * (
            p_up * v_g0 - pressure_pa * v_gt
        )
        mixture_volume = (1.0 - x0) * v_f0 + x0 * v_gt
        g2_momentum = 2.0 * (liquid_integral + vapor_integral) / mixture_volume**2
        if g2_momentum <= 0.0:
            return None
        g2_hf = 1.0 / denominator
        return _Trial(
            pressure_pa,
            x_e,
            n_factor,
            g2_hf,
            g2_momentum,
            math.log(g2_hf / g2_momentum),
        )

    def _scan_and_solve(
        self, p_up: float, evaluate: Callable[[float], _Trial | None]
    ) -> tuple[_Trial, int, int, int]:
        upper = p_up * (1.0 - 1.0e-9)
        pressures = np.geomspace(self.config.pressure_floor_pa, upper, self.config.scan_points)
        valid = [state for p in pressures if (state := evaluate(float(p))) is not None]
        brackets: list[tuple[_Trial, _Trial]] = []
        for left, right in zip(valid[:-1], valid[1:]):
            if left.residual == 0.0 or left.residual * right.residual <= 0.0:
                brackets.append((left, right))
        if not brackets:
            raise RuntimeError("HF1971 pressure scan found no sign-change root")

        roots: list[tuple[_Trial, int]] = []
        for left, right in brackets:
            a, b = left, right
            midpoint = left
            for iteration in range(1, self.config.max_iterations + 1):
                midpoint = evaluate(math.sqrt(a.pressure * b.pressure))
                if midpoint is None:
                    raise RuntimeError("invalid state inside HF1971 root bracket")
                relative_width = (b.pressure - a.pressure) / midpoint.pressure
                if (
                    abs(midpoint.residual) <= self.config.residual_tolerance
                    or relative_width <= self.config.relative_pressure_tolerance
                ):
                    roots.append((midpoint, iteration))
                    break
                if a.residual * midpoint.residual <= 0.0:
                    b = midpoint
                else:
                    a = midpoint
            else:
                roots.append((midpoint, self.config.max_iterations))
        selected = max(range(len(roots)), key=lambda index: roots[index][0].pressure)
        root, iterations = roots[selected]
        return root, iterations, len(roots), selected + 1

    def solve(self, p_up: float, h_up: float) -> HF1971CoreResult:
        if not all(math.isfinite(value) for value in (p_up, h_up)):
            raise ValueError("p_up and h_up must be finite")
        if not _P_TRIPLE_PA < p_up < _P_CRITICAL_PA:
            raise ValueError("p_up is outside the implemented IAPWS97 saturation range")
        regime, x0 = self.classify_upstream(p_up, h_up)
        if regime == "VAPOR_OR_SUPERHEATED":
            raise NotImplementedError("HF1971 vapor/superheated upstream branch is not implemented")

        liquid0, vapor0 = self._sat(p_up)
        if regime == "SUBCOOLED_LIQUID":
            upstream = IAPWS97(P=p_up * 1.0e-6, h=h_up * 1.0e-3)
            s0 = float(upstream.s) * 1.0e3
            v_l0 = float(upstream.v)

            def evaluate(pressure: float) -> _Trial | None:
                return self._liquid_trial(pressure, p_up=p_up, s0=s0, v_l0=v_l0)

            branch = "HF1971_LIQUID_x0_eq_0_Eq29_simplified_plus_momentum"
        else:
            s_f0 = float(liquid0.s) * 1.0e3
            s_g0 = float(vapor0.s) * 1.0e3
            s0 = (1.0 - x0) * s_f0 + x0 * s_g0
            cp_f = float(liquid0.cp) * 1.0e3
            cp_g = float(vapor0.cp) * 1.0e3
            cv_g = float(vapor0.cv) * 1.0e3
            gamma = cp_g / cv_g
            exponent = self._polytropic_exponent(x0, cp_f, cp_g, gamma)

            def evaluate(pressure: float) -> _Trial | None:
                return self._two_phase_trial(
                    pressure,
                    p_up=p_up,
                    x0=x0,
                    s0=s0,
                    v_f0=float(liquid0.v),
                    v_g0=float(vapor0.v),
                    s_f0=s_f0,
                    s_g0=s_g0,
                    cp_g=cp_g,
                    gamma=gamma,
                    exponent=exponent,
                )

            branch = "HF1971_TWO_PHASE_Eq29_plus_Eq32_33_momentum"

        root, iterations, root_count, selected_root = self._scan_and_solve(p_up, evaluate)
        return HF1971CoreResult(
            p_up=p_up,
            h_up=h_up,
            upstream_regime=regime,
            critical_pressure=root.pressure,
            Gc_hf=math.sqrt(root.g2_hf),
            x0=x0,
            equilibrium_quality_c=root.x_e,
            nonequilibrium_factor_c=root.n_factor,
            hf_branch=branch,
            converged=abs(root.residual) <= 5.0 * self.config.residual_tolerance,
            root_residual=abs(root.residual),
            iterations=iterations,
            number_of_roots=root_count,
            selected_root=selected_root,
        )


def solve_hf1971_core(
    p_up: float, h_up: float, *, config: HF1971CoreConfig | None = None
) -> HF1971CoreResult:
    return HF1971CoreSolver(config).solve(p_up, h_up)
