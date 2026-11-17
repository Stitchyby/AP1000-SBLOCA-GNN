"""Publication-style objective heatmaps from a completed coarse scan."""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

FIELDS = [
    ("J_Park", "Park MAPE (%)"),
    ("J_Sozzi", "Sozzi MAPE (%)"),
    ("J_joint", "Joint equal-facility MAPE (%)"),
]


def outline_joint_near_optimum(ax, data: pd.DataFrame) -> float:
    """Outline the union of cells within 0.25 percentage points of the best J."""
    threshold = float(data.J_joint.min() + .25)
    selected = data.loc[data.J_joint.le(threshold), ["p", "tau_star_ms"]]
    cells = {(int(row.p), int(round(row.tau_star_ms * 5)))
             for row in selected.itertuples()}

    def edge(x0: float, y0: float, x1: float, y1: float) -> None:
        for color, width in (("#171717", 4.0), ("white", 2.2)):
            ax.plot((x0, x1), (y0, y1), color=color, lw=width,
                    solid_capstyle="butt", zorder=5)

    for p, tau_index in cells:
        tau = tau_index / 5
        left, right = tau - .1, tau + .1
        bottom, top = p - .5, p + .5
        if (p, tau_index - 1) not in cells:
            edge(left, bottom, left, top)
        if (p, tau_index + 1) not in cells:
            edge(right, bottom, right, top)
        if (p - 1, tau_index) not in cells:
            edge(left, bottom, right, bottom)
        if (p + 1, tau_index) not in cells:
            edge(left, top, right, top)
    return threshold


def draw(data: pd.DataFrame, field: str, title: str, path: Path, *, zoom: bool = False) -> None:
    matrix = data.pivot(index="p", columns="tau_star_ms", values=field)
    taus = ([round(.2*i, 10) for i in range(5,16)] if zoom
            else [round(.2*i, 10) for i in range(1,51)])
    matrix = matrix.reindex(index=[2,3,4,5], columns=taus)
    values = np.ma.masked_invalid(matrix.to_numpy(float))
    fig, ax = plt.subplots(figsize=(11,4.0 if field == "J_joint" else 3.5),
                           layout="constrained")
    cmap = plt.colormaps["viridis"].copy()
    cmap.set_bad("#d9d9d9")
    finite_values = values.compressed()
    low = float(np.min(finite_values))
    high = (float(np.quantile(finite_values, .75)) if zoom
            else float(np.max(finite_values)))
    img = ax.imshow(values, aspect="auto", origin="lower", interpolation="nearest",
                    extent=(taus[0]-.1,taus[-1]+.1,1.5,5.5), cmap=cmap,
                    vmin=low, vmax=high)
    ax.set_yticks([2,3,4,5])
    ax.set_xticks(np.arange(1,3.1,.2) if zoom else np.arange(0,11,1))
    ax.set_xlim(taus[0]-.1,taus[-1]+.1)
    ax.set_xlabel(r"$\tau_*$ (ms)")
    ax.set_ylabel("p")
    if field == "J_joint":
        threshold = outline_joint_near_optimum(ax, data)
        title += ("; 1–3 ms detail" if zoom else "")
        title += f"\nOutlined: J <= {threshold:.3f}% (minimum + 0.25 percentage points)"
    elif zoom:
        title += "; 1–3 ms detail"
    ax.set_title(title)
    fig.colorbar(img, ax=ax, label="objective (%)", extend="max" if zoom else "neither")
    finite = data.loc[data[field].notna() & data.tau_star_ms.isin(taus)]
    if not finite.empty:
        best = finite.loc[finite[field].idxmin()]
        ax.plot(best.tau_star_ms, best.p, "r*", ms=12, mec="white", mew=.7)
    fig.savefig(path, dpi=180)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scan-dir", type=Path, required=True)
    args = ap.parse_args()
    data = pd.read_csv(args.scan_dir/"coarse_objectives.csv")
    for field, title in FIELDS:
        draw(data, field, title, args.scan_dir/f"heatmap_{field}.png")
        draw(data, field, title, args.scan_dir/f"heatmap_{field}_zoom.png", zoom=True)


if __name__ == "__main__":
    main()
