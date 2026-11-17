"""Independent SEG inversion of critical pressure and Henry coefficient N."""

from __future__ import annotations

from dataclasses import dataclass, asdict
import importlib.util
import math
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import brentq


HF_ROOT = Path(r"D:\TRANSFORM_Codex\HF")
if str(HF_ROOT) not in sys.path:
    sys.path.insert(0, str(HF_ROOT))

BASE_PATH = HF_ROOT / "H_HYD_ZU_SEG_20261019" / "source" / "model.py"
SPEC = importlib.util.spec_from_file_location("n_inverse_frozen_seg", BASE_PATH)
if SPEC is None or SPEC.loader is None:
    raise ImportError(f"cannot load frozen SEG model: {BASE_PATH}")
BASE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = BASE
SPEC.loader.exec_module(BASE)

B_HENRY = BASE.B_HENRY
sat_state = BASE.sat_state
saturation_pressure = BASE.saturation_pressure
henry_N = BASE.henry_N
darcy_friction_factor = BASE.darcy_friction_factor
_GL_X = BASE._GL_X
_GL_W = BASE._GL_W


@dataclass(frozen=True)
class InversionCase:
    P0: float
    T0: float
    Pb: float
    D: float
    L_channel: float
    L_hydraulic: float
    epsilon: float
    K_entry: float
    G_exp: float
    friction_mode: str = "COLEBROOK_FROM_EPSILON"
    f_D_fixed: float | None = None


@dataclass(frozen=True)
class InversionTrial:
    Pc: float
    N_req: float
    N_H: float
    R_N: float
    xE_c: float
    dxE_dP_c: float
    F_L: float
    x_t: float
    critical_term_quality: float
    critical_term_derivative: float
    critical_residual: float
    f_D_inlet: float
    l_n_raw: float
    l_n_used: float
    L_dev: float
    Pn: float
    P_start_effective: float
    dp_entry: float
    dp_f_l: float
    dp_f_tp: float
    dp_acc: float
    dp_total: float
    pressure_residual: float
    phi_lo2_mean: float
    f_D_tp_mean: float
    local_x_zero_fraction: float
    min_local_pressure: float


@dataclass(frozen=True)
class InversionResult:
    status: str
    warning: str
    trial: InversionTrial | None
    root_count: int
    grid_feasible_count: int
    closest_pressure_residual_normalized: float | None
    unconstrained_N_min: float | None
    unconstrained_N_max: float | None

    def to_dict(self) -> dict[str, object]:
        out: dict[str, object] = {
            "status": self.status,
            "warning": self.warning,
            "root_count": self.root_count,
            "grid_feasible_count": self.grid_feasible_count,
            "closest_pressure_residual_normalized": self.closest_pressure_residual_normalized,
            "unconstrained_N_min": self.unconstrained_N_min,
            "unconstrained_N_max": self.unconstrained_N_max,
        }
        if self.trial is not None:
            out.update(asdict(self.trial))
        return out


