"""Kim (2015) extended Henry--Fauske 的几何盲诊断实现。

液体动量式中的印刷符号 ``S_t`` 未在 Kim (2015) 或 An et al. (2020)
定义。严格模式因此故意拒绝运行；诊断模式把该无量纲量解释为实际喉部品质
``x_t``。长度和 L/D 不属于本模块接口，直径只用于面积与质量流量。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math

import numpy as np
from iapws import IAPWS97


STRICT_REPRODUCTION = False
_P_TRIPLE = 611.657
_P_CRITICAL = 22.064e6


@dataclass(frozen=True)
class Kim2015Config:
    contraction_coefficient: float = 1.0
    discharge_coefficient: float = 1.0
    pressure_floor_pa: float = 700.0
    scan_points: int = 240
    max_iterations: int = 120
    relative_pressure_tolerance: float = 2.0e-7
    residual_tolerance: float = 2.0e-7
    derivative_step_fraction: float = 1.0e-4
    near_saturation_enthalpy_tolerance: float = 100.0
    strict_mode: bool = False

    def __post_init__(self) -> None:
        if self.strict_mode:
            raise RuntimeError(
                "Kim 2015 Eq. A7 的 S_t 尚无可核验原始定义，严格复现模式不可用"
            )
        if self.contraction_coefficient <= 0.0:
            raise ValueError("contraction coefficient C 必须大于0")
        if self.discharge_coefficient <= 0.0:
            raise ValueError("discharge coefficient Cd 必须大于0")
        if self.scan_points < 40 or self.max_iterations < 20:
            raise ValueError("压力扫描或迭代点数过少")


@dataclass(frozen=True)
class Kim2015Result:
    regime: str
    p_up: float
    h_up: float
    p_down: float
    Pc: float
    Pc_over_P0: float
    x0: float
    xE_c: float
    xc: float
    N_c: float
    Gc_ideal: float
    Gc: float
    diameter: float
    area: float
    m_flow: float
    contraction_coefficient: float
    discharge_coefficient: float
    root_residual: float
    iterations: int
    converged: bool
    number_of_roots: int
    selected_root: int
    formula_branch: str
    strict_reproduction: bool
    source_assumptions: str

    @property
    def critical_pressure(self) -> float:
        return self.Pc

    def to_dict(self) -> dict[str, float | int | bool | str]:
        return asdict(self)


@dataclass(frozen=True)
class _Trial:
    pressure: float
    xE: float
    x: float
    N: float
    g2_hf: float
    g2_momentum: float
    residual: float


class Kim2015ExtendedHFSolver:
    """按 Kim/An 两分支公式求解；当前仅提供带标记的诊断模式。"""

    def __init__(self, config: Kim2015Config | None = None) -> None:
        self.config = config or Kim2015Config()

    @staticmethod
    def liquid_nonequilibrium_factor(x_e: float) -> float:
        return min(1.0, max(0.0, 20.0 * x_e))

    @staticmethod
    def two_phase_nonequilibrium_factor(x_e: float) -> float:
        return min(1.0, max(0.0, x_e / 0.14))

    @staticmethod
    def _flash_integral(x_e: float, threshold: float) -> float:
        x_e = min(1.0, max(0.0, x_e))
        if x_e < threshold:
            return x_e * x_e / (2.0 * threshold)
        return x_e - 0.5 * threshold

    @staticmethod
    def _sat(pressure_pa: float) -> tuple[IAPWS97, IAPWS97]:
        p_mpa = pressure_pa * 1.0e-6
        return IAPWS97(P=p_mpa, x=0), IAPWS97(P=p_mpa, x=1)

    def _sat_entropy_derivatives(self, pressure_pa: float) -> tuple[float, float]:
        step = max(10.0, self.config.derivative_step_fraction * pressure_pa)
        low = max(self.config.pressure_floor_pa, pressure_pa - step)
        high = min(_P_CRITICAL * (1.0 - 1.0e-9), pressure_pa + step)
        lf, lg = self._sat(low)
        hf, hg = self._sat(high)
        scale = 1.0e3 / (high - low)
        return (float(hf.s - lf.s) * scale, float(hg.s - lg.s) * scale)

    @staticmethod
    def _polytropic_exponent(x0: float, cp_f: float, cp_g: float, gamma: float) -> float:
        ratio = (1.0 - x0) * cp_f / cp_g
        return (ratio + 1.0) / (ratio + 1.0 / gamma)

    def classify_inlet(self, p_up: float, h_up: float) -> tuple[str, float]:
        liquid, vapor = self._sat(p_up)
        hf = float(liquid.h) * 1.0e3
        hg = float(vapor.h) * 1.0e3
        tol = self.config.near_saturation_enthalpy_tolerance
        x0 = (h_up - hf) / (hg - hf)
        if h_up < hf - tol:
            return "subcooled_liquid", x0
        if abs(h_up - hf) <= tol:
            return "near_saturated_liquid", max(0.0, x0)
        if h_up <= hg + tol:
            return "two_phase", min(1.0, max(0.0, x0))
        return "vapor", x0

    def _liquid_trial(
        self, pressure: float, *, p_up: float, s0: float, vf0: float,
        vg0: float, gamma: float
    ) -> _Trial | None:
        sf, sg = self._sat(pressure)
        sf_si, sg_si = float(sf.s) * 1.0e3, float(sg.s) * 1.0e3
        gap = sg_si - sf_si
        if gap <= 0.0:
            return None
        x_e = (s0 - sf_si) / gap
        if x_e <= 0.0:
            return None
        x_e = min(1.0, x_e)
        nfac = self.liquid_nonequilibrium_factor(x_e)
        dsf_dp, dsg_dp = self._sat_entropy_derivatives(pressure)
        dx_e_dp = -((1.0 - x_e) * dsf_dp + x_e * dsg_dp) / gap
        x = self._flash_integral(x_e, 0.05)
        vgt = vg0 * (pressure / p_up) ** (-1.0 / gamma)
        denom = x * vgt / pressure - (vgt - vf0) * nfac * dx_e_dp
        momentum_denom = (
            vf0 / (2.0 * self.config.contraction_coefficient**2)
            + x * (vgt - vf0)
        )
        if denom <= 0.0 or momentum_denom <= 0.0:
            return None
        g2_hf = 1.0 / denom
        g2_m = (p_up - pressure) / momentum_denom
        if g2_m <= 0.0:
            return None
        return _Trial(pressure, x_e, x, nfac, g2_hf, g2_m, math.log(g2_m / g2_hf))

    def _two_phase_trial(
        self, pressure: float, *, p_up: float, x0: float, s0: float,
        vf0: float, vg0: float, sf0: float, sg0: float, cp_g: float,
        gamma: float, exponent: float
    ) -> _Trial | None:
        sf, sg = self._sat(pressure)
        sf_si, sg_si = float(sf.s) * 1.0e3, float(sg.s) * 1.0e3
        gap = sg_si - sf_si
        if gap <= 0.0:
            return None
        x_e = min(1.0, max(0.0, (s0 - sf_si) / gap))
        if x_e <= 0.0:
            return None
        nfac = self.two_phase_nonequilibrium_factor(x_e)
        dsf_dp, _ = self._sat_entropy_derivatives(pressure)
        vgt = vg0 * (pressure / p_up) ** (-1.0 / exponent)
        inlet_entropy_gap = sg0 - sf0
        denom = x0 * vgt / (exponent * pressure)
        denom += (vgt - vf0) * (
            (1.0 - x0) * nfac * dsf_dp / gap
            - x0 * cp_g * (1.0 / exponent - 1.0 / gamma)
            / (pressure * inlet_entropy_gap)
        )
        if denom <= 0.0:
            return None
        liquid_term = (1.0 - x0) * vf0 * (p_up - pressure)
        vapor_term = x0 * exponent / (exponent - 1.0) * (
            p_up * vg0 - pressure * vgt
        )
        mix_v = (1.0 - x0) * vf0 + x0 * vgt
        g2_m = 2.0 * (liquid_term + vapor_term) / (mix_v * mix_v)
        if g2_m <= 0.0:
            return None
        x = min(1.0, max(x0, x0 + self._flash_integral(x_e, 0.14) - self._flash_integral(x0, 0.14)))
        g2_hf = 1.0 / denom
        return _Trial(pressure, x_e, x, nfac, g2_hf, g2_m, math.log(g2_m / g2_hf))

    def _roots(self, trial_function, p_up: float) -> tuple[list[_Trial], list[int]]:
        upper = p_up * (1.0 - 1.0e-9)
        pressures = np.geomspace(self.config.pressure_floor_pa, upper, self.config.scan_points)
        valid = [state for p in pressures if (state := trial_function(float(p))) is not None]
        brackets: list[tuple[_Trial, _Trial]] = []
        for left, right in zip(valid[:-1], valid[1:]):
            if left.residual == 0.0 or left.residual * right.residual <= 0.0:
                brackets.append((left, right))
        roots: list[_Trial] = []
        iterations: list[int] = []
        for left, right in brackets:
            a, b = left, right
            for iteration in range(1, self.config.max_iterations + 1):
                mid = trial_function(math.sqrt(a.pressure * b.pressure))
                if mid is None:
                    break
                if abs(mid.residual) <= self.config.residual_tolerance or (
                    (b.pressure - a.pressure) / mid.pressure
                    <= self.config.relative_pressure_tolerance
                ):
                    roots.append(mid)
                    iterations.append(iteration)
                    break
                if a.residual * mid.residual <= 0.0:
                    b = mid
                else:
                    a = mid
            else:
                roots.append(mid)
                iterations.append(self.config.max_iterations)
        return roots, iterations

    def solve(self, p_up: float, h_up: float, p_down: float, diameter: float) -> Kim2015Result:
        values = (p_up, h_up, p_down, diameter)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("所有输入必须为有限数")
        if not _P_TRIPLE < p_up < _P_CRITICAL or not 0.0 < p_down < p_up:
            raise ValueError("压力超出 IAPWS97/HF 求解范围")
        if diameter <= 0.0:
            raise ValueError("diameter 必须大于0")

        regime, x0_raw = self.classify_inlet(p_up, h_up)
        if regime == "vapor":
            raise ValueError("Kim 2015 本实验未实现过热蒸汽入口")
        liquid0, vapor0 = self._sat(p_up)
        vf0, vg0 = float(liquid0.v), float(vapor0.v)
        sf0, sg0 = float(liquid0.s) * 1.0e3, float(vapor0.s) * 1.0e3
        cp_g, cv_g = float(vapor0.cp) * 1.0e3, float(vapor0.cv) * 1.0e3
        gamma = cp_g / cv_g

        if regime in {"subcooled_liquid", "near_saturated_liquid"}:
            upstream = IAPWS97(P=p_up * 1.0e-6, h=h_up * 1.0e-3)
            s0 = float(upstream.s) * 1.0e3
            def evaluate(p: float) -> _Trial | None:
                return self._liquid_trial(p, p_up=p_up, s0=s0, vf0=float(upstream.v), vg0=vg0, gamma=gamma)
            branch = "Kim2015_liquid_Eq7_Eq8_Eq9_diagnostic_St_eq_xt"
            x0 = 0.0
        else:
            x0 = min(1.0, max(0.0, x0_raw))
            s0 = (1.0 - x0) * sf0 + x0 * sg0
            exponent = self._polytropic_exponent(
                x0, float(liquid0.cp) * 1.0e3, cp_g, gamma
            )
            def evaluate(p: float) -> _Trial | None:
                return self._two_phase_trial(
                    p, p_up=p_up, x0=x0, s0=s0, vf0=vf0, vg0=vg0,
                    sf0=sf0, sg0=sg0, cp_g=cp_g, gamma=gamma, exponent=exponent
                )
            branch = "Kim2015_two_phase_Eq3_Eq4"

        roots, root_iterations = self._roots(evaluate, p_up)
        if not roots:
            raise RuntimeError("压力扫描未找到 Kim 2015 方程的符号变化根")
        selected_index = max(range(len(roots)), key=lambda i: roots[i].pressure)
        root = roots[selected_index]
        g_ideal = math.sqrt(root.g2_hf)
        g = self.config.discharge_coefficient * g_ideal
        area = math.pi * diameter * diameter / 4.0
        return Kim2015Result(
            regime=regime, p_up=p_up, h_up=h_up, p_down=p_down,
            Pc=root.pressure, Pc_over_P0=root.pressure / p_up, x0=x0,
            xE_c=root.xE, xc=root.x, N_c=root.N, Gc_ideal=g_ideal, Gc=g,
            diameter=diameter, area=area, m_flow=g * area,
            contraction_coefficient=self.config.contraction_coefficient,
            discharge_coefficient=self.config.discharge_coefficient,
            root_residual=abs(root.residual), iterations=root_iterations[selected_index],
            converged=abs(root.residual) <= 5.0 * self.config.residual_tolerance,
            number_of_roots=len(roots), selected_root=selected_index + 1,
            formula_branch=branch, strict_reproduction=STRICT_REPRODUCTION,
            source_assumptions=(
                "Diagnostic only: undefined dimensionless S_t in Kim/An Eq.A7 is interpreted as x_t; "
                "C=1.0 and Cd=1.0 are uncalibrated nominal values."
            ),
        )


def solve_kim2015(p_up: float, h_up: float, p_down: float, diameter: float,
                  *, config: Kim2015Config | None = None) -> Kim2015Result:
    return Kim2015ExtendedHFSolver(config).solve(p_up, h_up, p_down, diameter)
