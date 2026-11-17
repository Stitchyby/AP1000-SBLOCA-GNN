"""Infer the DEM-implied Marviken rounded-entry loss coefficient.

This is a diagnostic of the explicit-geometry DEM result, not a fit to the
experimental mass flux.  It integrates each stored critical solution only to
the end of the rounded contraction and evaluates the mechanical total-pressure
loss between the finite-area inlet plane and the constant-diameter section.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys

import pandas as pd


HERE = Path(__file__).resolve().parent
DEM_ROOT = Path(r"D:\TRANSFORM_Codex\HF\DEM_2017_Reproduction")
RESULTS = HERE / "results"
INPUT = RESULTS / "marviken_rounded_algebraic_reg0.0001.csv"
sys.path.insert(0, str(DEM_ROOT / "src"))
sys.path.insert(0, str(HERE))

from dem2017.model import DEMConfig, DEMModel, FlowStatus  # noqa: E402
from rounded_geometry import RoundedEntranceTubeGeometry  # noqa: E402


@dataclass(frozen=True)
class EntranceSegment:
    base: RoundedEntranceTubeGeometry

    @property
    def length(self) -> float:
        return self.base.entrance_height

    @property
    def inlet_area(self) -> float:
        return self.base.inlet_area

    def at(self, z: float):
        return self.base.at(min(max(float(z), 0.0), self.length))


def calculate(row: dict) -> dict:
    geometry = RoundedEntranceTubeGeometry(
        straight_length=float(row["straight_length_m"]),
        diameter=float(row["D_m"]),
        entrance_height=float(row["entrance_height_m"]),
        entrance_radius=float(row["entrance_radius_m"]),
        regularization_fraction=1.0e-4,
    )
    segment = EntranceSegment(geometry)
    model = DEMModel(
        p0=float(row["P0_Pa"]),
        T0=float(row["T0_K"]),
        geometry=segment,
        config=DEMConfig(
            roughness_m=float(row["roughness_m"]),
            derivative_form="algebraic",
            max_step_fraction=1.0 / 160.0,
            method="RK45",
        ),
    )
    result = model.integrate(float(row["G_DEM_inlet_plane_kgm2s"]))
    base = {
        "case_id": row["case_id"],
        "geometry_id": row["geometry_id"],
        "P0_Pa": float(row["P0_Pa"]),
        "T0_K": float(row["T0_K"]),
        "G_constant_kgm2s": float(row["G_DEM_constant_section_kgm2s"]),
        "mass_flow_kg_s": float(row["m_dot_DEM_kg_s"]),
        "area_ratio_Ain_over_Aconstant": geometry.area_ratio,
        "integration_status": result.status.value,
        "integration_message": result.message,
    }
    if result.status != FlowStatus.POSSIBLE or not result.trajectory:
        return base | {
            "success": False,
            "failure_reason": result.message,
        }

    trajectory = result.trajectory
    p_exit = float(trajectory["p"][-1])
    u_exit = float(trajectory["u_m"][-1])
    rho_exit = float(trajectory["rho_m"][-1])
    X_exit = float(trajectory["X"][-1])
    y_exit = float(trajectory["y"][-1])
    rho_inlet = 1.0 / model.inlet.v_m
    u_inlet = float(row["G_DEM_inlet_plane_kgm2s"]) / rho_inlet
    q_inlet = 0.5 * rho_inlet * u_inlet**2
    q_exit = 0.5 * rho_exit * u_exit**2
    pressure_drop = float(row["P0_Pa"]) - p_exit

    # If the stored P0 is treated as a static pressure at the finite-area DEM
    # inlet (as the current code does), the total-pressure loss is
    # (p_in+q_in)-(p_e+q_e).  The user's reservoir-stagnation formula omits
    # q_in and is included only to show the size of that boundary correction.
    K_raw_zero_upstream_velocity = pressure_drop / q_exit - 1.0
    K_total_pressure = (pressure_drop + q_inlet - q_exit) / q_exit

    return base | {
        "success": True,
        "failure_reason": "",
        "p_constant_section_inlet_Pa": p_exit,
        "rho_inlet_kgm3": rho_inlet,
        "rho_constant_section_inlet_kgm3": rho_exit,
        "u_inlet_plane_ms": u_inlet,
        "u_constant_section_inlet_ms": u_exit,
        "q_inlet_Pa": q_inlet,
        "q_constant_section_inlet_Pa": q_exit,
        "pressure_drop_Pa": pressure_drop,
        "K_raw_assuming_zero_upstream_velocity": K_raw_zero_upstream_velocity,
        "K_DEM_total_pressure_loss": K_total_pressure,
        "X_at_constant_section_inlet": X_exit,
        "y_at_constant_section_inlet": y_exit,
        "stable_phase_present_at_constant_section_inlet": y_exit > 1.0e-8,
        "p_onset_Pa": model.p_onset,
        "p_exit_below_onset": p_exit <= model.p_onset,
    }


def metric_rows(points: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for grouping, groups in (
        ("overall", [("ALL", points)]),
        ("geometry_id", list(points.groupby("geometry_id", sort=True))),
        ("test_id", list(points.assign(test_id=points.case_id.str.split("_").str[0]).groupby("test_id", sort=True))),
    ):
        for group, frame in groups:
            valid = frame.loc[frame.success & ~frame.stable_phase_present_at_constant_section_inlet]
            all_success = frame.loc[frame.success]
            rows.append(
                {
                    "grouping": grouping,
                    "group": group,
                    "n_total": len(frame),
                    "n_success": len(all_success),
                    "n_single_liquid_at_arc_exit": len(valid),
                    "K_DEM_median_single_liquid": valid.K_DEM_total_pressure_loss.median(),
                    "K_DEM_mean_single_liquid": valid.K_DEM_total_pressure_loss.mean(),
                    "K_DEM_P05_single_liquid": valid.K_DEM_total_pressure_loss.quantile(0.05),
                    "K_DEM_P95_single_liquid": valid.K_DEM_total_pressure_loss.quantile(0.95),
                    "K_DEM_median_all": all_success.K_DEM_total_pressure_loss.median(),
                    "raw_K_median_all": all_success.K_raw_assuming_zero_upstream_velocity.median(),
                    "median_qin_over_qexit": (all_success.q_inlet_Pa / all_success.q_constant_section_inlet_Pa).median(),
                }
            )
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    source = pd.read_csv(INPUT)
    if args.limit:
        source = source.head(args.limit)
    payloads = source.to_dict(orient="records")
    if args.workers <= 1:
        records = [calculate(row) for row in payloads]
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            records = list(pool.map(calculate, payloads, chunksize=4))
    points = pd.DataFrame(records)
    summary = metric_rows(points)

    points_path = RESULTS / "marviken_inferred_entrance_k.csv"
    summary_path = RESULTS / "marviken_inferred_entrance_k_summary.csv"
    manifest_path = RESULTS / "marviken_inferred_entrance_k_manifest.json"
    points.to_csv(points_path, index=False)
    summary.to_csv(summary_path, index=False)
    manifest_path.write_text(
        json.dumps(
            {
                "input": str(INPUT),
                "rows": len(points),
                "success": int(points.success.sum()),
                "single_liquid_at_arc_exit": int((points.success & ~points.stable_phase_present_at_constant_section_inlet).sum()),
                "definition": "[(p_static_in+q_in)-(p_static_arc_exit+q_arc_exit)]/q_arc_exit",
                "interpretation": "DEM-implied distributed-friction equivalent; not an experimental local-loss measurement",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print(summary.to_string(index=False))
    print(f"Wrote {points_path}")


if __name__ == "__main__":
    main()

