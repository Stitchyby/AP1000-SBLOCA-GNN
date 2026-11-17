"""Documented and assumed hydraulic metadata for M2-H1."""

from __future__ import annotations

from .types import HydraulicMetadata


def sozzi_nozzle3_metadata(D: float, L: float) -> HydraulicMetadata:
    return HydraulicMetadata(
        source="SOZZI_SUTHERLAND",
        geometry_id="SOZZI_NOZZLE3_D12.7_L512.7",
        D_m=D,
        L_m=L,
        epsilon_m=10.16e-6,
        epsilon_method="LITERATURE_ASSUMED",
        epsilon_source="Later Darby modeling value: 0.0004 in",
        K_entry=0.4,
        K_method="LITERATURE_MODEL_VALUE",
        K_source="Later Darby modeling value; not an original measured Sozzi value",
        K_calibration_run_id="",
        entrance_type="SQUARE_ENTRY",
        surface_condition_note="Roughness is a later literature modeling assumption",
        calibration_quality="NO_CURRENT_SOZZI_DATA_CALIBRATION",
        validation_class="CLASS_B",
    )


def park_metadata(*, geometry_id: str, D: float, L: float, K: float, run_id: str) -> HydraulicMetadata:
    quality = "NEGATIVE_EFFECTIVE_K" if K < 0 else "INDEPENDENT_COLD_WATER"
    return HydraulicMetadata(
        source="PARK",
        geometry_id=geometry_id,
        D_m=D,
        L_m=L,
        epsilon_m=0.0,
        epsilon_method="ASSUMED_SMOOTH",
        epsilon_source="Park roughness not documented; smooth-pipe baseline",
        K_entry=K,
        K_method="INDEPENDENT_COLD_WATER",
        K_source="Park low-temperature hydraulic point; atmospheric discharge assumed",
        K_calibration_run_id=run_id,
        entrance_type="TEST_SECTION_ENTRY_NOT_FULLY_DOCUMENTED",
        surface_condition_note="epsilon unknown; K selected by nearest P0 within geometry",
        calibration_quality=quality,
        validation_class="CLASS_D",
        K_selection_method="NEAREST_CALIBRATION_P0_WITHIN_GEOMETRY",
    )


def marviken_metadata(
    *,
    geometry_id: str,
    D: float,
    L: float,
    K: float,
    run_id: str,
    quality: str,
    K_method: str = "HIGH_SUBCOOLING_SINGLE_PROXY",
    K_source: str = "Single highest-subcooling critical-flow state",
    K_selection_method: str = "HIGHEST_SUBCOOLING_SINGLE_IF_STABLE",
) -> HydraulicMetadata:
    return HydraulicMetadata(
        source="MARVIKEN",
        geometry_id=geometry_id,
        D_m=D,
        L_m=L,
        epsilon_m=25e-6,
        epsilon_method="DOCUMENTED_NOMINAL",
        epsilon_source="NUREG/CR-2671 manufacturing surface finish",
        K_entry=K,
        K_method=K_method,
        K_source=K_source,
        K_calibration_run_id=run_id,
        entrance_type="ROUNDED_ENTRY_RADIUS_APPROX_NOZZLE_RADIUS",
        surface_condition_note="Nominal finish; oxide, weld bead, step, burr, and local irregularities reported",
        calibration_quality=quality,
        validation_class="CLASS_C",
        K_selection_method=K_selection_method,
    )
