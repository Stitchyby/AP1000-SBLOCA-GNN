"""Invert the extra hydraulic loss required with the original HF N law."""

from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np
from scipy.optimize import brentq

from HF_M0_M1.baseline.model_hf1971 import HFPhysicalError
from HF_M0_M1.baseline.properties import WaterState
from HF_M0_M1.m2_h1.solver_hf_m2h1 import HF1971M2H1Solver

from .common import Eq45State, eq45_state, experimental_hydraulics, pressure_lower_bound


@dataclass(frozen=True)
class ExtraZetaInversionResult:
    Pc_zeta_required: float | None = None
    Pc_lower_bound: float | None = None
    Pc_lower_bound_source: str = ""
    xeq_zeta_required: float | None = None
    N_HF_at_Pczeta: float | None = None
    zeta_total_required: float | None = None
    zeta_H1_physical: float | None = None
    zeta_extra: float | None = None
    zeta_test: float | None = None
    G_zeta_reconstructed: float | None = None
    zeta_reconstruction_error: float | None = None
    zeta_root_count: int = 0
    zeta_inversion_status: str = "FAILED"
    zeta_inversion_flag: str = ""


def _scan_eq45_root(
    solver: HF1971M2H1Solver,
    *,
    P0: float,
    lower_pressure: float,
    G_exp: float,
    liquid0: WaterState,
    eta_hints: tuple[float, ...] = (),
) -> tuple[Eq45State, int]:
    margin = max(1e-5, 1e-12 * P0)
    lo = (lower_pressure + margin) / P0
    hi = 1.0 - 1e-9
    if lo >= hi:
        raise ValueError("no pressure interval remains above the lower bound")
    flash_eta = solver._liquid_flash_boundary_eta(P0, liquid0)
    near_flash = (() if flash_eta is None else tuple(
        flash_eta * (1.0 - 10.0 ** -power) for power in range(1, 12)
    ))
    extras = tuple(eta for eta in eta_hints + near_flash if lo < eta < hi)
    grid = np.unique(
        np.concatenate(
            (
                np.linspace(lo, hi, solver.config.scan_points),
                np.geomspace(lo, hi, max(40, solver.config.scan_points // 3)),
                np.asarray(extras),
            )
        )
    )
    brackets: list[tuple[float, float]] = []
    previous: tuple[float, float] | None = None
    for eta in grid:
        try:
            residual = eq45_state(solver, Pc=float(eta) * P0, liquid0=liquid0).G_eq45 - G_exp
        except (HFPhysicalError, ValueError, OverflowError, ZeroDivisionError):
            previous = None
            continue
        if previous is not None and previous[1] * residual <= 0.0:
            brackets.append((previous[0], float(eta)))
        previous = (float(eta), residual)
    roots: list[Eq45State] = []
    for a, b in brackets:
        try:
            eta = brentq(
                lambda value: eq45_state(solver, Pc=value * P0, liquid0=liquid0).G_eq45 - G_exp,
                a,
                b,
                xtol=1e-15,
                rtol=1e-14,
                maxiter=150,
            )
            state = eq45_state(solver, Pc=eta * P0, liquid0=liquid0)
        except (HFPhysicalError, ValueError, OverflowError, ZeroDivisionError):
            continue
        if not any(abs(state.Pc - item.Pc) <= 1e-8 * P0 for item in roots):
            roots.append(state)
    if not roots:
        raise RuntimeError("ZETA_INVERSION_NO_PHYSICAL_ROOT")
    return max(roots, key=lambda item: item.Pc), len(roots)


def invert_extra_zeta(
    solver: HF1971M2H1Solver,
    *,
    P0: float,
    Pb: float | None,
    G_exp: float,
    D: float,
    L: float,
    epsilon: float | None,
    K_fixed: float | None,
    liquid0: WaterState,
    mu0: float,
    Pb_basis: str = "BACKPRESSURE_INPUT",
    zeta_H1_override: float | None = None,
    eta_hints: tuple[float, ...] = (),
    reconstruction_tolerance: float = 1e-9,
) -> ExtraZetaInversionResult:
    hydraulic = experimental_hydraulics(
        G_exp=G_exp,
        D=D,
        L=L,
        epsilon=epsilon,
        K_fixed=K_fixed,
        mu0=mu0,
        zeta_H1_override=zeta_H1_override,
    )
    lower, lower_source, lower_flag = pressure_lower_bound(
        solver, Pb=Pb, Pb_basis=Pb_basis
    )
    flags = [lower_flag] if lower_flag else []
    base = dict(
        Pc_lower_bound=lower,
        Pc_lower_bound_source=lower_source,
        zeta_H1_physical=hydraulic.zeta_H1_exp,
    )
    try:
        state, root_count = _scan_eq45_root(
            solver,
            P0=P0,
            lower_pressure=lower,
            G_exp=G_exp,
            liquid0=liquid0,
            eta_hints=eta_hints,
        )
    except Exception as exc:
        flags.append(str(exc))
        return ExtraZetaInversionResult(
            **base,
            zeta_inversion_status="ZETA_INVERSION_NO_PHYSICAL_ROOT",
            zeta_inversion_flag="; ".join(flags),
        )
    zeta_total = 2.0 * (P0 - state.Pc) / (liquid0.v * G_exp * G_exp) - 1.0
    zeta_extra = zeta_total - hydraulic.zeta_H1_exp
    if zeta_extra < 0.0:
        flags.append("NEGATIVE_ZETA_EXTRA")
    zeta_test = hydraulic.zeta_H1_exp + zeta_extra
    Pc_test = P0 - (1.0 + zeta_test) * liquid0.v * G_exp * G_exp / 2.0
    reconstructed_state = eq45_state(solver, Pc=Pc_test, liquid0=liquid0)
    reconstructed = reconstructed_state.G_eq45
    reconstruction_error = (reconstructed - G_exp) / G_exp
    status = "OK"
    if abs(reconstruction_error) > reconstruction_tolerance:
        status = "ZETA_INVERSION_RECONSTRUCTION_FAILED"
    return ExtraZetaInversionResult(
        **base,
        Pc_zeta_required=state.Pc,
        xeq_zeta_required=state.x_eq,
        N_HF_at_Pczeta=state.N_HF,
        zeta_total_required=zeta_total,
        zeta_extra=zeta_extra,
        zeta_test=zeta_test,
        G_zeta_reconstructed=reconstructed,
        zeta_reconstruction_error=reconstruction_error,
        zeta_root_count=root_count,
        zeta_inversion_status=status,
        zeta_inversion_flag="; ".join(flags),
    )
