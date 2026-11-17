"""依据公开资料实现的 RELAP5 Henry--Fauske 临界流分支。

本模块与 :mod:`hf_reference.solver` 中原有的压力路径模型相互独立。这里实现
NUREG/IA-0457 式(5)以及 RELAP5 使用的非平衡关系

    N = min(1, x_eq,t / CNE)

并用入口液体冻结能量关系确定临界压力。此外，本模块还实现 NUREG/IA-0457
式(4)的一般饱和两相入口分支。两相分支采用 Henry--Fauske 的冻结入口干度、
液体不可压缩和蒸汽多变膨胀假设，并与停滞点到喉部的动量积分式联立求解。

当前一般分支接受饱和液体、饱和两相混合物和饱和蒸汽入口，不把过热蒸汽、
非临界孔口流动或有限长度管道摩阻误称为 Henry--Fauske 一般式的一部分。

所有公开接口均采用国际单位制。
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import math

import numpy as np

try:
    from iapws import IAPWS97
except ImportError as exc:  # pragma: no cover - 由安装环境决定
    raise ImportError(
        "relap_hf 需要开源 iapws 软件包；请安装 requirements.txt 中的依赖"
    ) from exc


_WATER_TRIPLE_PRESSURE_PA = 611.657
_WATER_CRITICAL_PRESSURE_PA = 22.064e6


@dataclass(frozen=True)
class RELAPHFConfig:
    """RELAP5 公开 Henry--Fauske 分支的配置。

    ``nonequilibrium_constant`` 用于过冷吹放；
    ``two_phase_nonequilibrium_constant`` 用于饱和/两相吹放。两者默认都采用
    RELAP5 的 ``CNE=0.14``，从而保证入口状态跨越饱和线时不会仅因经验参数
    改变而产生流量台阶。NUREG/IA-0186 针对饱和吹放给出的 ``CNE=0.01``
    是特定试验/流态的推荐校准值，需要显式指定，不是瞬态中的自动切换值。
    """

    nonequilibrium_constant: float = 0.14
    two_phase_nonequilibrium_constant: float = 0.14
    discharge_coefficient: float = 1.0
    pressure_floor_pa: float = 700.0
    scan_points: int = 180
    max_iterations: int = 100
    relative_pressure_tolerance: float = 2.0e-7
    derivative_step_fraction: float = 1.0e-4
    saturation_enthalpy_margin: float = 10.0

    def __post_init__(self) -> None:
        if self.nonequilibrium_constant <= 0.0:
            raise ValueError("CNE 必须大于 0")
        if self.two_phase_nonequilibrium_constant <= 0.0:
            raise ValueError("两相 CNE 必须大于 0")
        if not 0.0 < self.discharge_coefficient <= 2.0:
            raise ValueError("排放系数 Cd 必须位于 (0, 2] 范围内")
        if self.pressure_floor_pa < _WATER_TRIPLE_PRESSURE_PA:
            raise ValueError("最低压力不能低于水的三相点压力")
        if self.scan_points < 30:
            raise ValueError("压力扫描点数至少为 30")
        if self.max_iterations < 20:
            raise ValueError("最大迭代次数至少为 20")
        if not 1.0e-7 <= self.derivative_step_fraction <= 1.0e-2:
            raise ValueError("饱和物性导数相对步长应位于 [1e-7, 1e-2]")


@dataclass(frozen=True)
class RELAPHFSubcooledResult:
    """过冷入口 Henry--Fauske 临界流计算结果。

    ``Gc`` 和 ``m_flow`` 表示临界流容量。当 ``choked`` 为 ``False`` 时，实际
    流量必须由另外的非阻塞喷口模型计算，不能直接把这里的临界容量当作实际值。
    """

    p_up: float
    h_up: float
    p_down: float
    diameter: float
    area: float
    critical_pressure: float
    equilibrium_quality_c: float
    nonequilibrium_factor_c: float
    dsf_dp_c: float
    Gc_ideal: float
    Gc: float
    m_flow: float
    choked: bool
    critical_residual: float
    iterations: int
    converged: bool
    model: str = "RELAP5_public_HF_subcooled"

    def to_dict(self) -> dict[str, float | bool | str | int]:
        return asdict(self)

    def to_json(self, *, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)


@dataclass(frozen=True)
class RELAPHFTwoPhaseResult:
    """饱和两相入口 Henry--Fauske 一般式的计算结果。"""

    p_up: float
    h_up: float
    p_down: float
    diameter: float
    area: float
    inlet_quality: float
    critical_pressure: float
    equilibrium_quality_c: float
    nonequilibrium_factor_c: float
    nonequilibrium_constant_used: float
    polytropic_exponent: float
    vapor_heat_capacity_ratio: float
    vapor_specific_volume_c: float
    dsf_dp_c: float
    Gc_ideal: float
    Gc: float
    m_flow: float
    choked: bool
    critical_residual: float
    iterations: int
    converged: bool
    model: str = "RELAP5_public_HF_general_two_phase"

    def to_dict(self) -> dict[str, float | bool | str | int]:
        return asdict(self)

    def to_json(self, *, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)


@dataclass(frozen=True)
class _TrialState:
    pressure: float
    equilibrium_quality: float
    nonequilibrium_factor: float
    dsf_dp: float
    g2_hf: float
    g2_energy: float
    residual: float


@dataclass(frozen=True)
class _TwoPhaseTrialState:
    pressure: float
    equilibrium_quality: float
    nonequilibrium_factor: float
    vapor_specific_volume: float
    dsf_dp: float
    g2_hf: float
    g2_momentum: float
    residual: float


class RELAPHenryFauskeSubcooledSolver:
    """求解 RELAP5 公开 Henry--Fauske 过冷液体入口分支。

    对试算喉部压力 ``Pt``，式(5)写为：

        G_HF^2 = 1 / ((vg - vl0) * N/(sg - sf) * dsf/dP)

    对入口质量含汽率 ``x0=0``，冻结入口质量的能量关系化为：

        G_E^2 = 2 * (P0 - Pt) / vl0

    临界压力由 ``G_HF^2 = G_E^2`` 确定。排放系数只在求得理想临界质量
    通量后作为整体乘数施加，不参与临界压力求解。
    """

    def __init__(self, config: RELAPHFConfig | None = None) -> None:
        self.config = config or RELAPHFConfig()

    @staticmethod
    def _saturation_properties(pressure_pa: float) -> tuple[float, float, float, float]:
        """返回饱和液体/蒸汽的比容和比熵，单位分别为 m3/kg、J/(kg K)。"""
        p_mpa = pressure_pa * 1.0e-6
        liquid = IAPWS97(P=p_mpa, x=0)
        vapor = IAPWS97(P=p_mpa, x=1)
        return (
            float(liquid.v),
            float(vapor.v),
            float(liquid.s) * 1.0e3,
            float(vapor.s) * 1.0e3,
        )

    def _saturated_liquid_entropy_derivative(self, pressure_pa: float) -> float:
        """用受边界保护的中心差分计算饱和液体熵对压力的导数。"""
        relative_step = self.config.derivative_step_fraction
        step = max(10.0, relative_step * pressure_pa)
        lower = max(self.config.pressure_floor_pa, pressure_pa - step)
        upper = min(
            _WATER_CRITICAL_PRESSURE_PA * (1.0 - 1.0e-9),
            pressure_pa + step,
        )
        if not upper > lower:
            raise ValueError("无法在当前压力计算饱和液体熵导数")
        sf_lower = float(IAPWS97(P=lower * 1.0e-6, x=0).s) * 1.0e3
        sf_upper = float(IAPWS97(P=upper * 1.0e-6, x=0).s) * 1.0e3
        return (sf_upper - sf_lower) / (upper - lower)

    def _trial_state(
        self,
        pressure_pa: float,
        *,
        p_up: float,
        s_up: float,
        v_l0: float,
    ) -> _TrialState | None:
        """计算某一试算喉部压力对应的 HF 与能量关系。"""
        _, v_g, s_f, s_g = self._saturation_properties(pressure_pa)
        entropy_gap = s_g - s_f
        if entropy_gap <= 0.0:
            return None

        # 等熵降压到喉部压力时，对应的平衡质量含汽率。
        x_equilibrium = (s_up - s_f) / entropy_gap
        if x_equilibrium <= 0.0:
            # 尚未进入可能发生闪蒸的压力范围，HF 过冷临界式没有有限值。
            return None
        x_equilibrium = min(1.0, x_equilibrium)
        factor = min(1.0, x_equilibrium / self.config.nonequilibrium_constant)
        dsf_dp = self._saturated_liquid_entropy_derivative(pressure_pa)

        denominator = (v_g - v_l0) * factor / entropy_gap * dsf_dp
        if denominator <= 0.0 or not math.isfinite(denominator):
            return None

        g2_hf = 1.0 / denominator
        g2_energy = 2.0 * (p_up - pressure_pa) / v_l0
        if g2_energy <= 0.0:
            return None

        # 对数残差比直接相减更适合跨越多个数量级的正数方程。
        residual = math.log(g2_energy / g2_hf)
        return _TrialState(
            pressure=pressure_pa,
            equilibrium_quality=x_equilibrium,
            nonequilibrium_factor=factor,
            dsf_dp=dsf_dp,
            g2_hf=g2_hf,
            g2_energy=g2_energy,
            residual=residual,
        )

    def _find_bracket(
        self,
        *,
        p_up: float,
        s_up: float,
        v_l0: float,
    ) -> tuple[_TrialState, _TrialState]:
        lower = self.config.pressure_floor_pa
        upper_limit = min(
            p_up * (1.0 - 1.0e-9),
            _WATER_CRITICAL_PRESSURE_PA * 0.999999,
        )

        # 先求 sf(P)=s0 对应的闪蒸起始压力。临界根通常靠近该压力；若只在从
        # 三相点到上游压力的宽广区间作普通对数扫描，很容易漏掉这个窄区间。
        onset_low = lower
        onset_high = upper_limit
        sf_low = self._saturation_properties(onset_low)[2]
        sf_high = self._saturation_properties(onset_high)[2]
        if not sf_low < s_up < sf_high:
            raise RuntimeError("入口熵不在可求取闪蒸起始压力的饱和液体熵范围内")
        for _ in range(self.config.max_iterations):
            onset_mid = math.sqrt(onset_low * onset_high)
            sf_mid = self._saturation_properties(onset_mid)[2]
            if sf_mid < s_up:
                onset_low = onset_mid
            else:
                onset_high = onset_mid
            if (onset_high - onset_low) / onset_mid <= 1.0e-10:
                break
        upper = onset_high * (1.0 - 1.0e-10)

        pressures = np.geomspace(lower, upper, self.config.scan_points)
        valid: list[_TrialState] = []
        for pressure in pressures:
            state = self._trial_state(
                float(pressure), p_up=p_up, s_up=s_up, v_l0=v_l0
            )
            if state is not None and math.isfinite(state.residual):
                valid.append(state)

        candidates: list[tuple[_TrialState, _TrialState]] = []
        for left, right in zip(valid[:-1], valid[1:]):
            if left.residual == 0.0:
                return left, left
            if left.residual * right.residual <= 0.0:
                candidates.append((left, right))

        if not candidates:
            raise RuntimeError(
                "未找到 Henry--Fauske 临界压力根；请检查入口状态、CNE 或压力范围"
            )

        # 若存在多个数值交点，临界流动首先出现在最高压力交点。
        return max(candidates, key=lambda pair: pair[1].pressure)

    def _solve_root(
        self,
        left: _TrialState,
        right: _TrialState,
        *,
        p_up: float,
        s_up: float,
        v_l0: float,
    ) -> tuple[_TrialState, int, bool]:
        if left.pressure == right.pressure:
            return left, 0, True

        a, b = left, right
        for iteration in range(1, self.config.max_iterations + 1):
            # 压力采用几何中点，低压跨度较大时比算术中点更均匀。
            midpoint_pressure = math.sqrt(a.pressure * b.pressure)
            midpoint = self._trial_state(
                midpoint_pressure, p_up=p_up, s_up=s_up, v_l0=v_l0
            )
            if midpoint is None:
                raise RuntimeError("临界压力求解过程中出现无效热力状态")

            pressure_error = (b.pressure - a.pressure) / max(midpoint.pressure, 1.0)
            if (
                abs(midpoint.residual) <= 1.0e-10
                or pressure_error <= self.config.relative_pressure_tolerance
            ):
                return midpoint, iteration, True

            if a.residual * midpoint.residual <= 0.0:
                b = midpoint
            else:
                a = midpoint

        midpoint_pressure = math.sqrt(a.pressure * b.pressure)
        midpoint = self._trial_state(
            midpoint_pressure, p_up=p_up, s_up=s_up, v_l0=v_l0
        )
        if midpoint is None:  # pragma: no cover - 已由有效区间保护
            raise RuntimeError("临界压力迭代结束时状态无效")
        return midpoint, self.config.max_iterations, False

    def solve(
        self,
        p_up: float,
        h_up: float,
        p_down: float,
        diameter: float,
    ) -> RELAPHFSubcooledResult:
        """计算过冷液体入口的临界质量通量及破口临界流容量。

        参数依次为上游绝对压力 Pa、上游比焓 J/kg、下游绝对压力 Pa 和圆形
        破口直径 m。若 ``p_down > critical_pressure``，返回的 ``Gc`` 仍是临界
        容量而不是实际非阻塞流量，同时 ``choked`` 为 ``False``。
        """
        values = (p_up, h_up, p_down, diameter)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("所有输入必须是有限数值")
        if not self.config.pressure_floor_pa < p_up < _WATER_CRITICAL_PRESSURE_PA:
            raise ValueError("上游压力必须位于水三相点以上且低于临界压力")
        if not 0.0 < p_down < p_up:
            raise ValueError("下游压力必须满足 0 < p_down < p_up")
        if diameter <= 0.0:
            raise ValueError("破口直径必须大于 0")

        upstream = IAPWS97(P=p_up * 1.0e-6, h=h_up * 1.0e-3)
        saturated_liquid = IAPWS97(P=p_up * 1.0e-6, x=0)
        h_saturated_liquid = float(saturated_liquid.h) * 1.0e3
        if h_up >= h_saturated_liquid - self.config.saturation_enthalpy_margin:
            raise ValueError(
                "当前 RELAP5/HF 新分支只实现过冷液体入口；两相或蒸汽入口请继续使用旧基线求解器"
            )

        s_up = float(upstream.s) * 1.0e3
        v_l0 = float(upstream.v)
        left, right = self._find_bracket(p_up=p_up, s_up=s_up, v_l0=v_l0)
        critical, iterations, converged = self._solve_root(
            left, right, p_up=p_up, s_up=s_up, v_l0=v_l0
        )

        g_ideal = math.sqrt(critical.g2_hf)
        g_actual = self.config.discharge_coefficient * g_ideal
        area = math.pi * diameter * diameter / 4.0
        relative_residual = abs(critical.g2_energy - critical.g2_hf) / max(
            0.5 * (critical.g2_energy + critical.g2_hf), 1.0
        )

        return RELAPHFSubcooledResult(
            p_up=p_up,
            h_up=h_up,
            p_down=p_down,
            diameter=diameter,
            area=area,
            critical_pressure=critical.pressure,
            equilibrium_quality_c=critical.equilibrium_quality,
            nonequilibrium_factor_c=critical.nonequilibrium_factor,
            dsf_dp_c=critical.dsf_dp,
            Gc_ideal=g_ideal,
            Gc=g_actual,
            m_flow=g_actual * area,
            choked=p_down <= critical.pressure,
            critical_residual=relative_residual,
            iterations=iterations,
            converged=converged,
        )


def solve_relap_hf_subcooled(
    p_up: float,
    h_up: float,
    p_down: float,
    diameter: float,
    *,
    config: RELAPHFConfig | None = None,
) -> RELAPHFSubcooledResult:
    """``RELAPHenryFauskeSubcooledSolver.solve`` 的便捷函数接口。"""
    return RELAPHenryFauskeSubcooledSolver(config).solve(
        p_up, h_up, p_down, diameter
    )


class RELAPHenryFauskeTwoPhaseSolver:
    """求解 NUREG/IA-0457 式(4)的饱和两相入口分支。

    对给定入口干度 ``x0`` 和试算喉部压力 ``Pt``，一般式写为：

    ``G_HF^2 = 1 / D_HF``

    其中 ``D_HF`` 包含入口蒸汽压缩项、液体闪蒸项和蒸汽熵修正项。蒸汽多变
    指数采用 Tangren 热平衡表达式：

    ``eta = ((1-x0)*cpl/cpv + 1) / ((1-x0)*cpl/cpv + 1/gamma)``

    临界压力由一般式与停滞点至喉部的冻结干度动量积分式相等确定。该动量式
    在 ``x0=0`` 时严格退化为过冷分支使用的 ``2*(P0-Pt)/vl0``。
    """

    def __init__(self, config: RELAPHFConfig | None = None) -> None:
        self.config = config or RELAPHFConfig()

    @staticmethod
    def _saturated_state(pressure_pa: float, quality: float) -> IAPWS97:
        return IAPWS97(P=pressure_pa * 1.0e-6, x=quality)

    @staticmethod
    def _saturation_properties(pressure_pa: float) -> tuple[float, float, float, float]:
        liquid = IAPWS97(P=pressure_pa * 1.0e-6, x=0)
        vapor = IAPWS97(P=pressure_pa * 1.0e-6, x=1)
        return (
            float(liquid.v),
            float(vapor.v),
            float(liquid.s) * 1.0e3,
            float(vapor.s) * 1.0e3,
        )

    def _saturated_liquid_entropy_derivative(self, pressure_pa: float) -> float:
        relative_step = self.config.derivative_step_fraction
        step = max(10.0, relative_step * pressure_pa)
        lower = max(self.config.pressure_floor_pa, pressure_pa - step)
        upper = min(
            _WATER_CRITICAL_PRESSURE_PA * (1.0 - 1.0e-9),
            pressure_pa + step,
        )
        if not upper > lower:
            raise ValueError("无法在当前压力计算饱和液体熵导数")
        sf_lower = float(self._saturated_state(lower, 0).s) * 1.0e3
        sf_upper = float(self._saturated_state(upper, 0).s) * 1.0e3
        return (sf_upper - sf_lower) / (upper - lower)

    @staticmethod
    def _polytropic_exponent(
        inlet_quality: float,
        cp_liquid: float,
        cp_vapor: float,
        gamma_vapor: float,
    ) -> float:
        """计算 Henry--Fauske 使用的 Tangren 热平衡多变指数。"""
        capacity_ratio = (1.0 - inlet_quality) * cp_liquid / cp_vapor
        denominator = capacity_ratio + 1.0 / gamma_vapor
        eta = (capacity_ratio + 1.0) / denominator
        if not math.isfinite(eta) or eta <= 1.0:
            raise RuntimeError("两相入口的热平衡多变指数无效")
        return eta

    @staticmethod
    def _momentum_mass_flux_squared(
        pressure_pa: float,
        *,
        p_up: float,
        inlet_quality: float,
        v_l0: float,
        v_g0: float,
        v_gt: float,
        eta: float,
    ) -> float:
        """计算冻结干度、多变蒸汽膨胀下的动量积分质量通量。"""
        liquid_integral = (
            (1.0 - inlet_quality) * v_l0 * (p_up - pressure_pa)
        )

        # eta 接近 1 时使用对数极限，避免 eta/(eta-1) 的消减误差。
        if abs(eta - 1.0) < 1.0e-7:
            vapor_integral = (
                inlet_quality * v_g0 * p_up * math.log(p_up / pressure_pa)
            )
        else:
            vapor_integral = (
                inlet_quality
                * eta
                / (eta - 1.0)
                * (p_up * v_g0 - pressure_pa * v_gt)
            )

        mixture_volume_t = (
            (1.0 - inlet_quality) * v_l0 + inlet_quality * v_gt
        )
        numerator = 2.0 * (liquid_integral + vapor_integral)
        if numerator <= 0.0 or mixture_volume_t <= 0.0:
            return math.nan
        return numerator / (mixture_volume_t * mixture_volume_t)

    def _trial_state(
        self,
        pressure_pa: float,
        *,
        p_up: float,
        inlet_quality: float,
        inlet_entropy: float,
        v_l0: float,
        v_g0: float,
        s_f0: float,
        s_g0: float,
        cp_vapor: float,
        eta: float,
        gamma_vapor: float,
    ) -> _TwoPhaseTrialState | None:
        _, v_g_equilibrium, s_f, s_g = self._saturation_properties(pressure_pa)
        entropy_gap = s_g - s_f
        inlet_entropy_gap = s_g0 - s_f0
        if entropy_gap <= 0.0 or inlet_entropy_gap <= 0.0:
            return None

        x_equilibrium = (inlet_entropy - s_f) / entropy_gap
        if x_equilibrium <= 0.0:
            return None
        x_equilibrium = min(1.0, x_equilibrium)
        factor = min(
            1.0,
            x_equilibrium / self.config.two_phase_nonequilibrium_constant,
        )
        dsf_dp = self._saturated_liquid_entropy_derivative(pressure_pa)

        # 入口已有蒸汽按多变规律膨胀；x0=0 时使用喉部平衡蒸汽比容，确保与
        # NUREG/IA-0457 式(5)的饱和液体极限连续。
        if inlet_quality <= 1.0e-12:
            v_gt = v_g_equilibrium
        else:
            v_gt = v_g0 * (pressure_pa / p_up) ** (-1.0 / eta)

        vapor_compression = inlet_quality * v_gt / (eta * pressure_pa)
        flashing = (
            (1.0 - inlet_quality) * factor / entropy_gap * dsf_dp
        )
        vapor_entropy_correction = (
            inlet_quality
            * cp_vapor
            * (1.0 / eta - 1.0 / gamma_vapor)
            / (pressure_pa * inlet_entropy_gap)
        )
        denominator = vapor_compression + (v_gt - v_l0) * (
            flashing - vapor_entropy_correction
        )
        if denominator <= 0.0 or not math.isfinite(denominator):
            return None

        g2_hf = 1.0 / denominator
        g2_momentum = self._momentum_mass_flux_squared(
            pressure_pa,
            p_up=p_up,
            inlet_quality=inlet_quality,
            v_l0=v_l0,
            v_g0=v_g0,
            v_gt=v_gt,
            eta=eta,
        )
        if g2_momentum <= 0.0 or not math.isfinite(g2_momentum):
            return None

        return _TwoPhaseTrialState(
            pressure=pressure_pa,
            equilibrium_quality=x_equilibrium,
            nonequilibrium_factor=factor,
            vapor_specific_volume=v_gt,
            dsf_dp=dsf_dp,
            g2_hf=g2_hf,
            g2_momentum=g2_momentum,
            residual=math.log(g2_momentum / g2_hf),
        )

    def _find_bracket(self, **trial_arguments: float) -> tuple[_TwoPhaseTrialState, _TwoPhaseTrialState]:
        p_up = trial_arguments["p_up"]
        upper = min(
            p_up * (1.0 - 1.0e-9),
            _WATER_CRITICAL_PRESSURE_PA * 0.999999,
        )
        pressures = np.geomspace(
            self.config.pressure_floor_pa, upper, self.config.scan_points
        )
        valid: list[_TwoPhaseTrialState] = []
        for pressure in pressures:
            state = self._trial_state(float(pressure), **trial_arguments)
            if state is not None and math.isfinite(state.residual):
                valid.append(state)

        candidates: list[tuple[_TwoPhaseTrialState, _TwoPhaseTrialState]] = []
        for left, right in zip(valid[:-1], valid[1:]):
            if left.residual == 0.0:
                return left, left
            if left.residual * right.residual <= 0.0:
                candidates.append((left, right))
        if not candidates:
            raise RuntimeError(
                "未找到两相 Henry--Fauske 临界压力根；请检查入口状态、CNE 或压力范围"
            )
        return max(candidates, key=lambda pair: pair[1].pressure)

    def _solve_root(
        self,
        left: _TwoPhaseTrialState,
        right: _TwoPhaseTrialState,
        **trial_arguments: float,
    ) -> tuple[_TwoPhaseTrialState, int, bool]:
        if left.pressure == right.pressure:
            return left, 0, True
        a, b = left, right
        for iteration in range(1, self.config.max_iterations + 1):
            pressure = math.sqrt(a.pressure * b.pressure)
            midpoint = self._trial_state(pressure, **trial_arguments)
            if midpoint is None:
                raise RuntimeError("两相临界压力求解过程中出现无效热力状态")
            pressure_error = (b.pressure - a.pressure) / max(pressure, 1.0)
            if (
                abs(midpoint.residual) <= 1.0e-10
                or pressure_error <= self.config.relative_pressure_tolerance
            ):
                return midpoint, iteration, True
            if a.residual * midpoint.residual <= 0.0:
                b = midpoint
            else:
                a = midpoint

        pressure = math.sqrt(a.pressure * b.pressure)
        midpoint = self._trial_state(pressure, **trial_arguments)
        if midpoint is None:  # pragma: no cover - 有效根区间已保护
            raise RuntimeError("两相临界压力迭代结束时状态无效")
        return midpoint, self.config.max_iterations, False

    def solve(
        self,
        p_up: float,
        h_up: float,
        p_down: float,
        diameter: float,
    ) -> RELAPHFTwoPhaseResult:
        """计算饱和液体至饱和蒸汽入口的一般 HF 临界流容量。"""
        values = (p_up, h_up, p_down, diameter)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("所有输入必须是有限数值")
        if not self.config.pressure_floor_pa < p_up < _WATER_CRITICAL_PRESSURE_PA:
            raise ValueError("上游压力必须位于水三相点以上且低于临界压力")
        if not 0.0 < p_down < p_up:
            raise ValueError("下游压力必须满足 0 < p_down < p_up")
        if diameter <= 0.0:
            raise ValueError("破口直径必须大于 0")

        liquid0 = self._saturated_state(p_up, 0)
        vapor0 = self._saturated_state(p_up, 1)
        h_f0 = float(liquid0.h) * 1.0e3
        h_g0 = float(vapor0.h) * 1.0e3
        enthalpy_gap = h_g0 - h_f0
        inlet_quality = (h_up - h_f0) / enthalpy_gap
        quality_margin = self.config.saturation_enthalpy_margin / enthalpy_gap
        if inlet_quality < -quality_margin:
            raise ValueError("一般两相分支不接受过冷液体入口，请使用过冷分支")
        if inlet_quality > 1.0 + quality_margin:
            raise ValueError("一般两相分支不接受过热蒸汽入口")
        inlet_quality = min(1.0, max(0.0, inlet_quality))

        s_f0 = float(liquid0.s) * 1.0e3
        s_g0 = float(vapor0.s) * 1.0e3
        inlet_entropy = (1.0 - inlet_quality) * s_f0 + inlet_quality * s_g0
        v_l0 = float(liquid0.v)
        v_g0 = float(vapor0.v)
        cp_liquid = float(liquid0.cp) * 1.0e3
        cp_vapor = float(vapor0.cp) * 1.0e3
        cv_vapor = float(vapor0.cv) * 1.0e3
        gamma_vapor = cp_vapor / cv_vapor
        eta = self._polytropic_exponent(
            inlet_quality, cp_liquid, cp_vapor, gamma_vapor
        )

        trial_arguments = {
            "p_up": p_up,
            "inlet_quality": inlet_quality,
            "inlet_entropy": inlet_entropy,
            "v_l0": v_l0,
            "v_g0": v_g0,
            "s_f0": s_f0,
            "s_g0": s_g0,
            "cp_vapor": cp_vapor,
            "eta": eta,
            "gamma_vapor": gamma_vapor,
        }
        left, right = self._find_bracket(**trial_arguments)
        critical, iterations, converged = self._solve_root(
            left, right, **trial_arguments
        )

        g_ideal = math.sqrt(critical.g2_hf)
        g_actual = self.config.discharge_coefficient * g_ideal
        area = math.pi * diameter * diameter / 4.0
        relative_residual = abs(
            critical.g2_momentum - critical.g2_hf
        ) / max(0.5 * (critical.g2_momentum + critical.g2_hf), 1.0)
        return RELAPHFTwoPhaseResult(
            p_up=p_up,
            h_up=h_up,
            p_down=p_down,
            diameter=diameter,
            area=area,
            inlet_quality=inlet_quality,
            critical_pressure=critical.pressure,
            equilibrium_quality_c=critical.equilibrium_quality,
            nonequilibrium_factor_c=critical.nonequilibrium_factor,
            nonequilibrium_constant_used=(
                self.config.two_phase_nonequilibrium_constant
            ),
            polytropic_exponent=eta,
            vapor_heat_capacity_ratio=gamma_vapor,
            vapor_specific_volume_c=critical.vapor_specific_volume,
            dsf_dp_c=critical.dsf_dp,
            Gc_ideal=g_ideal,
            Gc=g_actual,
            m_flow=g_actual * area,
            choked=p_down <= critical.pressure,
            critical_residual=relative_residual,
            iterations=iterations,
            converged=converged,
        )


def solve_relap_hf_two_phase(
    p_up: float,
    h_up: float,
    p_down: float,
    diameter: float,
    *,
    config: RELAPHFConfig | None = None,
) -> RELAPHFTwoPhaseResult:
    """``RELAPHenryFauskeTwoPhaseSolver.solve`` 的便捷函数接口。"""
    return RELAPHenryFauskeTwoPhaseSolver(config).solve(
        p_up, h_up, p_down, diameter
    )


class RELAPHenryFauskeSolver:
    """按入口热力状态自动选择过冷式(5)或一般两相式(4)。

    默认在过冷式和一般两相式中统一采用 RELAP5 默认 ``CNE=0.14``。入口相态
    只决定使用式(5)还是式(4)，不会顺带改变 CNE。若研究者希望复现某组饱和
    吹放试验的 ``CNE=0.01`` 敏感性结果，应通过配置显式指定，并自行保证跨
    相态瞬态的连续性。
    """

    def __init__(self, config: RELAPHFConfig | None = None) -> None:
        self.config = config or RELAPHFConfig()
        self.subcooled = RELAPHenryFauskeSubcooledSolver(self.config)
        self.two_phase = RELAPHenryFauskeTwoPhaseSolver(self.config)

    def solve(
        self,
        p_up: float,
        h_up: float,
        p_down: float,
        diameter: float,
    ) -> RELAPHFSubcooledResult | RELAPHFTwoPhaseResult:
        if not math.isfinite(p_up) or not math.isfinite(h_up):
            raise ValueError("上游压力和比焓必须是有限数值")
        if not self.config.pressure_floor_pa < p_up < _WATER_CRITICAL_PRESSURE_PA:
            raise ValueError("上游压力必须位于水三相点以上且低于临界压力")
        saturated_liquid = IAPWS97(P=p_up * 1.0e-6, x=0)
        h_f = float(saturated_liquid.h) * 1.0e3
        if h_up < h_f - self.config.saturation_enthalpy_margin:
            return self.subcooled.solve(p_up, h_up, p_down, diameter)
        return self.two_phase.solve(p_up, h_up, p_down, diameter)


def solve_relap_hf(
    p_up: float,
    h_up: float,
    p_down: float,
    diameter: float,
    *,
    config: RELAPHFConfig | None = None,
) -> RELAPHFSubcooledResult | RELAPHFTwoPhaseResult:
    """自动分支 Henry--Fauske 求解器的便捷函数。"""
    return RELAPHenryFauskeSolver(config).solve(
        p_up, h_up, p_down, diameter
    )
