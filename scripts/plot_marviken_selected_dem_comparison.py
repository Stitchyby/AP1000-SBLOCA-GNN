"""Plot selected Marviken parity comparisons for the present model and DEM.

The script pairs the current p=3, tau_start=1.79 ms predictions with the
rounded-entry DEM results by the original Marviken point identifier.  It
exports a three-panel publication figure, one standalone figure per test,
and the paired point/metric tables used to draw the figures.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import ScalarFormatter
import numpy as np
import pandas as pd


ROOT = Path(r"D:\TRANSFORM_Codex\TRANSFORM")
PRESENT_CSV = (
    ROOT
    / "analysis_outputs"
    / "reprediction_08_p3_tau1p79_vs_p2_tau2p25_20261028"
    / "08_2BR_p3_tau1p79ms_ponset095_rootfix_predictions.csv"
)
DEM_CSV = (
    ROOT
    / "experiments"
    / "dem_marviken_rounded_entry"
    / "results"
    / "marviken_rounded_algebraic_reg0.0001.csv"
)
OUTPUT_DIR = (
    ROOT
    / "analysis_outputs"
    / "marviken_selected_dem_comparison_p3_tau1p79_20261028"
)

TEST_ORDER = ["Test25", "Test12", "Test14"]
TEST_META = {
    "Test25": {"panel": "(a)", "D_mm": 300, "L_mm": 511},
    "Test12": {"panel": "(b)", "D_mm": 300, "L_mm": 895},
    "Test14": {"panel": "(c)", "D_mm": 200, "L_mm": 590},
}
MODEL_META = {
    "Present model": {
        "prediction": "G_present_kgm2s",
        "error": "error_present_pct",
        "color": "#0072B2",
        "marker": "o",
        "label": r"Present model ($p=3$, $\tau_{start}=1.79$ ms)",
    },
    "DEM": {
        "prediction": "G_DEM_kgm2s",
        "error": "error_DEM_pct",
        "color": "#D55E00",
        "marker": "s",
        "label": "DEM",
    },
}


def load_and_pair() -> pd.DataFrame:
    present = pd.read_csv(PRESENT_CSV)
    dem = pd.read_csv(DEM_CSV)

    present = present.loc[
        present["source"].eq("MARVIKEN")
        & present["run_id"].str.startswith(tuple(f"{test}_" for test in TEST_ORDER))
    ].copy()
    dem = dem.loc[
        dem["case_id"].str.startswith(tuple(f"{test}_" for test in TEST_ORDER))
    ].copy()

    if present.empty or dem.empty:
        raise RuntimeError("No selected Marviken rows were found in one of the sources")
    if present["run_id"].duplicated().any() or dem["case_id"].duplicated().any():
        raise RuntimeError("Duplicate selected Marviken point identifiers detected")
    if not present["success"].astype(bool).all() or not dem["success"].astype(bool).all():
        raise RuntimeError("At least one selected model calculation is unsuccessful")
    if not dem["critical_flow_applicable"].astype(bool).all():
        raise RuntimeError("At least one selected DEM result is not critical-flow applicable")

    present_ids = set(present["run_id"])
    dem_ids = set(dem["case_id"])
    if not present_ids.issubset(dem_ids):
        raise RuntimeError(
            "At least one current-database point is absent from the DEM source: "
            f"present-only={sorted(present_ids - dem_ids)[:5]}"
        )
    # DEM was evaluated on the older 546-point collection.  Compare only the
    # exact public points retained by the current prediction database.
    dem = dem.loc[dem["case_id"].isin(present_ids)].copy()

    present_keep = present[
        [
            "run_id",
            "geometry_id",
            "D_m",
            "L_m",
            "P0_Pa",
            "T0_K",
            "Pb_Pa",
            "G_exp_kgm2s",
            "G_pred_kgm2s",
            "error_pct",
        ]
    ].rename(
        columns={
            "G_pred_kgm2s": "G_present_kgm2s",
            "error_pct": "error_present_pct",
        }
    )
    dem_keep = dem[
        [
            "case_id",
            "P0_Pa",
            "T0_K",
            "Pb_Pa",
            "D_m",
            "straight_length_m",
            "G_exp_kgm2s",
            "G_DEM_constant_section_kgm2s",
            "error_DEM_pct",
        ]
    ].rename(
        columns={
            "case_id": "run_id",
            "P0_Pa": "P0_DEM_Pa",
            "T0_K": "T0_DEM_K",
            "Pb_Pa": "Pb_DEM_Pa",
            "D_m": "D_DEM_m",
            "straight_length_m": "L_DEM_m",
            "G_exp_kgm2s": "G_exp_DEM_kgm2s",
            "G_DEM_constant_section_kgm2s": "G_DEM_kgm2s",
        }
    )
    paired = present_keep.merge(dem_keep, on="run_id", how="inner", validate="one_to_one")

    comparisons = {
        "P0": ("P0_Pa", "P0_DEM_Pa", 1e-6),
        "T0": ("T0_K", "T0_DEM_K", 1e-6),
        "Pb": ("Pb_Pa", "Pb_DEM_Pa", 1e-6),
        "D": ("D_m", "D_DEM_m", 1e-12),
        "L": ("L_m", "L_DEM_m", 1e-12),
        "G_exp": ("G_exp_kgm2s", "G_exp_DEM_kgm2s", 1e-8),
    }
    for label, (left, right, tolerance) in comparisons.items():
        maximum_difference = float((paired[left] - paired[right]).abs().max())
        if maximum_difference > tolerance:
            raise RuntimeError(
                f"{label} differs between paired sources: max difference={maximum_difference}"
            )

    paired["test"] = paired["run_id"].str.extract(r"^(Test\d+)", expand=False)
    paired["test"] = pd.Categorical(paired["test"], TEST_ORDER, ordered=True)
    paired = paired.sort_values(["test", "run_id"]).reset_index(drop=True)
    counts = paired.groupby("test", observed=True).size().to_dict()
    expected_counts = {"Test25": 84, "Test12": 51, "Test14": 52}
    if counts != expected_counts:
        raise RuntimeError(f"Unexpected selected point counts: {counts}")
    return paired


def summarize(paired: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, float | int | str]] = []
    for test in TEST_ORDER:
        group = paired.loc[paired["test"].eq(test)]
        for model, meta in MODEL_META.items():
            error = group[meta["error"]].to_numpy(dtype=float)
            rows.append(
                {
                    "test": test,
                    "model": model,
                    "n": len(error),
                    "MAPE_pct": float(np.mean(np.abs(error))),
                    "Bias_pct": float(np.mean(error)),
                    "RMSE_relative_pct": float(np.sqrt(np.mean(error**2))),
                    "Within10_pct": float(100.0 * np.mean(np.abs(error) <= 10.0)),
                    "Within20_pct": float(100.0 * np.mean(np.abs(error) <= 20.0)),
                    "Min_error_pct": float(np.min(error)),
                    "Max_error_pct": float(np.max(error)),
                }
            )
    return pd.DataFrame(rows)


def configure_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "Arial",
            "mathtext.fontset": "stixsans",
            "font.size": 9.5,
            "axes.titlesize": 11.0,
            "axes.labelsize": 10.0,
            "axes.linewidth": 0.9,
            "xtick.labelsize": 9.0,
            "ytick.labelsize": 9.0,
            "legend.fontsize": 9.0,
            "figure.dpi": 160,
            "savefig.dpi": 600,
        }
    )


def rounded_limit(values: np.ndarray) -> float:
    return float(np.ceil(float(np.nanmax(values)) * 1.06 / 5000.0) * 5000.0)


def add_parity_panel(
    ax: plt.Axes,
    group: pd.DataFrame,
    metrics: pd.DataFrame,
    test: str,
    limit: float,
    show_ylabel: bool,
) -> None:
    for model, meta in MODEL_META.items():
        ax.scatter(
            group[meta["prediction"]],
            group["G_exp_kgm2s"],
            s=26,
            marker=meta["marker"],
            facecolor=meta["color"],
            edgecolor="white",
            linewidth=0.4,
            alpha=0.78,
            label=meta["label"],
            zorder=3,
        )

    line = np.linspace(0.0, limit, 500)
    ax.plot(line, line, color="#202020", linewidth=1.25, label="1:1", zorder=2)
    # error = prediction / measurement - 1, with prediction on x and measurement on y
    ax.plot(line, line / 0.8, color="#6E6E6E", linewidth=0.85, linestyle="--", zorder=1)
    ax.plot(line, line / 1.2, color="#6E6E6E", linewidth=0.85, linestyle="--", zorder=1)
    ax.text(0.675 * limit, 0.865 * limit, "−20%", color="#555555", fontsize=8.4)
    ax.text(0.825 * limit, 0.675 * limit, "+20%", color="#555555", fontsize=8.4)

    metric_lines = []
    for model in MODEL_META:
        row = metrics.loc[(metrics["test"].eq(test)) & (metrics["model"].eq(model))].iloc[0]
        short_label = "Present" if model == "Present model" else "DEM"
        metric_lines.append(
            f"{short_label}: MAPE={row.MAPE_pct:.2f}%, Bias={row.Bias_pct:+.2f}%"
        )
    ax.text(
        0.035,
        0.965,
        "\n".join(metric_lines),
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=8.5,
        linespacing=1.35,
        bbox={
            "boxstyle": "round,pad=0.32",
            "facecolor": "white",
            "edgecolor": "#B0B0B0",
            "linewidth": 0.7,
            "alpha": 0.93,
        },
        zorder=4,
    )

    meta = TEST_META[test]
    ax.set_title(
        f"{meta['panel']} Marviken {test}\n"
        f"$D={meta['D_mm']}$ mm, $L={meta['L_mm']}$ mm, $n={len(group)}$"
    )
    ax.set_xlabel(r"Predicted critical mass flux (kg m$^{-2}$ s$^{-1}$)")
    if show_ylabel:
        ax.set_ylabel(r"Measured critical mass flux (kg m$^{-2}$ s$^{-1}$)")
    ax.set_xlim(0.0, limit)
    ax.set_ylim(0.0, limit)
    ax.set_aspect("equal", adjustable="box")
    formatter_x = ScalarFormatter(useMathText=True)
    formatter_x.set_powerlimits((4, 4))
    formatter_y = ScalarFormatter(useMathText=True)
    formatter_y.set_powerlimits((4, 4))
    ax.xaxis.set_major_formatter(formatter_x)
    ax.yaxis.set_major_formatter(formatter_y)
    ax.grid(True, color="#D9D9D9", linewidth=0.6, alpha=0.72)
    ax.tick_params(direction="in", top=True, right=True, length=3.5)


def save_figure(fig: plt.Figure, stem: Path) -> None:
    for extension in ("png", "pdf", "svg"):
        fig.savefig(
            stem.with_suffix(f".{extension}"),
            bbox_inches="tight",
            facecolor="white",
        )
    plt.close(fig)


def draw_combined(paired: pd.DataFrame, metrics: pd.DataFrame) -> None:
    all_values = paired[["G_exp_kgm2s", "G_present_kgm2s", "G_DEM_kgm2s"]].to_numpy(float)
    limit = rounded_limit(all_values)
    fig, axes = plt.subplots(1, 3, figsize=(15.2, 5.25), constrained_layout=True)
    for index, (ax, test) in enumerate(zip(axes, TEST_ORDER)):
        group = paired.loc[paired["test"].eq(test)]
        add_parity_panel(ax, group, metrics, test, limit, show_ylabel=index == 0)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="outside lower center",
        ncol=3,
        frameon=False,
        handletextpad=0.55,
        columnspacing=1.6,
    )
    save_figure(fig, OUTPUT_DIR / "marviken_test25_test12_test14_present_vs_dem")


def draw_individual(paired: pd.DataFrame, metrics: pd.DataFrame) -> None:
    for test in TEST_ORDER:
        group = paired.loc[paired["test"].eq(test)]
        values = group[["G_exp_kgm2s", "G_present_kgm2s", "G_DEM_kgm2s"]].to_numpy(float)
        limit = rounded_limit(values)
        fig, ax = plt.subplots(figsize=(7.2, 6.25), constrained_layout=True)
        add_parity_panel(ax, group, metrics, test, limit, show_ylabel=True)
        handles, labels = ax.get_legend_handles_labels()
        ax.legend(
            handles,
            labels,
            loc="lower right",
            frameon=True,
            framealpha=0.94,
            edgecolor="#C0C0C0",
        )
        save_figure(fig, OUTPUT_DIR / f"marviken_{test.lower()}_present_vs_dem")


def main() -> None:
    configure_style()
    paired = load_and_pair()
    metrics = summarize(paired)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    output_columns = [
        "test",
        "run_id",
        "geometry_id",
        "D_m",
        "L_m",
        "P0_Pa",
        "T0_K",
        "Pb_Pa",
        "G_exp_kgm2s",
        "G_present_kgm2s",
        "error_present_pct",
        "G_DEM_kgm2s",
        "error_DEM_pct",
    ]
    paired[output_columns].to_csv(
        OUTPUT_DIR / "marviken_selected_paired_points.csv",
        index=False,
        encoding="utf-8-sig",
    )
    metrics.to_csv(
        OUTPUT_DIR / "marviken_selected_metrics.csv",
        index=False,
        encoding="utf-8-sig",
    )
    draw_combined(paired, metrics)
    draw_individual(paired, metrics)
    print(metrics.to_string(index=False))
    print(f"Output directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
