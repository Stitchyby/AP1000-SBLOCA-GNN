"""Create the updated Sozzi four-model parity figure using M11 predictions."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd


ROOT = Path(r"D:\TRANSFORM_Codex\TRANSFORM")
M11_CSV = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\result"
    r"\full_database_validation_p3_tau1p79_20261030"
    r"\ponset095_time_response_predictions.csv"
)
CLASSIC_CSV = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\code\09_HEM_Moody_classic"
    r"\results\sozzi_hem_moody_predictions.csv"
)
DEM_CSV = (
    ROOT
    / "experiments"
    / "dem_sozzi_smooth_entry"
    / "results"
    / "sozzi_nozzle2_smooth_algebraic.csv"
)
OUTPUT_DIR = ROOT / "analysis_outputs" / "sozzi_four_models_m11_20261030"

MODEL_ORDER = ["HEM", "Moody1965", "DEM", "M11"]
MODEL_TITLES = {
    "HEM": "(a) HEM",
    "Moody1965": "(b) Moody (1965)",
    "DEM": "(c) DEM",
    "M11": "(d) M11 (present model)",
}
GEOMETRY_STYLE = {
    8.5: {
        "marker": "o",
        "color": "#2E8B57",
        "label": r"Sozzi N2 $L/D=8.5$",
    },
    53.5: {
        "marker": "^",
        "color": "#D07AAE",
        "label": r"Sozzi N2 $L/D=53.5$",
    },
    143.5: {
        "marker": "D",
        "color": "#7B3F98",
        "label": r"Sozzi N2 $L/D=143.5$",
    },
}


def load_four_models() -> pd.DataFrame:
    proposed = pd.read_csv(M11_CSV)
    proposed = proposed.loc[
        proposed["source"].eq("SOZZI_SUTHERLAND")
        & proposed["success"].astype(bool)
    ].copy()
    if len(proposed) != 56 or proposed["run_id"].duplicated().any():
        raise RuntimeError(
            f"Expected 56 unique successful M11 Sozzi rows, found {len(proposed)}"
        )
    base = proposed[
        ["run_id", "geometry_id", "L_over_D", "G_exp_kgm2s"]
    ].copy()

    classic = pd.read_csv(CLASSIC_CSV)
    classic = classic.loc[
        classic["success"].astype(bool),
        ["run_id", "model", "G_pred_kgm2s"],
    ].copy()
    classic_ids = set(classic["run_id"])
    if classic_ids != set(base["run_id"]):
        raise RuntimeError("HEM/Moody point identifiers do not match the M11 Sozzi set")
    classic_counts = classic.groupby("model").size().to_dict()
    if classic_counts != {"HEM": 56, "Moody1965": 56}:
        raise RuntimeError(f"Unexpected classic-model counts: {classic_counts}")
    # HEM/Moody predictions depend on the inlet state, not on the recorded
    # experimental mass flux.  Rebase their errors on the current M11
    # experimental values because six L/D=8.5 measurements were updated.
    classic = base.merge(classic, on="run_id", validate="one_to_many")

    dem = pd.read_csv(DEM_CSV)
    dem = dem.loc[
        dem["success"].astype(bool),
        ["case_id", "G_exp_kgm2s", "G_DEM_constant_section_kgm2s"],
    ].rename(
        columns={
            "case_id": "run_id",
            "G_exp_kgm2s": "G_exp_DEM_kgm2s",
            "G_DEM_constant_section_kgm2s": "G_pred_kgm2s",
        }
    )
    dem = base.merge(dem, on="run_id", validate="one_to_one")
    # DEM predictions are likewise independent of the stored experimental
    # value.  Keep the M11 file as the single measured-data baseline.
    dem["model"] = "DEM"
    dem = dem[
        ["run_id", "geometry_id", "L_over_D", "G_exp_kgm2s", "model", "G_pred_kgm2s"]
    ]

    m11 = proposed[
        ["run_id", "geometry_id", "L_over_D", "G_exp_kgm2s", "G_pred_kgm2s"]
    ].copy()
    m11["model"] = "M11"

    combined = pd.concat([classic, dem, m11], ignore_index=True, sort=False)
    combined["model"] = pd.Categorical(combined["model"], MODEL_ORDER, ordered=True)
    combined["error_pct"] = 100.0 * (
        combined["G_pred_kgm2s"] / combined["G_exp_kgm2s"] - 1.0
    )
    counts = combined.groupby("model", observed=True).size().to_dict()
    expected = {model: 56 for model in MODEL_ORDER}
    if counts != expected:
        raise RuntimeError(f"Unexpected four-model counts: {counts}")
    geometry_counts = base.groupby("L_over_D").size().to_dict()
    if geometry_counts != {8.5: 7, 53.5: 26, 143.5: 23}:
        raise RuntimeError(f"Unexpected Sozzi geometry counts: {geometry_counts}")
    return combined.sort_values(["model", "L_over_D", "run_id"]).reset_index(drop=True)


def summarize(data: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for model in MODEL_ORDER:
        error = data.loc[data["model"].eq(model), "error_pct"].to_numpy(float)
        rows.append(
            {
                "model": model,
                "MAPE_pct": float(np.mean(np.abs(error))),
                "Bias_pct": float(np.mean(error)),
            }
        )
    return pd.DataFrame(rows)


def setup_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.titlesize": 10,
            "axes.labelsize": 9,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "legend.fontsize": 8,
            "axes.linewidth": 0.8,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def draw_panel(
    ax: plt.Axes,
    frame: pd.DataFrame,
    metric: pd.Series,
    title: str,
    limit: float,
    show_xlabel: bool,
    show_ylabel: bool,
) -> None:
    scale = 1.0e4
    plot_limit = limit / scale
    reference = np.array([0.0, plot_limit])
    ax.plot(reference, reference, color="#303030", linewidth=1.25, zorder=1)
    ax.plot(
        reference,
        1.2 * reference,
        color="#8A8A8A",
        linewidth=0.9,
        linestyle="--",
        zorder=1,
    )
    ax.plot(
        reference,
        0.8 * reference,
        color="#8A8A8A",
        linewidth=0.9,
        linestyle="--",
        zorder=1,
    )

    for length_ratio, style in GEOMETRY_STYLE.items():
        group = frame.loc[np.isclose(frame["L_over_D"], length_ratio)]
        ax.scatter(
            group["G_pred_kgm2s"] / scale,
            group["G_exp_kgm2s"] / scale,
            marker=style["marker"],
            s=25,
            c=style["color"],
            edgecolors="white",
            linewidths=0.35,
            alpha=0.86,
            zorder=3,
        )

    ax.text(
        0.045,
        0.945,
        f"MAPE = {metric.MAPE_pct:.2f}%\nBias = {metric.Bias_pct:+.2f}%",
        transform=ax.transAxes,
        va="top",
        ha="left",
        fontsize=8,
        bbox={
            "boxstyle": "round,pad=0.28",
            "facecolor": "white",
            "edgecolor": "#C7C7C7",
            "linewidth": 0.6,
            "alpha": 0.93,
        },
    )
    ax.text(
        0.79 * plot_limit,
        0.96 * plot_limit,
        "+20%",
        color="#666666",
        fontsize=7,
        rotation=44,
        ha="center",
    )
    ax.text(
        0.94 * plot_limit,
        0.73 * plot_limit,
        "−20%",
        color="#666666",
        fontsize=7,
        rotation=39,
        ha="center",
    )
    ax.set_title(title, loc="left", fontweight="bold", pad=8)
    ax.set_xlim(0.0, plot_limit)
    ax.set_ylim(0.0, plot_limit)
    ax.set_aspect("equal", adjustable="box")
    ax.grid(True, color="#E7E7E7", linewidth=0.65)
    ax.set_axisbelow(True)
    if show_xlabel:
        ax.set_xlabel(r"Predicted $G_{\mathrm{pred}}$ ($10^4$ kg m$^{-2}$ s$^{-1}$)")
    if show_ylabel:
        ax.set_ylabel(r"Measured $G_{\mathrm{exp}}$ ($10^4$ kg m$^{-2}$ s$^{-1}$)")


def legend_handles() -> list[Line2D]:
    handles = [
        Line2D([], [], color="#303030", linewidth=1.25, label="1:1"),
        Line2D([], [], color="#8A8A8A", linewidth=0.9, linestyle="--", label="±20%"),
    ]
    for style in GEOMETRY_STYLE.values():
        handles.append(
            Line2D(
                [],
                [],
                marker=style["marker"],
                linestyle="None",
                markersize=5.5,
                markerfacecolor=style["color"],
                markeredgecolor="white",
                label=style["label"],
            )
        )
    return handles


def create_plot(data: pd.DataFrame, metrics: pd.DataFrame) -> None:
    setup_style()
    maximum = float(data[["G_pred_kgm2s", "G_exp_kgm2s"]].max().max())
    limit = float(np.ceil(maximum * 1.08 / 10000.0) * 10000.0)
    fig, axes = plt.subplots(2, 2, figsize=(9.0, 8.4), constrained_layout=False)
    for index, (ax, model) in enumerate(zip(axes.flat, MODEL_ORDER)):
        metric = metrics.loc[metrics["model"].eq(model)].iloc[0]
        draw_panel(
            ax,
            data.loc[data["model"].eq(model)],
            metric,
            MODEL_TITLES[model],
            limit,
            show_xlabel=index >= 2,
            show_ylabel=index % 2 == 0,
        )
    fig.suptitle(
        "Sozzi–Sutherland Nozzle 2: measured vs predicted critical mass flux",
        fontsize=12,
        fontweight="bold",
        y=0.985,
    )
    fig.legend(
        handles=legend_handles(),
        loc="lower center",
        ncol=3,
        frameon=False,
        bbox_to_anchor=(0.5, 0.012),
    )
    fig.subplots_adjust(
        left=0.085,
        right=0.985,
        top=0.91,
        bottom=0.14,
        wspace=0.055,
        hspace=0.17,
    )
    stem = OUTPUT_DIR / "sozzi_parity_four_models_M11"
    fig.savefig(stem.with_suffix(".png"), dpi=600, bbox_inches="tight", facecolor="white")
    fig.savefig(stem.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
    fig.savefig(stem.with_suffix(".svg"), bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    data = load_four_models()
    metrics = summarize(data)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    data.to_csv(
        OUTPUT_DIR / "sozzi_four_model_predictions_M11.csv",
        index=False,
        encoding="utf-8-sig",
    )
    metrics.to_csv(
        OUTPUT_DIR / "sozzi_four_model_metrics_M11.csv",
        index=False,
        encoding="utf-8-sig",
    )
    create_plot(data, metrics)
    print(metrics.to_string(index=False))
    print(f"Output directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
