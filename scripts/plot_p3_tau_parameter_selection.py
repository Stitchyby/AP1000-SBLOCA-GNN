"""Create paper figures supporting the selection of p=3 and tau*=1.79 ms."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from mpl_toolkits.axes_grid1.inset_locator import inset_axes
import numpy as np
import pandas as pd
from scipy.interpolate import PchipInterpolator


DEFAULT_INPUT = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\analysis_outputs"
    r"\p_tau_selection_p1_p5_L3_Sozzi_short_20261028"
)
DEFAULT_OUTPUT = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\analysis_outputs"
    r"\p3_tau1p79_paper_figures_20261028"
)
SELECTED_P = 3.0
SELECTED_TAU_MS = 1.79


def _configure_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
            "mathtext.fontset": "stix",
            "font.size": 11,
            "axes.titlesize": 13,
            "axes.labelsize": 12,
            "legend.fontsize": 9.5,
            "xtick.labelsize": 10.5,
            "ytick.labelsize": 10.5,
            "axes.linewidth": 0.9,
            "savefig.facecolor": "white",
            "figure.facecolor": "white",
        }
    )


def _load_summary(input_dir: Path) -> pd.DataFrame:
    p12 = pd.read_csv(input_dir / "p12_fine_best_summary.csv")
    p345 = pd.read_csv(input_dir / "p345_fine_best_summary.csv")
    summary = pd.concat([p12, p345], ignore_index=True).sort_values("p").reset_index(drop=True)
    expected = [1.0, 2.0, 3.0, 4.0, 5.0]
    if summary["p"].tolist() != expected:
        raise RuntimeError(f"unexpected p values: {summary['p'].tolist()}")
    return summary


def _load_p3_curve(input_dir: Path) -> pd.DataFrame:
    coarse = pd.read_csv(input_dir / "p1_p5_objective_grid.csv")
    coarse = coarse.loc[coarse["p"].eq(SELECTED_P)].copy()
    fine = pd.read_csv(input_dir / "p345_fine_objective_grid.csv")
    fine = fine.loc[fine["p"].eq(SELECTED_P)].copy()
    coarse["priority"] = 0
    fine["priority"] = 1
    merged = (
        pd.concat([coarse, fine], ignore_index=True)
        .sort_values(["tau_star_ms", "priority"])
        .drop_duplicates("tau_star_ms", keep="last")
        .sort_values("tau_star_ms")
        .reset_index(drop=True)
    )
    return merged


def _save_all(fig: plt.Figure, output: Path, stem: str) -> None:
    fig.savefig(output / f"{stem}.png", dpi=500, bbox_inches="tight")
    fig.savefig(output / f"{stem}.pdf", bbox_inches="tight")
    fig.savefig(output / f"{stem}.svg", bbox_inches="tight")


def _plot_exponent_selection(summary: pd.DataFrame, output: Path) -> None:
    fig, ax = plt.subplots(figsize=(7.2, 5.0), constrained_layout=True)
    p = summary["p"].to_numpy(float)
    objective = summary["fine_equal_mean_MAPE_pct"].to_numpy(float)
    tau = summary["fine_best_tau_ms"].to_numpy(float)

    p_smooth = np.linspace(float(p.min()), float(p.max()), 400)
    objective_smooth = PchipInterpolator(p, objective)(p_smooth)
    ax.plot(p_smooth, objective_smooth, color="#606060", linewidth=1.8, zorder=2)
    ax.scatter(p, objective, s=58, color="#7A7A7A", edgecolor="white", linewidth=0.8, zorder=3)
    selected = summary.loc[summary["p"].eq(SELECTED_P)].iloc[0]
    ax.scatter(
        [SELECTED_P],
        [selected["fine_equal_mean_MAPE_pct"]],
        s=115,
        color="#D94841",
        edgecolor="white",
        linewidth=1.0,
        zorder=5,
        label=rf"Selected: $p={SELECTED_P:g}$",
    )

    offsets = [(0, 11), (0, 11), (0, 14), (0, 11), (0, 11)]
    for x, y, t, offset in zip(p, objective, tau, offsets):
        color = "#B2322D" if x == SELECTED_P else "#404040"
        weight = "bold" if x == SELECTED_P else "normal"
        ax.annotate(
            f"{y:.3f}%\n" + rf"$\tau_*={t:.2f}$ ms",
            xy=(x, y),
            xytext=offset,
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=9.2,
            color=color,
            fontweight=weight,
        )

    ax.set(
        xlabel=r"Response exponent, $p$",
        ylabel="Minimum equal-facility mean MAPE (%)",
        title=r"Selection of the response exponent",
        xlim=(0.65, 5.35),
        ylim=(0.0, 14.2),
        xticks=[1, 2, 3, 4, 5],
    )
    ax.grid(axis="y", color="#D9D9D9", linewidth=0.8, alpha=0.75)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper right")
    _save_all(fig, output, "figure_1_exponent_selection")
    #plt.close(fig)


def _plot_tau_selection(curve: pd.DataFrame, output: Path) -> None:
    fig, ax = plt.subplots(figsize=(7.6, 5.25), constrained_layout=True)
    colors = {"L3": "#3266A8", "Sozzi": "#E1812C", "Mean": "#4D4D4D"}

    ax.plot(
        curve["tau_star_ms"],
        curve["L3_MAPE_pct"],
        color=colors["L3"],
        linewidth=2.0,
        label="L3-1",
    )
    ax.plot(
        curve["tau_star_ms"],
        curve["Sozzi_MAPE_pct"],
        color=colors["Sozzi"],
        linewidth=2.0,
        label=r"Sozzi short tube",
    )
    ax.plot(
        curve["tau_star_ms"],
        curve["equal_facility_mean_MAPE_pct"],
        color=colors["Mean"],
        linewidth=1.8,
        linestyle="--",
        label="Equal-facility mean",
    )
    ax.axvline(SELECTED_TAU_MS, color="#D94841", linewidth=1.6, linestyle=":")
    best = curve.iloc[(curve["tau_star_ms"] - SELECTED_TAU_MS).abs().argmin()]
    ax.scatter(
        [SELECTED_TAU_MS],
        [best["equal_facility_mean_MAPE_pct"]],
        s=72,
        color="#D94841",
        edgecolor="white",
        linewidth=0.8,
        zorder=6,
    )
    ax.set(
        xlabel=r"Characteristic time, $\tau_*$ (ms)",
        ylabel="MAPE (%)",
        title=rf"Calibration of $\tau_*$ at fixed $p={SELECTED_P:g}$",
        xlim=(0, 10),
        ylim=(0, 95),
    )
    ax.grid(color="#D9D9D9", linewidth=0.7, alpha=0.65)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="upper left")

    inset = inset_axes(
        ax,
        width="40%",
        height="35%",
        loc="center right",
        bbox_to_anchor=(-0.10, -0.23, 1.0, 1.0),
        bbox_transform=ax.transAxes,
        borderpad=1.15,
    )
    zoom = curve.loc[curve["tau_star_ms"].between(1.45, 2.10)]
    inset.plot(zoom["tau_star_ms"], zoom["L3_MAPE_pct"], color=colors["L3"], linewidth=1.7)
    inset.plot(zoom["tau_star_ms"], zoom["Sozzi_MAPE_pct"], color=colors["Sozzi"], linewidth=1.7)
    inset.plot(
        zoom["tau_star_ms"],
        zoom["equal_facility_mean_MAPE_pct"],
        color=colors["Mean"],
        linewidth=1.5,
        linestyle="--",
    )
    inset.axvline(SELECTED_TAU_MS, color="#D94841", linewidth=1.3, linestyle=":")
    inset.scatter(
        [SELECTED_TAU_MS],
        [best["equal_facility_mean_MAPE_pct"]],
        s=45,
        color="#D94841",
        edgecolor="white",
        linewidth=0.7,
        zorder=6,
    )
    inset.set(xlim=(1.50, 2.0), ylim=(0, 8), xlabel=r"$\tau_*$ (ms)", ylabel="MAPE (%)")
    inset.tick_params(labelsize=8)
    inset.xaxis.label.set_size(8.5)
    inset.yaxis.label.set_size(8.5)
    inset.grid(color="#E2E2E2", linewidth=0.55, alpha=0.7)
    zoom_box = Rectangle(
        (1.45, 0.0),
        2.10 - 1.45,
        8.2,
        facecolor=(0.38, 0.36, 0.36, 0.08),
        edgecolor="#928F8F",
        linewidth=1.4,
        linestyle="--",
        zorder=1,
    )
    ax.add_patch(zoom_box)
    for spine in inset.spines.values():
        spine.set_color("#383535")
        spine.set_linewidth(0.9)

    _save_all(fig, output, "figure_2_tau_calibration_p3")
    #plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    _configure_style()
    summary = _load_summary(args.input_dir)
    curve = _load_p3_curve(args.input_dir)
    summary.to_csv(args.output_dir / "parameter_selection_summary.csv", index=False, encoding="utf-8-sig")
    curve.to_csv(args.output_dir / "p3_tau_calibration_curve.csv", index=False, encoding="utf-8-sig")
    _plot_exponent_selection(summary, args.output_dir)
    _plot_tau_selection(curve, args.output_dir)
    print(summary.to_string(index=False), flush=True)
    print(f"WROTE {args.output_dir}", flush=True)
    plt.show()


if __name__ == "__main__":
    main()
