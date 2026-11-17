"""Plot all 444 current Marviken points for HEM, Moody, DEM, and M11."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd


ROOT = Path(r"D:\TRANSFORM_Codex\TRANSFORM")
CLASSIC_CODE_DIR = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\code\09_HEM_Moody_classic"
)
if str(CLASSIC_CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CLASSIC_CODE_DIR))

from hem_model import solve_hem  # noqa: E402
from moody1965_model import solve_moody1965  # noqa: E402


M11_CSV = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\result"
    r"\full_database_validation_p3_tau1p79_20261030"
    r"\ponset095_time_response_predictions.csv"
)
DEM_CSV = (
    ROOT
    / "experiments"
    / "dem_marviken_rounded_entry"
    / "results"
    / "marviken_rounded_algebraic_reg0.0001.csv"
)
CLASSIC_CACHE = (
    ROOT
    / "analysis_outputs"
    / "marviken_selected_four_models_m11_20261030"
    / "marviken_selected_four_model_predictions.csv"
)
OUTPUT_DIR = ROOT / "analysis_outputs" / "marviken_all_four_models_m11_20261030"

TEST_ORDER = ["Test12", "Test13", "Test14", "Test19", "Test24", "Test25", "Test26", "Test27"]
EXPECTED_TEST_COUNTS = {
    "Test12": 51,
    "Test13": 63,
    "Test14": 52,
    "Test19": 79,
    "Test24": 21,
    "Test25": 84,
    "Test26": 63,
    "Test27": 31,
}
MODEL_ORDER = ["HEM", "Moody1965", "DEM", "M11"]
MODEL_TITLES = {
    "HEM": "(a) HEM",
    "Moody1965": "(b) Moody (1965)",
    "DEM": "(c) DEM",
    "M11": "(d) M11 (present model)",
}
TEST_STYLE = {
    "Test12": {"marker": "^", "color": "#CC79A7", "label": r"Test 12: $D=300$ mm, $L=895$ mm"},
    "Test13": {"marker": "s", "color": "#0072B2", "label": r"Test 13: $D=200$ mm, $L=590$ mm"},
    "Test14": {"marker": "D", "color": "#7B3F98", "label": r"Test 14: $D=200$ mm, $L=590$ mm"},
    "Test19": {"marker": "v", "color": "#E69F00", "label": r"Test 19: $D=300$ mm, $L=1116$ mm"},
    "Test24": {"marker": "P", "color": "#A6761D", "label": r"Test 24: $D=500$ mm, $L=166$ mm"},
    "Test25": {"marker": "o", "color": "#009E73", "label": r"Test 25: $D=300$ mm, $L=511$ mm"},
    "Test26": {"marker": "X", "color": "#56B4E9", "label": r"Test 26: $D=300$ mm, $L=511$ mm"},
    "Test27": {"marker": "h", "color": "#D55E00", "label": r"Test 27: $D=500$ mm, $L=730$ mm"},
}


def finite_or_none(value: object) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if np.isfinite(number) else None


def load_m11() -> pd.DataFrame:
    data = pd.read_csv(M11_CSV)
    data = data.loc[data["source"].eq("MARVIKEN")].copy()
    if len(data) != 444 or data["run_id"].duplicated().any():
        raise RuntimeError(f"Expected 444 unique Marviken rows, found {len(data)}")
    if not data["success"].astype(bool).all():
        raise RuntimeError("At least one M11 Marviken calculation is unsuccessful")
    data["test"] = data["run_id"].str.extract(r"^(Test\d+)", expand=False)
    counts = data.groupby("test").size().to_dict()
    if counts != EXPECTED_TEST_COUNTS:
        raise RuntimeError(f"Unexpected Marviken test counts: {counts}")
    keep = [
        "test",
        "run_id",
        "geometry_id",
        "D_m",
        "L_m",
        "L_over_D",
        "P0_Pa",
        "T0_K",
        "Pb_Pa",
        "G_exp_kgm2s",
        "G_pred_kgm2s",
        "Pc_pred_Pa",
        "error_pct",
    ]
    data = data[keep].rename(
        columns={
            "G_pred_kgm2s": "G_M11_kgm2s",
            "Pc_pred_Pa": "Pc_M11_Pa",
            "error_pct": "error_M11_pct",
        }
    )
    data["test"] = pd.Categorical(data["test"], TEST_ORDER, ordered=True)
    return data.sort_values(["test", "run_id"]).reset_index(drop=True)


def load_dem(base: pd.DataFrame) -> pd.DataFrame:
    dem = pd.read_csv(DEM_CSV)
    dem = dem.loc[dem["case_id"].isin(set(base["run_id"]))].copy()
    if len(dem) != 444 or dem["case_id"].duplicated().any():
        raise RuntimeError(f"Expected 444 unique paired DEM rows, found {len(dem)}")
    if not dem["success"].astype(bool).all():
        raise RuntimeError("At least one paired DEM calculation is unsuccessful")
    keep = dem[
        [
            "case_id",
            "P0_Pa",
            "T0_K",
            "Pb_Pa",
            "D_m",
            "straight_length_m",
            "G_exp_kgm2s",
            "G_DEM_constant_section_kgm2s",
            "p_crit_DEM_Pa",
        ]
    ].rename(
        columns={
            "case_id": "run_id",
            "P0_Pa": "P0_DEM_Pa",
            "T0_K": "T0_DEM_K",
            "Pb_Pa": "Pb_DEM_Pa",
            "D_m": "D_DEM_m",
            "straight_length_m": "L_DEM_m",
            "G_exp_kgm2s": "G_exp_DEM_kgm2s",
            "G_DEM_constant_section_kgm2s": "G_pred_kgm2s",
            "p_crit_DEM_Pa": "Pc_pred_Pa",
        }
    )
    check = base.merge(keep, on="run_id", validate="one_to_one")
    comparisons = {
        "P0": ("P0_Pa", "P0_DEM_Pa", 1e-6),
        "T0": ("T0_K", "T0_DEM_K", 1e-6),
        "Pb": ("Pb_Pa", "Pb_DEM_Pa", 1e-6),
        "D": ("D_m", "D_DEM_m", 1e-12),
        "L": ("L_m", "L_DEM_m", 1e-12),
        "G_exp": ("G_exp_kgm2s", "G_exp_DEM_kgm2s", 1e-8),
    }
    for label, (left, right, tolerance) in comparisons.items():
        maximum = float((check[left] - check[right]).abs().max())
        if maximum > tolerance:
            raise RuntimeError(f"{label} mismatch between M11 and DEM sources: {maximum}")
    return keep[["run_id", "G_pred_kgm2s", "Pc_pred_Pa"]]


def load_classic_cache(base: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "run_id",
        "model",
        "success",
        "status",
        "G_pred_kgm2s",
        "Pc_pred_Pa",
        "x_crit",
        "slip_ratio_crit",
        "objective_evaluations",
        "runtime_s",
    ]
    if not CLASSIC_CACHE.exists():
        return pd.DataFrame(columns=columns)
    cached = pd.read_csv(CLASSIC_CACHE)
    cached = cached.loc[
        cached["model"].isin(["HEM", "Moody1965"])
        & cached["run_id"].isin(set(base["run_id"]))
    ].copy()
    for column in columns:
        if column not in cached:
            cached[column] = np.nan
    if cached.duplicated(["run_id", "model"]).any():
        raise RuntimeError("Duplicate classic-model cache entries")
    return cached[columns]


def compute_missing_classic(base: pd.DataFrame, cached: pd.DataFrame) -> pd.DataFrame:
    cached_keys = set(zip(cached["run_id"], cached["model"]))
    records: list[dict[str, object]] = []
    solvers = (("HEM", solve_hem), ("Moody1965", solve_moody1965))
    for row in base.itertuples(index=False):
        for model, solver in solvers:
            if (row.run_id, model) in cached_keys:
                continue
            started = time.perf_counter()
            result = solver(
                float(row.P0_Pa),
                float(row.T0_K),
                P_back_Pa=finite_or_none(row.Pb_Pa),
                scan_points=401,
            )
            records.append(
                {
                    "run_id": row.run_id,
                    "model": model,
                    "success": bool(result.success),
                    "status": result.status,
                    "G_pred_kgm2s": float(result.G_crit_kgm2s),
                    "Pc_pred_Pa": float(result.P_crit_Pa),
                    "x_crit": float(result.x_crit),
                    "slip_ratio_crit": float(result.slip_ratio_crit),
                    "objective_evaluations": int(result.objective_evaluations),
                    "runtime_s": time.perf_counter() - started,
                }
            )
    fresh = pd.DataFrame(records)
    classic = pd.concat([cached, fresh], ignore_index=True, sort=False)
    if classic.duplicated(["run_id", "model"]).any():
        raise RuntimeError("Duplicate classic-model results after cache merge")
    counts = classic.groupby("model").size().to_dict()
    if counts != {"HEM": 444, "Moody1965": 444}:
        raise RuntimeError(f"Unexpected classic-model counts: {counts}")
    failures = classic.loc[~classic["success"].astype(bool)]
    if not failures.empty:
        raise RuntimeError(
            "Classic-model failures: "
            + str(failures[["run_id", "model", "status"]].head().to_dict("records"))
        )
    return classic


def build_long(base: pd.DataFrame, dem: pd.DataFrame, classic: pd.DataFrame) -> pd.DataFrame:
    base_columns = [
        "test",
        "run_id",
        "geometry_id",
        "D_m",
        "L_m",
        "L_over_D",
        "P0_Pa",
        "T0_K",
        "Pb_Pa",
        "G_exp_kgm2s",
    ]
    shared = base[base_columns].copy()
    classic_long = shared.merge(classic, on="run_id", validate="one_to_many")

    dem_long = shared.merge(dem, on="run_id", validate="one_to_one")
    dem_long["model"] = "DEM"
    dem_long["success"] = True
    dem_long["status"] = "OK"

    m11_long = shared.copy()
    m11_long["model"] = "M11"
    m11_long["success"] = True
    m11_long["status"] = "OK"
    m11_long["G_pred_kgm2s"] = base["G_M11_kgm2s"].to_numpy()
    m11_long["Pc_pred_Pa"] = base["Pc_M11_Pa"].to_numpy()

    combined = pd.concat([classic_long, dem_long, m11_long], ignore_index=True, sort=False)
    combined["error_pct"] = 100.0 * (
        combined["G_pred_kgm2s"] / combined["G_exp_kgm2s"] - 1.0
    )
    combined["test"] = pd.Categorical(combined["test"], TEST_ORDER, ordered=True)
    combined["model"] = pd.Categorical(combined["model"], MODEL_ORDER, ordered=True)
    combined = combined.sort_values(["model", "test", "run_id"]).reset_index(drop=True)
    counts = combined.groupby("model", observed=True).size().to_dict()
    if counts != {model: 444 for model in MODEL_ORDER}:
        raise RuntimeError(f"Unexpected four-model counts: {counts}")
    return combined


def summarize(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    overall = []
    by_test = []
    for model in MODEL_ORDER:
        error = data.loc[data["model"].eq(model), "error_pct"].to_numpy(float)
        overall.append(
            {
                "model": model,
                "MAPE_pct": float(np.mean(np.abs(error))),
                "Bias_pct": float(np.mean(error)),
            }
        )
        for test in TEST_ORDER:
            test_error = data.loc[
                data["model"].eq(model) & data["test"].eq(test), "error_pct"
            ].to_numpy(float)
            by_test.append(
                {
                    "model": model,
                    "test": test,
                    "MAPE_pct": float(np.mean(np.abs(test_error))),
                    "Bias_pct": float(np.mean(test_error)),
                }
            )
    return pd.DataFrame(overall), pd.DataFrame(by_test)


def setup_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 8.6,
            "axes.titlesize": 10,
            "axes.labelsize": 9,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "legend.fontsize": 7.2,
            "axes.linewidth": 0.8,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def draw_panel(
    ax: plt.Axes,
    frame: pd.DataFrame,
    metric: pd.Series,
    title: str,
    limit: float,
    show_xlabel: bool,
    show_ylabel: bool,
) -> None:
    scale = 1.0e4
    plot_limit = limit / scale
    reference = np.array([0.0, plot_limit])
    ax.plot(reference, reference, color="#303030", linewidth=1.25, zorder=1)
    ax.plot(reference, 1.2 * reference, color="#8A8A8A", linewidth=0.9, linestyle="--", zorder=1)
    ax.plot(reference, 0.8 * reference, color="#8A8A8A", linewidth=0.9, linestyle="--", zorder=1)

    for test in TEST_ORDER:
        style = TEST_STYLE[test]
        group = frame.loc[frame["test"].eq(test)]
        ax.scatter(
            group["G_pred_kgm2s"] / scale,
            group["G_exp_kgm2s"] / scale,
            marker=style["marker"],
            s=14,
            c=style["color"],
            edgecolors="white",
            linewidths=0.22,
            alpha=0.62,
            zorder=3,
        )

    ax.text(
        0.045,
        0.945,
        f"MAPE = {metric.MAPE_pct:.2f}%\nBias = {metric.Bias_pct:+.2f}%",
        transform=ax.transAxes,
        va="top",
        ha="left",
        fontsize=8,
        bbox={
            "boxstyle": "round,pad=0.28",
            "facecolor": "white",
            "edgecolor": "#C7C7C7",
            "linewidth": 0.6,
            "alpha": 0.93,
        },
    )
    ax.text(0.79 * plot_limit, 0.96 * plot_limit, "+20%", color="#666666", fontsize=7, rotation=44, ha="center")
    ax.text(0.94 * plot_limit, 0.73 * plot_limit, "−20%", color="#666666", fontsize=7, rotation=39, ha="center")
    ax.set_title(title, loc="left", fontweight="bold", pad=8)
    ax.set_xlim(0.0, plot_limit)
    ax.set_ylim(0.0, plot_limit)
    ax.set_aspect("equal", adjustable="box")
    ax.grid(True, color="#E7E7E7", linewidth=0.65)
    ax.set_axisbelow(True)
    if show_xlabel:
        ax.set_xlabel(r"Predicted $G_{\mathrm{pred}}$ ($10^4$ kg m$^{-2}$ s$^{-1}$)")
    if show_ylabel:
        ax.set_ylabel(r"Measured $G_{\mathrm{exp}}$ ($10^4$ kg m$^{-2}$ s$^{-1}$)")


def legend_handles() -> list[Line2D]:
    handles = [
        Line2D([], [], color="#303030", linewidth=1.25, label="1:1"),
        Line2D([], [], color="#8A8A8A", linewidth=0.9, linestyle="--", label="±20%"),
    ]
    for test in TEST_ORDER:
        style = TEST_STYLE[test]
        handles.append(
            Line2D(
                [],
                [],
                marker=style["marker"],
                linestyle="None",
                markersize=4.8,
                markerfacecolor=style["color"],
                markeredgecolor="white",
                label=style["label"],
            )
        )
    return handles


def create_plot(data: pd.DataFrame, metrics: pd.DataFrame) -> None:
    setup_style()
    maximum = float(data[["G_pred_kgm2s", "G_exp_kgm2s"]].max().max())
    limit = float(np.ceil(maximum * 1.06 / 10000.0) * 10000.0)
    fig, axes = plt.subplots(2, 2, figsize=(9.2, 9.0), constrained_layout=False)
    for index, (ax, model) in enumerate(zip(axes.flat, MODEL_ORDER)):
        metric = metrics.loc[metrics["model"].eq(model)].iloc[0]
        draw_panel(
            ax,
            data.loc[data["model"].eq(model)],
            metric,
            MODEL_TITLES[model],
            limit,
            show_xlabel=index >= 2,
            show_ylabel=index % 2 == 0,
        )
    fig.suptitle(
        "Marviken: all measured vs predicted critical mass flux data",
        fontsize=12,
        fontweight="bold",
        y=0.986,
    )
    fig.legend(
        handles=legend_handles(),
        loc="lower center",
        ncol=2,
        frameon=False,
        bbox_to_anchor=(0.5, 0.012),
        columnspacing=1.5,
    )
    fig.subplots_adjust(left=0.085, right=0.985, top=0.91, bottom=0.23, wspace=0.15, hspace=0.22)
    stem = OUTPUT_DIR / "marviken_all_444_four_models_M11"
    fig.savefig(stem.with_suffix(".png"), dpi=600, bbox_inches="tight", facecolor="white")
    fig.savefig(stem.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
    fig.savefig(stem.with_suffix(".svg"), bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    base = load_m11()
    dem = load_dem(base)
    cached = load_classic_cache(base)
    classic = compute_missing_classic(base, cached)
    data = build_long(base, dem, classic)
    metrics, by_test = summarize(data)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    data.to_csv(
        OUTPUT_DIR / "marviken_all_444_four_model_predictions.csv",
        index=False,
        encoding="utf-8-sig",
    )
    metrics.to_csv(
        OUTPUT_DIR / "marviken_all_444_four_model_metrics_overall.csv",
        index=False,
        encoding="utf-8-sig",
    )
    by_test.to_csv(
        OUTPUT_DIR / "marviken_all_444_four_model_metrics_by_test.csv",
        index=False,
        encoding="utf-8-sig",
    )
    manifest = {
        "population": "all current M11 Marviken rows",
        "rows_per_model": 444,
        "tests": TEST_ORDER,
        "test_counts": EXPECTED_TEST_COUNTS,
        "classic_cache_rows_used": int(len(cached)),
        "classic_rows_recomputed": int(len(classic) - len(cached)),
        "error_definition": "100*(G_pred/G_exp-1)",
        "input_M11": str(M11_CSV),
        "input_DEM": str(DEM_CSV),
    }
    (OUTPUT_DIR / "run_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    create_plot(data, metrics)
    print(metrics.to_string(index=False))
    print(json.dumps(manifest, ensure_ascii=False))
    print(f"Output directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
