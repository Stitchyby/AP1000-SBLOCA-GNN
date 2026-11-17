"""Run the frozen-H0 versus fully coupled H1 derivative A/B experiment."""

from __future__ import annotations

import argparse
import contextlib
import io
import math
import os
from pathlib import Path
import sys
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

EXPERIMENT_CONTAINER_ROOT = Path(__file__).resolve().parents[2]
TRANSFORM_WORKSPACE_ROOT = Path(
    os.environ.get("TRANSFORM_WORKSPACE_ROOT", r"D:\TRANSFORM_Codex\TRANSFORM")
)
if (EXPERIMENT_CONTAINER_ROOT / "AP1000_test" / "HF_validation").exists():
    TRANSFORM_WORKSPACE_ROOT = EXPERIMENT_CONTAINER_ROOT
HF_PARENT = Path(os.environ.get("HENRY_HF_PARENT", r"D:\TRANSFORM_Codex\HF"))
if str(HF_PARENT) not in sys.path:
    sys.path.insert(0, str(HF_PARENT))

from HF_M0_M1.baseline.model_hf1971 import equilibrium_quality
from HF_M0_M1.baseline.solver_hf1971 import HF1971Config
from HF_M0_M1.m2_ehf_h1 import DarcyHydraulicModel, ParkTotalHydraulicModel
from HF_M0_M1.m2_ehf_h1.model_ehf_h1 import (
    equilibrium_quality_pressure_derivative,
    extended_hf_N,
)
from HF_M0_M1.m2_h1.total_cold_loss import model_from_summary
from HF_M0_M1.scripts.run_m2_h1 import _input_kwargs

from experiments.henry_h1_derivative_ab.model_h1 import finite_length_factor
from experiments.henry_h1_derivative_ab.solver_h1 import HenryDerivativeConsistentSolver

DEFAULT_OUTPUT = Path(__file__).resolve().parent
H0_DIR = TRANSFORM_WORKSPACE_ROOT / "AP1000_test" / "HF_validation" / "Henry1970_hydraulic_comparison_2026-10-12"
H0_POINTS = H0_DIR / "henry1970_hydraulic_prediction_points.csv"
H0_METRICS = H0_DIR / "henry1970_hydraulic_metrics.csv"
M2H1R_INPUT = HF_PARENT / "HF_M0_M1" / "results" / "m2_h1r" / "M2H1R_all_points.csv"
PARK_HYDRAULICS = HF_PARENT / "HF_M0_M1" / "results" / "m2_h1r" / "PARK_total_loss_by_geometry.csv"
L3_INPUT = (
    TRANSFORM_WORKSPACE_ROOT
    / "AP1000_test"
    / "HF_validation"
    / "L3_1_manual_redigitized_uniform_dataset_2026-10-11"
    / "L3_1_manual_complete_23_99s_1s.csv"
)

SOURCE_LABELS = {
    "PARK": "Park",
    "SOZZI_SUTHERLAND": "Sozzi Nozzle 3",
    "MARVIKEN": "Marviken",
    "LOFT_L3-1": "LOFT L3-1",
}
SOURCE_COLORS = {
    "PARK": "#4472C4",
    "SOZZI_SUTHERLAND": "#70AD47",
    "MARVIKEN": "#A5A5A5",
    "LOFT_L3-1": "#ED7D31",
}


def _float(value: Any, default: float = math.nan) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _geometry_label(value: str) -> str:
    return value.replace("SOZZI_NOZZLE3_", "SOZZI_N3_").replace("LOFT_L3-1_", "L3-1_")


