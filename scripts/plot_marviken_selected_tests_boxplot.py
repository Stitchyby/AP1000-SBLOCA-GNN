from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd


TEST_ORDER = ["Test13", "Test14", "Test19", "Test25", "Test26", "Test12", "Test27"]
MODEL_ORDER = ["01 Original Henry", "07 Modified, no time response"]
COLORS = {
    "01 Original Henry": "#4C78A8",
    "07 Modified, no time response": "#E45756",
}

ORIGINAL_CSV = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\data\01_henry1970_original_predictions.csv"
)
MODIFIED_CSV = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\outputs\marviken_onset_factor_sensitivity_20261027"
    r"\marviken_onset_factor_point_results.csv"
)
OUTPUT_DIR = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\outputs"
    r"\marviken_selected_tests_error_boxplot_k0p04_ponset095_20261027"
)


def load_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    original = pd.read_csv(ORIGINAL_CSV)
    original = original[original["source"].eq("MARVIKEN")].copy()
    original["test"] = original["run_id"].str.extract(r"(Test\d+)")
    original = original[original["test"].isin(TEST_ORDER)].copy()
    original["model_plot"] = MODEL_ORDER[0]

    modified = pd.read_csv(MODIFIED_CSV)
    modified = modified[
        modified["K_mode"].eq("geometry_0.04")
        & modified["model"].eq("07_no_time")
        & np.isclose(modified["onset_factor"], 0.95)
        & modified["test"].isin(TEST_ORDER)
    ].copy()
    modified["model_plot"] = MODEL_ORDER[1]

    expected = set(original["run_id"])
    actual = set(modified["run_id"])
    if expected != actual:
        raise RuntimeError(
            f"Point mismatch: original-only={sorted(expected-actual)[:5]}, "
            f"modified-only={sorted(actual-expected)[:5]}"
        )
    if original["run_id"].duplicated().any() or modified["run_id"].duplicated().any():
        raise RuntimeError("Duplicate run_id detected")
    if not original["success"].astype(bool).all() or not modified["success"].astype(bool).all():
        raise RuntimeError("At least one selected prediction did not succeed")
    return original, modified


def build_points(original: pd.DataFrame, modified: pd.DataFrame) -> pd.DataFrame:
    keep_original = [
        "source", "geometry_id", "run_id", "test", "D_m", "L_m", "L_over_D",
        "P0_Pa", "T0_K", "G_exp_kgm2s", "G_pred_kgm2s", "error_pct",
        "abs_error_pct", "success", "status", "model_plot",
    ]
    original_out = original[keep_original].copy()
    original_out["K_entry_used"] = np.nan
    original_out["onset_factor"] = np.nan

    keep_modified = [
        "geometry_id", "run_id", "test", "K_entry", "onset_factor",
        "G_exp_kgm2s", "G_pred_kgm2s", "error_pct", "abs_error_pct",
        "success", "status", "model_plot",
    ]
    modified_out = modified[keep_modified].copy()
    modified_out.insert(0, "source", "MARVIKEN")
    geometry = original.set_index("run_id")[["D_m", "L_m", "L_over_D", "P0_Pa", "T0_K"]]
    for column in geometry.columns:
        modified_out[column] = modified_out["run_id"].map(geometry[column])
    modified_out = modified_out.rename(columns={"K_entry": "K_entry_used"})
    columns = list(original_out.columns)
    modified_out = modified_out[columns]
    points = pd.concat([original_out, modified_out], ignore_index=True)
    points["test"] = pd.Categorical(points["test"], TEST_ORDER, ordered=True)
    points["model_plot"] = pd.Categorical(points["model_plot"], MODEL_ORDER, ordered=True)
    return points.sort_values(["test", "model_plot", "run_id"]).reset_index(drop=True)


