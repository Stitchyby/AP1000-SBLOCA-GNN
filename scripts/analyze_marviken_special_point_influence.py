from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


POINTS_CSV = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\outputs"
    r"\marviken_selected_tests_error_boxplot_k0p04_ponset095_20261027"
    r"\marviken_selected_tests_two_model_points.csv"
)
SENSITIVITY_CSV = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\outputs\marviken_onset_factor_sensitivity_20261027"
    r"\marviken_onset_factor_point_results.csv"
)
DATABASE_CSV = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\data\critical_flow_experimental_database.csv"
)
OUTPUT_DIR = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\outputs"
    r"\marviken_special_point_influence_k0p04_ponset095_20261027"
)
ORIGINAL = "01 Original Henry"
MODIFIED = "07 Modified, no time response"


def main() -> None:
    points = pd.read_csv(POINTS_CSV)
    wide = points.pivot(
        index=["test", "run_id"],
        columns="model_plot",
        values=["error_pct", "abs_error_pct", "G_exp_kgm2s", "G_pred_kgm2s", "status"],
    ).reset_index()
    wide.columns = ["_".join(str(value) for value in column if value != "").strip("_") for column in wide.columns]

    rows: list[dict[str, object]] = []
    for test, group in wide.groupby("test", sort=False):
        n = len(group)
        original_mape = group[f"abs_error_pct_{ORIGINAL}"].astype(float).mean()
        modified_mape = group[f"abs_error_pct_{MODIFIED}"].astype(float).mean()
        for _, row in group.iterrows():
            original_abs = float(row[f"abs_error_pct_{ORIGINAL}"])
            modified_abs = float(row[f"abs_error_pct_{MODIFIED}"])
            rows.append(
                {
                    "test": test,
                    "run_id": row["run_id"],
                    "n_test": n,
                    "original_error_pct": float(row[f"error_pct_{ORIGINAL}"]),
                    "modified_error_pct": float(row[f"error_pct_{MODIFIED}"]),
                    "original_abs_error_pct": original_abs,
                    "modified_abs_error_pct": modified_abs,
                    "delta_abs_error_pct": modified_abs - original_abs,
                    "original_MAPE_pct": original_mape,
                    "modified_MAPE_pct": modified_mape,
                    "original_LOO_MAPE_drop_pp": (original_abs - original_mape) / (n - 1),
                    "modified_LOO_MAPE_drop_pp": (modified_abs - modified_mape) / (n - 1),
                    "G_exp_kgm2s": float(row[f"G_exp_kgm2s_{MODIFIED}"]),
                    "G_original_kgm2s": float(row[f"G_pred_kgm2s_{ORIGINAL}"]),
                    "G_modified_kgm2s": float(row[f"G_pred_kgm2s_{MODIFIED}"]),
                    "modified_status_095": row[f"status_{MODIFIED}"],
                }
            )
    influence = pd.DataFrame(rows)

    database = pd.read_csv(DATABASE_CSV)[["run_id", "subcooling_K", "P0_Pa", "T0_K"]]
    influence = influence.merge(database, on="run_id", how="left", validate="one_to_one")

    sensitivity = pd.read_csv(SENSITIVITY_CSV)
    sensitivity = sensitivity[
        sensitivity["K_mode"].eq("geometry_0.04")
        & sensitivity["model"].eq("07_no_time")
        & sensitivity["onset_factor"].isin([0.95, 0.98, 1.00])
    ]
    for value, label in [(0.95, "095"), (0.98, "098"), (1.00, "100")]:
        subset = sensitivity[np.isclose(sensitivity["onset_factor"], value)].set_index("run_id")
        influence[f"modified_error_k{label}_pct"] = influence["run_id"].map(subset["error_pct"])
        influence[f"modified_status_k{label}"] = influence["run_id"].map(subset["status"])

    common = (
        (influence["modified_LOO_MAPE_drop_pp"] > 0.0)
        & (influence["original_LOO_MAPE_drop_pp"] <= 0.0)
        & (influence["delta_abs_error_pct"] >= 5.0)
    )
    influence["influence_tier"] = "NONE"
    influence.loc[common, "influence_tier"] = "SECONDARY"
    influence.loc[common & (influence["modified_LOO_MAPE_drop_pp"] >= 0.10), "influence_tier"] = "STRONG"

    candidates = influence[influence["influence_tier"].ne("NONE")].copy()
    candidates = candidates.sort_values(
        ["influence_tier", "test", "modified_LOO_MAPE_drop_pp"],
        ascending=[True, True, False],
    )

    summary_rows = []
    for test, group in influence.groupby("test", sort=False):
        for scope, levels in [("STRONG", {"STRONG"}), ("STRONG_PLUS_SECONDARY", {"STRONG", "SECONDARY"})]:
            removed = group["influence_tier"].isin(levels)
            summary_rows.append(
                {
                    "test": test,
                    "scope": scope,
                    "n_total": len(group),
                    "n_removed": int(removed.sum()),
                    "original_MAPE_before_pct": group["original_abs_error_pct"].mean(),
                    "original_MAPE_after_pct": group.loc[~removed, "original_abs_error_pct"].mean(),
                    "modified_MAPE_before_pct": group["modified_abs_error_pct"].mean(),
                    "modified_MAPE_after_pct": group.loc[~removed, "modified_abs_error_pct"].mean(),
                }
            )
    summary = pd.DataFrame(summary_rows)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    influence.to_csv(OUTPUT_DIR / "all_point_leave_one_out_influence.csv", index=False, encoding="utf-8-sig")
    candidates.to_csv(OUTPUT_DIR / "flagged_special_points.csv", index=False, encoding="utf-8-sig")
    both_high_modified_worse = influence[
        (influence["original_LOO_MAPE_drop_pp"] > 0.0)
        & (influence["modified_LOO_MAPE_drop_pp"] > influence["original_LOO_MAPE_drop_pp"])
        & (influence["delta_abs_error_pct"] > 0.0)
    ].copy()
    both_high_modified_worse.to_csv(
        OUTPUT_DIR / "original_high_error_modified_more_influential.csv",
        index=False,
        encoding="utf-8-sig",
    )
    summary.to_csv(OUTPUT_DIR / "removal_effect_summary.csv", index=False, encoding="utf-8-sig")

    fig, ax = plt.subplots(figsize=(8.2, 7.0), constrained_layout=True)
    styles = {
        "NONE": ("#B7B7B7", 22, 0.48),
        "SECONDARY": ("#F2A541", 54, 0.90),
        "STRONG": ("#D62728", 65, 0.95),
    }
    for tier in ["NONE", "SECONDARY", "STRONG"]:
        part = influence[influence["influence_tier"].eq(tier)]
        color, size, alpha = styles[tier]
        ax.scatter(
            part["original_abs_error_pct"], part["modified_abs_error_pct"],
            c=color, s=size, alpha=alpha, edgecolors="white" if tier != "NONE" else "none",
            linewidths=0.7, label=tier.title(), zorder=3 if tier != "NONE" else 1,
        )
    limit = max(influence["original_abs_error_pct"].max(), influence["modified_abs_error_pct"].max()) * 1.04
    ax.plot([0, limit], [0, limit], "--", color="#333333", linewidth=1.0, label="Equal absolute error")
    strong = candidates[candidates["influence_tier"].eq("STRONG")]
    annotation_specs = {
        "Test12": ("Test12: 0043", (44, -5)),
        "Test13": ("Test13: 0049-0054 (6 points)", (44, -31)),
        "Test14": ("Test14: 0003-0005, 0008 (4 points)", (44, 47)),
    }
    for test, (label, offset) in annotation_specs.items():
        part = strong[strong["test"].eq(test)]
        if part.empty:
            continue
        xy = (part["original_abs_error_pct"].mean(), part["modified_abs_error_pct"].mean())
        ax.annotate(
            label, xy, xytext=offset, textcoords="offset points", fontsize=8.0,
            color="#8B0000", arrowprops={"arrowstyle": "-", "color": "#8B0000", "lw": 0.7},
        )
    ax.set_xlim(-1.0, limit)
    ax.set_ylim(-1.0, limit)
    ax.set_xlabel("Absolute error: 01 Original Henry1970 (%)")
    ax.set_ylabel(r"Absolute error: 07 Modified, $K_{entry}=0.04$, $P_{onset}=0.95P_{sat}$ (%)")
    ax.set_title("Marviken pointwise error contrast and MAPE influence")
    ax.grid(True, color="#DDDDDD", linewidth=0.6, alpha=0.7)
    ax.legend(loc="upper left", frameon=True)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for extension in ("png", "pdf", "svg"):
        fig.savefig(OUTPUT_DIR / f"marviken_special_point_influence.{extension}", dpi=400, bbox_inches="tight")
    plt.close(fig)

    print(candidates[[
        "influence_tier", "test", "run_id", "subcooling_K",
        "original_error_pct", "modified_error_pct", "delta_abs_error_pct",
        "original_LOO_MAPE_drop_pp", "modified_LOO_MAPE_drop_pp",
        "modified_status_k095", "modified_status_k098", "modified_status_k100",
    ]].to_string(index=False))
    print(OUTPUT_DIR)


if __name__ == "__main__":
    main()
