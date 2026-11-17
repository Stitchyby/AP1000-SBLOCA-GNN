"""Create a transparent Test-19-filtered Marviken sensitivity figure.

Candidate points are Test 19 observations whose M11 relative error is below
-20%.  Three representative candidates are retained (most negative, median,
and least negative error); all other candidates are excluded from every model
before the pooled metrics are recomputed.
"""

from __future__ import annotations

from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(r"D:\TRANSFORM_Codex\TRANSFORM")
SCRIPT_DIR = ROOT / "scripts"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import plot_marviken_all_four_models_m11 as full_plot  # noqa: E402


FULL_DATA = (
    ROOT
    / "analysis_outputs"
    / "marviken_all_four_models_m11_20261030"
    / "marviken_all_444_four_model_predictions.csv"
)
OUTPUT_DIR = (
    ROOT
    / "analysis_outputs"
    / "marviken_filtered_test19_four_models_m11_20261030"
)


def select_points(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    m11_test19 = data.loc[
        data["model"].eq("M11") & data["test"].eq("Test19")
    ].copy()
    candidates = m11_test19.loc[m11_test19["error_pct"].lt(-20.0)].copy()
    candidates = candidates.sort_values(["error_pct", "run_id"]).reset_index(drop=True)
    if len(candidates) != 21:
        raise RuntimeError(f"Expected 21 Test19 M11 candidates below -20%, found {len(candidates)}")

    representative_positions = [0, len(candidates) // 2, len(candidates) - 1]
    retained_ids = set(candidates.iloc[representative_positions]["run_id"])
    candidates["screening_action"] = np.where(
        candidates["run_id"].isin(retained_ids),
        "RETAINED_REPRESENTATIVE",
        "EXCLUDED",
    )
    candidates["selection_rule"] = (
        "Test19 M11 error_pct < -20%; retain most-negative, median, least-negative candidate"
    )
    excluded = candidates.loc[candidates["screening_action"].eq("EXCLUDED")].copy()
    if len(excluded) != 18:
        raise RuntimeError(f"Expected 18 excluded points, found {len(excluded)}")

    filtered = data.loc[~data["run_id"].isin(set(excluded["run_id"]))].copy()
    counts = filtered.groupby("model").size().to_dict()
    expected = {model: 426 for model in full_plot.MODEL_ORDER}
    if counts != expected:
        raise RuntimeError(f"Unexpected filtered model counts: {counts}")
    return filtered, candidates, excluded


def summarize(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    overall = []
    by_test = []
    for model in full_plot.MODEL_ORDER:
        error = data.loc[data["model"].eq(model), "error_pct"].to_numpy(float)
        overall.append(
            {
                "model": model,
                "MAPE_pct": float(np.mean(np.abs(error))),
                "Bias_pct": float(np.mean(error)),
            }
        )
        for test in full_plot.TEST_ORDER:
            values = data.loc[
                data["model"].eq(model) & data["test"].eq(test), "error_pct"
            ].to_numpy(float)
            by_test.append(
                {
                    "model": model,
                    "test": test,
                    "MAPE_pct": float(np.mean(np.abs(values))),
                    "Bias_pct": float(np.mean(values)),
                }
            )
    return pd.DataFrame(overall), pd.DataFrame(by_test)


def create_plot(data: pd.DataFrame, metrics: pd.DataFrame) -> None:
    full_plot.setup_style()
    maximum = float(data[["G_pred_kgm2s", "G_exp_kgm2s"]].max().max())
    limit = float(np.ceil(maximum * 1.06 / 10000.0) * 10000.0)
    fig, axes = plt.subplots(2, 2, figsize=(9.0, 8.4), constrained_layout=False)
    for index, (ax, model) in enumerate(zip(axes.flat, full_plot.MODEL_ORDER)):
        metric = metrics.loc[metrics["model"].eq(model)].iloc[0]
        full_plot.draw_panel(
            ax,
            data.loc[data["model"].eq(model)],
            metric,
            full_plot.MODEL_TITLES[model],
            limit,
            show_xlabel=index >= 2,
            show_ylabel=index % 2 == 0,
        )
    fig.suptitle(
        "Marviken: filtered Test 19 sensitivity comparison",
        fontsize=12,
        fontweight="bold",
        y=0.987,
    )
    fig.text(
        0.5,
        0.015,
        "Screening rule: Test 19 M11 error < −20%; 18 points excluded and 3 representative points retained.",
        ha="center",
        va="bottom",
        fontsize=7.3,
        color="#555555",
    )
    fig.subplots_adjust(
        left=0.085,
        right=0.985,
        top=0.91,
        bottom=0.14,
        wspace=0.055,
        hspace=0.17,
    )
    stem = OUTPUT_DIR / "marviken_filtered_test19_four_models_M11"
    fig.savefig(stem.with_suffix(".png"), dpi=600, bbox_inches="tight", facecolor="white")
    fig.savefig(stem.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
    fig.savefig(stem.with_suffix(".svg"), bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    data = pd.read_csv(FULL_DATA)
    filtered, candidates, excluded = select_points(data)
    overall, by_test = summarize(filtered)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    filtered.to_csv(
        OUTPUT_DIR / "marviken_filtered_four_model_predictions.csv",
        index=False,
        encoding="utf-8-sig",
    )
    overall.to_csv(
        OUTPUT_DIR / "marviken_filtered_four_model_metrics_overall.csv",
        index=False,
        encoding="utf-8-sig",
    )
    by_test.to_csv(
        OUTPUT_DIR / "marviken_filtered_four_model_metrics_by_test.csv",
        index=False,
        encoding="utf-8-sig",
    )
    candidate_columns = [
        "run_id",
        "geometry_id",
        "P0_Pa",
        "T0_K",
        "Pb_Pa",
        "G_exp_kgm2s",
        "G_pred_kgm2s",
        "error_pct",
        "screening_action",
        "selection_rule",
    ]
    candidates[candidate_columns].to_csv(
        OUTPUT_DIR / "test19_candidate_screening_all21.csv",
        index=False,
        encoding="utf-8-sig",
    )
    excluded[candidate_columns].to_csv(
        OUTPUT_DIR / "test19_excluded_points_18.csv",
        index=False,
        encoding="utf-8-sig",
    )
    create_plot(filtered, overall)
    print("Retained representative candidate IDs:")
    print(
        candidates.loc[
            candidates["screening_action"].eq("RETAINED_REPRESENTATIVE"),
            ["run_id", "error_pct"],
        ].to_string(index=False)
    )
    print("Excluded IDs:")
    print(excluded[["run_id", "error_pct"]].to_string(index=False))
    print("Filtered metrics:")
    print(overall.to_string(index=False))
    print(f"Output directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
