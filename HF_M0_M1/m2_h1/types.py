"""Typed M2-H1 metadata records."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HydraulicMetadata:
    source: str
    geometry_id: str
    D_m: float
    L_m: float
    epsilon_m: float
    epsilon_method: str
    epsilon_source: str
    K_entry: float
    K_method: str
    K_source: str
    K_calibration_run_id: str
    entrance_type: str
    surface_condition_note: str
    calibration_quality: str
    validation_class: str
    K_selection_method: str = "FIXED_BY_GEOMETRY"
