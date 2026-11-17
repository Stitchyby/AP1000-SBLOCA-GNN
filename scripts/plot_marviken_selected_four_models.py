"""Run HEM/Moody and plot four-model parity for selected Marviken tests.

The selected population is the union of Test 25, Test 12, and Test 14 in the
current p=3, tau_start=1.79 ms prediction database.  DEM results are paired
on the exact point identifier.  HEM and Moody (1965) are recomputed from the
same P0, T0, and backpressure inputs.  All reported panel metrics pool the
three tests into one 187-point population.
"""

from __future__ import annotations

import hashlib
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


PRESENT_CSV = Path(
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
OUTPUT_DIR = (
    ROOT
    / "analysis_outputs"
    / "marviken_selected_four_models_m11_20261030"
)

TEST_ORDER = ["Test25", "Test12", "Test14"]
EXPECTED_TEST_COUNTS = {"Test25": 84, "Test12": 51, "Test14": 52}
MODEL_ORDER = ["HEM", "Moody1965", "DEM", "M11"]
MODEL_TITLES = {
    "HEM": "(a) HEM",
    "Moody1965": "(b) Moody (1965)",
    "DEM": "(c) DEM",
    "M11": "(d) M11 (present model)",
}
TEST_STYLE = {
    "Test25": {
        "marker": "o",
        "color": "#2E8B57",
        "label": r"Marviken Test 25: $D=300$ mm, $L=511$ mm",
    },
    "Test12": {
        "marker": "^",
        "color": "#D07AAE",
        "label": r"Marviken Test 12: $D=300$ mm, $L=895$ mm",
    },
    "Test14": {
        "marker": "D",
        "color": "#7B3F98",
        "label": r"Marviken Test 14: $D=200$ mm, $L=590$ mm",
    },
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def finite_or_none(value: object) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if np.isfinite(number) else None


def load_selected_inputs() -> pd.DataFrame:
    current = pd.read_csv(PRESENT_CSV)
    current = current.loc[
        current["source"].eq("MARVIKEN")
        & current["run_id"].str.startswith(tuple(f"{test}_" for test in TEST_ORDER))
    ].copy()
    current["test"] = current["run_id"].str.extract(r"^(Test\d+)", expand=False)

    if current["run_id"].duplicated().any():
        raise RuntimeError("Duplicate run_id in selected current predictions")
    if not current["success"].astype(bool).all():
        raise RuntimeError("At least one selected proposed-model result is unsuccessful")
    counts = current.groupby("test").size().to_dict()
    if counts != EXPECTED_TEST_COUNTS:
        raise RuntimeError(f"Unexpected selected test counts: {counts}")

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
    current = current[keep].rename(
        columns={
            "G_pred_kgm2s": "G_proposed_kgm2s",
            "Pc_pred_Pa": "Pc_proposed_Pa",
            "error_pct": "error_proposed_pct",
        }
    )
    current["test"] = pd.Categorical(current["test"], TEST_ORDER, ordered=True)
    return current.sort_values(["test", "run_id"]).reset_index(drop=True)


def load_dem(selected: pd.DataFrame) -> pd.DataFrame:
    dem = pd.read_csv(DEM_CSV)
    dem = dem.loc[dem["case_id"].isin(set(selected["run_id"]))].copy()
    if dem["case_id"].duplicated().any():
        raise RuntimeError("Duplicate case_id in paired DEM data")
    if set(dem["case_id"]) != set(selected["run_id"]):
        missing = sorted(set(selected["run_id"]) - set(dem["case_id"]))[:5]
        raise RuntimeError(f"Selected current points missing from DEM data: {missing}")
    if not dem["success"].astype(bool).all():
        raise RuntimeError("At least one paired DEM result is unsuccessful")
    if not dem["critical_flow_applicable"].astype(bool).all():
        raise RuntimeError("At least one paired DEM result is not critical-flow applicable")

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
            "error_DEM_pct",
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
            "error_DEM_pct": "error_pct",
        }
    )
    check = selected.merge(keep, on="run_id", validate="one_to_one")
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
            raise RuntimeError(f"{label} mismatch between current and DEM sources: {maximum}")
    return keep[["run_id", "G_pred_kgm2s", "Pc_pred_Pa", "error_pct"]]


