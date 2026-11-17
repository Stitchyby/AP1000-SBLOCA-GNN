"""Plot the Marviken test-wise error distribution at p=2, tau*=6.25 ms."""

from pathlib import Path
import sys

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import pandas as pd


SOURCE = Path(
    r"D:\TRANSFORM_Codex\HF\N_change_time_stage2B_marviken_no_test23\outputs"
    r"\Marviken_no_Test23_extended_tau_points.csv"
)
TAU_MS = float(sys.argv[1]) if len(sys.argv) > 1 else 6.25
TAU_TAG = f"{TAU_MS:g}".replace(".", "p")
OUTPUT = (
    Path(r"D:\TRANSFORM_Codex\TRANSFORM\N_change_time_stage2B_marviken_no_test23\outputs")
    / f"Marviken_p2_tau{TAU_TAG}ms_error_boxplot_by_test.png"
)
TEST_ORDER = [
    "Test6",
    "Test7",
    "Test12",
    "Test13",
    "Test14",
    "Test19",
    "Test24",
    "Test25",
    "Test26",
    "Test27",
]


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
        & frame["tau_star_ms"].eq(TAU_MS)
        & frame["status"].isin({"OK", "OK_NO_INTERNAL_FLASH"})
        & frame["relative_error_pct"].notna()
    ].copy()

    if len(selected) != 542 or selected["point_key"].nunique() != 542:
        raise RuntimeError(f"Expected 542 successful unique points, got {len(selected)} rows")
    if "Test23" in set(selected["experiment_id"]):
        raise RuntimeError("Test23 must not be present in the derived analysis")
    if set(selected["experiment_id"]) != set(TEST_ORDER):
        raise RuntimeError(f"Unexpected tests: {sorted(selected['experiment_id'].unique())}")

    geometries = selected[["geometry_id", "L_m", "D_m"]].drop_duplicates()
    geometry_order = geometries.sort_values(["L_m", "D_m", "geometry_id"])["geometry_id"]
    palette = ["#DCEAF7", "#C8DFF2", "#B4D4ED", "#9FC8E7", "#7EB4DC", "#5EA0D1", "#3F86BC"]
    geometry_colors = {
        geometry: palette[index % len(palette)]
        for index, geometry in enumerate(geometry_order)
    }

    values = []
    labels = []
    box_colors = []
    for test in TEST_ORDER:
        group = selected[selected["experiment_id"].eq(test)].copy()
        if group["L_m"].nunique() != 1 or group["D_m"].nunique() != 1:
            raise RuntimeError(f"{test} does not map to one L/D pair")
        length_mm = float(group["L_m"].iloc[0]) * 1000.0
        diameter_mm = float(group["D_m"].iloc[0]) * 1000.0
        labels.append(
            f"Test {test.removeprefix('Test')}\n"
            f"L={length_mm:g} mm\nD={diameter_mm:g} mm\nn={len(group)}"
        )
        values.append(group["relative_error_pct"].to_numpy(dtype=float))
        box_colors.append(geometry_colors[str(group["geometry_id"].iloc[0])])

    overall_mape = float(selected["relative_error_pct"].abs().mean())
    overall_bias = float(selected["relative_error_pct"].mean())

    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "Arial"],
            "axes.unicode_minus": False,
            "font.size": 10.5,
        }
    )
    fig, ax = plt.subplots(figsize=(15.5, 8.0), dpi=180)
    ax.axhspan(-10.0, 10.0, color="#9CA3AF", alpha=0.12, zorder=0)
    ax.axhline(0.0, color="#374151", linewidth=1.1, zorder=1)
    boxes = ax.boxplot(
        values,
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

    # Keep one common scale across 6.25--10 ms so the panels are directly comparable.
    ax.set_ylim(-30.0, 125.0)
    ax.set_title(
        rf"Marviken各Test误差分布（排除Test23，p=2，$\tau_*$={TAU_MS:g} ms）",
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
        f"全部542点：MAPE={overall_mape:.2f}%，Bias={overall_bias:+.2f}%",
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
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTPUT, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(OUTPUT)


if __name__ == "__main__":
    main()
