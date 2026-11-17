"""Audit the user-digitized Sozzi Nozzle 2 points from Kim (2015) Fig. 5.

The script does not edit the source CSV or the project master database.  It
creates a traceable audit table and identifies points compatible with the
frozen Henry liquid-inlet branch.
"""

from __future__ import annotations

from pathlib import Path
import re

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image
from iapws import IAPWS97
from scipy.ndimage import distance_transform_edt


HERE = Path(__file__).resolve().parent
SOURCE_DIR = Path(r"D:\TRANSFORM_Codex\HF\Sozzi数据点")
SOURCE_CSV = SOURCE_DIR / "Sozzi数据点.csv"
SOURCE_FIGURE = SOURCE_DIR / "Sozzi数据点D为12.7mmextend论文里面罗列的数据.png"
MASTER_CSV = Path(r"D:\TRANSFORM_Codex\HF\HF_M0_M1\data\critical_flow_master.csv")

P0_PA = 6.56e6
D_M = 0.0127
CONVERGING_LENGTH_M = 0.04445  # 1.75 in, the rounded converging section
FIG_X_MIN = 9.0e5
FIG_X_MAX = 1.3e6
FIG_LEFT_PX = 151
FIG_RIGHT_PX = 720

# Major y tick centers measured from the supplied 806x620 raster.  The y axis
# is logarithmic.  Fitting the tick centers avoids assuming the unlabeled lower
# axis limit.
FIG_Y_TICK_PX = np.array([33, 82, 146, 235, 388], dtype=float)
FIG_Y_TICK_VALUE = np.array([1e5, 8e4, 6e4, 4e4, 2e4], dtype=float)

COLORS = {
    8.5: "#d62728",
    18.5: "#ff7f0e",
    28.5: "#2ca02c",
    53.5: "#1f77b4",
    143.5: "#9467bd",
}


def load_digitized() -> pd.DataFrame:
    raw = pd.read_csv(SOURCE_CSV, header=[0, 1])
    rows: list[dict[str, float | int | str]] = []
    for col_index in range(0, raw.shape[1], 2):
        group = str(raw.columns[col_index][0])
        match = re.fullmatch(r"LD([0-9.]+)", group)
        if not match:
            raise RuntimeError(f"unexpected group header: {group}")
        ld = float(match.group(1))
        pair = raw.iloc[:, [col_index, col_index + 1]].dropna()
        for point_index, (h0, flux) in enumerate(pair.itertuples(index=False, name=None), 1):
            rows.append({
                "digitized_group": group,
                "point_index_within_group": point_index,
                "L_over_D_total": ld,
                "h0_digitized_Jkg": float(h0),
                "G_exp_digitized_kgm2s": float(flux),
            })
    return pd.DataFrame(rows)


def y_pixel(flux: np.ndarray) -> np.ndarray:
    slope, intercept = np.polyfit(np.log10(FIG_Y_TICK_VALUE), FIG_Y_TICK_PX, 1)
    return intercept + slope * np.log10(flux)


def add_figure_checks(points: pd.DataFrame) -> pd.DataFrame:
    image = np.array(Image.open(SOURCE_FIGURE).convert("L"))
    dark_distance = distance_transform_edt(image >= 120)
    x_px = FIG_LEFT_PX + (
        (points["h0_digitized_Jkg"].to_numpy() - FIG_X_MIN)
        / (FIG_X_MAX - FIG_X_MIN)
        * (FIG_RIGHT_PX - FIG_LEFT_PX)
    )
    y_px = y_pixel(points["G_exp_digitized_kgm2s"].to_numpy())
    x_index = np.rint(x_px).astype(int)
    y_index = np.rint(y_px).astype(int)
    out = points.copy()
    out["figure_x_px_reconstructed"] = x_px
    out["figure_y_px_reconstructed"] = y_px
    out["nearest_dark_mark_distance_px"] = dark_distance[y_index, x_index]
    out["within_3px_of_source_mark"] = out["nearest_dark_mark_distance_px"] <= 3.0
    return out