def _save_figure(fig: plt.Figure, path: Path) -> None:
    fig.savefig(path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def load_cases() -> tuple[pd.DataFrame, dict[tuple[str, str], dict[str, str]], dict[int, dict[str, Any]]]:
    frozen = pd.read_csv(H0_POINTS)
    source_rows = pd.read_csv(M2H1R_INPUT, dtype=str, keep_default_na=False)
    source_map = {
        (str(row["source"]), str(row["run_id"])): row.to_dict()
        for _, row in source_rows.iterrows()
    }
    l3 = pd.read_csv(L3_INPUT)
    l3_map = {int(row["time_s"]): row.to_dict() for _, row in l3.iterrows()}
    return frozen, source_map, l3_map


def build_park_models() -> dict[str, ParkTotalHydraulicModel]:
    summary = pd.read_csv(PARK_HYDRAULICS, dtype=str, keep_default_na=False)
    return {
        str(row["geometry_id"]): ParkTotalHydraulicModel(model_from_summary(row.to_dict()))
        for _, row in summary.iterrows()
    }


def case_inputs(
    row: pd.Series,
    source_map: dict[tuple[str, str], dict[str, str]],
    l3_map: dict[int, dict[str, Any]],
    park_models: dict[str, ParkTotalHydraulicModel],
) -> tuple[dict[str, Any], Any, float | None, str]:
    source = str(row["source"])
    D, L = float(row["D_m"]), float(row["L_m"])
    if source == "LOFT_L3-1":
        original = l3_map[int(float(row["time_s"]))]
        kwargs = {"T0": float(original["T_upstream_K"])}
        hydraulic = DarcyHydraulicModel(D=D, L=L, epsilon=25e-6, K_entry=0.23)
        return kwargs, hydraulic, 0.23, "FROZEN_K0.23_PLUS_COLEBROOK_EPS25UM_2026-10-21"
    original = source_map[(source, str(row["run_id"]))]
    kwargs = _input_kwargs(original)
    if source == "PARK":
        return kwargs, park_models[str(row["geometry_id"])], None, "INDEPENDENT_COLD_WATER_TOTAL_LOSS"
    K_entry = float(original["K_fixed"])
    hydraulic = DarcyHydraulicModel(D=D, L=L, epsilon=float(original["epsilon_m"]), K_entry=K_entry)
    return kwargs, hydraulic, K_entry, "FROZEN_K_PLUS_FD_L_OVER_D"


def h0_diagnostic(
    row: pd.Series,
    *,
    solver: HenryDerivativeConsistentSolver,
    input_kwargs: dict[str, Any],
    K_entry: float | None,
) -> dict[str, Any]:
    P0, Pt = float(row["P0_Pa"]), float(row["Pc_H1970_HYD_Pa"])
    D, L = float(row["D_m"]), float(row["L_m"])
    entrance = str(row["entrance"])
    liquid0 = solver._upstream_liquid(P0, input_kwargs.get("T0"), input_kwargs.get("h0"))
    vapor0 = solver.properties.sat_vapor(P0)
    liquid_t, vapor_t = solver.properties.sat_liquid(Pt), solver.properties.sat_vapor(Pt)
    x_eq = equilibrium_quality(liquid0.s, liquid_t.s, vapor_t.s)
    N = extended_hf_N(x_eq)
    dsf_dP, dsg_dP = solver.saturation_entropy_derivatives(Pt)
    dxE_dPt = equilibrium_quality_pressure_derivative(
        x_eq=x_eq,
        sf=liquid_t.s,
        sg=vapor_t.s,
        dsf_dP=dsf_dP,
        dsg_dP=dsg_dP,
    )
    factor = finite_length_factor(L / D, entrance=entrance)
    x_t = float(row["x_t"])
    dx_original = N * dxE_dPt
    A1 = x_t * vapor_t.v / Pt
    A2 = -(vapor_t.v - liquid0.v) * dx_original
    Acrit = A1 + A2
    Gc = float(row["G_H1970_HYD_kgm2s"])
    Gc2 = Gc * Gc
    zeta_h = float(row["zeta_h"])
    gamma = vapor0.cp / vapor0.cv
    vg_mom = vapor0.v * (Pt / P0) ** (-1.0 / gamma)
    dp_basic = 0.5 * Gc2 * liquid0.v
    dp_hydraulic = dp_basic * zeta_h
    dp_flashing = Gc2 * x_t * (vg_mom - liquid0.v)
    residual_pa = (P0 - Pt) - (dp_basic + dp_hydraulic + dp_flashing)
    return {
        "source": row["source"],
        "geometry_id": row["geometry_id"],
        "run_id": row["run_id"],
        "time_s": row["time_s"],
        "P0_Pa": P0,
        "T0_K": float(row["T0_K"]),
        "Pb_Pa": float(row["Pb_Pa"]),
        "D_m": D,
        "L_m": L,
        "L_over_D": L / D,
        "entrance": entrance,
        "x_E": x_eq,
        "N": N,
        "x_t": x_t,
        "F_H": factor,
        "dxE_dPt": dxE_dPt,
        "dx_original_dPt": dx_original,
        "A1": A1,
        "A2": A2,
        "Acrit": Acrit,
        "A2_fraction": A2 / Acrit,
        "Pt_Pa": Pt,
        "Gc_kgm2s": Gc,
        "dp_basic_Pa": dp_basic,
        "dp_hydraulic_Pa": dp_hydraulic,
        "dp_flashing_Pa": dp_flashing,
        "K_entry": K_entry,
        "f_D": _float(row.get("f_D")),
        "zeta_h": zeta_h,
        "root_count": np.nan,
        "iterations": np.nan,
        "root_metadata_flag": "NOT_STORED_IN_FROZEN_H0_EXPORT",
        "residual_reconstructed_Pa": residual_pa,
        "relative_error_pct": float(row["relative_error_pct"]),
        "status": "OK",
        "warning": str(row.get("warning", "")),
    }


def h1_record(
    row: pd.Series,
    *,
    result,
    K_entry: float | None,
    hydraulic_basis: str,
) -> dict[str, Any]:
    g_exp = float(row["G_exp_kgm2s"])
    h0_g = float(row["G_H1970_HYD_kgm2s"])
    h0_pt = float(row["Pc_H1970_HYD_Pa"])
    h1_error = 100.0 * (result.Gc / g_exp - 1.0)
    return {
        "source": row["source"],
        "geometry_id": row["geometry_id"],
        "run_id": row["run_id"],
        "time_s": row["time_s"],
        "evaluation_role": row["evaluation_role"],
        "entrance": row["entrance"],
        "hydraulic_basis": hydraulic_basis,
        "P0_Pa": row["P0_Pa"],
        "T0_K": result.T0,
        "Pb_Pa": row["Pb_Pa"],
        "D_m": row["D_m"],
        "L_m": row["L_m"],
        "L_over_D": result.L_over_D,
        "subcooling_K": result.subcooling_K,
        "G_exp_kgm2s": g_exp,
        "G_H0_kgm2s": h0_g,
        "G_H1_kgm2s": result.Gc,
        "error_H0_pct": float(row["relative_error_pct"]),
        "error_H1_pct": h1_error,
        "Pt_H0_Pa": h0_pt,
        "Pt_H1_Pa": result.Pt,
        "x_t_H0": row["x_t"],
        "x_t_H1": result.x_t,
        "x_E_H1": result.x_eq_t,
        "N_H1": result.N,
        "dx_original_at_H1_root_dPt": result.dx_original_dPt,
        "dx_actual_H1_dPt": result.dx_actual_dPt,
        "A1_H1": result.A1,
        "A2_H1": result.A2,
        "Acrit_H1": result.Acrit,
        "A2_fraction_H1": result.A2_fraction,
        "F_H": result.F_H,
        "dN_dxE": result.dN_dxE,
        "derivative_ratio_H1_over_H0_at_H1_root": result.derivative_ratio_H1_over_H0,
        "G_H1_over_H0": result.Gc / h0_g,
        "Pt_H1_minus_H0_Pa": result.Pt - h0_pt,
        "K_entry": K_entry,
        "f_D_H1": result.f_D,
        "zeta_h_H1": result.zeta_h,
        "dp_basic_H1_Pa": result.dp_basic,
        "dp_hydraulic_H1_Pa": result.dp_hydraulic,
        "dp_flashing_H1_Pa": result.dp_flashing,
        "residual_H1_Pa": result.residual_pa,
        "residual_H1_normalized": result.residual,
        "root_count_H1": result.root_count,
        "iterations_H1": result.iterations,
        "status_H1": "OK",
        "failure_reason_H1": "",
        "warning_H1": "; ".join(result.warnings),
    }


def failed_h1_record(row: pd.Series, exc: Exception, hydraulic_basis: str) -> dict[str, Any]:
    return {
        "source": row["source"],
        "geometry_id": row["geometry_id"],
        "run_id": row["run_id"],
        "time_s": row["time_s"],
        "evaluation_role": row["evaluation_role"],
        "entrance": row["entrance"],
        "hydraulic_basis": hydraulic_basis,
        "P0_Pa": row["P0_Pa"],
        "T0_K": row["T0_K"],
        "Pb_Pa": row["Pb_Pa"],
        "D_m": row["D_m"],
        "L_m": row["L_m"],
        "L_over_D": row["L_over_D"],
        "subcooling_K": row["subcooling_K"],
        "G_exp_kgm2s": row["G_exp_kgm2s"],
        "G_H0_kgm2s": row["G_H1970_HYD_kgm2s"],
        "error_H0_pct": row["relative_error_pct"],
        "Pt_H0_Pa": row["Pc_H1970_HYD_Pa"],
        "x_t_H0": row["x_t"],
        "status_H1": "FAILED",
        "failure_reason_H1": f"{type(exc).__name__}: {exc}",
        "warning_H1": "",
    }


def metric_record(frame: pd.DataFrame, *, facility: str, geometry: str | None = None) -> dict[str, Any]:
    ok = frame[frame["status_H1"] == "OK"]
    h0_error = pd.to_numeric(frame["error_H0_pct"], errors="coerce").dropna()
    h1_error = pd.to_numeric(ok["error_H1_pct"], errors="coerce").dropna()
    record: dict[str, Any] = {
        "Facility": facility,
        "geometry_id": geometry or "ALL",
        "n_total": len(frame),
        "n_H0_success": len(h0_error),
        "n_H1_success": len(h1_error),
        "H1_failed_points": len(frame) - len(h1_error),
        "H1_coverage_pct": 100.0 * len(h1_error) / len(frame),
        "H0_MAPE_pct": h0_error.abs().mean(),
        "H0_Bias_pct": h0_error.mean(),
        "H0_RMSE_pct": math.sqrt(float(np.mean(h0_error**2))),
        "H0_P90_abs_error_pct": h0_error.abs().quantile(0.9),
    }
    if len(h1_error):
        record.update({
            "H1_MAPE_pct": h1_error.abs().mean(),
            "H1_Bias_pct": h1_error.mean(),
            "H1_RMSE_pct": math.sqrt(float(np.mean(h1_error**2))),
            "H1_P90_abs_error_pct": h1_error.abs().quantile(0.9),
            "Delta_MAPE_H1_minus_H0_pctpt": h1_error.abs().mean() - h0_error.abs().mean(),
        })
    return record


def make_plots(points: pd.DataFrame, h0_diag: pd.DataFrame, plot_dir: Path) -> None:
    plot_dir.mkdir(parents=True, exist_ok=True)
    ok = points[points["status_H1"] == "OK"].copy()

    fig, ax = plt.subplots(figsize=(7.2, 6.6))
    for source, group in ok.groupby("source", sort=False):
        ax.scatter(group["error_H0_pct"], group["error_H1_pct"], s=20, alpha=0.62, label=SOURCE_LABELS[source], color=SOURCE_COLORS[source])
    limits = [min(ok["error_H0_pct"].min(), ok["error_H1_pct"].min()) - 3, max(ok["error_H0_pct"].max(), ok["error_H1_pct"].max()) + 3]
    ax.plot(limits, limits, "k--", linewidth=1.0, label="H1 error = H0 error")
    ax.axhline(0, color="#666666", linewidth=0.8)
    ax.axvline(0, color="#666666", linewidth=0.8)
    ax.set(xlim=limits, ylim=limits, xlabel="H0 relative error (%)", ylabel="H1 relative error (%)", title="Pointwise prediction-error migration: H0 to H1")
    ax.grid(alpha=0.2)
    ax.legend(fontsize=8)
    _save_figure(fig, plot_dir / "01_pointwise_error_H0_vs_H1.png")

    geo = []
    for (source, geometry), group in points.groupby(["source", "geometry_id"], sort=False):
        geo.append(metric_record(group, facility=source, geometry=geometry))
    gm = pd.DataFrame(geo).sort_values("H0_MAPE_pct")
    x = np.arange(len(gm))
    width = 0.38
    fig, ax = plt.subplots(figsize=(16, 7.5))
    ax.bar(x - width / 2, gm["H0_MAPE_pct"], width, label="H0", color="#8EA9DB")
    ax.bar(x + width / 2, gm["H1_MAPE_pct"], width, label="H1", color="#ED7D31")
    ax.set_xticks(x, [_geometry_label(value) for value in gm["geometry_id"]], rotation=52, ha="right")
    ax.set(ylabel="MAPE (%)", title="H0/H1 MAPE by geometry")
    ax.grid(axis="y", alpha=0.2)
    ax.legend()
    _save_figure(fig, plot_dir / "02_geometry_MAPE_grouped.png")

    long = pd.concat([
        ok[["geometry_id", "error_H0_pct"]].rename(columns={"error_H0_pct": "error_pct"}).assign(model="H0"),
        ok[["geometry_id", "error_H1_pct"]].rename(columns={"error_H1_pct": "error_pct"}).assign(model="H1"),
    ])
    order = gm["geometry_id"].tolist()
    fig, ax = plt.subplots(figsize=(16, 7.5))
    positions, data, colors = [], [], []
    for index, geometry in enumerate(order, start=1):
        for offset, model, color in ((-0.18, "H0", "#8EA9DB"), (0.18, "H1", "#ED7D31")):
            positions.append(index + offset)
            data.append(long[(long["geometry_id"] == geometry) & (long["model"] == model)]["error_pct"].to_numpy())
            colors.append(color)
    boxes = ax.boxplot(data, positions=positions, widths=0.28, patch_artist=True, showfliers=False)
    for box, color in zip(boxes["boxes"], colors):
        box.set_facecolor(color)
        box.set_alpha(0.55)
    ax.axhline(0, color="#444444", linewidth=0.9)
    ax.set_xticks(range(1, len(order) + 1), [_geometry_label(value) for value in order], rotation=52, ha="right")
    ax.set(ylabel="Relative error (%)", title="H0/H1 error distributions by geometry")
    ax.grid(axis="y", alpha=0.2)
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color="#8EA9DB", alpha=0.55, label="H0"), plt.Rectangle((0, 0), 1, 1, color="#ED7D31", alpha=0.55, label="H1")])
    _save_figure(fig, plot_dir / "03_geometry_error_boxplots.png")

    fig, ax = plt.subplots(figsize=(7.2, 6.6))
    for source, group in ok.groupby("source", sort=False):
        ax.scatter(group["Pt_H0_Pa"] / 1e6, group["Pt_H1_Pa"] / 1e6, s=20, alpha=0.62, label=SOURCE_LABELS[source], color=SOURCE_COLORS[source])
    max_p = max(ok["Pt_H0_Pa"].max(), ok["Pt_H1_Pa"].max()) / 1e6 * 1.04
    ax.plot([0, max_p], [0, max_p], "k--", linewidth=1.0)
    ax.set(xlim=(0, max_p), ylim=(0, max_p), xlabel="H0 critical pressure (MPa)", ylabel="H1 critical pressure (MPa)", title="Critical-pressure shift after full H1 re-solution")
    ax.grid(alpha=0.2)
    ax.legend(fontsize=8)
    _save_figure(fig, plot_dir / "04_critical_pressure_H0_vs_H1.png")

    joined = ok.merge(h0_diag[["source", "run_id", "A2_fraction"]], on=["source", "run_id"], how="left")
    fig, ax = plt.subplots(figsize=(8.0, 6.2))
    for source, group in joined.groupby("source", sort=False):
        ax.scatter(group["A2_fraction"], group["G_H1_over_H0"], s=20, alpha=0.62, label=SOURCE_LABELS[source], color=SOURCE_COLORS[source])
    ax.axhline(1.0, color="#444444", linewidth=0.9)
    ax.set(xlabel="H0 A2 / (A1 + A2)", ylabel="G_H1 / G_H0", title="H0 vaporization-response dominance versus H1 flux change")
    ax.grid(alpha=0.2)
    ax.legend(fontsize=8)
    _save_figure(fig, plot_dir / "05_A2_fraction_vs_G_ratio.png")

    fig, ax = plt.subplots(figsize=(13, 6.8))
    order_sources = list(SOURCE_LABELS)
    data = [h0_diag[h0_diag["source"] == source]["A2_fraction"].to_numpy() for source in order_sources]
    boxes = ax.boxplot(data, tick_labels=[SOURCE_LABELS[source] for source in order_sources], patch_artist=True, showfliers=False)
    for box, source in zip(boxes["boxes"], order_sources):
        box.set_facecolor(SOURCE_COLORS[source])
        box.set_alpha(0.45)
    ax.set(ylabel="H0 A2 / (A1 + A2)", title="H0 critical-term contribution by facility")
    ax.grid(axis="y", alpha=0.2)
    _save_figure(fig, plot_dir / "06_H0_A2_fraction_boxplot.png")

    fig, ax = plt.subplots(figsize=(8.0, 6.2))
    for source, group in h0_diag.groupby("source", sort=False):
        ax.scatter(group["A2_fraction"], group["relative_error_pct"], s=20, alpha=0.62, label=SOURCE_LABELS[source], color=SOURCE_COLORS[source])
    ax.axhline(0.0, color="#444444", linewidth=0.9)
    ax.set(xlabel="H0 A2 / (A1 + A2)", ylabel="H0 relative error (%)", title="H0 vaporization-response contribution versus prediction error")
    ax.grid(alpha=0.2)
    ax.legend(fontsize=8)
    _save_figure(fig, plot_dir / "07_H0_A2_fraction_vs_error.png")


