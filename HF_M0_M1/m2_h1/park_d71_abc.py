"""Small Park D=7.1 mm hydraulic sensitivity models with N=20*x_E."""

from __future__ import annotations

from dataclasses import dataclass

from ..baseline.model_hf1971 import hf_N_original
from .solver_hf_total_loss import HF1971TotalLossSolver
from .total_cold_loss import ParkTotalLossModel


class HF1971N20TotalLossSolver(HF1971TotalLossSolver):
    """Park total-loss solver changing only the liquid flashing factor to N=20*x_E."""

    @staticmethod
    def _N(x_eq_t: float, override: float | None) -> float:
        # Reuse the original domain check: the liquid flashing model requires x_E>0.
        hf_N_original(x_eq_t)
        if override is not None:
            return override
        return min(20.0 * x_eq_t, 1.0)


@dataclass(frozen=True)
class ClippedParkTotalLossModel:
    """Retain a cold-water log-Re relation but prevent zeta extrapolation."""

    base: ParkTotalLossModel
    zeta_min: float
    zeta_max: float
    kind: str = "CLIPPED_LINEAR_LOG10_RE"

    def __post_init__(self) -> None:
        if not self.zeta_min <= self.zeta_max:
            raise ValueError("zeta_min must not exceed zeta_max")

    def raw_value(self, reynolds: float) -> float:
        return self.base.evaluate(reynolds)

    def evaluate(self, reynolds: float) -> float:
        return min(max(self.raw_value(reynolds), self.zeta_min), self.zeta_max)

    def is_extrapolation(self, reynolds: float) -> bool:
        return self.base.is_extrapolation(reynolds)


def constant_median_model(summary: dict[str, str]) -> ParkTotalLossModel:
    """Case B: use the three cold-water losses' median at every hot condition."""

    return ParkTotalLossModel(
        kind="CONSTANT_COLD_MEDIAN",
        intercept=float(summary["zeta_median"]),
        slope_log10_re=0.0,
        cv_zeta=float(summary["zeta_CV_population"]),
        calibration_re_min=float(summary["cold_Re_min"]),
        calibration_re_max=float(summary["cold_Re_max"]),
    )


def clipped_log_re_model(
    base: ParkTotalLossModel, summary: dict[str, str]
) -> ClippedParkTotalLossModel:
    """Case C: preserve the cold-only trend but clip zeta to its observed range."""

    return ClippedParkTotalLossModel(
        base=base,
        zeta_min=float(summary["zeta_min"]),
        zeta_max=float(summary["zeta_max"]),
    )