def summarize(points: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (test, model), group in points.groupby(
        ["test", "model_plot"], observed=True, sort=False
    ):
        error = group["error_pct"].to_numpy(float)
        rows.append(
            {
                "test": str(test),
                "model": str(model),
                "n": len(group),
                "MAPE_pct": float(np.mean(np.abs(error))),
                "Bias_pct": float(np.mean(error)),
                "Median_error_pct": float(np.median(error)),
                "Q1_error_pct": float(np.quantile(error, 0.25)),
                "Q3_error_pct": float(np.quantile(error, 0.75)),
                "Error_std_pct": float(np.std(error, ddof=1)),
                "RMSE_pct": float(np.sqrt(np.mean(error**2))),
                "Min_error_pct": float(np.min(error)),
                "Max_error_pct": float(np.max(error)),
            }
        )
    return pd.DataFrame(rows)


def draw(points: pd.DataFrame, output_stem: Path) -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10.5,
            "axes.linewidth": 0.9,
            "figure.dpi": 160,
            "savefig.dpi": 400,
        }
    )
    fig, ax = plt.subplots(figsize=(11.2, 6.3), constrained_layout=True)
    centers = np.arange(1, len(TEST_ORDER) + 1, dtype=float)
    offsets = [-0.19, 0.19]
    width = 0.32

    for model, offset in zip(MODEL_ORDER, offsets):
        values = [
            points[(points["test"] == test) & (points["model_plot"] == model)]["error_pct"].to_numpy(float)
            for test in TEST_ORDER
        ]
        box = ax.boxplot(
            values,
            positions=centers + offset,
            widths=width,
            patch_artist=True,
            showmeans=True,
            whis=1.5,
            manage_ticks=False,
            medianprops={"color": "white", "linewidth": 1.7},
            meanprops={
                "marker": "D", "markerfacecolor": "white", "markeredgecolor": "black",
                "markersize": 4.2, "markeredgewidth": 0.7,
            },
            whiskerprops={"color": COLORS[model], "linewidth": 1.1},
            capprops={"color": COLORS[model], "linewidth": 1.1},
            flierprops={
                "marker": "o", "markerfacecolor": "none", "markeredgecolor": COLORS[model],
                "markersize": 3.2, "alpha": 0.68, "markeredgewidth": 0.7,
            },
        )
        for patch in box["boxes"]:
            patch.set_facecolor(COLORS[model])
            patch.set_edgecolor(COLORS[model])
            patch.set_alpha(0.82)
            patch.set_linewidth(1.1)

    counts = points[points["model_plot"] == MODEL_ORDER[0]].groupby("test", observed=True).size()
    labels = [f"{test}\n(n={int(counts.loc[test])})" for test in TEST_ORDER]
    ax.set_xticks(centers, labels)
    ax.axhline(0.0, color="#222222", linewidth=1.0, linestyle="--", alpha=0.8, zorder=0)
    ax.grid(axis="y", color="#D9D9D9", linewidth=0.65, alpha=0.75)
    ax.set_axisbelow(True)
    ax.set_xlim(0.45, len(TEST_ORDER) + 0.55)
    ax.set_ylabel(r"Relative error, $(G_{pred}/G_{exp}-1)\times100$ (%)")
    ax.set_xlabel("Marviken experiment")
    ax.set_title("Marviken prediction-error distributions by experiment")
    legend = [
        Line2D([0], [0], color=COLORS[MODEL_ORDER[0]], lw=8, alpha=0.82, label="01 Original Henry1970"),
        Line2D(
            [0], [0], color=COLORS[MODEL_ORDER[1]], lw=8, alpha=0.82,
            label=r"07 Modified: no time response, $K_{entry}=0.04$, $P_{onset}=0.95P_{sat}$",
        ),
        Line2D([0], [0], marker="D", color="none", markerfacecolor="white", markeredgecolor="black", markersize=5, label="Mean"),
    ]
    ax.legend(handles=legend, loc="upper left", frameon=True, framealpha=0.96, fontsize=9.2)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)

    for extension in ("png", "pdf", "svg"):
        fig.savefig(output_stem.with_suffix(f".{extension}"), bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    original, modified = load_data()
    points = build_points(original, modified)
    stats = summarize(points)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    points.to_csv(OUTPUT_DIR / "marviken_selected_tests_two_model_points.csv", index=False, encoding="utf-8-sig")
    stats.to_csv(OUTPUT_DIR / "marviken_selected_tests_two_model_summary.csv", index=False, encoding="utf-8-sig")
    draw(points, OUTPUT_DIR / "marviken_selected_tests_error_boxplot")
    print(stats.to_string(index=False))
    print(OUTPUT_DIR)


if __name__ == "__main__":
    main()
