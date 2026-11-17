"""Training-only MAPE/Bias sensitivity and Pareto analysis for p=2..5."""

from __future__ import annotations

import json
import math
from concurrent.futures import ProcessPoolExecutor

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import run_calibration as cal


TAUS_MS = np.round(np.arange(0.0, 5.0001, 0.25), 6)
P_VALUES = (2, 3, 4, 5)
LAMBDAS = (0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 5.0)
GROUPS = tuple(cal.TRAIN_GROUPS)


def main() -> None:
    data = pd.read_csv(cal.DATA_CSV)
    training = cal.select_rows(data, cal.TRAIN_GROUPS)
    expected = training.groupby("calibration_group").size().astype(int).to_dict()
    records = []
    with ProcessPoolExecutor(max_workers=6, initializer=cal.worker_init) as pool:
        cal.POOL = pool
        model = cal.load_model()
        total = len(P_VALUES) * len(TAUS_MS)
        for ix, (p, tau) in enumerate(((p, float(t)) for p in P_VALUES for t in TAUS_MS), 1):
            points = cal.evaluate(training, model, p, tau, "Rational 2B-R; both terms")
            objective, group_metrics = cal.score(points, expected)
            row = {"p": p, "tau_star_ms": tau, "equal_group_MAPE_pct": objective}
            for group, subset in points.groupby("calibration_group"):
                ok = subset.status.isin(cal.SUCCESS) & subset.error_pct.notna()
                err = subset.loc[ok, "error_pct"].astype(float)
                row[f"MAPE_{group}_pct"] = float(err.abs().mean()) if len(err) == expected[group] else math.nan
                row[f"Bias_{group}_pct"] = float(err.mean()) if len(err) == expected[group] else math.nan
            row["mean_abs_group_Bias_pct"] = float(np.mean([abs(row[f"Bias_{g}_pct"]) for g in GROUPS]))
            row["equal_group_signed_Bias_pct"] = float(np.mean([row[f"Bias_{g}_pct"] for g in GROUPS]))
            row["all_training_success"] = bool(np.isfinite(objective))
            records.append(row)
            if ix % 10 == 0 or ix == total:
                print(f"completed {ix}/{total}", flush=True)
        cal.POOL = None

    frame = pd.DataFrame(records)
    frame.to_csv(cal.OUT / "joint_mape_bias_grid_training_only.csv", index=False, encoding="utf-8-sig")
    valid = frame[frame.all_training_success].copy()
    valid["Pareto"] = False
    for p, indices in valid.groupby("p").groups.items():
        subset = valid.loc[indices]
        for idx, row in subset.iterrows():
            dominated = ((subset.equal_group_MAPE_pct <= row.equal_group_MAPE_pct)
                         & (subset.mean_abs_group_Bias_pct <= row.mean_abs_group_Bias_pct)
                         & ((subset.equal_group_MAPE_pct < row.equal_group_MAPE_pct)
                            | (subset.mean_abs_group_Bias_pct < row.mean_abs_group_Bias_pct))).any()
            valid.loc[idx, "Pareto"] = not dominated
    valid.to_csv(cal.OUT / "joint_mape_bias_pareto_training_only.csv", index=False, encoding="utf-8-sig")

    summaries = []
    for lam in LAMBDAS:
        valid["joint_objective_pct"] = valid.equal_group_MAPE_pct + lam * valid.mean_abs_group_Bias_pct
        winners = valid.sort_values(["joint_objective_pct", "p", "tau_star_ms"]).groupby("p", as_index=False).first()
        win = winners.sort_values(["joint_objective_pct", "p", "tau_star_ms"]).iloc[0]
        summaries.append({"lambda_bias": lam, "selected_p": int(win.p), "selected_tau_star_ms": float(win.tau_star_ms),
                          "MAPE_pct": float(win.equal_group_MAPE_pct),
                          "mean_abs_group_Bias_pct": float(win.mean_abs_group_Bias_pct),
                          "joint_objective_pct": float(win.joint_objective_pct)})
    pd.DataFrame(summaries).to_csv(cal.OUT / "joint_mape_bias_lambda_sensitivity.csv", index=False, encoding="utf-8-sig")

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    colors = {2: "#2878B5", 3: "#D9534F", 4: "#4E9A70", 5: "#8C6BB1"}
    for p in P_VALUES:
        subset = valid[valid.p.eq(p)].sort_values("tau_star_ms")
        for lam, alpha, ls in ((0.0, 0.48, "--"), (1.0, 0.75, "-"), (2.0, 1.0, ":")):
            axes[0].plot(subset.tau_star_ms,
                         subset.equal_group_MAPE_pct + lam * subset.mean_abs_group_Bias_pct,
                         color=colors[p], alpha=alpha, linestyle=ls,
                         label=f"p={p}, lambda={lam:g}")
    axes[0].set(xlabel=r"Characteristic time, $\tau_*$ (ms)", ylabel="Joint objective (%)",
                title="Training objective across characteristic time")
    axes[0].grid(alpha=.25)
    axes[0].legend(ncol=2, fontsize=8, frameon=False)
    for p in P_VALUES:
        subset = valid[valid.p.eq(p)]
        axes[1].scatter(subset.equal_group_MAPE_pct, subset.mean_abs_group_Bias_pct,
                        s=24, color=colors[p], alpha=.5, label=f"p={p}")
        pareto = subset[subset.Pareto].sort_values("equal_group_MAPE_pct")
        axes[1].plot(pareto.equal_group_MAPE_pct, pareto.mean_abs_group_Bias_pct,
                     color=colors[p], linewidth=1.5)
        for _, r in subset.loc[subset.tau_star_ms.isin([1.75, 2.0, 2.25, 2.5, 3.0])].iterrows():
            axes[1].annotate(f"{r.p}, {r.tau_star_ms:g}",
                             (r.equal_group_MAPE_pct, r.mean_abs_group_Bias_pct),
                             xytext=(3, 3), textcoords="offset points", fontsize=7)
    axes[1].set(xlabel="Equal-group MAPE (%)", ylabel="Mean absolute group Bias (%)",
                title="Training-set Pareto trade-off")
    axes[1].grid(alpha=.25)
    axes[1].legend(frameon=False)
    fig.tight_layout()
    fig.savefig(cal.OUT / "joint_mape_bias_tradeoff.png", dpi=180)
    plt.close(fig)

    manifest = {
        "training_only": True,
        "training_groups": {name: expected[name] for name in GROUPS},
        "excluded_p": [1], "p_values": list(P_VALUES),
        "tau_star_ms_grid": [float(TAUS_MS[0]), float(TAUS_MS[-1]), 0.25],
        "bias_definition": "arithmetic mean across three groups of absolute within-group signed Bias",
        "joint_objective": "equal_group_MAPE + lambda_bias * mean_abs_group_Bias",
        "lambda_values": list(LAMBDAS),
        "pareto_dimensions": ["equal_group_MAPE_pct", "mean_abs_group_Bias_pct"],
        "results": summaries,
    }
    (cal.OUT / "joint_mape_bias_analysis_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summaries, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
