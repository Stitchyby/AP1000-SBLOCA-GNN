"""Run DEM for the 56 screened Sozzi Nozzle 2 points.

The 43.2 mm to 12.7 mm rounded contraction is modeled explicitly with the
sine profile reported by Hendrickson et al. (2022).  No empirical entrance
loss coefficient is added.  Experimental and predicted mass fluxes are both
reported on the 12.7 mm constant-section area.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import math
from pathlib import Path
import sys
import time

import pandas as pd


HERE = Path(__file__).resolve().parent
DEM_ROOT = Path(r"D:\TRANSFORM_Codex\HF\DEM_2017_Reproduction")
INPUT = DEM_ROOT / "data" / "sozzi_combined_input.csv"
sys.path.insert(0, str(DEM_ROOT / "src"))
sys.path.insert(0, str(HERE))

from dem2017.model import DEMConfig, DEMModel  # noqa: E402
from dem2017.pif import PIFConfig, solve_critical_flow  # noqa: E402
from smooth_geometry import SozziSmoothContractionGeometry  # noqa: E402


INLET_DIAMETER_M = 0.0432
THROAT_DIAMETER_M = 0.0127
CONTRACTION_LENGTH_M = 0.0445
ROUGHNESS_M = 10.16e-6


def run_case(payload: tuple[dict, str, float]) -> dict:
    row, derivative_form, max_step_fraction = payload
    started = time.perf_counter()
    total_length = float(row["L_m"])
    straight_length = total_length - CONTRACTION_LENGTH_M
    geometry = SozziSmoothContractionGeometry(
        straight_length=straight_length,
        throat_diameter=THROAT_DIAMETER_M,
        inlet_diameter=INLET_DIAMETER_M,
        contraction_length=CONTRACTION_LENGTH_M,
    )
    base = {
        "case_id": row["run_id"],
        "geometry_id": row["geometry_id"],
        "P0_Pa": float(row["P0_Pa"]),
        "T0_K": float(row["T0_K"]),
        "Pb_Pa": float(row["Pb_Pa"]),
        "D_m": THROAT_DIAMETER_M,
        "L_over_D_total": float(row["L_over_D"]),
        "contraction_length_m": CONTRACTION_LENGTH_M,
        "straight_length_m": straight_length,
        "total_model_length_m": geometry.length,
        "inlet_diameter_m": INLET_DIAMETER_M,
        "area_ratio_Ain_over_Aconstant": geometry.area_ratio,
        "G_exp_kgm2s": float(row["G_exp_kgm2s"]),
        "derivative_form": derivative_form,
        "roughness_m": ROUGHNESS_M,
        "K_entry": 0.0,
        "geometry_basis": "HENDRICKSON2022_EQ10_1_TO_10_3_SINE_CONTRACTION",
        "data_quality_tag": row.get("data_quality_tag", ""),
    }
    try:
        model = DEMModel(
            p0=base["P0_Pa"],
            T0=base["T0_K"],
            geometry=geometry,
            config=DEMConfig(
                roughness_m=ROUGHNESS_M,
                derivative_form=derivative_form,
                max_step_fraction=max_step_fraction,
                method="RK45",
            ),
        )
        result = solve_critical_flow(model, PIFConfig(relative_tolerance=1.0e-4))
        G_constant = result.m_dot_crit / geometry.throat_area if result.success else math.nan
        base.update(
            success=result.success,
            status=result.status,
            failure_reason=result.failure_reason,
            G_DEM_inlet_plane_kgm2s=result.G_crit,
            G_DEM_constant_section_kgm2s=G_constant,
            m_dot_DEM_kg_s=result.m_dot_crit,
            p_crit_DEM_Pa=result.p_crit,
            z_crit_DEM_m=result.z_crit,
            z_crit_from_constant_section_inlet_m=result.z_crit - CONTRACTION_LENGTH_M,
            pif_iterations=result.iterations,
            runtime_s=result.runtime_s,
        )
    except Exception as exc:
        base.update(
            success=False,
            status="INPUT_OR_MODEL_ERROR",
            failure_reason=f"{type(exc).__name__}: {exc}",
            G_DEM_inlet_plane_kgm2s=math.nan,
            G_DEM_constant_section_kgm2s=math.nan,
            m_dot_DEM_kg_s=math.nan,
            p_crit_DEM_Pa=math.nan,
            z_crit_DEM_m=math.nan,
            z_crit_from_constant_section_inlet_m=math.nan,
            pif_iterations=0,
            runtime_s=time.perf_counter() - started,
        )
    return base


def summarize(points: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    groupings = (
        ("overall", [("ALL_NOZZLE2", points)]),
        ("L_over_D_total", list(points.groupby("L_over_D_total", sort=True))),
    )
    for grouping, groups in groupings:
        for group, frame in groups:
            valid = frame["success"] & frame["G_DEM_constant_section_kgm2s"].notna()
            used = frame.loc[valid]
            rel = (
                used["G_DEM_constant_section_kgm2s"] / used["G_exp_kgm2s"] - 1.0
            )
            rows.append(
                {
                    "grouping": grouping,
                    "group": group,
                    "n_total": len(frame),
                    "n_success": int(valid.sum()),
                    "MAPE_pct": 100.0 * rel.abs().mean() if len(rel) else math.nan,
                    "mean_signed_error_pct": 100.0 * rel.mean() if len(rel) else math.nan,
                    "median_abs_error_pct": 100.0 * rel.abs().median() if len(rel) else math.nan,
                    "P90_abs_error_pct": 100.0 * rel.abs().quantile(0.90) if len(rel) else math.nan,
                    "within_10pct_pct": 100.0 * (rel.abs() <= 0.10).mean() if len(rel) else math.nan,
                    "within_20pct_pct": 100.0 * (rel.abs() <= 0.20).mean() if len(rel) else math.nan,
                }
            )
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--one-per-geometry", action="store_true")
    parser.add_argument("--derivative-form", choices=("paper", "algebraic"), default="algebraic")
    parser.add_argument("--max-step-fraction", type=float, default=1.0 / 160.0)
    parser.add_argument("--output-dir", type=Path, default=HERE / "results")
    args = parser.parse_args()

    data = pd.read_csv(INPUT)
    data = data.loc[data["input_origin"] == "ADDED_SCREENED56_REGISTRY"].copy()
    if len(data) != 56:
        raise AssertionError(f"expected 56 Nozzle 2 records, found {len(data)}")
    if not data["D_m"].sub(THROAT_DIAMETER_M).abs().lt(1e-12).all():
        raise AssertionError("unexpected Nozzle 2 throat diameter")
    if not data["L_m"].gt(CONTRACTION_LENGTH_M).all():
        raise AssertionError("total path length must exceed contraction length")
    if args.one_per_geometry:
        data = data.groupby("geometry_id", sort=True, as_index=False).first()
    if args.limit:
        data = data.head(args.limit)

    payloads = [
        (row, args.derivative_form, args.max_step_fraction)
        for row in data.to_dict(orient="records")
    ]
    if args.workers <= 1:
        records = [run_case(payload) for payload in payloads]
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            records = list(pool.map(run_case, payloads, chunksize=2))

    points = pd.DataFrame(records)
    points["error_DEM_pct"] = 100.0 * (
        points["G_DEM_constant_section_kgm2s"] / points["G_exp_kgm2s"] - 1.0
    )
    points["critical_flow_applicable"] = points["p_crit_DEM_Pa"] > points["Pb_Pa"]
    metrics = summarize(points)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    suffix = args.derivative_form
    points_path = args.output_dir / f"sozzi_nozzle2_smooth_{suffix}.csv"
    metrics_path = args.output_dir / f"sozzi_nozzle2_smooth_metrics_{suffix}.csv"
    manifest_path = args.output_dir / f"sozzi_nozzle2_smooth_manifest_{suffix}.json"
    points.to_csv(points_path, index=False)
    metrics.to_csv(metrics_path, index=False)
    manifest_path.write_text(
        json.dumps(
            {
                "input": str(INPUT),
                "rows": len(points),
                "success": int(points["success"].sum()),
                "critical_flow_applicable": int(points["critical_flow_applicable"].sum()),
                "derivative_form": args.derivative_form,
                "max_step_fraction": args.max_step_fraction,
                "entrance_loss_coefficient": 0.0,
                "geometry_source": "Hendrickson et al. 2022, Fig. 10.1 and Eqs. 10.1-10.3",
                "inlet_diameter_m": INLET_DIAMETER_M,
                "throat_diameter_m": THROAT_DIAMETER_M,
                "contraction_length_m": CONTRACTION_LENGTH_M,
                "mass_flux_reporting_area": "12.7 mm constant-section area",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(points[[
        "case_id", "L_over_D_total", "success", "status",
        "G_exp_kgm2s", "G_DEM_constant_section_kgm2s", "error_DEM_pct",
    ]].to_string(index=False))
    print("\nMetrics")
    print(metrics.to_string(index=False))
    print(f"\nWrote {points_path}")


if __name__ == "__main__":
    main()

