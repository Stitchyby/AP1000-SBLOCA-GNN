"""Invert the nonequilibrium factor required to reproduce experimental flux."""

from __future__ import annotations

from dataclasses import dataclass
import math

from HF_M0_M1.baseline.model_hf1971 import equilibrium_quality, hf_N_original
from HF_M0_M1.baseline.properties import WaterState
from HF_M0_M1.m2_h1.solver_hf_m2h1 import HF1971M2H1Solver

from .common import experimental_hydraulics, pressure_lower_bound


@dataclass(frozen=True)
class RequiredNInversionResult:
    Re_exp: float | None = None
    f_D_exp: float | None = None
    zeta_H1_exp: float | None = None
    Pc_N_required: float | None = None
    Pc_lower_bound: float | None = None
    Pc_lower_bound_source: str = ""
    xeq_N_required: float | None = None
    N_HF_at_PcN: float | None = None
    N_required: float | None = None
    N_ratio_required_to_HF: float | None = None
    Delta_N: float | None = None
    N_reconstructed: float | None = None
    N_reconstruction_error: float | None = None
    N_inversion_status: str = "FAILED"
    N_inversion_flag: str = ""


def invert_required_N(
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
    reconstruction_tolerance: float = 1e-10,
) -> RequiredNInversionResult:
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
    Pc = P0 - (1.0 + hydraulic.zeta_H1_exp) * liquid0.v * G_exp * G_exp / 2.0
    flags = [lower_flag] if lower_flag else []
    base = dict(
        Re_exp=hydraulic.Re_exp,
        f_D_exp=hydraulic.f_D_exp,
        zeta_H1_exp=hydraulic.zeta_H1_exp,
        Pc_N_required=Pc,
        Pc_lower_bound=lower,
        Pc_lower_bound_source=lower_source,
    )
    if not math.isfinite(Pc) or not lower < Pc < P0:
        return RequiredNInversionResult(
            **base,
            N_inversion_status="N_INVERSION_INVALID_PC",
            N_inversion_flag="; ".join(flags),
        )
    try:
        liqE = solver.properties.sat_liquid(Pc)
        vapE = solver.properties.sat_vapor(Pc)
        x_eq = equilibrium_quality(liquid0.s, liqE.s, vapE.s)
        N_HF = hf_N_original(x_eq)
        dsf_dP = solver.dsf_dP_sat(Pc)
        A = (vapE.v - liquid0.v) * dsf_dP / (vapE.s - liqE.s)
        if not math.isfinite(A) or A <= 0.0:
            raise ValueError("Eq. (45) coefficient A must be positive")
        N_required = 1.0 / (A * G_exp * G_exp)
        if N_required < 0.0 or N_required > 1.0:
            flags.append("N_REQ_OUTSIDE_HF_PHYSICAL_RANGE")
        reconstructed = math.sqrt(1.0 / (A * N_required))
        reconstruction_error = (reconstructed - G_exp) / G_exp
        status = "OK"
        if abs(reconstruction_error) > reconstruction_tolerance:
            status = "N_INVERSION_RECONSTRUCTION_FAILED"
        return RequiredNInversionResult(
            **base,
            xeq_N_required=x_eq,
            N_HF_at_PcN=N_HF,
            N_required=N_required,
            N_ratio_required_to_HF=N_required / N_HF,
            Delta_N=N_required - N_HF,
            N_reconstructed=reconstructed,
            N_reconstruction_error=reconstruction_error,
            N_inversion_status=status,
            N_inversion_flag="; ".join(flags),
        )
    except Exception as exc:
        flags.append(f"{type(exc).__name__}: {exc}")
        return RequiredNInversionResult(
            **base,
            N_inversion_status="N_INVERSION_INVALID_XEQ_OR_PROPERTIES",
            N_inversion_flag="; ".join(flags),
        )