def add_physics_and_provenance(points: pd.DataFrame) -> pd.DataFrame:
    sat = IAPWS97(P=P0_PA / 1e6, x=0)
    hf = sat.h * 1e3
    out = points.copy()
    out["source"] = "SOZZI_SUTHERLAND"
    out["source_dataset"] = "Kim 2015 Fig. 5 replot, user digitization"
    out["source_file"] = str(SOURCE_CSV)
    out["source_figure"] = str(SOURCE_FIGURE)
    out["P0_nominal_Pa"] = P0_PA
    out["D_m"] = D_M
    out["L_total_m"] = out["L_over_D_total"] * D_M
    out["L_converging_m"] = CONVERGING_LENGTH_M
    out["L_straight_m"] = out["L_total_m"] - CONVERGING_LENGTH_M
    out["L_over_D_straight"] = out["L_straight_m"] / D_M
    out["entrance_type"] = "WELL_ROUNDED_NOZZLE2"
    out["K_entry_reference"] = 0.0
    out["K_entry_note"] = "Later Darby modeling value; not an original measured loss coefficient"
    out["roughness_m"] = np.nan
    out["roughness_note"] = (
        "Original test-tube roughness was unavailable; later Darby modeling "
        "assumed 0.01016 mm (10.16 micrometres), not a measured value"
    )
    out["Pb_assumed_Pa"] = 101325.0
    out["Tsat_at_nominal_P0_K"] = sat.T
    out["hf_at_nominal_P0_Jkg"] = hf
    out["enthalpy_margin_below_hf_Jkg"] = hf - out["h0_digitized_Jkg"]
    out["H0_liquid_branch_eligible"] = out["h0_digitized_Jkg"] <= hf

    temperatures: list[float] = []
    for h0, eligible in zip(out["h0_digitized_Jkg"], out["H0_liquid_branch_eligible"]):
        temperatures.append(IAPWS97(P=P0_PA / 1e6, h=h0 / 1e3).T if eligible else np.nan)
    out["T0_reconstructed_K"] = temperatures
    out["subcooling_reconstructed_K"] = sat.T - out["T0_reconstructed_K"]
    out["subcooling_ge_2K"] = out["subcooling_reconstructed_K"] >= 2.0
    out["subcooling_ge_4K"] = out["subcooling_reconstructed_K"] >= 4.0
    out["near_saturation_sensitivity_flag"] = (
        out["H0_liquid_branch_eligible"] & (out["subcooling_reconstructed_K"] < 2.0)
    )
    out["recommended_role"] = np.where(
        out["H0_liquid_branch_eligible"],
        "SECONDARY_VALIDATION_H0_LIQUID_BRANCH",
        "HOLD_OUTSIDE_H0_LIQUID_BRANCH",
    )
    out["data_grade"] = "SECONDARY_PLOT_DIGITIZATION"
    out["measurement_uncertainty_available"] = False
    out["quality_note"] = (
        "Marker location is traceable to Kim 2015 Fig. 5; original pointwise P0, run ID, "
        "and measured uncertainty are unavailable. Do not use for calibration."
    )

    h_per_pixel = (FIG_X_MAX - FIG_X_MIN) / (FIG_RIGHT_PX - FIG_LEFT_PX)
    y_slope, _ = np.polyfit(np.log10(FIG_Y_TICK_VALUE), FIG_Y_TICK_PX, 1)
    relative_g_per_pixel = np.exp(np.log(10.0) / abs(y_slope)) - 1.0
    out["figure_h0_scale_Jkg_per_px"] = h_per_pixel
    out["figure_G_relative_scale_per_px"] = relative_g_per_pixel
    out["nominal_2px_h0_reading_resolution_Jkg"] = 2.0 * h_per_pixel
    out["nominal_2px_G_reading_resolution_pct"] = 200.0 * relative_g_per_pixel
    return out


def add_master_reconciliation(points: pd.DataFrame) -> pd.DataFrame:
    master = pd.read_csv(MASTER_CSV)
    master = master[
        (master["source"] == "SOZZI_SUTHERLAND")
        & master["geometry_id"].str.contains("NOZZLE2", na=False)
    ][["geometry_id", "run_id", "L_over_D", "h0_Jkg", "G_exp_kgm2s", "data_grade"]]
    lookup = master.rename(columns={
        "L_over_D": "L_over_D_total",
        "h0_Jkg": "h0_digitized_Jkg",
        "G_exp_kgm2s": "G_exp_digitized_kgm2s",
        "data_grade": "master_data_grade",
    })
    out = points.merge(
        lookup,
        on=["L_over_D_total", "h0_digitized_Jkg", "G_exp_digitized_kgm2s"],
        how="left",
        validate="one_to_one",
    )
    out["exactly_present_in_project_master"] = out["run_id"].notna()
    if len(out) != 123 or not out["exactly_present_in_project_master"].all():
        raise RuntimeError("digitized source does not reconcile exactly to project master")
    return out


