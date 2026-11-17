"""M00/M10/M11 short-tube comparison: MAPE and signed Bias."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from audit_panel_alignment import (matplotlib_layout_manifest,
                                   require_matplotlib_panel_alignment)


GROUPS = ["L3-1", "Park 3.4/100", "Park 7.1/100", "Sozzi 12.7/107.95"]
MODELS = ["M00", "M10", "M11"]
STYLE = {
    "M00": ("#4E5154", "o", .16, True),
    "M10": ("#787D82", "s", 0.0, False),
    "M11": ("#176FB3", "o", -.16, True),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--result-dir", type=Path, required=True)
    args = ap.parse_args()
    summary = pd.read_csv(args.result_dir/"three_model_summary.csv")
    data = summary[summary.group.isin(GROUPS)].copy()
    assert len(data) == 12 and data.n_failed.eq(0).all()
    assert set(data.model) == set(MODELS)
    counts = data.groupby("group").n.first().to_dict()
    assert counts == {"L3-1": 21, "Park 3.4/100": 21,
                      "Park 7.1/100": 19, "Sozzi 12.7/107.95": 7}
    y = {group: 3-index for index, group in enumerate(GROUPS)}

    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"],
        "font.size": 7, "axes.spines.top": False, "axes.spines.right": False,
        "axes.linewidth": .7, "svg.fonttype": "none", "pdf.fonttype": 42,
        "legend.frameon": False,
    })
    fig, axes = plt.subplots(1, 2, figsize=(7.35, 3.65), sharey=True)
    fig.subplots_adjust(left=.23, right=.985, bottom=.23, top=.86, wspace=.15)
    for ax in axes:
        for row in range(4):
            ax.axhline(row, color="#E7EAED", linewidth=.55, zorder=0)
        ax.set_ylim(-.55, 3.55)
        ax.set_yticks([y[group] for group in GROUPS])
        ax.tick_params(axis="both", length=2.5, width=.6, labelsize=6.7)
    axes[0].set_yticklabels([
        "L3-1  (n=21)", "Park 3.4/100  (n=21)",
        "Park 7.1/100  (n=19)", "Sozzi 12.7/107.95  (n=7)",
    ], fontsize=6.7)
    axes[1].tick_params(axis="y", left=False, labelleft=False)
    axes[0].set_xlim(0, 50)
    axes[0].set_xticks(np.arange(0, 51, 10))
    axes[1].set_xlim(-50, 20)
    axes[1].set_xticks(np.arange(-50, 21, 10))
    axes[1].axvline(0, color="#8B9196", linewidth=.8, zorder=0)
    axes[0].set_xlabel("MAPE (%)", fontsize=7.3)
    axes[1].set_xlabel("Bias (%)", fontsize=7.3)
    axes[0].text(-.07, 1.08, "a", transform=axes[0].transAxes,
                 weight="bold", fontsize=8, va="bottom")
    axes[1].text(-.07, 1.08, "b", transform=axes[1].transAxes,
                 weight="bold", fontsize=8, va="bottom")
    axes[0].text(.02, 1.08, "Magnitude of error", transform=axes[0].transAxes,
                 fontsize=7.3, va="bottom")
    axes[1].text(.02, 1.08, "Direction of error", transform=axes[1].transAxes,
                 fontsize=7.3, va="bottom")

    # Show the paired gain of adding time response within the hydraulic/onset model.
    for group in GROUPS:
        subset = data[data.group.eq(group)].set_index("model")
        x10, x11 = float(subset.loc["M10", "MAPE_pct"]), float(subset.loc["M11", "MAPE_pct"])
        axes[0].plot([x10, x11], [y[group], y[group]-.16],
                     color="#8EB8D6", linewidth=1.0, alpha=.8, zorder=1)

    handles = []
    labels = []
    for model in MODELS:
        color, marker, offset, filled = STYLE[model]
        subset = data[data.model.eq(model)].set_index("group").loc[GROUPS]
        ys = np.array([y[group]+offset for group in GROUPS])
        face = color if filled else "white"
        edge = color
        for ax, metric in zip(axes, ["MAPE_pct", "Bias_pct"]):
            artist = ax.scatter(subset[metric].to_numpy(), ys, s=35,
                                marker=marker, facecolors=face, edgecolors=edge,
                                linewidths=1.15 if not filled else .7,
                                zorder=4 if model == "M11" else 3)
            if ax is axes[0]:
                handles.append(artist)
                labels.append(model)
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(.60, .045),
               ncol=3, fontsize=7.2, handletextpad=.35, columnspacing=1.7)
    manifest = matplotlib_layout_manifest(fig, axes=axes, panel_ids=["a", "b"])
    (args.result_dir/"three_model_comparison.layout.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8")
    require_matplotlib_panel_alignment(
        fig, axes=axes, panel_ids=["a", "b"],
        json_out=args.result_dir/"three_model_comparison.alignment.json",
        require_panel_labels=True, strict=True)
    stem = args.result_dir/"three_model_short_tube_mape_bias"
    fig.savefig(stem.with_suffix(".pdf"))
    fig.savefig(stem.with_suffix(".svg"))
    fig.savefig(stem.with_suffix(".png"), dpi=600)
    fig.savefig(stem.with_suffix(".tiff"), dpi=600)
    plt.close(fig)


if __name__ == "__main__":
    main()
