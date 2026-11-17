"""Generate cross-condition figures for strict Henry (1970) + hydraulic loss.

The thermal/critical-flow closure is the unmodified Henry (1970) finite-L/D
implementation.  Existing frozen project hydraulics are reused so this run is
directly comparable with the established Park/Sozzi/Marviken database:

* Park: geometry-level total loss from independent cold-water tests;
* Sozzi and Marviken: K + f_D L/D from the frozen M2-H1R metadata;
* LOFT L3-1: project-frozen slightly rounded entrance K=0.23 and
  epsilon=25 micrometres, with Darcy friction from Colebrook.

Entrance type affects only Henry's finite-length quality closure.  Hydraulic
entry losses are represented once by the supplied hydraulic model; Henry's
fixed C loss is not added a second time.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np
import pandas as pd


WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
HF_PARENT = Path(r"D:\TRANSFORM_Codex\HF")
if str(HF_PARENT) not in sys.path:
    sys.path.insert(0, str(HF_PARENT))

from HF_M0_M1.baseline.solver_hf1971 import HF1971Config
from HF_M0_M1.m2_ehf_h1 import DarcyHydraulicModel, ParkTotalHydraulicModel
from HF_M0_M1.m2_ehf_henry1970 import Henry1970EHFSolver
from HF_M0_M1.m2_h1.total_cold_loss import model_from_summary
from HF_M0_M1.scripts.run_m2_h1 import _input_kwargs


DEFAULT_OUTPUT = (
    WORKSPACE_ROOT
    / "AP1000_test"
    / "HF_validation"
    / "Henry1970_hydraulic_comparison_2026-10-12"
)
M2H1R_INPUT = HF_PARENT / "HF_M0_M1" / "results" / "m2_h1r" / "M2H1R_all_points.csv"
PARK_HYDRAULICS = HF_PARENT / "HF_M0_M1" / "results" / "m2_h1r" / "PARK_total_loss_by_geometry.csv"
L3_INPUT = (
    WORKSPACE_ROOT
    / "AP1000_test"
    / "HF_validation"
    / "L3_1_manual_redigitized_uniform_dataset_2026-10-11"
    / "L3_1_manual_complete_23_99s_1s.csv"
)

SOURCE_COLORS = {
    "PARK": "#4472C4",
    "SOZZI_SUTHERLAND": "#70AD47",
    "MARVIKEN": "#A5A5A5",
    "LOFT_L3-1": "#ED7D31",
}
SOURCE_LABELS = {
    "PARK": "Park",
    "SOZZI_SUTHERLAND": "Sozzi Nozzle 3",
    "MARVIKEN": "Marviken",
    "LOFT_L3-1": "LOFT L3-1",
}


def entrance_for(source: str, geometry_id: str) -> tuple[str, str]:
    if source == "PARK":
        return "sharp", "Park test-section drawing: abrupt contraction into the constant-area tube"
    if source == "SOZZI_SUTHERLAND":
        return "sharp", "Sozzi Nozzle 3: square entrance"
    if source == "MARVIKEN":
        return "smooth", "Marviken nozzle: documented rounded entrance"
    if source == "LOFT_L3-1":
        return "smooth", "Project-wide frozen slightly rounded entrance assumption (2026-10-21)"
    raise ValueError(f"unknown source {source!r} for {geometry_id!r}")


def metric_record(frame: pd.DataFrame, *, scope: str, value: str) -> dict[str, object]:
    error = frame["relative_error_pct"].dropna()
    return {
        "scope": scope,
        "scope_value": value,
        "n": int(len(error)),
        "MAPE_pct": float(error.abs().mean()),
        "bias_pct": float(error.mean()),
        "median_error_pct": float(error.median()),
        "median_absolute_error_pct": float(error.abs().median()),
        "RMSE_relative_pct": float(np.sqrt(np.mean(error**2))),
        "P90_absolute_error_pct": float(error.abs().quantile(0.9)),
        "P0_min_MPa": float(frame["P0_Pa"].min() / 1e6),
        "P0_max_MPa": float(frame["P0_Pa"].max() / 1e6),
        "subcooling_min_K": float(frame["subcooling_K"].min()),
        "subcooling_max_K": float(frame["subcooling_K"].max()),
    }


def run_reference_database(solver: Henry1970EHFSolver) -> list[dict[str, object]]:
    source_rows = pd.read_csv(M2H1R_INPUT, dtype=str, keep_default_na=False)
    park_summary = pd.read_csv(PARK_HYDRAULICS, dtype=str, keep_default_na=False)
    park_models = {
        row["geometry_id"]: ParkTotalHydraulicModel(model_from_summary(row.to_dict()))
        for _, row in park_summary.iterrows()
    }
    output: list[dict[str, object]] = []
    for _, series in source_rows.iterrows():
        row = series.to_dict()
        if row.get("M2H1R_status") != "OK" or row.get("evaluation_role") != "PREDICTION":
            continue
        source = row["source"]
        geometry_id = row["geometry_id"]
        if source not in {"PARK", "SOZZI_SUTHERLAND", "MARVIKEN"}:
            continue
        try:
            P0 = float(row["P0_Pa"])
            Pb = float(row["Pb_M2H1R_Pa"])
            D = float(row["D_m"])
            L = float(row["L_m"])
            entrance, entrance_basis = entrance_for(source, geometry_id)
            if source == "PARK":
                hydraulic_model = park_models[geometry_id]
                hydraulic_basis = "INDEPENDENT_COLD_WATER_TOTAL_LOSS"
            else:
                hydraulic_model = DarcyHydraulicModel(
                    D=D,
                    L=L,
                    epsilon=float(row["epsilon_m"]),
                    K_entry=float(row["K_fixed"]),
                )
                hydraulic_basis = "FROZEN_K_PLUS_FD_L_OVER_D"
            result = solver.solve(
                P0,
                Pb=Pb,
                D=D,
                L=L,
                entrance=entrance,
                hydraulic_model=hydraulic_model,
                **_input_kwargs(row),
            )
            g_exp = float(row["G_exp_kgm2s"])
            output.append(
                {
                    "source": source,
                    "geometry_id": geometry_id,
                    "run_id": row["run_id"],
                    "time_s": np.nan,
                    "evaluation_role": "PREDICTION",
                    "entrance": entrance,
                    "entrance_basis": entrance_basis,
                    "hydraulic_basis": hydraulic_basis,
                    "P0_Pa": P0,
                    "T0_K": result.T0,
                    "Pb_Pa": Pb,
                    "D_m": D,
                    "L_m": L,
                    "L_over_D": L / D,
                    "subcooling_K": result.subcooling_K,
                    "G_exp_kgm2s": g_exp,
                    "G_H1970_HYD_kgm2s": result.Gc,
                    "relative_error_pct": 100.0 * (result.Gc / g_exp - 1.0),
                    "Pc_H1970_HYD_Pa": result.Pt,
                    "xE_t": result.x_eq_t,
                    "x_t": result.x_t,
                    "zeta_h": result.zeta_h,
                    "f_D": result.f_D,
                    "status": "OK",
                    "warning": "; ".join(result.warnings),
                }
            )
        except Exception as exc:
            output.append(
                {
                    "source": source,
                    "geometry_id": geometry_id,
                    "run_id": row.get("run_id", ""),
                    "status": "FAILED",
                    "warning": f"{type(exc).__name__}: {exc}",
                }
            )
    return output


def run_l3(solver: Henry1970EHFSolver) -> list[dict[str, object]]:
    df = pd.read_csv(L3_INPUT)
    output: list[dict[str, object]] = []
    area_m2 = 205.9e-6
    D = float(np.sqrt(4.0 * area_m2 / np.pi))
    L = 0.054
    entrance, entrance_basis = entrance_for("LOFT_L3-1", "LOFT_L3-1_D16.19_L54")
    # Project-wide frozen L3-1 hydraulics (2026-10-21): slightly rounded inlet.
    hydraulic_model = DarcyHydraulicModel(D=D, L=L, epsilon=25e-6, K_entry=0.23)
    for _, row in df.iterrows():
        # Keep the predeclared primary liquid-domain comparison used by the L3 report.
        P0 = float(row["P_upstream_Pa"])
        T0 = float(row["T_upstream_K"])
        subcooling = solver.properties.sat_liquid(P0).T - T0
        if subcooling < 4.0:
            continue
        try:
            result = solver.solve(
                P0,
                Pb=float(row["Pb_Pa"]),
                D=D,
                L=L,
                entrance=entrance,
                hydraulic_model=hydraulic_model,
                T0=T0,
            )
            m_dot = float(row["m_dot_kg_s"])
            g_exp = m_dot / area_m2
            output.append(
                {
                    "source": "LOFT_L3-1",
                    "geometry_id": "LOFT_L3-1_D16.19_L54",
                    "run_id": f"L3-1_t{int(row['time_s']):03d}s",
                    "time_s": float(row["time_s"]),
                    "evaluation_role": "EXTERNAL_PRIMARY_GE4K",
                    "entrance": entrance,
                    "entrance_basis": entrance_basis,
                    "hydraulic_basis": "FROZEN_K0.23_PLUS_COLEBROOK_EPS25UM_2026-10-21",
                    "P0_Pa": float(row["P_upstream_Pa"]),
                    "T0_K": float(row["T_upstream_K"]),
                    "Pb_Pa": float(row["Pb_Pa"]),
                    "D_m": D,
                    "L_m": L,
                    "L_over_D": L / D,
                    "subcooling_K": result.subcooling_K,
                    "G_exp_kgm2s": g_exp,
                    "G_H1970_HYD_kgm2s": result.Gc,
                    "relative_error_pct": 100.0 * (result.Gc / g_exp - 1.0),
                    "Pc_H1970_HYD_Pa": result.Pt,
                    "xE_t": result.x_eq_t,
                    "x_t": result.x_t,
                    "zeta_h": result.zeta_h,
                    "f_D": result.f_D,
                    "status": "OK",
                    "warning": "; ".join(result.warnings),
                }
            )
        except Exception as exc:
            output.append(
                {
                    "source": "LOFT_L3-1",
                    "geometry_id": "LOFT_L3-1_D16.19_L54",
                    "run_id": f"L3-1_t{int(row['time_s']):03d}s",
                    "status": "FAILED",
                    "warning": f"{type(exc).__name__}: {exc}",
                }
            )
    return output


def geometry_label(geometry_id: str) -> str:
    return (
        geometry_id.replace("SOZZI_NOZZLE3_", "SOZZI_N3_")
        .replace("LOFT_L3-1_", "L3-1_")
    )


def save_figure(fig: plt.Figure, path: Path) -> None:
    fig.savefig(path, dpi=240, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def plot_error_boxplot(points: pd.DataFrame, metrics: pd.DataFrame, path: Path) -> None:
    gm = metrics[metrics["scope"] == "GEOMETRY"].sort_values("MAPE_pct")
    order = gm["scope_value"].tolist()
    groups = [points.loc[points["geometry_id"] == geometry, "relative_error_pct"].to_numpy() for geometry in order]
    fig, ax = plt.subplots(figsize=(15, 7.4))
    box = ax.boxplot(
        groups,
        patch_artist=True,
        widths=0.58,
        showfliers=False,
        medianprops={"color": "#D55E00", "linewidth": 1.8},
        whiskerprops={"color": "#333333", "linewidth": 1.2},
        capprops={"color": "#333333", "linewidth": 1.2},
        boxprops={"edgecolor": "#222222", "linewidth": 1.2},
    )
    source_by_geometry = points.groupby("geometry_id")["source"].first().to_dict()
    for patch, geometry in zip(box["boxes"], order):
        patch.set_facecolor(SOURCE_COLORS[source_by_geometry[geometry]])
        patch.set_alpha(0.34)
    ax.axhline(0.0, color="#4B5563", linewidth=1.1)
    ax.axhspan(-10.0, 10.0, color="#009E73", alpha=0.055, zorder=0)
    labels = []
    counts = gm.set_index("scope_value")["n"].astype(int).to_dict()
    for geometry in order:
        labels.append(f"{geometry_label(geometry)}\n(n={counts[geometry]})")
    ax.set_xticks(range(1, len(order) + 1), labels, rotation=52, ha="right", rotation_mode="anchor")
    ax.set_title("Henry (1970) + hydraulic loss: pointwise relative-error distribution by geometry")
    ax.set_xlabel("Geometry")
    ax.set_ylabel("Relative error in critical mass flux (%)")
    ax.grid(axis="y", alpha=0.22)
    legend = [Patch(facecolor=color, alpha=0.34, edgecolor="#222222", label=SOURCE_LABELS[source]) for source, color in SOURCE_COLORS.items()]
    fig.legend(handles=legend, ncol=4, loc="lower center", bbox_to_anchor=(0.5, 0.015), frameon=False)
    fig.tight_layout(rect=(0.0, 0.16, 1.0, 1.0))
    save_figure(fig, path)


def plot_geometry_mape(points: pd.DataFrame, metrics: pd.DataFrame, path: Path) -> None:
    gm = metrics[metrics["scope"] == "GEOMETRY"].sort_values("MAPE_pct")
    source_by_geometry = points.groupby("geometry_id")["source"].first().to_dict()
    colors = [SOURCE_COLORS[source_by_geometry[g]] for g in gm["scope_value"]]
    x = np.arange(len(gm))
    fig, ax = plt.subplots(figsize=(15, 7.4))
    bars = ax.bar(x, gm["MAPE_pct"], color=colors, edgecolor="white", linewidth=0.8)
    ax.axhline(10.0, color="#C00000", linestyle="--", linewidth=1.3, label="10% MAPE")
    ax.set_xticks(x, [f"{geometry_label(g)}\n(n={int(n)})" for g, n in zip(gm["scope_value"], gm["n"])], rotation=52, ha="right", rotation_mode="anchor")
    ax.set_title("Henry (1970) + hydraulic loss: MAPE by geometry")
    ax.set_xlabel("Geometry")
    ax.set_ylabel("MAPE (%)")
    ax.grid(axis="y", alpha=0.22)
    for bar, value in zip(bars, gm["MAPE_pct"]):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.6, f"{value:.1f}", ha="center", va="bottom", fontsize=9)
    legend = [Patch(facecolor=color, label=SOURCE_LABELS[source]) for source, color in SOURCE_COLORS.items()]
    legend.append(plt.Line2D([0], [0], color="#C00000", linestyle="--", label="10% MAPE"))
    fig.legend(handles=legend, ncol=5, loc="lower center", bbox_to_anchor=(0.5, 0.015), frameon=False)
    ax.set_ylim(0.0, max(12.0, float(gm["MAPE_pct"].max()) * 1.18))
    fig.tight_layout(rect=(0.0, 0.16, 1.0, 1.0))
    save_figure(fig, path)


def plot_source_metrics(metrics: pd.DataFrame, path: Path) -> None:
    sm = metrics[metrics["scope"] == "SOURCE"].copy()
    preferred = [source for source in SOURCE_COLORS if source in set(sm["scope_value"])]
    sm = sm.set_index("scope_value").loc[preferred].reset_index()
    x = np.arange(len(sm))
    width = 0.36
    fig, ax = plt.subplots(figsize=(9.5, 5.8))
    bars1 = ax.bar(x - width / 2, sm["MAPE_pct"], width, color="#4472C4", label="MAPE")
    bars2 = ax.bar(x + width / 2, sm["bias_pct"].abs(), width, color="#A5A5A5", label="Absolute bias")
    ax.axhline(10.0, color="#C00000", linestyle="--", linewidth=1.2)
    ax.set_xticks(x, [f"{SOURCE_LABELS[s]}\n(n={int(n)})" for s, n in zip(sm["scope_value"], sm["n"])])
    ax.set_title("Henry (1970) + hydraulic loss: performance by experimental source")
    ax.set_ylabel("Error metric (%)")
    ax.grid(axis="y", alpha=0.22)
    ax.legend()
    for bars in (bars1, bars2):
        for bar in bars:
            value = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, value + 0.55, f"{value:.1f}", ha="center", fontsize=9)
    ax.set_ylim(0.0, max(12.0, float(max(sm["MAPE_pct"].max(), sm["bias_pct"].abs().max())) * 1.20))
    fig.tight_layout()
    save_figure(fig, path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    solver = Henry1970EHFSolver(config=HF1971Config(scan_points=60))
    records = run_reference_database(solver) + run_l3(solver)
    raw = pd.DataFrame(records)
    raw.to_csv(args.output_dir / "henry1970_hydraulic_all_attempts.csv", index=False, encoding="utf-8-sig")
    failed = raw[raw["status"] != "OK"]
    if not failed.empty:
        failed.to_csv(args.output_dir / "failed_points.csv", index=False, encoding="utf-8-sig")
    points = raw[raw["status"] == "OK"].copy()
    points.to_csv(args.output_dir / "henry1970_hydraulic_prediction_points.csv", index=False, encoding="utf-8-sig")

    metric_rows = [metric_record(points, scope="ALL", value="ALL")]
    metric_rows.extend(metric_record(group, scope="SOURCE", value=str(value)) for value, group in points.groupby("source", sort=False))
    metric_rows.extend(metric_record(group, scope="GEOMETRY", value=str(value)) for value, group in points.groupby("geometry_id", sort=False))
    metrics = pd.DataFrame(metric_rows)
    metrics.to_csv(args.output_dir / "henry1970_hydraulic_metrics.csv", index=False, encoding="utf-8-sig")

    plot_error_boxplot(points, metrics, args.output_dir / "01_pointwise_error_boxplot_by_geometry.png")
    plot_geometry_mape(points, metrics, args.output_dir / "02_mape_by_geometry.png")
    plot_source_metrics(metrics, args.output_dir / "03_error_metrics_by_source.png")

    summary_lines = [
        "# Henry 1970 + hydraulic loss cross-condition comparison",
        "",
        "## Scope",
        "",
        "- Strict Henry (1970) finite-L/D thermal/critical-flow closure; no hybrid or alternative phase-change formula.",
        "- Park entrance: sharp; hydraulic loss from independent cold-water total-loss measurements.",
        "- Sozzi Nozzle 3 entrance: sharp/square; frozen K + f_D L/D.",
        "- Marviken entrance: smooth/rounded; frozen K + f_D L/D.",
        "- LOFT L3-1 entrance: project-wide slightly-rounded assumption; frozen K=0.23 and epsilon=25 micrometres with Colebrook friction; primary subcooled domain only (subcooling >= 4 K).",
        "- The supplied hydraulic model represents entry loss once; Henry's fixed-C loss is not added again.",
        "",
        "## Metrics by source",
        "",
        "| Source | n | MAPE (%) | Bias (%) | P0 range (MPa) | Subcooling range (K) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for _, row in metrics[metrics["scope"] == "SOURCE"].iterrows():
        summary_lines.append(
            f"| {SOURCE_LABELS[str(row['scope_value'])]} | {int(row['n'])} | {row['MAPE_pct']:.3f} | {row['bias_pct']:.3f} | "
            f"{row['P0_min_MPa']:.3f}-{row['P0_max_MPa']:.3f} | {row['subcooling_min_K']:.3f}-{row['subcooling_max_K']:.3f} |"
        )
    summary_lines.extend(
        [
            "",
            "The time points in LOFT L3-1 are correlated samples from one transient and must not be interpreted as independent experiments.",
            "Marviken K values retain the existing proxy-calibration status and are not independent measured entrance-loss coefficients.",
        ]
    )
    (args.output_dir / "README_CN.md").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")

    print(
        {
            "output_dir": str(args.output_dir),
            "successful_points": int(len(points)),
            "failed_points": int(len(failed)),
            "geometries": int(points["geometry_id"].nunique()),
            "sources": int(points["source"].nunique()),
        }
    )


if __name__ == "__main__":
    main()
