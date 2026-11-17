"""Plot Marviken signed relative-error distributions for the Stage-2B p=2 scan."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd


SOURCE = Path(
    r"D:\TRANSFORM_Codex\HF\N_change_time_stage2B\outputs\Stage2B_all_points.csv"
)
OUTPUT = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\N_change_time_stage2B\outputs"
    r"\08_Marviken_p2_tau1p5_to_5_error_boxplot.png"
)
OUTPUT_DIR = OUTPUT.parent
TAUS = [1.5, 2.0, 2.5, 3.0, 4.0, 5.0]
TEST_ORDER = ["Test6", "Test7", "Test12", "Test13", "Test14", "Test19", "Test23", "Test24", "Test25", "Test26", "Test27"]
TEST_FILENAMES = {
    1.5: "09_Marviken_p2_tau1p5ms_error_boxplot_by_test.png",
    2.0: "10_Marviken_p2_tau2p0ms_error_boxplot_by_test.png",
    2.5: "11_Marviken_p2_tau2p5ms_error_boxplot_by_test.png",
    3.0: "12_Marviken_p2_tau3p0ms_error_boxplot_by_test.png",
    4.0: "13_Marviken_p2_tau4p0ms_error_boxplot_by_test.png",
    5.0: "14_Marviken_p2_tau5p0ms_error_boxplot_by_test.png",
}


def main() -> None:
    columns = [
        "facility",
        "p",
        "tau_star_ms",
        "status",
        "relative_error_pct",
        "point_key",
        "experiment_id",
        "geometry_id",
        "D_m",
        "L_m",
    ]
    frame = pd.read_csv(SOURCE, usecols=columns)
    selected = frame[
        frame["facility"].eq("Marviken")
        & frame["p"].eq(2.0)
        & frame["tau_star_ms"].isin(TAUS)
        & frame["status"].isin({"OK", "OK_NO_INTERNAL_FLASH"})
        & frame["relative_error_pct"].notna()
    ].copy()

    counts = selected.groupby("tau_star_ms")["point_key"].nunique().reindex(TAUS)
    if not counts.eq(546).all():
        raise RuntimeError(f"Expected 546 unique Marviken points per tau*: {counts.to_dict()}")

    values = [
        selected.loc[selected["tau_star_ms"].eq(tau), "relative_error_pct"].to_numpy()
        for tau in TAUS
    ]
    mapes = [float(np.mean(np.abs(group))) for group in values]

    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "Arial"],
            "axes.unicode_minus": False,
            "font.size": 10.5,
        }
    )
    fig, ax = plt.subplots(figsize=(9.4, 5.8), dpi=180)
    ax.axhspan(-10.0, 10.0, color="#9CA3AF", alpha=0.12, zorder=0)
    ax.axhline(0.0, color="#374151", linewidth=1.1, zorder=1)

    boxes = ax.boxplot(
        values,
        tick_labels=[f"{tau:g}" for tau in TAUS],
        widths=0.58,
        patch_artist=True,
        showfliers=True,
        showmeans=True,
        meanprops={
            "marker": "D",
            "markerfacecolor": "#166534",
            "markeredgecolor": "white",
            "markersize": 4.5,
        },
        medianprops={"color": "#B45309", "linewidth": 1.8},
        whiskerprops={"color": "#4B5563", "linewidth": 1.0},
        capprops={"color": "#4B5563", "linewidth": 1.0},
        flierprops={
            "marker": "o",
            "markerfacecolor": "#6B7280",
            "markeredgecolor": "none",
            "markersize": 2.2,
            "alpha": 0.35,
        },
    )
    colors = ["#DCEAF7", "#C8DFF2", "#B4D4ED", "#9FC8E7", "#7EB4DC", "#5EA0D1"]
    for box, color in zip(boxes["boxes"], colors):
        box.set_facecolor(color)
        box.set_edgecolor("#2563EB")
        box.set_linewidth(1.1)

    ax.set_ylim(-30.0, 70.0)
    for position, mape in enumerate(mapes, start=1):
        ax.text(
            position,
            66.0,
            f"MAPE\n{mape:.2f}%",
            ha="center",
            va="top",
            fontsize=8.2,
            color="#1F2937",
        )

    ax.set_title("Marviken误差分布（p=2）", fontsize=14, pad=12)
    ax.set_xlabel(r"$\tau_*$（ms）")
    ax.set_ylabel(r"相对误差 $(G_{pred}/G_{exp}-1)\times100\%$")
    ax.grid(axis="y", color="#D1D5DB", alpha=0.65, linewidth=0.7)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(
        handles=[
            Line2D([0], [0], color="#B45309", linewidth=1.8, label="中位数"),
            Line2D(
                [0],
                [0],
                marker="D",
                color="none",
                markerfacecolor="#166534",
                markeredgecolor="white",
                markersize=6,
                label="均值",
            ),
            Line2D([0], [0], color="#9CA3AF", linewidth=7, alpha=0.25, label="±10%区间"),
        ],
        loc="lower right",
        frameon=False,
        ncol=3,
        fontsize=8.5,
    )
    fig.text(
        0.01,
        0.012,
        "每组 n=546；箱体为Q1–Q3，须线为1.5×IQR，圆点为离群点。",
        fontsize=8.5,
        color="#4B5563",
    )
    fig.tight_layout(rect=(0.0, 0.04, 1.0, 1.0))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTPUT, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(OUTPUT)

    geometry_colors = {
        geometry: color
        for geometry, color in zip(
            selected["geometry_id"].drop_duplicates().sort_values(),
            ["#DCEAF7", "#C8DFF2", "#B4D4ED", "#9FC8E7", "#7EB4DC", "#5EA0D1", "#3F86BC"],
        )
    }
    for tau in TAUS:
        subset = selected[selected["tau_star_ms"].eq(tau)].copy()
        observed_tests = set(subset["experiment_id"])
        if observed_tests != set(TEST_ORDER):
            raise RuntimeError(
                f"Unexpected Marviken tests for tau*={tau:g}: {sorted(observed_tests)}"
            )

        test_values: list[np.ndarray] = []
        labels: list[str] = []
        box_colors: list[str] = []
        for test in TEST_ORDER:
            group = subset[subset["experiment_id"].eq(test)].copy()
            if group["L_m"].nunique() != 1 or group["D_m"].nunique() != 1:
                raise RuntimeError(f"{test} does not map to one L/D pair")
            length_mm = float(group["L_m"].iloc[0]) * 1000.0
            diameter_mm = float(group["D_m"].iloc[0]) * 1000.0
            geometry = str(group["geometry_id"].iloc[0])
            test_number = test.removeprefix("Test")
            labels.append(
                f"Test {test_number}\nL={length_mm:g} mm\nD={diameter_mm:g} mm\nn={len(group)}"
            )
            test_values.append(group["relative_error_pct"].to_numpy(dtype=float))
            box_colors.append(geometry_colors[geometry])

        overall_mape = float(subset["relative_error_pct"].abs().mean())
        overall_bias = float(subset["relative_error_pct"].mean())

        fig, ax = plt.subplots(figsize=(15.5, 8.0), dpi=180)
        ax.axhspan(-10.0, 10.0, color="#9CA3AF", alpha=0.12, zorder=0)
        ax.axhline(0.0, color="#374151", linewidth=1.1, zorder=1)
        boxes = ax.boxplot(
            test_values,
            tick_labels=labels,
            widths=0.58,
            patch_artist=True,
            showfliers=True,
            showmeans=True,
            meanprops={
                "marker": "D",
                "markerfacecolor": "#166534",
                "markeredgecolor": "white",
                "markersize": 4.5,
            },
            medianprops={"color": "#B45309", "linewidth": 1.8},
            whiskerprops={"color": "#4B5563", "linewidth": 1.0},
            capprops={"color": "#4B5563", "linewidth": 1.0},
            flierprops={
                "marker": "o",
                "markerfacecolor": "#6B7280",
                "markeredgecolor": "none",
                "markersize": 2.3,
                "alpha": 0.4,
            },
        )
        for box, color in zip(boxes["boxes"], box_colors):
            box.set_facecolor(color)
            box.set_edgecolor("#2563EB")
            box.set_linewidth(1.1)

        ax.set_ylim(-30.0, 70.0)
        ax.set_title(
            rf"Marviken各Test误差分布（p=2，$\tau_*$={tau:g} ms）",
            fontsize=14,
            pad=12,
        )
        ax.set_xlabel("Marviken实验组及几何尺寸")
        ax.set_ylabel(r"相对误差 $(G_{pred}/G_{exp}-1)\times100\%$")
        ax.grid(axis="y", color="#D1D5DB", alpha=0.65, linewidth=0.7)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(axis="x", labelsize=8.3, pad=7)
        ax.text(
            0.012,
            0.975,
            f"全部546点：MAPE={overall_mape:.2f}%，Bias={overall_bias:+.2f}%",
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=9.2,
            color="#1F2937",
            bbox={"facecolor": "white", "edgecolor": "#D1D5DB", "alpha": 0.9, "pad": 4},
        )
        ax.legend(
            handles=[
                Line2D([0], [0], color="#B45309", linewidth=1.8, label="中位数"),
                Line2D(
                    [0],
                    [0],
                    marker="D",
                    color="none",
                    markerfacecolor="#166534",
                    markeredgecolor="white",
                    markersize=6,
                    label="均值",
                ),
                Line2D([0], [0], color="#9CA3AF", linewidth=7, alpha=0.25, label="±10%区间"),
            ],
            loc="lower right",
            frameon=False,
            ncol=3,
            fontsize=8.5,
        )
        fig.text(
            0.01,
            0.012,
            "箱体为Q1–Q3，须线为1.5×IQR，圆点为离群点；相同颜色表示相同L、D几何尺寸。",
            fontsize=8.5,
            color="#4B5563",
        )
        fig.tight_layout(rect=(0.0, 0.045, 1.0, 1.0))
        output_path = OUTPUT_DIR / TEST_FILENAMES[tau]
        fig.savefig(output_path, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        print(output_path)


if __name__ == "__main__":
    main()
