"""Henry1970+SEG Stage-2B model with a self-consistent time-scale N correction.

Only the Henry non-equilibrium coefficient is changed.  The frozen Stage-2A
SEG implementation supplies the onset, hydraulic loss, two-phase multiplier,
acceleration and no-internal-flash branches.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path
import sys

import numpy as np


HF_ROOT = Path(r"D:\TRANSFORM_Codex\HF")
STAGE2A_MODEL = HF_ROOT / "N_change_time_stage2A" / "source" / "model.py"
SPEC = importlib.util.spec_from_file_location("stage2b_stage2a_model", STAGE2A_MODEL)
if SPEC is None or SPEC.loader is None:
    raise ImportError(f"cannot load frozen Stage-2A model: {STAGE2A_MODEL}")
S2A = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = S2A
SPEC.loader.exec_module(S2A)

B_HENRY = S2A.B_HENRY
ForwardCase = S2A.ForwardCase
SolveResult = S2A.SolveResult
Trial = S2A.Trial
sat_state = S2A.sat_state
saturation_pressure = S2A.saturation_pressure
henry_N = S2A.henry_N
length_factor = S2A.length_factor
equilibrium_quality_pressure_derivative = S2A.equilibrium_quality_pressure_derivative
extended_hf_gc2 = S2A.extended_hf_gc2
_GL_X = S2A._GL_X
_GL_W = S2A._GL_W


def time_scale_phi(tau_nom_s: float, tau_star_s: float, p: float) -> float:
    """Return tau^p/(tau^p+tau_star^p), with an exact baseline at tau_star=0."""
    if not (math.isfinite(tau_nom_s) and tau_nom_s > 0.0):
        raise ValueError("tau_nom must be positive and finite")
    if not (math.isfinite(tau_star_s) and tau_star_s >= 0.0):
        raise ValueError("tau_star must be non-negative and finite")
    if not (math.isfinite(p) and p > 0.0):
        raise ValueError("p must be positive and finite")
    if tau_star_s == 0.0:
        return 1.0
    ratio = tau_star_s / tau_nom_s
    return 1.0 / (1.0 + ratio**p)


class TimeScaleNSolver(S2A.ScaledNSolver):
    """Frozen SEG solver with N_eff = N_H * Phi(rho_l0*L/G)."""

    def __init__(self, *, tau_star_s: float, p: float) -> None:
        super().__init__(1.0)
        if not math.isfinite(tau_star_s) or tau_star_s < 0.0:
            raise ValueError("tau_star_s must be non-negative")
        if not math.isfinite(p) or p <= 0.0:
            raise ValueError("p must be positive")
        self.tau_star_s = float(tau_star_s)
        self.p = float(p)

    def time_scale(self, case: ForwardCase, G: float, liquid0) -> tuple[float, float]:
        rho_l0 = 1.0 / liquid0.v
        tau_nom = rho_l0 * case.L_channel / G
        return tau_nom, time_scale_phi(tau_nom, self.tau_star_s, self.p)

    def _quality_and_critical(self, case, G, Pc, liquid0, mu0):
        sat_c = sat_state(Pc)
        xE = (liquid0.s - sat_c.sf) / (sat_c.sg - sat_c.sf)
        N_H = henry_N(xE)
        tau_nom, phi_time = self.time_scale(case, G, liquid0)
        N_eff = N_H * phi_time
        xLT = N_eff * xE
        if not 0.0 < xLT < 1.0:
            raise ValueError("time-scale Henry long-tube quality is outside (0, 1)")
        f_D = self.friction_factor(case, G=G, mu=mu0)
        q = 0.5 * G * G * liquid0.v
        Pn = saturation_pressure(case.T0)
        l_raw = case.D / f_D * (
            2.0 * (case.P0 - Pn) / (G * G * liquid0.v) - (1.0 + case.K_entry)
        )
        l_used = max(l_raw, 0.0)
        if l_used >= case.L_channel:
            raise ValueError("NO_INTERNAL_FLASH")
        L_dev = case.L_channel - l_used
        F_L = length_factor(L_dev, case.D)
        x_c = F_L * xLT
        dsf, dsg = self.derivatives.saturation_entropy_derivatives(Pc)
        dxE_dP = equilibrium_quality_pressure_derivative(
            x_eq=xE,
            sf=sat_c.sf,
            sg=sat_c.sg,
            dsf_dP=dsf,
            dsg_dP=dsg,
        )
        # Requested Henry local derivative closure: N_eff is held local.
        gc2, Acrit = extended_hf_gc2(
            Pt=Pc,
            x_t=x_c,
            vg_eq_t=sat_c.vg,
            vf0=liquid0.v,
            N=N_eff,
            dxE_dP=dxE_dP,
        )
        return {
            "sat_c": sat_c,
            "xE": xE,
            "N_H": N_H,
            "N": N_eff,
            "xLT": xLT,
            "F_L": F_L,
            "x_c": x_c,
            "dx": dxE_dP,
            "gc2_target": gc2,
            "Acrit": Acrit,
            "f_D": f_D,
            "q": q,
            "Pn": Pn,
            "l_raw": l_raw,
            "l_used": l_used,
            "L_dev": L_dev,
            "tau_nom": tau_nom,
            "Phi": phi_time,
        }

    def local_quality_with_phi(
        self, *, s0: float, P: float, distance: float, D: float, phi_time: float
    ) -> float:
        if distance <= 0.0:
            return 0.0
        sat = sat_state(P)
        xE = (s0 - sat.sf) / (sat.sg - sat.sf)
        if xE <= 0.0:
            return 0.0
        x = phi_time * henry_N(xE) * xE * length_factor(distance, D)
        if not 0.0 <= x < 1.0:
            raise ValueError("local quality outside [0,1)")
        return x

    def _integrated_two_phase_friction(
        self,
        *,
        case: ForwardCase,
        G: float,
        s0: float,
        P_start: float,
        Pc: float,
        L_dev: float,
    ):
        if not Pc < P_start:
            raise ValueError("critical pressure is not below effective flashing-start pressure")
        liquid0 = self.properties.state_PT(case.P0, case.T0)
        _, phi_time = self.time_scale(case, G, liquid0)
        half = 0.5 * L_dev
        distances = half * (_GL_X + 1.0)
        pressures = P_start + (Pc - P_start) * distances / L_dev
        gradients: list[float] = []
        multipliers: list[float] = []
        fds: list[float] = []
        zero_count = 0
        for distance, pressure in zip(distances, pressures):
            sat = sat_state(float(pressure))
            x = self.local_quality_with_phi(
                s0=s0,
                P=float(pressure),
                distance=float(distance),
                D=case.D,
                phi_time=phi_time,
            )
            if x == 0.0:
                zero_count += 1
            phi_lo2 = (1.0 + x * (sat.vg / sat.vl - 1.0)) * (
                1.0 + x * (sat.mu_l / sat.mu_g - 1.0)
            ) ** (-0.25)
            f_D = self.friction_factor(case, G=G, mu=sat.mu_l)
            gradients.append(phi_lo2 * f_D * G * G * sat.vl / (2.0 * case.D))
            multipliers.append(phi_lo2)
            fds.append(f_D)
        dp = half * float(np.dot(_GL_W, np.asarray(gradients)))
        phi_mean = 0.5 * float(np.dot(_GL_W, np.asarray(multipliers)))
        fd_mean = 0.5 * float(np.dot(_GL_W, np.asarray(fds)))
        x_exit = self.local_quality_with_phi(
            s0=s0, P=Pc, distance=L_dev, D=case.D, phi_time=phi_time
        )
        sat_exit = sat_state(Pc)
        phi_exit = (1.0 + x_exit * (sat_exit.vg / sat_exit.vl - 1.0)) * (
            1.0 + x_exit * (sat_exit.mu_l / sat_exit.mu_g - 1.0)
        ) ** (-0.25)
        return (
            dp,
            zero_count / len(distances),
            phi_mean,
            phi_exit,
            fd_mean,
            float(np.min(pressures)),
        )

    def diagnostics(self, case: ForwardCase, trial: Trial) -> dict[str, float | bool]:
        common = super().diagnostics(case, trial)
        if not math.isfinite(trial.xE_c):
            liquid0 = self.properties.state_PT(case.P0, case.T0)
            tau_nom, phi_time = self.time_scale(case, trial.G, liquid0)
            common.update({"tau_nom_pred_s": tau_nom, "Phi": phi_time})
            return common
        liquid0 = self.properties.state_PT(case.P0, case.T0)
        tau_nom, phi_time = self.time_scale(case, trial.G, liquid0)
        N_H = henry_N(trial.xE_c)
        N_eff = N_H * phi_time
        F_L = length_factor(trial.L_dev, case.D)
        sat_c = sat_state(trial.Pc)
        dx_quality_dP = N_eff * trial.dxE_dP_c
        term_quality = trial.x_c * sat_c.vg / trial.Pc
        term_derivative = -(sat_c.vg - liquid0.v) * dx_quality_dP
        denominator = term_quality + term_derivative
        common.update(
            {
                "N_H": N_H,
                "N_eff": N_eff,
                "F_L": F_L,
                "tau_nom_pred_s": tau_nom,
                "Phi": phi_time,
                "dx_quality_dP": dx_quality_dP,
                "critical_term_quality": term_quality,
                "critical_term_derivative": term_derivative,
                "critical_share_quality": term_quality / denominator,
                "critical_share_derivative": term_derivative / denominator,
                "critical_residual_log": math.log(trial.G * trial.G * denominator),
            }
        )
        return common


__all__ = [
    "B_HENRY",
    "ForwardCase",
    "TimeScaleNSolver",
    "SolveResult",
    "Trial",
    "henry_N",
    "length_factor",
    "sat_state",
    "saturation_pressure",
    "time_scale_phi",
]
