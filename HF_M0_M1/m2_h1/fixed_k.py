"""Geometry-level fixed-K aggregation for the M2-H1R model."""

from __future__ import annotations

import math
from statistics import fmean, median, pstdev
from typing import Iterable, Mapping


def summarize_park_fixed_k(
    calibrations: Iterable[Mapping[str, object]],
) -> list[dict[str, object]]:
    """Aggregate all valid Park cold-water K values by geometry.

    The production value is the untrimmed median. Negative individual values and
    negative geometry medians are retained because they are diagnostic evidence.
    ``K_std`` is the population standard deviation and ``K_MAD`` is the raw
    (unscaled) median absolute deviation.
    """
    groups: dict[str, list[Mapping[str, object]]] = {}
    for calibration in calibrations:
        geometry_id = str(calibration["geometry_id"])
        value = float(calibration["K_entry"])
        if not math.isfinite(value):
            raise ValueError(f"non-finite Park K for {geometry_id}")
        groups.setdefault(geometry_id, []).append(calibration)

    summaries: list[dict[str, object]] = []
    for geometry_id, group in sorted(groups.items()):
        values = [float(item["K_entry"]) for item in group]
        k_median = float(median(values))
        k_mad = float(median(abs(value - k_median) for value in values))
        first = group[0]
        summaries.append(
            {
                "source": "PARK",
                "geometry_id": geometry_id,
                "D_m": float(first["D_m"]),
                "L_m": float(first["L_m"]),
                "K_count": len(values),
                "K_mean": float(fmean(values)),
                "K_median": k_median,
                "K_std": float(pstdev(values)) if len(values) > 1 else 0.0,
                "K_MAD": k_mad,
                "K_min": min(values),
                "K_max": max(values),
                "negative_K_count": sum(value < 0.0 for value in values),
                "K_geom": k_median,
                "K_geometry_flag": "K_GEOMETRY_UNPHYSICAL" if k_median < 0.0 else "",
                "K_statistic": "MEDIAN",
                "K_input_scope": "ALL_VALID_COLD_WATER_POINTS_IN_GEOMETRY",
                "calibration_run_ids": ";".join(sorted(str(item["run_id"]) for item in group)),
            }
        )
    return summaries
