"""Combine three training groups' MAPE and signed Bias on a single axis."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import json
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import MultipleLocator
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar

from plot_tau_calibration_reference import (
    OUT, GROUP_COLUMNS, BIAS_COLUMNS, complete_bias_grid,
)


def refine_joint_minimum(points):
    import run_calibration as cal

    cache = OUT / "figure5_p2_joint_objective_refinement.csv"
    manifest = OUT / "figure5_p2_joint_objective_minimum.json"
    extra = pd.read_csv(cache) if cache.is_file() else pd.DataFrame()
    model = None
    training = None

    def evaluate(tau):
        nonlocal extra, model, training
        all_points = pd.concat([points, extra], ignore_index=True)
        existing = all_points[np.isclose(all_points.tau_star_ms, tau, atol=1e-10, rtol=0)]
        if not existing.empty:
            row = existing.iloc[0]
            return row.equal_group_MAPE_pct + row.mean_abs_group_Bias_pct
        if model is None:
            training = cal.select_rows(pd.read_csv(cal.DATA_CSV), cal.TRAIN_GROUPS)
            model = cal.load_model()
        records = cal.evaluate(training, model, 2, float(tau), "Joint objective refinement; training only")
        if not records.status.isin(cal.SUCCESS).all() or not np.isfinite(records.error_pct).all():
            raise RuntimeError(f"Incomplete predictions at tau={tau}")
        row = {"p": 2, "tau_star_ms": float(tau), "all_training_success": True}
        for group, subset in records.groupby("calibration_group"):
            assert len(subset) == int(training.calibration_group.eq(group).sum())
            row[f"MAPE_{group}_pct"] = subset.error_pct.abs().mean()
            row[f"Bias_{group}_pct"] = subset.error_pct.mean()
        row["equal_group_MAPE_pct"] = np.mean([row[c] for c in GROUP_COLUMNS])
        row["mean_abs_group_Bias_pct"] = np.mean([abs(row[c]) for c in BIAS_COLUMNS])
        row["equal_group_signed_Bias_pct"] = np.mean([row[c] for c in BIAS_COLUMNS])
        extra = pd.concat([extra, pd.DataFrame([row])], ignore_index=True)
        extra.to_csv(cache, index=False, encoding="utf-8-sig")
        records.to_csv(OUT / f"figure5_p2_joint_tau{tau:.9f}_predictions.csv",
                       index=False, encoding="utf-8-sig")
        value = row["equal_group_MAPE_pct"] + row["mean_abs_group_Bias_pct"]
        print(f"Joint refinement: tau={tau:.6f} ms, J={value:.9f}%", flush=True)
        return value

    values = points.equal_group_MAPE_pct + points.mean_abs_group_Bias_pct
    best_index = int(np.argmin(values.to_numpy()))
    bounds = (float(points.iloc[max(0, best_index - 1)].tau_star_ms),
              float(points.iloc[min(len(points) - 1, best_index + 1)].tau_star_ms))
    if not manifest.is_file():
        result = minimize_scalar(evaluate, bounds=bounds, method="bounded",
                                 options={"xatol": .002, "maxiter": 25})
        if not result.success:
            raise RuntimeError(f"Joint objective optimization failed: {result.message}")
        info = {"p": 2, "lambda_bias": 1.0, "training_only": True,
                "objective": "mean(group MAPE) + mean(abs(group signed Bias))",
                "method": "coarse global scan followed by bounded local refinement",
                "local_bounds_ms": bounds, "xatol_ms": .002,
                "optimizer_tau_ms": float(result.x), "optimizer_J_pct": float(result.fun)}
        manifest.write_text(json.dumps(info, indent=2), encoding="utf-8")
    points = pd.concat([points, extra], ignore_index=True)
    points = points.drop_duplicates("tau_star_ms").sort_values("tau_star_ms")
    points["joint_objective_pct"] = points.equal_group_MAPE_pct + points.mean_abs_group_Bias_pct
    minimum = points.loc[points.joint_objective_pct.idxmin()]
    points.to_csv(OUT / "figure5_p2_joint_objective_plot_data.csv", index=False, encoding="utf-8-sig")
    print(f"Minimum: tau={minimum.tau_star_ms:.6f} ms, J={minimum.joint_objective_pct:.9f}%", flush=True)
    return points, minimum


def main():
    coarse = pd.read_csv(OUT / "calibration_parameter_scan.csv")
    coarse = coarse[coarse.p.eq(2) & coarse.all_training_points_success]
    coarse = coarse.rename(columns={"objective_equal_group_MAPE_pct": "equal_group_MAPE_pct"})
    grid = pd.read_csv(OUT / "joint_mape_bias_grid_training_only.csv")
    grid = grid[grid.p.eq(2) & grid.all_training_success]
    # Use identical sampled times for both metrics so interpolation cannot
    # introduce artificial separation where MAPE and signed Bias are equal.
    points = complete_bias_grid(grid, coarse)
    points = points.drop_duplicates("tau_star_ms").sort_values("tau_star_ms")
    points["joint_objective_pct"] = .5 * (
        points.equal_group_MAPE_pct + points.mean_abs_group_Bias_pct
    )
    selected = points.loc[np.isclose(points.tau_star_ms, 2.0, atol=1e-10)].iloc[0]
    points.to_csv(OUT / "figure5_p2_joint_objective_plot_data.csv", index=False, encoding="utf-8-sig")
    assert points.p.eq(2).all() and points.all_training_success.all()
    assert np.isfinite(points[GROUP_COLUMNS + BIAS_COLUMNS].to_numpy()).all()
    assert (points[GROUP_COLUMNS].to_numpy() + 1e-10 >=
            np.abs(points[BIAS_COLUMNS].to_numpy())).all()
    np.testing.assert_allclose(points[GROUP_COLUMNS].mean(axis=1), points.equal_group_MAPE_pct)

    plt.rcParams.update({
        "font.family": "Times New Roman", "font.size": 12,
        "mathtext.fontset": "stix", "axes.linewidth": 1.0,
        "pdf.fonttype": 42, "ps.fonttype": 42,
    })
    fig, ax = plt.subplots(figsize=(9.6, 6.9))
    fig.subplots_adjust(left=.10, bottom=.14, right=.975, top=.91)
    inset = ax.inset_axes([.47, .34, .49, .43])
    colors = ["#2462a5", "#178779", "#ee7d1a"]
    labels = [
        "Park ($D=3.4$ mm, $L=100$ mm)",
        "Park ($D=7.1$ mm, $L=100$ mm)",
        "Sozzi ($D=12.7$ mm, $L=107.95$ mm)",
    ]
    local = points[points.tau_star_ms.between(1.5, 2.5)]
    local_columns = GROUP_COLUMNS + BIAS_COLUMNS + ["joint_objective_pct"]
    inset_ymin, inset_ymax = 3.0, 13.0
    ax.add_patch(Rectangle(
        (1.5, inset_ymin), 1.0, inset_ymax - inset_ymin,
        facecolor="#d83c35", edgecolor="#d83c35", linewidth=1.0,
        alpha=.12, zorder=.5,
    ))
    for target in (ax, inset):
        for mape, bias, color in zip(GROUP_COLUMNS, BIAS_COLUMNS, colors):
            # A lighter solid underlay keeps coincident dashed curves visible.
            target.plot(points.tau_star_ms, points[mape], color=color,
                        linewidth=2.3 if target is ax else 1.9, alpha=.65,
                        label=f"{mape} (MAPE)")
            target.plot(points.tau_star_ms, points[bias], color=color,
                        linewidth=1.65 if target is ax else 1.4,
                        linestyle=(0, (5, 3)), label=f"{bias} (signed Bias)")
        target.plot(points.tau_star_ms, points.joint_objective_pct, color="#333333",
                    linewidth=2.1 if target is ax else 1.7, linestyle="-.")
        target.axhline(0, color="#888888", linewidth=.8, linestyle="-.", zorder=0)
        target.axvline(2.0, color="#d83c35", linestyle=":", linewidth=1.5)
        target.scatter([2.0], [selected.joint_objective_pct],
                       color="#d83c35", s=36, edgecolors="white", linewidths=.6, zorder=6)
        target.grid(color="#dddddd", linewidth=.6, alpha=.75)
        target.set_axisbelow(True)

    ax.set(xlim=(0, 10), ylim=(-12, 72), ylabel="MAPE, Bias and joint objective (%)",
           xlabel=r"Characteristic time, $\tau_*$ (ms)",
           title=r"Calibration of $\tau_*$ at fixed $p=2$")
    ax.xaxis.set_major_locator(MultipleLocator(2))
    ax.yaxis.set_major_locator(MultipleLocator(10))
    ax.spines[["top", "right"]].set_visible(False)
    legend = ax.legend(
        handles=[*[Line2D([], [], color=color, linewidth=2.1, label=label)
                   for color, label in zip(colors, labels)],
                 Line2D([], [], color="#333333", linewidth=2.1, linestyle="-.",
                        label=r"$J=\frac{1}{2}(\overline{\mathrm{MAPE}}+\overline{|\mathrm{Bias}|})$")],
        loc="upper left", fontsize=10.5, frameon=True, facecolor="white",
        edgecolor="none", framealpha=1, handlelength=2.5,
    )
    legend.set_zorder(20)
    legend.get_frame().set_facecolor("white")
    legend.get_frame().set_alpha(1)
    inset.set(xlim=(1.5, 2.5),
              ylim=(inset_ymin, inset_ymax),
              xlabel=r"$\tau_*$ (ms)")
    inset.xaxis.set_major_locator(MultipleLocator(.2))
    inset.yaxis.set_major_locator(MultipleLocator(5))
    inset.tick_params(labelsize=9.5, length=3)
    inset.xaxis.label.set_size(10.5)
    for extension in ("png", "pdf"):
        path = OUT / f"figure5_tau_calibration_p2_combined_joint.{extension}"
        fig.savefig(path, dpi=600)
        print(path, flush=True)
    plt.close(fig)
    print(f"Verified six experimental curves plus joint objective, {len(points)} samples each; no extrapolation data.")


if __name__ == "__main__":
    main()
