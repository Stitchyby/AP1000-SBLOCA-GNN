"""Run the 2017 DEM on Marviken with the reported rounded entrances.

No empirical entrance-loss coefficient is applied.  Irreversible loss inside
the modeled domain is only the DEM wall-shear closure.  The area-contraction
term is supplied by the explicit circular-arc geometry.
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
INPUT = DEM_ROOT / "data" / "henry1970_hydraulic_frozen735.csv"
sys.path.insert(0, str(DEM_ROOT / "src"))
sys.path.insert(0, str(HERE))

from dem2017.model import DEMConfig, DEMModel  # noqa: E402
from dem2017.pif import PIFConfig, solve_critical_flow  # noqa: E402
from rounded_geometry import RoundedEntranceTubeGeometry  # noqa: E402


# MXC-301 Table 3:1.  Lengths are in metres here.  Only geometries present in
# the frozen Marviken validation dataset are listed.
MARVIKEN_GEOMETRY = {
    "MARVIKEN_D200_L590": {"entrance_height_m": 0.100, "entrance_radius_m": 0.100},
    "MARVIKEN_D300_L290": {"entrance_height_m": 0.150, "entrance_radius_m": 0.150},
    "MARVIKEN_D300_L511": {"entrance_height_m": 0.150, "entrance_radius_m": 0.150},
    "MARVIKEN_D300_L895": {"entrance_height_m": 0.150, "entrance_radius_m": 0.150},
    "MARVIKEN_D300_L1116": {"entrance_height_m": 0.150, "entrance_radius_m": 0.150},
    "MARVIKEN_D500_L166": {"entrance_height_m": 0.225, "entrance_radius_m": 0.250},
    "MARVIKEN_D500_L730": {"entrance_height_m": 0.225, "entrance_radius_m": 0.250},
}


def run_case(payload: tuple[dict, str, float, float]) -> dict:
    row, derivative_form, regularization_fraction, max_step_fraction = payload
    started = time.perf_counter()
    geometry_id = str(row["geometry_id"])
    dimensions = MARVIKEN_GEOMETRY[geometry_id]
    geometry = RoundedEntranceTubeGeometry(
        straight_length=float(row["L_m"]),
        diameter=float(row["D_m"]),
        entrance_height=dimensions["entrance_height_m"],
        entrance_radius=dimensions["entrance_radius_m"],
        regularization_fraction=regularization_fraction,
    )
    base = {
        "case_id": row["run_id"],
        "geometry_id": geometry_id,
        "time_s": row.get("time_s"),
        "P0_Pa": float(row["P0_Pa"]),
        "T0_K": float(row["T0_K"]),
        "Pb_Pa": float(row["Pb_Pa"]),
        "D_m": float(row["D_m"]),
        "straight_length_m": float(row["L_m"]),
        "entrance_height_m": geometry.entrance_height,
        "entrance_radius_m": geometry.entrance_radius,
        "total_model_length_m": geometry.length,
        "inlet_diameter_m": 2.0 * geometry.inlet_radius,
        "area_ratio_Ain_over_Aconstant": geometry.area_ratio,
        "G_exp_kgm2s": float(row["G_exp_kgm2s"]),
        "derivative_form": derivative_form,
        "roughness_m": 25.0e-6,
        "K_entry": 0.0,
        "geometry_basis": "MXC301_TABLE3_1_CIRCULAR_ARC_PLUS_CONSTANT_DIAMETER",
    }
    try:
        model = DEMModel(
            p0=base["P0_Pa"],
            T0=base["T0_K"],
            geometry=geometry,
            config=DEMConfig(
                roughness_m=base["roughness_m"],
                derivative_form=derivative_form,
                max_step_fraction=max_step_fraction,
                method="RK45",
            ),
        )
        result = solve_critical_flow(model, PIFConfig(relative_tolerance=1.0e-4))
        # The existing PIF API reports flux on geometry.inlet_area.  Marviken
        # reports flux on the constant-diameter test-section area.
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
            z_crit_from_constant_section_inlet_m=result.z_crit - geometry.entrance_height,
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
    for grouping, groups in (
        ("overall", [("ALL", points)]),
        ("geometry_id", list(points.groupby("geometry_id"))),
    ):
        for group, frame in groups:
            valid = frame["success"] & frame["G_DEM_constant_section_kgm2s"].notna()
            used = frame.loc[valid]
            rel = (
                used["G_DEM_constant_section_kgm2s"] - used["G_exp_kgm2s"]
            ) / used["G_exp_kgm2s"]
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
                    "within_20pct_pct": 100.0 * (rel.abs() <= 0.20).mean() if len(rel) else math.nan,
                }
            )
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--one-per-geometry", action="store_true")
    parser.add_argument("--geometry")
    parser.add_argument("--derivative-form", choices=("paper", "algebraic"), default="paper")
    parser.add_argument("--regularization-fraction", type=float, default=1.0e-4)
    parser.add_argument("--max-step-fraction", type=float, default=1.0 / 160.0)
    parser.add_argument("--output-dir", type=Path, default=HERE / "results")
    args = parser.parse_args()

    data = pd.read_csv(INPUT)
    data = data.loc[data["source"] == "MARVIKEN"].copy()
    unknown = sorted(set(data["geometry_id"]) - set(MARVIKEN_GEOMETRY))
    if unknown:
        raise ValueError(f"Missing rounded-entry dimensions for: {unknown}")
    if args.geometry:
        data = data.loc[data["geometry_id"] == args.geometry]
    if args.one_per_geometry:
        data = data.groupby("geometry_id", sort=True, as_index=False).first()
    if args.limit:
        data = data.head(args.limit)

    payloads = [
        (row, args.derivative_form, args.regularization_fraction, args.max_step_fraction)
        for row in data.to_dict(orient="records")
    ]
    if args.workers <= 1:
        records = [run_case(payload) for payload in payloads]
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            records = list(pool.map(run_case, payloads, chunksize=2))
    points = pd.DataFrame(records)
    points["error_DEM_pct"] = 100.0 * (
        points["G_DEM_constant_section_kgm2s"] - points["G_exp_kgm2s"]
    ) / points["G_exp_kgm2s"]
    points["critical_flow_applicable"] = points["p_crit_DEM_Pa"] > points["Pb_Pa"]
    metrics = summarize(points)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    suffix = f"{args.derivative_form}_reg{args.regularization_fraction:g}"
    points_path = args.output_dir / f"marviken_rounded_{suffix}.csv"
    metrics_path = args.output_dir / f"marviken_rounded_metrics_{suffix}.csv"
    manifest_path = args.output_dir / f"marviken_rounded_manifest_{suffix}.json"
    points.to_csv(points_path, index=False)
    metrics.to_csv(metrics_path, index=False)
    manifest_path.write_text(
        json.dumps(
            {
                "input": str(INPUT),
                "rows": len(points),
                "success": int(points["success"].sum()),
                "derivative_form": args.derivative_form,
                "regularization_fraction": args.regularization_fraction,
                "max_step_fraction": args.max_step_fraction,
                "entrance_loss_coefficient": 0.0,
                "geometry_source": "MXC-301 Table 3:1 and Figs. 3:3/3:5",
                "mass_flux_reporting_area": "constant-diameter test-section area",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(points[["case_id", "geometry_id", "success", "status", "G_exp_kgm2s", "G_DEM_constant_section_kgm2s", "error_DEM_pct"]].to_string(index=False))
    print("\nMetrics")
    print(metrics.to_string(index=False))
    print(f"\nWrote {points_path}")


if __name__ == "__main__":
    main()

