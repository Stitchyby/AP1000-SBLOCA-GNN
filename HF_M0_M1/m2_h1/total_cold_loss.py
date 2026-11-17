"""Park cold-water total-loss calibration without a K/friction split."""

from __future__ import annotations

from dataclasses import dataclass
import math
from statistics import fmean, median, pstdev
from typing import Iterable, Mapping

from iapws import IAPWS97


CV_THRESHOLD = 0.15


@dataclass(frozen=True)
class ColdWaterTotalLoss:
    rho_kgm3: float
    mu_Pas: float
    Re: float
    zeta_total: float


@dataclass(frozen=True)
class ParkTotalLossModel:
    kind: str
    intercept: float
    slope_log10_re: float
    cv_zeta: float
    calibration_re_min: float
    calibration_re_max: float

    def evaluate(self, reynolds: float) -> float:
        if not math.isfinite(reynolds) or reynolds <= 0.0:
            raise ValueError("Reynolds number must be finite and positive")
        value = self.intercept + self.slope_log10_re * math.log10(reynolds)
        if not math.isfinite(value) or value <= -0.99:
            raise ValueError("cold-water total-loss model produced an invalid zeta")
        return value

    def is_extrapolation(self, reynolds: float) -> bool:
        return self.kind == "LINEAR_LOG10_RE" and (
            reynolds < self.calibration_re_min or reynolds > self.calibration_re_max
        )


def calibrate_cold_water_total_loss(
    *, P0: float, Pb: float, T: float, G: float, D: float
) -> ColdWaterTotalLoss:
    if not P0 > Pb > 0.0 or not G > 0.0 or not D > 0.0:
        raise ValueError("invalid cold-water total-loss inputs")
    state = IAPWS97(P=P0 * 1e-6, T=T)
    rho = float(state.rho)
    mu = float(state.mu)
    reynolds = G * D / mu
    zeta_total = 2.0 * rho * (P0 - Pb) / (G * G) - 1.0
    if not math.isfinite(zeta_total) or zeta_total <= -0.99:
        raise ValueError("cold-water point produced an invalid total loss")
    return ColdWaterTotalLoss(rho, mu, reynolds, zeta_total)


def summarize_park_total_loss(
    calibrations: Iterable[Mapping[str, object]],
    *,
    cv_threshold: float = CV_THRESHOLD,
) -> list[dict[str, object]]:
    """Use the cold-water total-loss median for every Park geometry.

    CV is retained as a dispersion diagnostic only.  The former high-CV
    log-Re branch was retired after the D7.1 sensitivity study showed that its
    three-point positive slope caused a large high-Re extrapolation bias.
    """
    if not math.isfinite(cv_threshold) or cv_threshold <= 0.0:
        raise ValueError("CV threshold must be finite and positive")
    groups: dict[str, list[Mapping[str, object]]] = {}
    for calibration in calibrations:
        geometry_id = str(calibration["geometry_id"])
        zeta = float(calibration["zeta_total_cal"])
        reynolds = float(calibration["Re_cal"])
        if not math.isfinite(zeta) or not math.isfinite(reynolds) or reynolds <= 0.0:
            raise ValueError(f"invalid Park cold-water calibration for {geometry_id}")
        groups.setdefault(geometry_id, []).append(calibration)

    rows: list[dict[str, object]] = []
    for geometry_id, group in sorted(groups.items()):
        zeta = [float(item["zeta_total_cal"]) for item in group]
        reynolds = [float(item["Re_cal"]) for item in group]
        mean = float(fmean(zeta))
        std = float(pstdev(zeta)) if len(zeta) > 1 else 0.0
        cv = std / abs(mean) if mean else math.inf
        zeta_median = float(median(zeta))
        kind = "CONSTANT_MEDIAN"
        intercept = zeta_median
        slope = 0.0
        fitted = [intercept + slope * math.log10(value) for value in reynolds]
        rmse = math.sqrt(fmean((prediction - observed) ** 2 for prediction, observed in zip(fitted, zeta)))
        first = group[0]
        rows.append(
            {
                "source": "PARK",
                "geometry_id": geometry_id,
                "D_m": float(first["D_m"]),
                "L_m": float(first["L_m"]),
                "zeta_count": len(zeta),
                "zeta_mean": mean,
                "zeta_median": zeta_median,
                "zeta_std_population": std,
                "zeta_CV_population": cv,
                "zeta_min": min(zeta),
                "zeta_max": max(zeta),
                "CV_threshold": cv_threshold,
                "model_kind": kind,
                "model_intercept_a": intercept,
                "model_slope_b_log10_Re": slope,
                "model_calibration_RMSE": rmse,
                "cold_Re_min": min(reynolds),
                "cold_Re_max": max(reynolds),
                "loss_basis": "TOTAL_COLD_WATER_LOSS_NOT_DECOMPOSED",
                "selection_rule": "CONSTANT_MEDIAN_ALL_PARK_GEOMETRIES_PROJECT_DECISION",
                "calibration_scope": "ALL_VALID_COLD_WATER_POINTS_IN_GEOMETRY",
                "calibration_run_ids": ";".join(sorted(str(item["run_id"]) for item in group)),
            }
        )
    return rows


def model_from_summary(summary: Mapping[str, object]) -> ParkTotalLossModel:
    return ParkTotalLossModel(
        kind=str(summary["model_kind"]),
        intercept=float(summary["model_intercept_a"]),
        slope_log10_re=float(summary["model_slope_b_log10_Re"]),
        cv_zeta=float(summary["zeta_CV_population"]),
        calibration_re_min=float(summary["cold_Re_min"]),
        calibration_re_max=float(summary["cold_Re_max"]),
    )