def recompute_classic(selected: pd.DataFrame, scan_points: int = 401) -> pd.DataFrame:
    records: list[dict[str, object]] = []
    solvers = (("HEM", solve_hem), ("Moody1965", solve_moody1965))
    for row in selected.itertuples(index=False):
        for model, solver in solvers:
            started = time.perf_counter()
            result = solver(
                float(row.P0_Pa),
                float(row.T0_K),
                P_back_Pa=finite_or_none(row.Pb_Pa),
                scan_points=scan_points,
            )
            elapsed = time.perf_counter() - started
            prediction = float(result.G_crit_kgm2s)
            error = 100.0 * (prediction / float(row.G_exp_kgm2s) - 1.0) if result.success else np.nan
            records.append(
                {
                    "run_id": row.run_id,
                    "model": model,
                    "success": bool(result.success),
                    "status": result.status,
                    "G_pred_kgm2s": prediction,
                    "Pc_pred_Pa": float(result.P_crit_Pa),
                    "x_crit": float(result.x_crit),
                    "slip_ratio_crit": float(result.slip_ratio_crit),
                    "objective_evaluations": int(result.objective_evaluations),
                    "runtime_s": elapsed,
                    "error_pct": error,
                }
            )
    classic = pd.DataFrame(records)
    failures = classic.loc[~classic["success"]]
    if not failures.empty:
        detail = failures[["run_id", "model", "status"]].head().to_dict("records")
        raise RuntimeError(f"HEM/Moody failures detected: {detail}")
    expected = {"HEM": len(selected), "Moody1965": len(selected)}
    counts = classic.groupby("model").size().to_dict()
    if counts != expected:
        raise RuntimeError(f"Unexpected classic-model counts: {counts}")
    return classic


def build_long_results(selected: pd.DataFrame, dem: pd.DataFrame, classic: pd.DataFrame) -> pd.DataFrame:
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
    base = selected[base_columns].copy()

    classic_long = base.merge(classic, on="run_id", validate="one_to_many")

    dem_long = base.merge(dem, on="run_id", validate="one_to_one")
    dem_long["model"] = "DEM"
    dem_long["success"] = True
    dem_long["status"] = "OK"

    proposed_long = base.copy()
    proposed_long["model"] = "M11"
    proposed_long["success"] = True
    proposed_long["status"] = "OK"
    proposed_long["G_pred_kgm2s"] = selected["G_proposed_kgm2s"].to_numpy()
    proposed_long["Pc_pred_Pa"] = selected["Pc_proposed_Pa"].to_numpy()
    proposed_long["error_pct"] = selected["error_proposed_pct"].to_numpy()

    combined = pd.concat([classic_long, dem_long, proposed_long], ignore_index=True, sort=False)
    combined["test"] = pd.Categorical(combined["test"], TEST_ORDER, ordered=True)
    combined["model"] = pd.Categorical(combined["model"], MODEL_ORDER, ordered=True)
    combined = combined.sort_values(["model", "test", "run_id"]).reset_index(drop=True)
    expected = {model: len(selected) for model in MODEL_ORDER}
    counts = combined.groupby("model", observed=True).size().to_dict()
    if counts != expected:
        raise RuntimeError(f"Unexpected four-model counts: {counts}")
    return combined


def metrics_for(group: pd.DataFrame) -> dict[str, float | int]:
    error = group["error_pct"].to_numpy(dtype=float)
    return {
        "MAPE_pct": float(np.mean(np.abs(error))),
        "Bias_pct": float(np.mean(error)),
    }