class NInversionSolver:
    """Solve Pc and N_req with G fixed to the measured mass flux.

    The two simultaneous equations are reduced without approximation: at a
    candidate Pc the Henry critical equation is linear in N_req, so N_req is
    calculated analytically and the full SEG pressure residual is rooted in Pc.
    """

    def __init__(self) -> None:
        self.properties = BASE.FastIAPWS97WaterProperties()
        self.derivatives = BASE.M2EHFH1Solver(properties=self.properties)

    def friction_factor(self, case: InversionCase, *, G: float, mu: float) -> float:
        if case.friction_mode == "FIXED_DARCY":
            if case.f_D_fixed is None or not (0.0 < case.f_D_fixed < 1.0):
                raise ValueError("missing or invalid fixed Darcy friction factor")
            return float(case.f_D_fixed)
        if case.friction_mode != "COLEBROOK_FROM_EPSILON":
            raise ValueError(f"unknown friction mode: {case.friction_mode}")
        return float(darcy_friction_factor(G * case.D / mu, case.epsilon / case.D))

    def geometry(self, case: InversionCase) -> dict[str, float]:
        liquid0 = self.properties.state_PT(case.P0, case.T0)
        mu0 = float(BASE.IAPWS97(P=case.P0 * 1e-6, T=case.T0).mu)
        f_D = self.friction_factor(case, G=case.G_exp, mu=mu0)
        Pn = saturation_pressure(case.T0)
        q = 0.5 * case.G_exp * case.G_exp * liquid0.v
        l_raw = case.D / f_D * (
            2.0 * (case.P0 - Pn) / (case.G_exp * case.G_exp * liquid0.v)
            - (1.0 + case.K_entry)
        )
        l_used = max(l_raw, 0.0)
        L_dev = max(case.L_channel - l_used, 0.0)
        dp_entry = (1.0 + case.K_entry) * q
        dp_f_l = f_D * min(l_used, case.L_hydraulic) / case.D * q
        P_start = case.P0 - dp_entry - dp_f_l
        return {
            "liquid0": liquid0,
            "mu0": mu0,
            "f_D": f_D,
            "Pn": Pn,
            "q": q,
            "l_raw": l_raw,
            "l_used": l_used,
            "L_dev": L_dev,
            "dp_entry": dp_entry,
            "dp_f_l": dp_f_l,
            "P_start": P_start,
        }

    def n_from_critical(self, case: InversionCase, Pc: float, geo: dict) -> dict[str, float]:
        sat_c = sat_state(Pc)
        liquid0 = geo["liquid0"]
        xE = (liquid0.s - sat_c.sf) / (sat_c.sg - sat_c.sf)
        if not (0.0 < xE < 1.0):
            raise ValueError("non-positive or invalid equilibrium quality")
        dsf, dsg = self.derivatives.saturation_entropy_derivatives(Pc)
        dx = -((1.0 - xE) * dsf + xE * dsg) / (sat_c.sg - sat_c.sf)
        F_L = 1.0 - math.exp(-B_HENRY * geo["L_dev"] / case.D)
        coefficient = F_L * xE * sat_c.vg / Pc - (sat_c.vg - liquid0.v) * dx
        if not math.isfinite(coefficient) or coefficient <= 0.0:
            raise ValueError("non-positive critical coefficient")
        N_req = 1.0 / (case.G_exp * case.G_exp * coefficient)
        return {
            "sat_c": sat_c,
            "xE": xE,
            "dx": dx,
            "F_L": F_L,
            "coefficient": coefficient,
            "N_req": N_req,
        }

    def _two_phase_friction(
        self, case: InversionCase, *, Pc: float, N_req: float, geo: dict
    ) -> tuple[float, float, float, float, float]:
        P_start = geo["P_start"]
        L_dev = geo["L_dev"]
        if not Pc < P_start or L_dev <= 0.0:
            raise ValueError("invalid two-phase integration interval")
        half = 0.5 * L_dev
        distances = half * (_GL_X + 1.0)
        pressures = P_start + (Pc - P_start) * distances / L_dev
        gradients: list[float] = []
        multipliers: list[float] = []
        fds: list[float] = []
        zero_count = 0
        s0 = geo["liquid0"].s
        for distance, pressure in zip(distances, pressures):
            sat = sat_state(float(pressure))
            xE_local = (s0 - sat.sf) / (sat.sg - sat.sf)
            if xE_local <= 0.0:
                x = 0.0
                zero_count += 1
            else:
                x = N_req * xE_local * (1.0 - math.exp(-B_HENRY * float(distance) / case.D))
                if not 0.0 <= x < 1.0:
                    raise ValueError("local quality outside [0,1)")
            phi = (1.0 + x * (sat.vg / sat.vl - 1.0)) * (
                1.0 + x * (sat.mu_l / sat.mu_g - 1.0)
            ) ** (-0.25)
            f_D = self.friction_factor(case, G=case.G_exp, mu=sat.mu_l)
            gradient = phi * f_D * case.G_exp * case.G_exp * sat.vl / (2.0 * case.D)
            gradients.append(gradient)
            multipliers.append(phi)
            fds.append(f_D)
        dp = half * float(np.dot(_GL_W, np.asarray(gradients)))
        return (
            dp,
            0.5 * float(np.dot(_GL_W, np.asarray(multipliers))),
            0.5 * float(np.dot(_GL_W, np.asarray(fds))),
            zero_count / len(distances),
            float(np.min(pressures)),
        )

    def trial(self, case: InversionCase, Pc: float, geo: dict, *, enforce_N: bool = True) -> InversionTrial:
        critical = self.n_from_critical(case, Pc, geo)
        N_req = critical["N_req"]
        if enforce_N and not (0.0 < N_req <= 1.0):
            raise ValueError("N_req outside (0,1]")
        sat_c = critical["sat_c"]
        x_t = critical["F_L"] * N_req * critical["xE"]
        if not 0.0 < x_t < 1.0:
            raise ValueError("exit quality outside (0,1)")
        dp_f_tp, phi_mean, fd_mean, zero_fraction, min_pressure = self._two_phase_friction(
            case, Pc=Pc, N_req=N_req, geo=geo
        )
        sat_start = sat_state(geo["P_start"])
        vm_c = (1.0 - x_t) * sat_c.vl + x_t * sat_c.vg
        dp_acc = case.G_exp * case.G_exp * (vm_c - sat_start.vl)
        dp_total = geo["dp_entry"] + geo["dp_f_l"] + dp_f_tp + dp_acc
        pressure_residual = case.P0 - Pc - dp_total
        N_H = henry_N(critical["xE"])
        term_quality = x_t * sat_c.vg / Pc
        term_derivative = -(sat_c.vg - geo["liquid0"].v) * N_req * critical["dx"]
        critical_residual = 1.0 / (case.G_exp * case.G_exp) - term_quality - term_derivative
        return InversionTrial(
            Pc=Pc,
            N_req=N_req,
            N_H=N_H,
            R_N=N_req / N_H,
            xE_c=critical["xE"],
            dxE_dP_c=critical["dx"],
            F_L=critical["F_L"],
            x_t=x_t,
            critical_term_quality=term_quality,
            critical_term_derivative=term_derivative,
            critical_residual=critical_residual,
            f_D_inlet=geo["f_D"],
            l_n_raw=geo["l_raw"],
            l_n_used=geo["l_used"],
            L_dev=geo["L_dev"],
            Pn=geo["Pn"],
            P_start_effective=geo["P_start"],
            dp_entry=geo["dp_entry"],
            dp_f_l=geo["dp_f_l"],
            dp_f_tp=dp_f_tp,
            dp_acc=dp_acc,
            dp_total=dp_total,
            pressure_residual=pressure_residual,
            phi_lo2_mean=phi_mean,
            f_D_tp_mean=fd_mean,
            local_x_zero_fraction=zero_fraction,
            min_local_pressure=min_pressure,
        )

    def solve(self, case: InversionCase, *, old_pc: float | None = None) -> InversionResult:
        try:
            geo = self.geometry(case)
        except Exception as exc:
            return InversionResult("MISSING_OR_INVALID_HYDRAULICS", f"{type(exc).__name__}: {exc}", None, 0, 0, None, None, None)
        if case.P0 <= geo["Pn"]:
            return InversionResult("NOT_APPLICABLE_INLET_NOT_SUBCOOLED", "P0<=Psat(T0)", None, 0, 0, None, None, None)
        if geo["l_raw"] >= case.L_channel:
            return InversionResult("NO_INTERNAL_FLASH_GEXP", "l_n_raw(G_exp)>=L; Henry two-phase condition not applied", None, 0, 0, None, None, None)

        lower = max(case.Pb * 1.000001, 701.0)
        upper = min(case.P0, geo["Pn"], geo["P_start"]) * 0.999999
        if lower >= upper:
            return InversionResult("NO_ADMISSIBLE_PC_INTERVAL", "Pb >= min(P0,Pn,P_start)", None, 0, 0, None, None, None)

        grid = np.geomspace(lower, upper, 72)
        values: list[tuple[float, float, InversionTrial]] = []
        n_unconstrained: list[float] = []
        for pc in grid:
            try:
                crit = self.n_from_critical(case, float(pc), geo)
                n_unconstrained.append(float(crit["N_req"]))
                trial = self.trial(case, float(pc), geo, enforce_N=True)
                values.append((float(pc), trial.pressure_residual, trial))
            except Exception:
                continue

        roots: list[InversionTrial] = []
        for left, right in zip(values[:-1], values[1:]):
            if not math.isclose(left[0], right[0]) and left[1] * right[1] <= 0.0:
                try:
                    root = brentq(
                        lambda pc: self.trial(case, float(pc), geo, enforce_N=True).pressure_residual,
                        left[0],
                        right[0],
                        xtol=1e-7,
                        rtol=1e-12,
                        maxiter=100,
                    )
                    candidate = self.trial(case, float(root), geo, enforce_N=True)
                    if not roots or all(abs(candidate.Pc - prior.Pc) > 1.0 for prior in roots):
                        roots.append(candidate)
                except Exception:
                    continue

        n_min = min(n_unconstrained) if n_unconstrained else None
        n_max = max(n_unconstrained) if n_unconstrained else None
        closest = min((abs(v[1]) / case.P0 for v in values), default=None)
        if not roots:
            if n_unconstrained and min(n_unconstrained) > 1.0:
                status = "NO_SOLUTION_REQUIRES_N_GT_1"
            elif n_unconstrained and max(n_unconstrained) <= 0.0:
                status = "NO_SOLUTION_REQUIRES_N_LE_0"
            elif not values:
                status = "NO_PHYSICAL_CRITICAL_STATE"
            else:
                status = "NO_PRESSURE_BALANCE_ROOT_IN_N_RANGE"
            return InversionResult(status, "no simultaneous physical root", None, 0, len(values), closest, n_min, n_max)

        if old_pc is not None and math.isfinite(old_pc):
            roots.sort(key=lambda trial: abs(math.log(trial.Pc / old_pc)))
        else:
            roots.sort(key=lambda trial: abs(trial.pressure_residual))
        selected = roots[0]
        warning_parts = []
        if geo["l_raw"] < 0.0:
            warning_parts.append("RAW_LN_LT_0_USED_LN_0")
        if len(roots) > 1:
            warning_parts.append(f"MULTIPLE_ROOTS={len(roots)}; selected nearest old Pc")
        return InversionResult("OK", "; ".join(warning_parts), selected, len(roots), len(values), closest, n_min, n_max)


__all__ = [
    "B_HENRY",
    "InversionCase",
    "InversionResult",
    "InversionTrial",
    "NInversionSolver",
    "henry_N",
    "sat_state",
    "saturation_pressure",
]