def geometry_summary(points: pd.DataFrame) -> pd.DataFrame:
    return points.groupby(["geometry_id", "L_over_D_total"], as_index=False).agg(
        n_digitized=("run_id", "size"),
        n_H0_liquid_candidates=("H0_liquid_branch_eligible", "sum"),
        n_subcooling_ge_2K=("subcooling_ge_2K", "sum"),
        n_subcooling_ge_4K=("subcooling_ge_4K", "sum"),
        n_near_saturation_sensitivity=("near_saturation_sensitivity_flag", "sum"),
        L_total_m=("L_total_m", "first"),
        L_straight_m=("L_straight_m", "first"),
        L_over_D_straight=("L_over_D_straight", "first"),
        h0_min_Jkg=("h0_digitized_Jkg", "min"),
        h0_max_Jkg=("h0_digitized_Jkg", "max"),
        G_min_kgm2s=("G_exp_digitized_kgm2s", "min"),
        G_max_kgm2s=("G_exp_digitized_kgm2s", "max"),
        subcooling_min_K=("subcooling_reconstructed_K", "min"),
        subcooling_median_K=("subcooling_reconstructed_K", "median"),
        subcooling_max_K=("subcooling_reconstructed_K", "max"),
        marker_distance_median_px=("nearest_dark_mark_distance_px", "median"),
        marker_distance_max_px=("nearest_dark_mark_distance_px", "max"),
    )


def make_overlay(points: pd.DataFrame) -> None:
    image = np.array(Image.open(SOURCE_FIGURE).convert("RGB"))
    # Crop out the printed caption so the audit legend remains separate from
    # the source figure text while retaining both axes and axis titles.
    image = image[:525, :, :]
    fig, ax = plt.subplots(figsize=(10.4, 7.2), dpi=140)
    ax.imshow(image)
    for ld, frame in points.groupby("L_over_D_total"):
        ax.scatter(
            frame["figure_x_px_reconstructed"],
            frame["figure_y_px_reconstructed"],
            s=16,
            color=COLORS[float(ld)],
            edgecolor="white",
            linewidth=0.4,
            alpha=0.75,
            label=f"Digitized L/D={ld:g}",
        )
    ax.set_axis_off()
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.10), ncol=3, fontsize=8)
    fig.suptitle("Digitized-point overlay on Kim (2015) Fig. 5", fontsize=12)
    fig.savefig(HERE / "fig5_digitization_overlay.png", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    points = load_digitized()
    if points.duplicated(["L_over_D_total", "h0_digitized_Jkg", "G_exp_digitized_kgm2s"]).any():
        raise RuntimeError("exact duplicate digitized point")
    points = add_figure_checks(points)
    points = add_physics_and_provenance(points)
    points = add_master_reconciliation(points)
    summary = geometry_summary(points)

    preferred = [
        "source", "source_dataset", "geometry_id", "run_id", "digitized_group",
        "point_index_within_group", "P0_nominal_Pa", "D_m", "L_total_m",
        "L_over_D_total", "L_converging_m", "L_straight_m", "L_over_D_straight",
        "h0_digitized_Jkg", "G_exp_digitized_kgm2s", "T0_reconstructed_K",
        "subcooling_reconstructed_K", "Tsat_at_nominal_P0_K",
        "hf_at_nominal_P0_Jkg", "enthalpy_margin_below_hf_Jkg",
        "H0_liquid_branch_eligible", "subcooling_ge_2K", "subcooling_ge_4K",
        "near_saturation_sensitivity_flag", "recommended_role", "data_grade",
        "nearest_dark_mark_distance_px", "within_3px_of_source_mark",
        "exactly_present_in_project_master", "measurement_uncertainty_available",
        "entrance_type", "K_entry_reference", "K_entry_note", "roughness_m",
        "roughness_note", "Pb_assumed_Pa", "quality_note", "source_file",
        "source_figure",
    ]
    remainder = [column for column in points.columns if column not in preferred]
    points[preferred + remainder].to_csv(HERE / "sozzi_fig5_point_audit.csv", index=False)
    points[points["H0_liquid_branch_eligible"]][preferred + remainder].to_csv(
        HERE / "sozzi_fig5_h0_liquid_candidates.csv", index=False
    )
    summary.to_csv(HERE / "sozzi_fig5_geometry_summary.csv", index=False)
    make_overlay(points)
    print({
        "all_digitized": len(points),
        "H0_liquid_candidates": int(points["H0_liquid_branch_eligible"].sum()),
        "subcooling_ge_2K": int(points["subcooling_ge_2K"].sum()),
        "subcooling_ge_4K": int(points["subcooling_ge_4K"].sum()),
        "max_marker_distance_px": float(points["nearest_dark_mark_distance_px"].max()),
        "all_in_master": bool(points["exactly_present_in_project_master"].all()),
    })


if __name__ == "__main__":
    main()
