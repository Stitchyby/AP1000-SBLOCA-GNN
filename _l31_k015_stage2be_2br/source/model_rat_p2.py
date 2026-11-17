"""Henry1970+SEG 2B-R: p=2 rational response on the critical derivative only.

The frozen SEG quality, friction, acceleration, onset, and hydraulic closures
are unchanged.  Phi_R multiplies only the second term of the Henry critical
condition.  In particular, x_t and all axial qualities remain the original
SEG values.
"""

from __future__ import annotations

import importlib.util
import math
from pathlib import Path
import sys


HF_ROOT = Path(r"D:\TRANSFORM_Codex\HF")
STAGE2A_MODEL = HF_ROOT / "N_change_time_stage2A" / "source" / "model.py"
SPEC = importlib.util.spec_from_file_location("stage2be_stage2a_model", STAGE2A_MODEL)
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


def rational_phi(tau_res_s: float, tau_star_s: float, p: float = 2.0) -> float:
    """Return tau_res^p/(tau_res^p+tau_star^p), with exact SEG baseline."""
    if not (math.isfinite(tau_res_s) and tau_res_s >= 0.0):
        raise ValueError("tau_res must be non-negative and finite")
    if not (math.isfinite(tau_star_s) and tau_star_s >= 0.0):
        raise ValueError("tau_star must be non-negative and finite")
    if not (math.isfinite(p) and p > 0.0):
        raise ValueError("p must be positive and finite")
    if tau_star_s == 0.0:
        return 1.0
    if tau_res_s == 0.0:
        return 0.0
    ratio = tau_star_s / tau_res_s
    return 1.0 / (1.0 + ratio**p)


