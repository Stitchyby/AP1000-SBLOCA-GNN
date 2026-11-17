"""Merge the five fixed Park–Sozzi predictions with original Henry on L3-1."""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


COLORS = {
    (2, 1.8): "#4B8FBE",
    (2, 2.0): "#C83D3B",
    (2, 2.2): "#E3A223",
    (3, 1.8): "#55A875",
    (3, 2.0): "#8D6BB9",
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--near-dir", type=Path, required=True)
    ap.add_argument("--henry-csv", type=Path, required=True)
    ap.add_argument("--output-dir", type=Path, required=True)
    args = ap.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    near = pd.read_csv(args.near_dir/"l3_1_predictions.csv")
    henry = pd.read_csv(args.henry_csv)
    assert len(near) == 105 and len(henry) == 21
    assert near.groupby("run_id").size().eq(5).all()
    assert len(henry.run_id.unique()) == 21
    assert near.status.astype(str).str.startswith("OK").all()
    near["time_s"] = near.run_id.str.extract(r"_t(\d+)s").astype(int)
    near["signed_error_pct"] = 100*(near.G_pred_kgm2s/near.G_exp_kgm2s-1)
    henry["signed_error_pct"] = 100*(henry.G_henry_kgm2s/henry.G_exp_kgm2s-1)
    assert np.allclose(near.signed_error_pct, near.error_pct, atol=1e-10)
    assert np.allclose(henry.signed_error_pct, henry.error_pct, atol=1e-10)

    common = near[["run_id", "time_s", "G_exp_kgm2s"]].drop_duplicates("run_id")
    joined = common.merge(henry[["run_id", "time_s", "G_exp_kgm2s",
                                 "G_henry_kgm2s", "signed_error_pct"]],
                          on="run_id", validate="one_to_one", suffixes=("", "_henry"))
    assert (joined.time_s == joined.time_s_henry).all()
    assert np.allclose(joined.G_exp_kgm2s, joined.G_exp_kgm2s_henry,
                       atol=1e-8, rtol=0)
    joined = joined.rename(columns={"signed_error_pct": "error_henry_pct"})
    joined = joined.drop(columns=["time_s_henry", "G_exp_kgm2s_henry"])
    for p, tau in COLORS:
        subset = near[near.p.eq(p) & near.tau_star_ms.eq(tau)]
        assert len(subset) == 21
        suffix = f"p{p}_tau{tau:.1f}ms"
        joined = joined.merge(subset[["run_id", "G_pred_kgm2s", "signed_error_pct"]]
                              .rename(columns={"G_pred_kgm2s": f"G_{suffix}_kgm2s",
                                               "signed_error_pct": f"error_{suffix}_pct"}),
                              on="run_id", validate="one_to_one")
    joined = joined.sort_values("time_s")
    assert list(joined.time_s) == list(range(23, 44))
    joined.to_csv(args.output_dir/"l3_1_six_predictions_pointwise.csv",
                  index=False, encoding="utf-8-sig")

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(10.5, 8.2), sharex=True,
        gridspec_kw={"height_ratios": [2.1, 1]},
    )
    fig.subplots_adjust(left=.10, right=.98, bottom=.10, top=.80, hspace=.07)
    x = joined.time_s.to_numpy()
    flux_columns = [f"G_p{p}_tau{tau:.1f}ms_kgm2s" for p, tau in COLORS]
    error_columns = [f"error_p{p}_tau{tau:.1f}ms_pct" for p, tau in COLORS]
    low_g = joined[flux_columns].min(axis=1).to_numpy()/1000
    high_g = joined[flux_columns].max(axis=1).to_numpy()/1000
    low_e = joined[error_columns].min(axis=1).to_numpy()
    high_e = joined[error_columns].max(axis=1).to_numpy()
    ax1.fill_between(x, low_g, high_g, color="#BBD6EC", alpha=.56,
                     label="Range of five parameter sets", zorder=1)
    ax2.fill_between(x, low_e, high_e, color="#BBD6EC", alpha=.56, zorder=1)

    for (p, tau), color in COLORS.items():
        suffix = f"p{p}_tau{tau:.1f}ms"
        focus = (p, tau) == (2, 2.0)
        label = rf"$p={p},\ \tau^*={tau:.1f}$ ms"
        ax1.plot(x, joined[f"G_{suffix}_kgm2s"]/1000,
                 color=color, linewidth=2.6 if focus else 1.35,
                 alpha=1 if focus else .82, label=label,
                 zorder=4 if focus else 2)
        ax2.plot(x, joined[f"error_{suffix}_pct"], color=color,
                 linewidth=2.6 if focus else 1.35,
                 alpha=1 if focus else .82, zorder=4 if focus else 2)

    henry_style = dict(color="#34495E", linewidth=2.0, linestyle="--",
                       marker="s", markersize=3.3, markevery=2, zorder=3)
    ax1.plot(x, joined.G_henry_kgm2s/1000,
             label="Original Henry (1970), smooth inlet, C=1", **henry_style)
    ax2.plot(x, joined.error_henry_pct, **henry_style)
    ax1.plot(x, joined.G_exp_kgm2s/1000, linestyle="none", marker="o",
             markersize=4.7, color="#111111", label="Experiment", zorder=6)
    ax2.axhline(0, color="#333333", linewidth=.9)

    ax1.set_ylabel(r"Mass flux ($10^3$ kg m$^{-2}$ s$^{-1}$)")
    ax2.set_ylabel("Signed error (%)")
    ax2.set_xlabel("L3-1 time (s)")
    ax2.set_xticks(np.arange(23, 44, 2))
    ax1.set_ylim(40, 90)
    ax2.set_ylim(-44, 19)
    for ax in (ax1, ax2):
        ax.grid(alpha=.23)
        ax.set_axisbelow(True)
        ax.tick_params(labelsize=9)

    fig.suptitle("L3-1: original Henry and five Park–Sozzi parameter sets",
                 y=.985, fontsize=13)
    handles, labels = ax1.get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(.54, .945),
               ncol=2, frameon=False, fontsize=8.5, columnspacing=1.7,
               handlelength=2.7)
    stem = args.output_dir/"l3_1_five_parameter_sets_with_original_henry"
    fig.savefig(stem.with_suffix(".png"), dpi=260)
    fig.savefig(stem.with_suffix(".pdf"))
    fig.savefig(stem.with_suffix(".svg"))
    plt.close(fig)

    summary = [{"series": "Original Henry (1970)",
                "MAPE_pct": joined.error_henry_pct.abs().mean(),
                "Bias_pct": joined.error_henry_pct.mean()}]
    for p, tau in COLORS:
        error = joined[f"error_p{p}_tau{tau:.1f}ms_pct"]
        summary.append({"series": f"p={p}, tau*={tau:.1f} ms",
                        "MAPE_pct": error.abs().mean(), "Bias_pct": error.mean()})
    pd.DataFrame(summary).to_csv(args.output_dir/"l3_1_six_series_summary.csv",
                                 index=False, encoding="utf-8-sig")
    print(pd.DataFrame(summary).to_string(index=False))


if __name__ == "__main__":
    main()