def summarize(combined: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    overall_rows = []
    for model in MODEL_ORDER:
        row = {"model": model, **metrics_for(combined.loc[combined["model"].eq(model)])}
        overall_rows.append(row)

    by_test_rows = []
    for model in MODEL_ORDER:
        for test in TEST_ORDER:
            group = combined.loc[combined["model"].eq(model) & combined["test"].eq(test)]
            by_test_rows.append({"model": model, "test": test, **metrics_for(group)})
    return pd.DataFrame(overall_rows), pd.DataFrame(by_test_rows)


def setup_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.titlesize": 10,
            "axes.labelsize": 9,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "legend.fontsize": 8,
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
            s=24,
            c=style["color"],
            edgecolors="white",
            linewidths=0.35,
            alpha=0.82,
            zorder=3,
        )

    ax.text(
        0.045,
        0.945,
        f"MAPE = {metric.MAPE_pct:.2f}%\n"
        f"Bias = {metric.Bias_pct:+.2f}%",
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
                markersize=5.5,
                markerfacecolor=style["color"],
                markeredgecolor="white",
                label=style["label"],
            )
        )
    return handles


def create_plot(combined: pd.DataFrame, overall: pd.DataFrame) -> None:
    setup_style()
    maximum = float(combined[["G_pred_kgm2s", "G_exp_kgm2s"]].max().max())
    limit = float(np.ceil(maximum * 1.08 / 10000.0) * 10000.0)
    fig, axes = plt.subplots(2, 2, figsize=(8.8, 8.2), constrained_layout=False)
    for index, (ax, model) in enumerate(zip(axes.flat, MODEL_ORDER)):
        metric = overall.loc[overall["model"].eq(model)].iloc[0]
        draw_panel(
            ax,
            combined.loc[combined["model"].eq(model)],
            metric,
            MODEL_TITLES[model],
            limit,
            show_xlabel=index >= 2,
            show_ylabel=index % 2 == 0,
        )
    fig.suptitle(
        "Marviken Tests 12, 14, and 25: measured vs predicted critical mass flux",
        fontsize=12,
        fontweight="bold",
        y=0.985,
    )
    fig.legend(
        handles=legend_handles(),
        loc="lower center",
        ncol=2,
        frameon=False,
        bbox_to_anchor=(0.5, 0.012),
    )
    fig.subplots_adjust(left=0.09, right=0.985, top=0.91, bottom=0.18, wspace=0.14, hspace=0.22)
    stem = OUTPUT_DIR / "marviken_test25_test12_test14_four_models_M11"
    fig.savefig(stem.with_suffix(".png"), dpi=600, bbox_inches="tight", facecolor="white")
    fig.savefig(stem.with_suffix(".pdf"), bbox_inches="tight", facecolor="white")
    fig.savefig(stem.with_suffix(".svg"), bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    selected = load_selected_inputs()
    dem = load_dem(selected)
    classic = recompute_classic(selected)
    combined = build_long_results(selected, dem, classic)
    overall, by_test = summarize(combined)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    combined.to_csv(
        OUTPUT_DIR / "marviken_selected_four_model_predictions.csv",
        index=False,
        encoding="utf-8-sig",
    )
    overall.to_csv(
        OUTPUT_DIR / "marviken_selected_four_model_metrics_overall.csv",
        index=False,
        encoding="utf-8-sig",
    )
    by_test.to_csv(
        OUTPUT_DIR / "marviken_selected_four_model_metrics_by_test.csv",
        index=False,
        encoding="utf-8-sig",
    )
    manifest = {
        "selected_tests": TEST_ORDER,
        "selected_test_counts": EXPECTED_TEST_COUNTS,
        "pooled_n_per_model": len(selected),
        "error_definition": "100*(G_pred/G_exp-1)",
        "classic_models": {
            "HEM": "equilibrium, slip ratio S=1",
            "Moody1965": "equilibrium, slip ratio S=(rho_l/rho_v)^(1/3)",
        },
        "proposed_model": "M11 (present model): 2B-R_p3_tau1.79ms_Ponset0.95Psat",
        "input_files": {
            "present": str(PRESENT_CSV),
            "present_sha256": sha256(PRESENT_CSV),
            "DEM": str(DEM_CSV),
            "DEM_sha256": sha256(DEM_CSV),
        },
        "classic_code_sha256": {
            name: sha256(CLASSIC_CODE_DIR / name)
            for name in ("equilibrium_core.py", "hem_model.py", "moody1965_model.py")
        },
    }
    (OUTPUT_DIR / "run_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    create_plot(combined, overall)
    print(overall.to_string(index=False))
    print(f"Output directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
