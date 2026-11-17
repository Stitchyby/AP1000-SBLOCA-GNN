"""Geometry wrapper around the geometry-free HF1971 thermodynamic core."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math

from .hf1971_core import HF1971CoreConfig, solve_hf1971_core


@dataclass(frozen=True)
class CircularBreakHFResult:
    p_up: float
    h_up: float
    p_back: float
    upstream_regime: str
    x0: float
    critical_pressure: float
    equilibrium_quality_c: float
    nonequilibrium_factor_c: float
    Gc_hf: float
    diameter: float
    length: float
    L_over_D: float
    area: float
    geometry_factor: float
    Gc_break: float
    is_choked: bool
    flow_status: str
    m_flow: float
    hf_branch: str
    converged: bool
    root_residual: float
    iterations: int

    def to_dict(self) -> dict[str, float | int | bool | str]:
        return asdict(self)


def solve_circular_break(
    p_up: float,
    h_up: float,
    p_back: float,
    diameter: float,
    length: float,
    *,
    geometry_mode: str = "unity_baseline",
    core_config: HF1971CoreConfig | None = None,
) -> CircularBreakHFResult:
    if not all(math.isfinite(value) for value in (p_back, diameter, length)):
        raise ValueError("geometry and backpressure inputs must be finite")
    if not 0.0 < p_back < p_up:
        raise ValueError("backpressure must satisfy 0 < p_back < p_up")
    if diameter <= 0.0 or length < 0.0:
        raise ValueError("diameter must be positive and length non-negative")

    core = solve_hf1971_core(p_up, h_up, config=core_config)
    if geometry_mode == "unity_baseline":
        geometry_factor = 1.0
    elif geometry_mode == "hf1971_two_phase_orifice_legacy":
        if core.upstream_regime != "TWO_PHASE":
            raise ValueError("legacy Cd=0.84 diagnostic is allowed only for TWO_PHASE upstream")
        geometry_factor = 0.84
    else:
        raise ValueError(f"unknown geometry_mode: {geometry_mode}")

    area = math.pi * diameter**2 / 4.0
    is_choked = p_back <= core.critical_pressure
    flow_status = "CHOKED" if is_choked else "SUBCRITICAL_MODEL_NOT_IMPLEMENTED"
    gc_break = geometry_factor * core.Gc_hf if is_choked else math.nan
    m_flow = gc_break * area if is_choked else math.nan
    return CircularBreakHFResult(
        p_up=p_up,
        h_up=h_up,
        p_back=p_back,
        upstream_regime=core.upstream_regime,
        x0=core.x0,
        critical_pressure=core.critical_pressure,
        equilibrium_quality_c=core.equilibrium_quality_c,
        nonequilibrium_factor_c=core.nonequilibrium_factor_c,
        Gc_hf=core.Gc_hf,
        diameter=diameter,
        length=length,
        L_over_D=length / diameter,
        area=area,
        geometry_factor=geometry_factor,
        Gc_break=gc_break,
        is_choked=is_choked,
        flow_status=flow_status,
        m_flow=m_flow,
        hf_branch=core.hf_branch,
        converged=core.converged,
        root_residual=core.root_residual,
        iterations=core.iterations,
    )


solve_circular_short_break = solve_circular_break
