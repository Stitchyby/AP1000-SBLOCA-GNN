"""Lee et al. (2020) HF parameterization without modifying HF1971 source.

The paper supplies N=x_eq/C_N (Eq. 1) and x_t=N*x_eq*f(L/D) (Eq. 2), but
does not explicitly prescribe how x_t feeds back into its critical-flux
equation. The optional N_eff=N*f(L/D) feedback is therefore labeled as an
engineering inference, disabled by default. No Marviken fit is performed.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

from hf1971_original import HF1971Config, HF1971Result, HF1971Solver, WaterProperties
from hf1971_original.model import hf_N_original

from .model import eq1_nonequilibrium_factor, eq2_length_factor, eq2_throat_quality


@dataclass(frozen=True)
class Lee2020Result:
    hf_result: HF1971Result
    C_N: float
    C_D: float
    L_over_D: float | None
    length_factor: float | None
    N_eq1_raw: float | None
    N_eq1_capped: float | None
    N_used_in_flux: float | None
    x_t_eq2_literal: float | None
    x_t_eq2_capped: float | None
    couple_ld_to_flux: bool
    Gc_before_CD: float
    Gc: float
    warnings: tuple[str, ...]

    @property
    def P0(self) -> float:
        return self.hf_result.P0

    @property
    def Pt(self) -> float:
        return self.hf_result.Pt

    @property
    def eta_c(self) -> float:
        return self.hf_result.eta_c

    @property
    def x_eq_t(self) -> float | None:
        return self.hf_result.x_eq_t


class _ModifiedNCore(HF1971Solver):
    """Private per-call adapter; original equations and files remain intact."""

    def __init__(
        self, *, C_N: float, length_factor: float | None,
        couple_ld_to_flux: bool, properties: WaterProperties | None,
        config: HF1971Config | None,
    ) -> None:
        super().__init__(properties=properties, config=config)
        self._lee_C_N = C_N
        self._lee_length_factor = length_factor
        self._lee_couple = couple_ld_to_flux

    def _N(self, x_eq_t: float, override: float | None) -> float:
        if override is not None:
            raise ValueError("N_override is not used in the Lee2020 adapter")
        # Reuse the original domain check, not the original 0.14 correlation.
        hf_N_original(x_eq_t)
        N = min(eq1_nonequilibrium_factor(x_eq_t, self._lee_C_N), 1.0)
        if self._lee_couple:
            assert self._lee_length_factor is not None
            # ENGINEERING INFERENCE, not an explicit substitution in Lee Eq. 1:
            # x_t/x_eq = N*f(L/D), so use this ratio as an effective N.
            N *= self._lee_length_factor
        return N


class Lee2020Solver:
    """Parameterized Lee2020 HF study with explicit provenance of each term."""

    def __init__(self, properties: WaterProperties | None = None,
                 config: HF1971Config | None = None) -> None:
        self.properties = properties
        self.config = config

    def solve(
        self, P0: float, *, x0: float | None = None,
        T0: float | None = None, h0: float | None = None,
        C_N: float = 0.14, C_D: float = 1.0,
        L_over_D: float | None = None, couple_ld_to_flux: bool = False,
    ) -> Lee2020Result:
        """Solve with SI inputs; geometry ratio and coefficients are dimensionless.

        Default: Eq. 1 modifies N; Eq. 2 is reported if L/D is supplied but
        does not alter Gc. Setting couple_ld_to_flux=True enables a clearly
        labeled inference N_eff=N*[1-exp(-1.63 L/D)] for 0<x0<1 only.
        """
        if not math.isfinite(C_N) or C_N <= 0:
            raise ValueError("C_N must be positive and finite")
        if not math.isfinite(C_D) or C_D <= 0:
            raise ValueError("C_D must be positive and finite")
        if L_over_D is not None:
            factor = eq2_length_factor(L_over_D)
        else:
            factor = None
        if couple_ld_to_flux:
            if L_over_D is None:
                raise ValueError("L_over_D is required for L/D-to-flux coupling")
            if x0 is None or not 0 < x0 < 1:
                raise NotImplementedError(
                    "inferred L/D-to-flux coupling is defined only for a two-phase inlet"
                )
        core = _ModifiedNCore(
            C_N=C_N, length_factor=factor,
            couple_ld_to_flux=couple_ld_to_flux,
            properties=self.properties, config=self.config,
        )
        base = core.solve(P0, x0=x0, T0=T0, h0=h0, geometry="ideal_nozzle")
        if base.x_eq_t is None:
            N_raw = None
            N_capped = None
            x_t_literal = None
            x_t_capped = None
        else:
            N_raw = eq1_nonequilibrium_factor(base.x_eq_t, C_N)
            N_capped = min(N_raw, 1.0)
            x_t_literal = (
                eq2_throat_quality(base.x_eq_t, N_raw, L_over_D)
                if L_over_D is not None else None
            )
            x_t_capped = (
                eq2_throat_quality(base.x_eq_t, N_capped, L_over_D)
                if L_over_D is not None else None
            )
        warnings = list(base.warnings)
        if N_raw is not None and N_raw > 1:
            warnings.append(
                "Eq. (1) raw N exceeds 1; solver caps N at 1 by the HF physical limit"
            )
        if x_t_literal is not None and x_t_literal > 1:
            warnings.append("literal Eq. (2) x_t exceeds one; not a physical quality")
        if x_t_capped is not None and base.x0 > 0 and x_t_capped < base.x0:
            warnings.append(
                "Eq. (2) x_t is below upstream x0; direct use would imply "
                "net condensation, so check the quality definitions"
            )
        if couple_ld_to_flux:
            warnings.append(
                "L/D-to-flux feedback uses inferred N_eff=N*[1-exp(-1.63 L/D)], "
                "not an explicit Lee2020 equation"
            )
        elif L_over_D is not None:
            warnings.append(
                "Eq. (2) L/D quality is diagnostic only; paper does not specify "
                "direct feedback to Eq. (1)"
            )
        if base.x0 == 0:
            warnings.append(
                "liquid branch applies Eq. (1) N to HF1971 Eq. (45); "
                "Lee2020 does not provide a standalone subcooled-liquid closure"
            )
        if C_N < 0.01 or C_N > 100:
            warnings.append("C_N is outside the 0.01-100 sweep in Lee2020 Table 2")
        return Lee2020Result(
            hf_result=base, C_N=C_N, C_D=C_D, L_over_D=L_over_D,
            length_factor=factor, N_eq1_raw=N_raw,
            N_eq1_capped=N_capped, N_used_in_flux=base.N,
            x_t_eq2_literal=x_t_literal, x_t_eq2_capped=x_t_capped,
            couple_ld_to_flux=couple_ld_to_flux,
            Gc_before_CD=base.Gc, Gc=C_D * base.Gc,
            warnings=tuple(warnings),
        )