class RationalDerivativeSolver(S2A.ScaledNSolver):
    """Frozen SEG with p=2 Phi_R applied only to N_H*dxE/dPc in Eq. (7)."""

    def __init__(self, *, tau_star_s: float, p: float = 2.0) -> None:
        super().__init__(1.0)
        if not math.isfinite(tau_star_s) or tau_star_s < 0.0:
            raise ValueError("tau_star_s must be non-negative")
        if not math.isfinite(p) or p <= 0.0:
            raise ValueError("p must be positive")
        self.tau_star_s = float(tau_star_s)
        self.p = float(p)

    def _quality_and_critical(self, case, G, Pc, liquid0, mu0):
        sat_c = sat_state(Pc)
        xE = (liquid0.s - sat_c.sf) / (sat_c.sg - sat_c.sf)
        N_H = henry_N(xE)

        # Original SEG quality is intentionally unchanged.
        xLT = N_H * xE
        if not 0.0 < xLT < 1.0:
            raise ValueError("Henry long-tube quality is outside (0, 1)")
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

        rho_l0 = 1.0 / liquid0.v
        tau_res = rho_l0 * L_dev / G
        phi_r = rational_phi(tau_res, self.tau_star_s, self.p)

        dsf, dsg = self.derivatives.saturation_entropy_derivatives(Pc)
        dxE_dP = equilibrium_quality_pressure_derivative(
            x_eq=xE,
            sf=sat_c.sf,
            sg=sat_c.sg,
            dsf_dP=dsf,
            dsg_dP=dsg,
        )
        # Local empirical closure only: do not differentiate Phi_R, N_H, F_L,
        # or l_n.  Only the derivative coefficient is changed.
        N_derivative = N_H * phi_r
        gc2, Acrit = extended_hf_gc2(
            Pt=Pc,
            x_t=x_c,
            vg_eq_t=sat_c.vg,
            vf0=liquid0.v,
            N=N_derivative,
            dxE_dP=dxE_dP,
        )
        return {
            "sat_c": sat_c,
            "xE": xE,
            # Trial.N_c denotes the coefficient used in the critical derivative.
            "N": N_derivative,
            "N_H": N_H,
            "N_derivative": N_derivative,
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
            "rho_l0": rho_l0,
            "tau_res": tau_res,
            "Phi_R": phi_r,
        }

    @staticmethod
    def _relabel(result: SolveResult, status: str, extra_warning: str = "") -> SolveResult:
        warning = result.warning or ""
        if extra_warning:
            warning = "; ".join(value for value in (warning, extra_warning) if value)
        return SolveResult(
            status,
            warning,
            result.variant,
            result.trial,
            result.residual_norm,
            result.nfev,
        )

    def solve(self, case, *, G_initial: float, Pc_initial: float, variant: str):
        """Apply deterministic branch priority: internal root, then outlet fallback."""
        internal = super().solve(
            case, G_initial=G_initial, Pc_initial=Pc_initial, variant=variant
        )
        if internal.status == "OK":
            return self._relabel(internal, "OK_INTERNAL_FLASH")
        if internal.status == "OK_NO_INTERNAL_FLASH":
            label = (
                "OK_OUTLET_FLASH_FALLBACK"
                if case.Pb < saturation_pressure(case.T0)
                else "OK_SINGLE_PHASE_NO_FLASH_FALLBACK"
            )
            return self._relabel(internal, label)

        fallback = self.solve_no_internal_flash(case, variant=variant)
        if fallback.status == "OK_NO_INTERNAL_FLASH":
            label = (
                "OK_OUTLET_FLASH_FALLBACK"
                if case.Pb < saturation_pressure(case.T0)
                else "OK_SINGLE_PHASE_NO_FLASH_FALLBACK"
            )
            return self._relabel(
                fallback,
                label,
                f"INTERNAL_BRANCH_FAILED={internal.warning}",
            )
        return self._relabel(
            internal,
            "FAILED_NO_PHYSICAL_BRANCH",
            f"OUTLET_FALLBACK_FAILED={fallback.warning}",
        )

    def diagnostics(self, case: ForwardCase, trial: Trial) -> dict[str, float | bool]:
        liquid0 = self.properties.state_PT(case.P0, case.T0)
        rho_l0 = 1.0 / liquid0.v
        tau_res = rho_l0 * max(trial.L_dev, 0.0) / trial.G
        phi_r = rational_phi(tau_res, self.tau_star_s, self.p)

        onset_tolerance = max(1.0, 1.0e-8 * abs(trial.Pn))
        pstart_below_pn = trial.P_start_effective < trial.Pn - onset_tolerance
        common = {
            "rho_l0_kgm3": rho_l0,
            "tau_res_s": tau_res,
            "Phi_E": math.nan,
            "Phi_R": phi_r,
            "Pstart_minus_Pn_Pa": trial.P_start_effective - trial.Pn,
            "raw_ln_negative": trial.l_n_raw < 0.0,
            "Pstart_below_Pn": pstart_below_pn,
        }
        if not math.isfinite(trial.xE_c):
            common.update(
                {
                    "N_H": math.nan,
                    "N_derivative_effective": math.nan,
                    "F_L": math.nan,
                    "x_t": 0.0,
                    "dx_quality_dP_original": math.nan,
                    "dx_quality_dP_modified": math.nan,
                    "critical_term_first": math.nan,
                    "critical_term_second_original": math.nan,
                    "critical_term_second_modified": math.nan,
                    "critical_share_first_modified": math.nan,
                    "critical_share_second_modified": math.nan,
                    "critical_residual_log": math.nan,
                }
            )
            return common

        N_H = henry_N(trial.xE_c)
        N_derivative = N_H * phi_r
        F_L = length_factor(trial.L_dev, case.D)
        sat_c = sat_state(trial.Pc)
        dx_original = N_H * trial.dxE_dP_c
        dx_modified = N_derivative * trial.dxE_dP_c
        term_first = trial.x_c * sat_c.vg / trial.Pc
        term_second_original = -(sat_c.vg - liquid0.v) * dx_original
        term_second_modified = -(sat_c.vg - liquid0.v) * dx_modified
        denominator = term_first + term_second_modified
        common.update(
            {
                "N_H": N_H,
                "N_derivative_effective": N_derivative,
                "F_L": F_L,
                "x_t": trial.x_c,
                "dx_quality_dP_original": dx_original,
                "dx_quality_dP_modified": dx_modified,
                "critical_term_first": term_first,
                "critical_term_second_original": term_second_original,
                "critical_term_second_modified": term_second_modified,
                "critical_share_first_modified": term_first / denominator,
                "critical_share_second_modified": term_second_modified / denominator,
                "critical_residual_log": math.log(trial.G * trial.G * denominator),
            }
        )
        return common


__all__ = [
    "B_HENRY",
    "RationalDerivativeSolver",
    "ForwardCase",
    "SolveResult",
    "Trial",
    "rational_phi",
    "henry_N",
    "length_factor",
    "sat_state",
    "saturation_pressure",
]