def write_unit_test_log(output_dir: Path) -> None:
    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    import pytest

    arguments = [
        "-q",
        "-p",
        "no:cacheprovider",
        str(Path(__file__).resolve().parent / "tests" / "test_h1_derivative.py"),
        str(HF_PARENT / "HF_M0_M1" / "tests" / "test_m2_ehf_henry1970.py"),
    ]
    stream = io.StringIO()
    old_cwd = Path.cwd()
    os.chdir(EXPERIMENT_CONTAINER_ROOT)
    try:
        with contextlib.redirect_stdout(stream), contextlib.redirect_stderr(stream):
            return_code = int(pytest.main(arguments))
    finally:
        os.chdir(old_cwd)
    content = [
        "H1 derivative and frozen H0 unit-test run",
        f"pytest_arguments: {' '.join(arguments)}",
        f"return_code: {return_code}",
        "",
        stream.getvalue(),
    ]
    (output_dir / "H1_derivative_unit_tests.txt").write_text("\n".join(content), encoding="utf-8")
    if return_code != 0:
        raise RuntimeError("H1/H0 unit tests failed; see H1_derivative_unit_tests.txt")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--limit", type=int, default=None, help="Development-only case limit")
    args = parser.parse_args()
    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    frozen, source_map, l3_map = load_cases()
    if args.limit is not None:
        frozen = frozen.iloc[: args.limit].copy()
    frozen.to_csv(output_dir / "H0_baseline_verified.csv", index=False, encoding="utf-8-sig")

    reference_metrics = pd.read_csv(H0_METRICS)
    expected = {"PARK": (106, 5.3102477073), "MARVIKEN": (546, 11.1356901729), "SOZZI_SUTHERLAND": (6, 10.2733459197), "LOFT_L3-1": (21, 46.2264257923)}
    if args.limit is None:
        for source, (count, mape) in expected.items():
            row = reference_metrics[(reference_metrics["scope"] == "SOURCE") & (reference_metrics["scope_value"] == source)].iloc[0]
            if int(row["n"]) != count or not math.isclose(float(row["MAPE_pct"]), mape, rel_tol=0.0, abs_tol=1e-8):
                raise RuntimeError(f"frozen H0 baseline mismatch for {source}")

    solver = HenryDerivativeConsistentSolver(config=HF1971Config(scan_points=60))
    park_models = build_park_models()
    h0_diagnostics: list[dict[str, Any]] = []
    h1_records: list[dict[str, Any]] = []
    for index, row in frozen.iterrows():
        input_kwargs, hydraulic_model, K_entry, hydraulic_basis = case_inputs(row, source_map, l3_map, park_models)
        h0_diagnostics.append(h0_diagnostic(row, solver=solver, input_kwargs=input_kwargs, K_entry=K_entry))
        try:
            result = solver.solve(
                float(row["P0_Pa"]),
                Pb=float(row["Pb_Pa"]),
                D=float(row["D_m"]),
                L=float(row["L_m"]),
                entrance=str(row["entrance"]),
                hydraulic_model=hydraulic_model,
                **input_kwargs,
            )
            h1_records.append(h1_record(row, result=result, K_entry=K_entry, hydraulic_basis=hydraulic_basis))
        except Exception as exc:
            h1_records.append(failed_h1_record(row, exc, hydraulic_basis))
        if (index + 1) % 50 == 0:
            print(f"processed {index + 1}/{len(frozen)} cases", flush=True)

    h0_diag = pd.DataFrame(h0_diagnostics)
    points = pd.DataFrame(h1_records)
    h0_for_merge = h0_diag[[
        "source", "run_id", "x_E", "N", "dx_original_dPt", "A1", "A2", "Acrit", "A2_fraction",
        "dp_basic_Pa", "dp_hydraulic_Pa", "dp_flashing_Pa", "residual_reconstructed_Pa",
    ]].rename(columns={
        "x_E": "x_E_H0",
        "N": "N_H0",
        "dx_original_dPt": "dx_original_H0_dPt",
        "A1": "A1_H0",
        "A2": "A2_H0",
        "Acrit": "Acrit_H0",
        "A2_fraction": "A2_fraction_H0",
        "dp_basic_Pa": "dp_basic_H0_Pa",
        "dp_hydraulic_Pa": "dp_hydraulic_H0_Pa",
        "dp_flashing_Pa": "dp_flashing_H0_Pa",
        "residual_reconstructed_Pa": "residual_reconstructed_H0_Pa",
    })
    points = points.merge(h0_for_merge, on=["source", "run_id"], how="left", validate="one_to_one")
    h0_diag.to_csv(output_dir / "H0_critical_term_diagnostics.csv", index=False, encoding="utf-8-sig")
    points.to_csv(output_dir / "H1_pointwise_predictions.csv", index=False, encoding="utf-8-sig")

    facility_rows = [metric_record(group, facility=str(source)) for source, group in points.groupby("source", sort=False)]
    geometry_rows = [metric_record(group, facility=str(source), geometry=str(geometry)) for (source, geometry), group in points.groupby(["source", "geometry_id"], sort=False)]
    pd.DataFrame(facility_rows).to_csv(output_dir / "H0_H1_facility_metrics.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(geometry_rows).to_csv(output_dir / "H0_H1_geometry_metrics.csv", index=False, encoding="utf-8-sig")

    diagnostic_columns = [
        "source", "geometry_id", "run_id", "status_H1", "failure_reason_H1", "root_count_H1", "iterations_H1",
        "residual_H1_Pa", "residual_H1_normalized", "Pt_H0_Pa", "Pt_H1_Pa", "Pt_H1_minus_H0_Pa",
        "G_H0_kgm2s", "G_H1_kgm2s", "G_H1_over_H0", "x_E_H0", "x_E_H1", "N_H0", "N_H1",
        "x_t_H0", "x_t_H1", "dx_original_H0_dPt", "dx_original_at_H1_root_dPt", "dx_actual_H1_dPt",
        "A1_H0", "A2_H0", "Acrit_H0", "A2_fraction_H0", "A1_H1", "A2_H1", "Acrit_H1", "A2_fraction_H1", "F_H",
        "derivative_ratio_H1_over_H0_at_H1_root", "dp_basic_H1_Pa", "dp_hydraulic_H1_Pa", "dp_flashing_H1_Pa", "warning_H1",
    ]
    points.reindex(columns=diagnostic_columns).to_csv(output_dir / "H1_solver_diagnostics.csv", index=False, encoding="utf-8-sig")

    make_plots(points, h0_diag, output_dir / "H0_H1_comparison_plots")
    write_unit_test_log(output_dir)
    print({"output_dir": str(output_dir), "cases": len(points), "H1_success": int((points["status_H1"] == "OK").sum()), "H1_failed": int((points["status_H1"] != "OK").sum())})


if __name__ == "__main__":
    main()
