"""Henry--Fauske型均相非平衡临界流参考求解器。

本程序独立于 RELAP5。水和蒸汽物性由开源 ``iapws`` 软件包中的
IAPWS-IF97 实现提供。流动路径采用均相（两相速度相同）、绝热且无摩擦的
假设；不完全闪蒸过程借鉴Henry--Fauske非平衡因子，采用下列简化关系：

    dx = N dx_E,  N = min(1, x_E / C_ne).

对于每一个试算喉部压力，质量通量由下列动量积分式计算：

    G^2 = 2 integral(v dp) / v_t^2.

使质量通量 G 达到最大值的压力即为临界压力。如果下游压力高于临界压力，
则输出该下游压力对应的非阻塞边界解。所有公开接口均采用国际单位制。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import math
from typing import Callable

import numpy as np

try:
    from iapws import IAPWS97
except ImportError as exc:  # pragma: no cover - 由安装检查覆盖
    raise ImportError(
        "hf_reference 需要开源 iapws 软件包；请按照 "
        "Resources/python/hf_reference/requirements.txt 安装依赖"
    ) from exc


@dataclass(frozen=True)
class HFConfig:
    """参考计算所用的数值参数和物理参数。"""

    nonequilibrium_constant: float = 0.14
    discharge_coefficient: float = 1.0
    pressure_floor_pa: float = 700.0
    quadrature_order: int = 48
    scan_points: int = 80
    max_iterations: int = 80
    relative_pressure_tolerance: float = 2.0e-7
    derivative_step_fraction: float = 2.0e-4

    def __post_init__(self) -> None:
        if self.nonequilibrium_constant < 0.0:
            raise ValueError("非平衡常数 nonequilibrium_constant 不能为负数")
        if not 0.0 < self.discharge_coefficient <= 2.0:
            raise ValueError("排放系数 discharge_coefficient 必须位于 (0, 2] 范围内")
        if self.pressure_floor_pa < 611.657:
            raise ValueError("最低压力 pressure_floor_pa 不能低于水的三相点压力")
        if self.quadrature_order < 8 or self.scan_points < 12:
            raise ValueError("积分阶数至少为8，压力扫描点数至少为12")


@dataclass(frozen=True)
class HFResult:
    """参考求解结果；所有有量纲数值均采用国际单位制。"""

    p_up: float
    h_up: float
    p_down: float
    diameter: float
    area: float
    critical_pressure: float
    Pc: float
    xc: float
    equilibrium_quality_c: float
    rho_m: float
    hc: float
    velocity_c: float
    Gc: float
    m_flow: float
    choked: bool
    regime: str
    nonequilibrium_factor_c: float
    energy_residual: float
    mechanical_energy_residual: float
    critical_residual: float
    iterations: int
    converged: bool

    def to_dict(self) -> dict[str, float | bool | str | int]:
        return asdict(self)

    def to_json(self, *, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)


@dataclass(frozen=True)
class _PathState:
    """某一试算压力下的流动路径内部状态。"""

    pressure: float
    equilibrium_quality: float
    quality: float
    specific_volume: float
    regime: str
    nonequilibrium_factor: float


class HenryFauskeSolver:
    """用于水/蒸汽破口泄放的Henry--Fauske型参考求解器。

    类名为保持现有接口而保留。本实现不是RELAP5或1971年原始论文完整公式的复现；
    具体差异见AP1000_test/HF_validation/Henry-Fauske方程对应审计.md。
    """

    def __init__(self, config: HFConfig | None = None) -> None:
        self.config = config or HFConfig()
        self._nodes, self._weights = np.polynomial.legendre.leggauss(
            self.config.quadrature_order
        )

    @staticmethod
    def _quality(state: IAPWS97) -> float:
        """从 IF97 物性返回的状态中，提取干度 x"""
        x = getattr(state, "x", None)
        phase = str(getattr(state, "phase", "")).lower()
        if x is not None and math.isfinite(float(x)):
            return min(1.0, max(0.0, float(x)))
        if "vap" in phase or "gas" in phase:
            return 1.0
        return 0.0

    def _flash_antiderivative(self, x_eq: float) -> float:
        """计算从0到 x_eq 的 N(x_E) dx_E 积分。"""
        x_eq = min(1.0, max(0.0, x_eq))
        c_ne = self.config.nonequilibrium_constant
        if c_ne <= 1.0e-12:
            return x_eq
        if x_eq < c_ne:
            return x_eq * x_eq / (2.0 * c_ne)
        return x_eq - 0.5 * c_ne

    def _nonequilibrium_factor(self, x_eq: float) -> float:
        """Henry-Fauske 的非平衡因子N"""
        c_ne = self.config.nonequilibrium_constant
        if c_ne <= 1.0e-12:
            return 1.0
        return min(1.0, max(0.0, x_eq / c_ne))

    def _make_path_state_function(
        self, p_up: float, h_up: float
    ) -> tuple[Callable[[float], _PathState], float]:
        upstream = IAPWS97(P=p_up * 1.0e-6, h=h_up * 1.0e-3)
        s_up = upstream.s
        x_up = self._quality(upstream)
        phase_up = str(getattr(upstream, "phase", "")).lower()
        upstream_is_vapor = x_up >= 1.0 - 1.0e-10 and (
            "vap" in phase_up or "gas" in phase_up or h_up > 2.0e6
        )
        f0 = self._flash_antiderivative(x_up)

        def state_at(pressure_pa: float) -> _PathState:
            p_mpa = pressure_pa * 1.0e-6
            equilibrium = IAPWS97(P=p_mpa, s=s_up)
            x_eq = self._quality(equilibrium)

            if upstream_is_vapor:
                # 从饱和蒸汽侧膨胀时，等熵平衡态可能落入湿蒸汽区。
                # Henry--Fauske闪蒸关系只描述液体汽化，不能在入口干度从
                # 1的左侧极限到纯蒸汽分支时突然引入平衡凝结。若等熵参考态
                # 位于两相区，保持实际干度为1并采用同压饱和蒸汽比容；若参考
                # 态本身是单相蒸汽，则直接采用IF97给出的单相蒸汽比容。
                if x_eq < 1.0 - 1.0e-10:
                    vapor_volume = float(IAPWS97(P=p_mpa, x=1).v)
                else:
                    vapor_volume = float(equilibrium.v)
                return _PathState(
                    pressure_pa,
                    1.0,
                    1.0,
                    vapor_volume,
                    "vapor",
                    1.0,
                )

            if x_eq <= 1.0e-10:
                return _PathState(
                    pressure_pa,
                    0.0,
                    0.0,
                    float(equilibrium.v),
                    "subcooled_liquid",
                    0.0,
                )

            x_actual = x_up + self._flash_antiderivative(x_eq) - f0
            x_actual = min(1.0, max(x_up, x_actual))
            saturated_liquid = IAPWS97(P=p_mpa, x=0)
            saturated_vapor = IAPWS97(P=p_mpa, x=1)
            v_mix = (1.0 - x_actual) * saturated_liquid.v + x_actual * saturated_vapor.v
            regime = "flashing_two_phase" if x_up <= 1.0e-10 else "two_phase"
            return _PathState(
                pressure_pa,
                x_eq,
                x_actual,
                float(v_mix),
                regime,
                self._nonequilibrium_factor(x_eq),
            )

        return state_at, x_up

    def _momentum_integral(
        self, p_throat: float, p_up: float, state_at: Callable[[float], _PathState]
    ) -> float:
        if p_throat >= p_up:
            return 0.0
        # 采用对数压力坐标下的高斯-勒让德积分；令 p=exp(y)，则 dp=p dy。
        y0, y1 = math.log(p_throat), math.log(p_up)
        half = 0.5 * (y1 - y0)
        center = 0.5 * (y1 + y0)
        total = 0.0
        for node, weight in zip(self._nodes, self._weights):
            y = center + half * float(node)
            pressure = math.exp(y)
            total += float(weight) * state_at(pressure).specific_volume * pressure
        return half * total

    def _mass_flux_ideal(
        self, pressure: float, p_up: float, state_at: Callable[[float], _PathState]
    ) -> tuple[float, _PathState, float]:
        throat = state_at(pressure)
        integral = self._momentum_integral(pressure, p_up, state_at)
        if integral <= 0.0 or throat.specific_volume <= 0.0:
            return 0.0, throat, integral
        flux = math.sqrt(2.0 * integral) / throat.specific_volume
        return flux, throat, integral

    def _golden_max(
        self, function: Callable[[float], float], left: float, right: float
    ) -> tuple[float, float, int, bool]:
        ratio = 0.5 * (math.sqrt(5.0) - 1.0)
        c = right - ratio * (right - left)
        d = left + ratio * (right - left)
        fc, fd = function(c), function(d)
        converged = False
        iterations = 0
        for iterations in range(1, self.config.max_iterations + 1):
            if right - left <= self.config.relative_pressure_tolerance * max(c, d, 1.0):
                converged = True
                break
            if fc > fd:
                right, d, fd = d, c, fc
                c = right - ratio * (right - left)
                fc = function(c)
            else:
                left, c, fc = c, d, fd
                d = left + ratio * (right - left)
                fd = function(d)
        pressure = c if fc >= fd else d
        return pressure, max(fc, fd), iterations, converged

    def solve(self, p_up: float, h_up: float, p_down: float, diameter: float) -> HFResult:
        """求解一个给定的破口泄放状态。

        输入依次为上游绝对压力 [Pa]、上游比焓 [J/kg]、下游绝对压力 [Pa]
        和圆形破口直径 [m]。
        """
        values = (p_up, h_up, p_down, diameter)
        if not all(math.isfinite(v) for v in values):
            raise ValueError("所有输入都必须是有限数值")
        if p_up <= self.config.pressure_floor_pa:
            raise ValueError("上游压力 p_up 低于 IF97 支持的压力范围")
        if not 0.0 < p_down < p_up:
            raise ValueError("下游压力必须满足 0 < p_down < p_up")
        if diameter <= 0.0:
            raise ValueError("破口直径 diameter 必须大于0")

        # 进入临界压力搜索前，先检查上游热力状态是否可由 IF97 正常计算。
        IAPWS97(P=p_up * 1.0e-6, h=h_up * 1.0e-3)
        state_at, _ = self._make_path_state_function(p_up, h_up)
        lower = max(self.config.pressure_floor_pa, 0.0001 * p_up)
        upper = p_up * (1.0 - 1.0e-8)

        scan = np.geomspace(lower, upper, self.config.scan_points)
        scan_flux = np.array(
            [self._mass_flux_ideal(float(p), p_up, state_at)[0] for p in scan]
        )
        peak = int(np.argmax(scan_flux))
        left = float(scan[max(0, peak - 1)])
        right = float(scan[min(len(scan) - 1, peak + 1)])

        def objective(pressure: float) -> float:
            return self._mass_flux_ideal(pressure, p_up, state_at)[0]

        p_critical, _, iterations, converged = self._golden_max(objective, left, right)
        choked = p_down <= p_critical
        p_exit = p_critical if choked else p_down
        ideal_flux, throat, integral = self._mass_flux_ideal(p_exit, p_up, state_at)
        flux = self.config.discharge_coefficient * ideal_flux
        area = math.pi * diameter * diameter / 4.0

        step = max(10.0, self.config.derivative_step_fraction * p_exit)
        p_lo = max(lower, p_exit - step)
        p_hi = min(upper, p_exit + step)
        if p_hi > p_lo:
            derivative = (objective(p_hi) - objective(p_lo)) / (p_hi - p_lo)
            critical_residual = abs(derivative) * p_exit / max(ideal_flux, 1.0)
        else:
            critical_residual = math.inf
        mechanical_residual = 0.5 * (ideal_flux * throat.specific_volume) ** 2 - integral
        velocity_c = ideal_flux * throat.specific_volume
        # 对于热力非平衡喉部，hc 是由绝热能量平衡得到的流体总体静焓。
        # 不能直接使用 (Pc, xc) 对应的平衡饱和混合物焓替代该数值。
        h_c = h_up - 0.5 * velocity_c * velocity_c
        energy_residual = h_up - h_c - 0.5 * velocity_c * velocity_c

        return HFResult(
            p_up=p_up,
            h_up=h_up,
            p_down=p_down,
            diameter=diameter,
            area=area,
            critical_pressure=p_critical,
            Pc=p_exit,
            xc=throat.quality,
            equilibrium_quality_c=throat.equilibrium_quality,
            rho_m=1.0 / throat.specific_volume,
            hc=h_c,
            velocity_c=velocity_c,
            Gc=flux,
            m_flow=flux * area,
            choked=choked,
            regime=throat.regime,
            nonequilibrium_factor_c=throat.nonequilibrium_factor,
            energy_residual=energy_residual,
            mechanical_energy_residual=mechanical_residual,
            critical_residual=critical_residual,
            iterations=iterations,
            converged=converged,
        )


def solve_hf(
    p_up: float,
    h_up: float,
    p_down: float,
    diameter: float,
    *,
    config: HFConfig | None = None,
) -> HFResult:
    """HenryFauskeSolver.solve 的便捷函数式接口。"""
    return HenryFauskeSolver(config).solve(p_up, h_up, p_down, diameter)
