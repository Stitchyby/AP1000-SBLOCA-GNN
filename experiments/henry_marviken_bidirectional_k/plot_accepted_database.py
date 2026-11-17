"""Publication-style validation figures for the accepted 9.4% K-calibrated database."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import ScalarFormatter
import numpy as np
import pandas as pd


ROOT = Path(r"D:\TRANSFORM_Codex\TRANSFORM")
DATABASE_DIR = (
    ROOT
    / "AP1000_test"
    / "HF_validation"
    / "Henry1970_hydraulic_marviken_k_tuned_2026-10-13"
)
POINTS = DATABASE_DIR / "henry1970_marviken_k_tuned_prediction_points.csv"
OUT = DATABASE_DIR / "figures"

FACILITIES = {
    "PARK": {"title": "Park", "file": "01_parity_park"},
    "MARVIKEN": {"title": "Marviken", "file": "02_parity_marviken"},
    "SOZZI_SUTHERLAND": {"title": "Sozzi-Sutherland", "file": "03_parity_sozzi"},
}

MARKERS = ["o", "s", "^", "D", "v", "P", "X", "<", ">"]
PALETTES = {
    "PARK": ["#08306B", "#2171B5", "#6BAED6", "#9ECAE1"],
    "MARVIKEN": ["#4E79A7", "#F28E2B", "#E15759", "#76B7B2", "#59A14F", "#EDC948", "#B07AA1"],
    "SOZZI_SUTHERLAND": ["#8E3B87", "#B45AA5", "#D58BC8", "#59A14F"],
}

GEOMETRY_ORDER = [
    "PARK_D3.4_L100",
    "PARK_D7.1_L100",
    "PARK_D7.15_L200",
    "PARK_D7.15_L400",
    "SOZZI_NOZZLE2_D12.7_LD8.5",
    "SOZZI_NOZZLE2_D12.7_LD53.5",
    "SOZZI_NOZZLE2_D12.7_LD143.5",
    "SOZZI_NOZZLE3_D12.7_L512.7",
    "MARVIKEN_D200_L590",
    "MARVIKEN_D300_L290",
    "MARVIKEN_D300_L511",
    "MARVIKEN_D300_L895",
    "MARVIKEN_D300_L1116",
    "MARVIKEN_D500_L166",
    "MARVIKEN_D500_L730",
]


def geometry_label(geometry: str) -> str:
    replacements = {
        "PARK_": "Park ",
        "MARVIKEN_": "Marviken ",
        "SOZZI_NOZZLE2_D12.7_": "Sozzi N2 ",
        "SOZZI_NOZZLE3_D12.7_": "Sozzi N3 ",
    }
    label = geometry
    for old, new in replacements.items():
        label = label.replace(old, new)
    return label.replace("_", "-")


def geometry_style(source: str, geometry: str, index: int) -> tuple[str, str]:
    if source == "SOZZI_SUTHERLAND":
        color = "#59A14F" if "NOZZLE3" in geometry else PALETTES[source][index % 3]
    else:
        color = PALETTES[source][index % len(PALETTES[source])]
    return color, MARKERS[index % len(MARKERS)]


def save_both(fig: plt.Figure, stem: str) -> None:
    fig.savefig(OUT / f"{stem}.png", dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(OUT / f"{stem}.pdf", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def plot_parity(frame: pd.DataFrame, source: str) -> None:
    subset = frame[frame.source.eq(source)].copy()
    if subset.empty:
        raise AssertionError(f"no rows for {source}")

    meta = FACILITIES[source]
    fig, ax = plt.subplots(figsize=(9.6, 7.2), constrained_layout=True)
    geometries = list(subset.geometry_id.drop_duplicates())
    for index, geometry in enumerate(geometries):
        group = subset[subset.geometry_id.eq(geometry)]
        color, marker = geometry_style(source, geometry, index)
        ax.scatter(
            group.G_H1970_HYD_kgm2s,
            group.G_exp_kgm2s,
            s=34,
            marker=marker,
            facecolor=color,
            edgecolor="black",
            linewidth=0.35,
            alpha=0.88,
            label=f"{geometry_label(geometry)} (n={len(group)})",
            zorder=3,
        )

    raw_max = float(
        max(subset.G_H1970_HYD_kgm2s.max(), subset.G_exp_kgm2s.max())
    )
    limit = np.ceil(raw_max * 1.08 / 5000.0) * 5000.0
    x = np.linspace(0.0, limit, 400)
    ax.plot(x, x, color="black", linewidth=1.4, label="1:1", zorder=2)
    ax.plot(x, 1.2 * x, color="#555555", linewidth=0.9, linestyle="--", zorder=1)
    ax.plot(x, 0.8 * x, color="#555555", linewidth=0.9, linestyle="--", zorder=1)
    ax.text(0.73 * limit, 0.895 * limit, "+20%", fontsize=9, color="#444444")
    ax.text(0.84 * limit, 0.66 * limit, "−20%", fontsize=9, color="#444444")

    mape = float(subset.relative_error_pct.abs().mean())
    bias = float(subset.relative_error_pct.mean())
    ax.text(
        0.035,
        0.965,
        f"n = {len(subset)}\nMAPE = {mape:.2f}%\nBias = {bias:+.2f}%",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=10,
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "white", "edgecolor": "#B0B0B0", "alpha": 0.92},
    )
    ax.set(
        xlim=(0, limit),
        ylim=(0, limit),
        xlabel=r"Predicted critical mass flux, $G_{\mathrm{Henry+hyd}}$ (kg m$^{-2}$ s$^{-1}$)",
        ylabel=r"Measured critical mass flux, $G_{\mathrm{exp}}$ (kg m$^{-2}$ s$^{-1}$)",
        title=f"{meta['title']}: measured vs predicted critical mass flux",
    )
    ax.set_aspect("equal", adjustable="box")
    formatter = ScalarFormatter(useMathText=True)
    formatter.set_powerlimits((4, 4))
    ax.xaxis.set_major_formatter(formatter)
    ax.yaxis.set_major_formatter(formatter)
    ax.grid(True, color="#D9D9D9", linewidth=0.6, alpha=0.6)
    ax.tick_params(direction="in", top=True, right=True)
    ax.legend(
        loc="center left",
        bbox_to_anchor=(1.02, 0.5),
        frameon=False,
        fontsize=8.5,
        borderaxespad=0.0,
    )
    save_both(fig, meta["file"])


def plot_filtered_marviken(frame: pd.DataFrame) -> None:
    full = frame[frame.source.eq("MARVIKEN")].copy()
    subset = full[full.relative_error_pct.abs().le(20.0)].copy()
    excluded = len(full) - len(subset)
    if len(full) != 546 or len(subset) != 463 or excluded != 83:
        raise AssertionError(
            f"unexpected Marviken filter counts: full={len(full)}, kept={len(subset)}, excluded={excluded}"
        )

    fig, ax = plt.subplots(figsize=(9.6, 7.2), constrained_layout=True)
    geometries = list(full.geometry_id.drop_duplicates())
    filtered_colors = [
        "#08306B",
        "#08519C",
        "#2171B5",
        "#4292C6",
        "#6BAED6",
        "#9ECAE1",
        "#BFD3E6",
    ]
    for index, geometry in enumerate(geometries):
        group = subset[subset.geometry_id.eq(geometry)]
        color = filtered_colors[index % len(filtered_colors)]
        marker = MARKERS[index % len(MARKERS)]
        ax.scatter(
            group.G_H1970_HYD_kgm2s,
            group.G_exp_kgm2s,
            s=34,
            marker=marker,
            facecolor=color,
            edgecolor="black",
            linewidth=0.35,
            alpha=0.88,
            label=f"{geometry_label(geometry)} (n={len(group)})",
            zorder=3,
        )

    raw_max = float(max(subset.G_H1970_HYD_kgm2s.max(), subset.G_exp_kgm2s.max()))
    limit = np.ceil(raw_max * 1.08 / 5000.0) * 5000.0
    x = np.linspace(0.0, limit, 400)
    ax.plot(x, x, color="black", linewidth=1.4, label="1:1", zorder=2)
    # Error is defined as predicted/measured - 1.  With measured on y and
    # predicted on x, the exact +/-20% boundaries are y=x/1.2 and y=x/0.8.
    ax.plot(x, x / 0.8, color="#555555", linewidth=0.9, linestyle="--", zorder=1)
    ax.plot(x, x / 1.2, color="#555555", linewidth=0.9, linestyle="--", zorder=1)
    ax.text(0.68 * limit, 0.88 * limit, r"$\varepsilon_G=-20\%$", fontsize=9, color="#444444")
    ax.text(0.82 * limit, 0.67 * limit, r"$\varepsilon_G=+20\%$", fontsize=9, color="#444444")

    mape = float(subset.relative_error_pct.abs().mean())
    bias = float(subset.relative_error_pct.mean())
    ax.text(
        0.035,
        0.965,
        f"n = {len(subset)}\nMAPE = {mape:.2f}%\nBias = {bias:+.2f}%",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=10,
        bbox={"boxstyle": "round,pad=0.35", "facecolor": "white", "edgecolor": "#B0B0B0", "alpha": 0.92},
    )
    ax.set(
        xlim=(0, limit),
        ylim=(0, limit),
        xlabel=r"Predicted critical mass flux, $G_{\mathrm{Henry+hyd}}$ (kg m$^{-2}$ s$^{-1}$)",
        ylabel=r"Measured critical mass flux, $G_{\mathrm{exp}}$ (kg m$^{-2}$ s$^{-1}$)",
        title=r"Marviken: measured vs predicted ($|\varepsilon_G|\leq20\%$)",
    )
    ax.set_aspect("equal", adjustable="box")
    formatter = ScalarFormatter(useMathText=True)
    formatter.set_powerlimits((4, 4))
    ax.xaxis.set_major_formatter(formatter)
    ax.yaxis.set_major_formatter(formatter)
    ax.grid(True, color="#D9D9D9", linewidth=0.6, alpha=0.6)
    ax.tick_params(direction="in", top=True, right=True)
    ax.legend(
        loc="center left",
        bbox_to_anchor=(1.02, 0.5),
        frameon=False,
        fontsize=8.5,
        borderaxespad=0.0,
    )
    save_both(fig, "05_parity_marviken_within_20pct")


def plot_error_boxplot(frame: pd.DataFrame) -> None:
    available = set(frame.geometry_id)
    missing = [geometry for geometry in GEOMETRY_ORDER if geometry not in available]
    if missing:
        raise AssertionError(f"missing expected geometry groups: {missing}")

    data = [
        frame.loc[frame.geometry_id.eq(geometry), "relative_error_pct"].to_numpy(dtype=float)
        for geometry in GEOMETRY_ORDER
    ]
    labels = [
        f"{geometry_label(geometry)}\n(n={len(values)})"
        for geometry, values in zip(GEOMETRY_ORDER, data)
    ]
    colors = []
    for geometry in GEOMETRY_ORDER:
        if geometry.startswith("PARK"):
            colors.append("#AFC6E9")
        elif "SOZZI_NOZZLE2" in geometry:
            colors.append("#E5BCD8")
        elif "SOZZI_NOZZLE3" in geometry:
            colors.append("#BFDDAE")
        else:
            colors.append("#D3D3D3")

    fig, ax = plt.subplots(figsize=(19, 8.5), constrained_layout=True)
    box = ax.boxplot(
        data,
        tick_labels=labels,
        patch_artist=True,
        showfliers=False,
        whis=(0, 100),
        widths=0.58,
        medianprops={"color": "#E66101", "linewidth": 2.0},
        boxprops={"edgecolor": "#8A8A8A", "linewidth": 1.0},
        whiskerprops={"color": "#333333", "linewidth": 1.0},
        capprops={"color": "#333333", "linewidth": 1.0},
    )
    for patch, color in zip(box["boxes"], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.9)

    ymin = min(float(values.min()) for values in data)
    ymax = max(float(values.max()) for values in data)
    lower = np.floor((ymin - 3.0) / 10.0) * 10.0
    upper = np.ceil((ymax + 3.0) / 10.0) * 10.0
    ax.set_ylim(lower, upper)
    ax.axhline(0.0, color="#4D5966", linewidth=1.0)
    ax.axvline(4.5, color="#C7C7C7", linewidth=0.8)
    ax.axvline(8.5, color="#C7C7C7", linewidth=0.8)
    ax.set_title("Accepted Henry + hydraulic-loss calibration: error by geometry (L3-1 excluded)")
    ax.set_ylabel("Relative error in critical mass flux (%)")
    ax.tick_params(axis="x", labelrotation=48)
    for label in ax.get_xticklabels():
        label.set_horizontalalignment("right")
    ax.grid(axis="y", color="#D9D9D9", linewidth=0.7, alpha=0.65)
    ax.text(
        0.01,
        0.97,
        f"n = {sum(len(values) for values in data)}; whiskers show full range",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=10,
    )
    ax.legend(
        handles=[
            Patch(facecolor="#AFC6E9", edgecolor="#8A8A8A", label="Park"),
            Patch(facecolor="#E5BCD8", edgecolor="#8A8A8A", label="Sozzi Nozzle 2 (screened Fig. 5)"),
            Patch(facecolor="#BFDDAE", edgecolor="#8A8A8A", label="Sozzi Nozzle 3"),
            Patch(facecolor="#D3D3D3", edgecolor="#8A8A8A", label="Marviken"),
        ],
        loc="upper center",
        bbox_to_anchor=(0.5, -0.27),
        ncol=4,
        frameon=False,
    )
    save_both(fig, "04_error_boxplot_by_geometry_no_l3_1")


def plot_filtered_error_boxplot(frame: pd.DataFrame) -> None:
    retained = frame[frame.relative_error_pct.abs().le(20.0)].copy()
    marviken_full_n = int(frame.source.eq("MARVIKEN").sum())
    marviken_kept_n = int(retained.source.eq("MARVIKEN").sum())
    sozzi_full_n = int(frame.source.eq("SOZZI_SUTHERLAND").sum())
    sozzi_kept_n = int(retained.source.eq("SOZZI_SUTHERLAND").sum())
    park_full_n = int(frame.source.eq("PARK").sum())
    park_kept_n = int(retained.source.eq("PARK").sum())
    excluded = len(frame) - len(retained)
    if len(retained) != 630 or marviken_kept_n != 463 or sozzi_kept_n != 61 or park_kept_n != 106:
        raise AssertionError(
            "unexpected filtered boxplot counts: "
            f"total={len(retained)}, Marviken={marviken_kept_n}, "
            f"Sozzi={sozzi_kept_n}, Park={park_kept_n}, excluded={excluded}"
        )

    data = [
        retained.loc[retained.geometry_id.eq(geometry), "relative_error_pct"].to_numpy(dtype=float)
        for geometry in GEOMETRY_ORDER
    ]
    labels = [
        f"{geometry_label(geometry)}\n(n={len(values)})"
        for geometry, values in zip(GEOMETRY_ORDER, data)
    ]
    colors = []
    for geometry in GEOMETRY_ORDER:
        if geometry.startswith("PARK"):
            colors.append("#AFC6E9")
        elif "SOZZI_NOZZLE2" in geometry:
            colors.append("#E5BCD8")
        elif "SOZZI_NOZZLE3" in geometry:
            colors.append("#BFDDAE")
        else:
            colors.append("#D3D3D3")

    fig, ax = plt.subplots(figsize=(19, 8.5), constrained_layout=True)
    box = ax.boxplot(
        data,
        tick_labels=labels,
        patch_artist=True,
        showfliers=False,
        whis=(0, 100),
        widths=0.58,
        medianprops={"color": "#E66101", "linewidth": 2.0},
        boxprops={"edgecolor": "#8A8A8A", "linewidth": 1.0},
        whiskerprops={"color": "#333333", "linewidth": 1.0},
        capprops={"color": "#333333", "linewidth": 1.0},
    )
    for patch, color in zip(box["boxes"], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.9)

    ymin = min(float(values.min()) for values in data)
    ymax = max(float(values.max()) for values in data)
    lower = np.floor((ymin - 3.0) / 10.0) * 10.0
    upper = np.ceil((ymax + 3.0) / 10.0) * 10.0
    ax.set_ylim(lower, upper)
    ax.axhline(0.0, color="#4D5966", linewidth=1.0)
    ax.axhline(20.0, color="#B55A5A", linewidth=0.8, linestyle="--", alpha=0.7)
    ax.axhline(-20.0, color="#B55A5A", linewidth=0.8, linestyle="--", alpha=0.7)
    ax.axvline(4.5, color="#C7C7C7", linewidth=0.8)
    ax.axvline(8.5, color="#C7C7C7", linewidth=0.8)
    ax.set_title(r"Error by geometry: $|\varepsilon_G|\leq20\%$; L3-1 excluded")
    ax.set_ylabel("Relative error in critical mass flux (%)")
    ax.tick_params(axis="x", labelrotation=48)
    for label in ax.get_xticklabels():
        label.set_horizontalalignment("right")
    ax.grid(axis="y", color="#D9D9D9", linewidth=0.7, alpha=0.65)
    ax.legend(
        handles=[
            Patch(facecolor="#AFC6E9", edgecolor="#8A8A8A", label="Park"),
            Patch(facecolor="#E5BCD8", edgecolor="#8A8A8A", label="Sozzi Nozzle 2 (screened Fig. 5)"),
            Patch(facecolor="#BFDDAE", edgecolor="#8A8A8A", label="Sozzi Nozzle 3"),
            Patch(facecolor="#D3D3D3", edgecolor="#8A8A8A", label="Marviken"),
        ],
        loc="upper center",
        bbox_to_anchor=(0.5, -0.27),
        ncol=4,
        frameon=False,
    )
    save_both(fig, "06_error_boxplot_within_20pct_no_l3_1")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    frame = pd.read_csv(POINTS)
    frame = frame[~frame.source.str.contains("L3", case=False, na=False)].copy()
    if len(frame) != 714:
        raise AssertionError(f"expected 714 non-L3-1 rows, found {len(frame)}")
    if frame.run_id.duplicated().any():
        raise AssertionError("run_id values must be unique")
    if frame[["G_exp_kgm2s", "G_H1970_HYD_kgm2s", "relative_error_pct"]].isna().any().any():
        raise AssertionError("required plotting values contain missing data")

    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 11,
            "axes.titlesize": 14,
            "axes.labelsize": 11,
            "axes.linewidth": 0.9,
            "figure.dpi": 120,
            "savefig.dpi": 300,
        }
    )
    for source in FACILITIES:
        plot_parity(frame, source)
    plot_error_boxplot(frame)
    plot_filtered_marviken(frame)
    plot_filtered_error_boxplot(frame)

    readme = """# 独立校准数据库图件

输入为本目录上一级的 735 点独立校准数据库。所有图均排除 LOFT L3-1。

- `01_parity_park`：Park 预测值与实验值，含 1:1 和 ±20% 参考线。
- `02_parity_marviken`：Marviken 预测值与实验值，含 1:1 和 ±20% 参考线。
- `03_parity_sozzi`：Sozzi-Sutherland 预测值与实验值；筛选后的 Nozzle 2 与冻结 Nozzle 3 分色。
- `04_error_boxplot_by_geometry_no_l3_1`：按几何组的相对误差箱线图，须线为组内全范围。
- `05_parity_marviken_within_20pct`：仅保留 Marviken `|relative_error_pct| <= 20%` 的一致性图；保留 463/546 点。
- `06_error_boxplot_within_20pct_no_l3_1`：对 Park、Sozzi 和 Marviken 全部应用 `|relative_error_pct| <= 20%` 的几何组箱线图；保留 630/714 点。

PNG 为 300 dpi，PDF 为矢量输出。这里的预测使用同一验证残差校准得到的 K，不是独立验证结果。
"""
    (OUT / "README_CN.md").write_text(readme, encoding="utf-8")
    print(f"wrote figures to {OUT}")


if __name__ == "__main__":
    main()
