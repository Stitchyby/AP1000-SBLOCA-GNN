"""Plot training-group MAPE and signed Bias with manuscript-style insets."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator
import numpy as np
import pandas as pd


OUT = Path(__file__).resolve().parent / "outputs"
GROUP_COLUMNS = [
    "MAPE_PARK_D3.4_L100_pct",
    "MAPE_PARK_D7.1_L100_pct",
    "MAPE_SOZZI_LD8.5_pct",
]
BIAS_COLUMNS = [column.replace("MAPE_", "Bias_") for column in GROUP_COLUMNS]


def complete_bias_grid(grid, coarse):
    import run_calibration as cal

    cache = OUT / "figure5_p2_bias_extension_metrics.csv"
    extra = pd.read_csv(cache) if cache.is_file() else pd.DataFrame()
    points = pd.concat([grid, extra], ignore_index=True)
    missing = [tau for tau in range(6, 11)
               if not np.isclose(points.tau_star_ms, tau).any()]
    if missing:
        training = cal.select_rows(pd.read_csv(cal.DATA_CSV), cal.TRAIN_GROUPS)
        expected = training.groupby("calibration_group").size().to_dict()
        model = cal.load_model()
        for tau in missing:
            records = cal.evaluate(training, model, 2, float(tau), "Figure 5 training only")
            if not records.status.isin(cal.SUCCESS).all() or not np.isfinite(records.error_pct).all():
                raise RuntimeError(f"Incomplete training predictions at tau={tau} ms")
            row = {"p": 2, "tau_star_ms": float(tau), "all_training_success": True}
            for group, count in expected.items():
                errors = records.loc[records.calibration_group.eq(group), "error_pct"]
                assert len(errors) == count
                row[f"MAPE_{group}_pct"] = errors.abs().mean()
                row[f"Bias_{group}_pct"] = errors.mean()
            row["equal_group_MAPE_pct"] = np.mean([row[c] for c in GROUP_COLUMNS])
            row["mean_abs_group_Bias_pct"] = np.mean([abs(row[c]) for c in BIAS_COLUMNS])
            row["equal_group_signed_Bias_pct"] = np.mean([row[c] for c in BIAS_COLUMNS])
            reference = coarse[np.isclose(coarse.tau_star_ms, tau)].iloc[0]
            np.testing.assert_allclose([row[c] for c in GROUP_COLUMNS], reference[GROUP_COLUMNS].astype(float),
                                       rtol=1e-7, atol=1e-7)
            extra = pd.concat([extra, pd.DataFrame([row])], ignore_index=True)
            extra.to_csv(cache, index=False, encoding="utf-8-sig")
            records.to_csv(OUT / f"figure5_p2_tau{tau}_training_predictions.csv",
                           index=False, encoding="utf-8-sig")
            print(f"Completed training-only Bias: tau={tau} ms", flush=True)
        points = pd.concat([grid, extra], ignore_index=True)
    points = points.drop_duplicates("tau_star_ms").sort_values("tau_star_ms")
    np.testing.assert_allclose(points[BIAS_COLUMNS].abs().mean(axis=1), points.mean_abs_group_Bias_pct)
    return points


def main():
    coarse = pd.read_csv(OUT / "calibration_parameter_scan.csv")
    coarse = coarse[coarse.p.eq(2) & coarse.all_training_points_success]
    coarse = coarse.rename(columns={"objective_equal_group_MAPE_pct": "equal_group_MAPE_pct"})
    grid = pd.read_csv(OUT / "joint_mape_bias_grid_training_only.csv")
    grid = grid[grid.p.eq(2) & grid.all_training_success]
    bias_points = complete_bias_grid(grid, coarse)
    columns = ["tau_star_ms", *GROUP_COLUMNS, "equal_group_MAPE_pct"]
    points = pd.concat([grid[columns], coarse[columns]], ignore_index=True)
    points = points.drop_duplicates("tau_star_ms").sort_values("tau_star_ms")
    np.testing.assert_allclose(points[GROUP_COLUMNS].mean(axis=1), points.equal_group_MAPE_pct)
    selected = points[np.isclose(points.tau_star_ms, 2.0, atol=1e-10)].iloc[0]
    minimum = points.loc[points.equal_group_MAPE_pct.idxmin()]

    plt.rcParams.update({
        "font.family": "Times New Roman", "font.size": 12,
        "mathtext.fontset": "stix", "axes.linewidth": 1.0,
        "pdf.fonttype": 42, "ps.fonttype": 42,
    })
    fig, axes = plt.subplots(1, 2, figsize=(14.4, 5.8))
    fig.subplots_adjust(left=.06, bottom=.14, right=.985, top=.88, wspace=.22)
    fig.suptitle(r"Calibration of $\tau_*$ at fixed $p=2$", y=.975, fontsize=15)
    labels = [
        "Park ($D=3.4$ mm, $L=100$ mm)",
        "Park ($D=7.1$ mm, $L=100$ mm)",
        r"Sozzi ($L/D=8.5$)",
    ]
    colors = ["#2462a5", "#178779", "#ee7d1a", "#555555"]
    selected_bias = bias_points[np.isclose(bias_points.tau_star_ms, 2.0)].iloc[0]
    for index, (ax, frame, columns, aggregate, aggregate_label, ylabel, ylim, local_ylim) in enumerate([
        (axes[0], points, GROUP_COLUMNS, "equal_group_MAPE_pct", "Equal-group mean MAPE",
         "MAPE (%)", (0, 72), (0, 12)),
        (axes[1], bias_points, BIAS_COLUMNS, "mean_abs_group_Bias_pct", r"Mean $|$group Bias$|$",
         "Bias (%)", (-12, 72), (-10, 12)),
    ]):
        selected_value = selected[aggregate] if index == 0 else selected_bias[aggregate]
        series = list(zip([*columns, aggregate], [*labels, aggregate_label], colors, ["-", "-", "-", "--"]))
        inset = ax.inset_axes([.48, .31, .48, .37])
        for target in (ax, inset):
            for column, label, color, linestyle in series:
                target.plot(frame.tau_star_ms, frame[column], label=label, color=color,
                            linestyle=linestyle, linewidth=1.9 if target is ax else 1.45)
            if index == 1:
                target.axhline(0, color="#888888", linewidth=.8, linestyle="-.", zorder=0)
            target.axvline(2.0, color="#e44840", linestyle=":", linewidth=1.4)
            target.scatter([2.0], [selected_value], color="#e44840", s=38,
                           edgecolors="white", linewidths=.7, zorder=6)
            target.grid(color="#dddddd", linewidth=.55, alpha=.75)
            target.set_axisbelow(True)
        ax.set(xlim=(0, 10), ylim=ylim, ylabel=ylabel,
               xlabel=r"Characteristic time, $\tau_*$ (ms)",
               title="(a) MAPE" if index == 0 else "(b) Signed Bias")
        ax.xaxis.set_major_locator(MultipleLocator(2))
        ax.yaxis.set_major_locator(MultipleLocator(10))
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(loc="upper left", frameon=True, facecolor="white", edgecolor="none",
                  framealpha=1, fontsize=10.2, handlelength=2.4)
        inset.set(xlim=(1.5, 2.5), ylim=local_ylim, xlabel=r"$\tau_*$ (ms)")
        inset.xaxis.set_major_locator(MultipleLocator(.2))
        inset.yaxis.set_major_locator(MultipleLocator(2 if index == 0 else 5))
        inset.tick_params(labelsize=9, length=3)
        inset.xaxis.label.set_size(10)
        inset.annotate("Selected " + r"$\tau_*=2.00$ ms" + "\n"
                    + (f"Mean MAPE = {selected_value:.3f}%" if index == 0
                       else f"Mean |group Bias| = {selected_value:.3f}%"),
                    xy=(.04, .97), xycoords="axes fraction", ha="left", va="top",
                    color="#d83c35", fontsize=9.6)
    png = OUT / "figure5_tau_calibration_p2_updated.png"
    pdf = OUT / "figure5_tau_calibration_p2_updated.pdf"
    fig.savefig(png, dpi=300)
    fig.savefig(pdf)
    plt.close(fig)
    print(f"PNG: {png}")
    print(f"PDF: {pdf}")
    print(f"Selected: tau={selected.tau_star_ms:.6f} ms, mean MAPE={selected.equal_group_MAPE_pct:.9f}%")
    print(f"MAPE minimum in available samples: tau={minimum.tau_star_ms:.9f} ms, mean MAPE={minimum.equal_group_MAPE_pct:.9f}%")
    print(f"Training-only samples: {len(points)}; no L3-1 data used")


if __name__ == "__main__":
    main()
