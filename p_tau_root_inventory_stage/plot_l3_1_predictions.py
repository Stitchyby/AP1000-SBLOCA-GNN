"""Plot L3-1 observed flux and the five fixed-parameter predictions."""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--result-dir", type=Path, required=True)
    args = ap.parse_args()
    points = pd.read_csv(args.result_dir / "l3_1_predictions.csv")
    ranges = pd.read_csv(args.result_dir / "l3_1_pointwise_range.csv")
    points["time_s"] = points.run_id.str.extract(r"_t(\d+)s").astype(int)
    ranges["time_s"] = ranges.run_id.str.extract(r"_t(\d+)s").astype(int)
    ranges = ranges.sort_values("time_s")
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 7), sharex=True,
                                   layout="constrained", gridspec_kw={"height_ratios": [2, 1]})
    ax1.fill_between(ranges.time_s, ranges.G_pred_min_kgm2s / 1000,
                     ranges.G_pred_max_kgm2s / 1000, color="#88b7de", alpha=.45,
                     label="Five-parameter prediction range")
    ax2.fill_between(ranges.time_s, ranges.error_min_pct, ranges.error_max_pct,
                     color="#88b7de", alpha=.45)
    colors = {(2, 1.8): "#2f77ad", (2, 2.0): "#c43c39",
              (2, 2.2): "#e69f00", (3, 1.8): "#32965a",
              (3, 2.0): "#7647a2"}
    for (p, tau), group in points.groupby(["p", "tau_star_ms"]):
        group = group.sort_values("time_s")
        focus = p == 2 and tau == 2.0
        color = colors[(int(p), round(float(tau), 1))]
        ax1.plot(group.time_s, group.G_pred_kgm2s / 1000,
                 lw=2.2 if focus else 1.0, alpha=1 if focus else .7,
                 color=color, label=f"p={p}, tau*={tau:.1f} ms")
        ax2.plot(group.time_s, group.error_pct,
                 lw=2.2 if focus else 1.0, alpha=1 if focus else .7, color=color)
    ax1.scatter(ranges.time_s, ranges.G_exp_kgm2s / 1000, s=25, color="black",
                zorder=7, label="Experiment")
    ax1.set_ylabel(r"Mass flux ($10^3$ kg m$^{-2}$ s$^{-1}$)")
    ax1.set_title("L3-1 predictions from five Park–Sozzi near-optimal parameter sets")
    ax1.legend(ncol=2, fontsize=8)
    ax1.grid(alpha=.25)
    ax2.axhline(0, color="black", lw=.8)
    ax2.set_xlabel("L3-1 time (s)")
    ax2.set_ylabel("Signed error (%)")
    ax2.grid(alpha=.25)
    fig.savefig(args.result_dir / "l3_1_prediction_range.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
