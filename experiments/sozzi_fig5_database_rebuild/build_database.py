"""Promote the screened Sozzi Fig. 5 subset into the frozen H0 validation DB.

The existing 679-point H0 results are never recomputed.  Their original CSV is
archived byte-for-byte on the first run.  Fifty-six stored H0 results are
appended: the 66 KEEP_SECONDARY_VALIDATION points except L/D=18.5 and 28.5.

The raw master database is staged here and copied into HF_M0_M1 only after QA.
Legacy M1 flags remain false because this is a Henry-1970 validation promotion,
not authorization to use the points for fitting or the legacy M1 pipeline.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np
import pandas as pd


WORKSPACE = Path(r"D:\TRANSFORM_Codex\TRANSFORM")
HF_PROJECT = Path(r"D:\TRANSFORM_Codex\HF\HF_M0_M1")
EXPERIMENT = WORKSPACE / "experiments" / "sozzi_fig5_database_rebuild"
STAGING = EXPERIMENT / "staging"
H0_DIR = (
    WORKSPACE
    / "AP1000_test"
    / "HF_validation"
    / "Henry1970_hydraulic_comparison_2026-10-12"
)
ARCHIVE = H0_DIR / "archive_frozen679"

DECISIONS = (
    HF_PROJECT
    / "experiments"
    / "sozzi_fig5_h0_secondary_validation"
    / "sozzi_fig5_point_review_decisions.csv"
)
H0_RESULTS = (
    HF_PROJECT
    / "experiments"
    / "sozzi_fig5_h0_secondary_validation"
    / "sozzi_fig5_h0_point_results.csv"
)
MASTER = HF_PROJECT / "data" / "critical_flow_master.csv"
M0_ALL = HF_PROJECT / "results" / "M0_all_points.csv"

POINTS_NAME = "henry1970_hydraulic_prediction_points.csv"
ATTEMPTS_NAME = "henry1970_hydraulic_all_attempts.csv"
METRICS_NAME = "henry1970_hydraulic_metrics.csv"
README_NAME = "README_CN.md"

SUBSET = "SOZZI_FIG5_SCREENED_56"
STYLE_KEY = "SOZZI_NOZZLE2_FIG5_SCREENED"
STYLE_COLOR = "#CC79A7"

STYLE = {
    "PARK": ("Park", "#4472C4"),
    "SOZZI_NOZZLE3": ("Sozzi Nozzle 3", "#70AD47"),
    STYLE_KEY: ("Sozzi Nozzle 2 (screened Fig. 5)", STYLE_COLOR),
    "MARVIKEN": ("Marviken", "#A5A5A5"),
    "LOFT_L3-1": ("LOFT L3-1", "#ED7D31"),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def append_warning(value: object, token: str) -> str:
    parts = [part.strip() for part in str(value or "").split(";") if part.strip() and part.strip().lower() != "nan"]
    if token not in parts:
        parts.append(token)
    return "; ".join(parts)


def selected_registry() -> pd.DataFrame:
    decisions = pd.read_csv(DECISIONS)
    keep = decisions[
        decisions.recommended_status.eq("KEEP_SECONDARY_VALIDATION")
        & ~decisions.L_over_D_total.astype(float).isin([18.5, 28.5])
    ].copy()
    if len(keep) != 56:
        raise AssertionError(f"expected 56 selected points, found {len(keep)}")
    expected = {8.5: 7, 53.5: 26, 143.5: 23}
    actual = keep.groupby("L_over_D_total").size().to_dict()
    if actual != expected:
        raise AssertionError(f"unexpected selected geometry counts: {actual}")
    if keep.run_id.duplicated().any():
        raise AssertionError("selected run_id values are not unique")
    return keep


def ensure_archive() -> Path:
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    target = ARCHIVE / POINTS_NAME
    current = H0_DIR / POINTS_NAME
    if not target.exists():
        current_df = pd.read_csv(current)
        if len(current_df) != 679:
            raise AssertionError("first archive creation requires the original 679-point database")
        shutil.copy2(current, target)
        for name in (ATTEMPTS_NAME, METRICS_NAME, README_NAME):
            source = H0_DIR / name
            if source.exists():
                shutil.copy2(source, ARCHIVE / name)
    archived = pd.read_csv(target)
    if len(archived) != 679:
        raise AssertionError("archive does not contain exactly 679 rows")
    return target


def style_original(base: pd.DataFrame) -> pd.DataFrame:
    base = base.copy()
    base["validation_subset"] = "FROZEN_679_ORIGINAL"
    base["data_quality_tag"] = "EXISTING_FROZEN_VALIDATION"
    base["plot_style_key"] = base.source.map(
        {
            "PARK": "PARK",
            "SOZZI_SUTHERLAND": "SOZZI_NOZZLE3",
            "MARVIKEN": "MARVIKEN",
            "LOFT_L3-1": "LOFT_L3-1",
        }
    )
    base["plot_color_hex"] = base.plot_style_key.map({key: value[1] for key, value in STYLE.items()})
    base["source_display"] = base.plot_style_key.map({key: value[0] for key, value in STYLE.items()})
    if base[["plot_style_key", "plot_color_hex", "source_display"]].isna().any().any():
        raise AssertionError("an original source has no plot style")
    return base


def build_new_rows(registry: pd.DataFrame) -> pd.DataFrame:
    results = pd.read_csv(H0_RESULTS)
    selected = results[results.run_id.isin(set(registry.run_id))].copy()
    if len(selected) != 56:
        raise AssertionError(f"expected 56 stored H0 results, found {len(selected)}")
    if not selected.root_count_H0_baseline.eq(1).all():
        raise AssertionError("selected H0 results are not all single-root solutions")
    if selected.run_id.duplicated().any():
        raise AssertionError("stored H0 selected results contain duplicate run_id")

    out = pd.DataFrame(
        {
            "source": "SOZZI_SUTHERLAND",
            "geometry_id": selected.geometry_id,
            "run_id": selected.run_id,
            "time_s": np.nan,
            "evaluation_role": "PREDICTION",
            "entrance": "smooth",
            "entrance_basis": "Sozzi Nozzle 2: well-rounded contraction",
            "hydraulic_basis": "K0_PLUS_FD_L_STRAIGHT_OVER_D_EPS10.16UM",
            "P0_Pa": selected.P0_nominal_Pa,
            "T0_K": selected.T0_reconstructed_K,
            "Pb_Pa": selected.Pb_assumed_Pa,
            "D_m": selected.D_m,
            "L_m": selected.L_total_m,
            "L_over_D": selected.L_over_D_total,
            "subcooling_K": selected.subcooling_reconstructed_K,
            "G_exp_kgm2s": selected.G_exp_digitized_kgm2s,
            "G_H1970_HYD_kgm2s": selected.G_H0_baseline_kgm2s,
            "relative_error_pct": selected.error_pct_baseline,
            "Pc_H1970_HYD_Pa": selected.Pc_H0_baseline_Pa,
            "xE_t": selected.xE_H0_baseline,
            "x_t": selected.xt_H0_baseline,
            "zeta_h": selected.zeta_friction_H0_baseline,
            "f_D": selected.fD_H0_baseline,
            "status": "OK",
            "warning": (
                "SECONDARY_DIGITIZED_SCREENED_56; P0_NOMINAL_6.56MPA; "
                "POINTWISE_UNCERTAINTY_UNAVAILABLE; HYDRAULIC_ROUGHNESS_ASSUMPTION_10.16UM; "
                "DARCY_FRICTION_USES_L_STRAIGHT_WHILE_HENRY_USES_L_TOTAL; EXCLUDED_FROM_MODEL_FIT"
            ),
            "validation_subset": SUBSET,
            "data_quality_tag": "SECONDARY_DIGITIZED_SCREENED",
            "plot_style_key": STYLE_KEY,
            "plot_color_hex": STYLE_COLOR,
            "source_display": STYLE[STYLE_KEY][0],
        }
    )
    return out.sort_values(["L_over_D", "h0_sort"], kind="stable") if "h0_sort" in out else out.sort_values(["L_over_D", "run_id"])


def metric_record(frame: pd.DataFrame, scope: str, value: str) -> dict[str, object]:
    error = pd.to_numeric(frame.relative_error_pct, errors="coerce").dropna()
    return {
        "scope": scope,
        "scope_value": value,
        "n": len(error),
        "MAPE_pct": error.abs().mean(),
        "bias_pct": error.mean(),
        "median_error_pct": error.median(),
        "median_absolute_error_pct": error.abs().median(),
        "RMSE_relative_pct": np.sqrt(np.mean(error**2)),
        "P90_absolute_error_pct": error.abs().quantile(0.9),
        "P0_min_MPa": frame.P0_Pa.min() / 1e6,
        "P0_max_MPa": frame.P0_Pa.max() / 1e6,
        "subcooling_min_K": frame.subcooling_K.min(),
        "subcooling_max_K": frame.subcooling_K.max(),
    }


def build_metrics(points: pd.DataFrame) -> pd.DataFrame:
    rows = [metric_record(points, "ALL", "ALL")]
    for col, scope in (
        ("validation_subset", "VALIDATION_SUBSET"),
        ("source", "SOURCE"),
        ("source_display", "SOURCE_DISPLAY"),
        ("geometry_id", "GEOMETRY"),
    ):
        rows.extend(metric_record(group, scope, str(value)) for value, group in points.groupby(col, sort=False))
    return pd.DataFrame(rows)


def geometry_label(value: str) -> str:
    return (
        value.replace("SOZZI_NOZZLE3_", "SOZZI_N3_")
        .replace("SOZZI_NOZZLE2_", "SOZZI_N2_")
        .replace("LOFT_L3-1_", "L3-1_")
    )


def save_figure(fig: plt.Figure, path: Path) -> None:
    fig.savefig(path, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def rebuild_plots(points: pd.DataFrame, metrics: pd.DataFrame) -> None:
    gm = metrics[metrics.scope.eq("GEOMETRY")].sort_values("MAPE_pct")
    order = gm.scope_value.tolist()
    style_by_geometry = points.groupby("geometry_id").plot_style_key.first().to_dict()

    fig, ax = plt.subplots(figsize=(16, 7.6))
    groups = [points.loc[points.geometry_id.eq(geometry), "relative_error_pct"].to_numpy() for geometry in order]
    box = ax.boxplot(groups, patch_artist=True, widths=0.58, showfliers=False,
                     medianprops={"color": "#D55E00", "linewidth": 1.8})
    for patch, geometry in zip(box["boxes"], order):
        patch.set_facecolor(STYLE[style_by_geometry[geometry]][1])
        patch.set_alpha(0.38)
    ax.axhline(0, color="#4B5563", lw=1)
    counts = gm.set_index("scope_value").n.astype(int).to_dict()
    ax.set_xticks(range(1, len(order) + 1), [f"{geometry_label(g)}\n(n={counts[g]})" for g in order], rotation=50, ha="right")
    ax.set_ylabel("Relative error in critical mass flux (%)")
    ax.set_title("Frozen Henry + hydraulic-loss validation database: error by geometry")
    ax.grid(axis="y", alpha=0.22)
    handles = [Patch(facecolor=color, alpha=0.38, label=label) for label, color in STYLE.values()]
    fig.legend(handles=handles, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 0.01), frameon=False)
    fig.tight_layout(rect=(0, 0.15, 1, 1))
    save_figure(fig, H0_DIR / "01_pointwise_error_boxplot_by_geometry.png")

    fig, ax = plt.subplots(figsize=(16, 7.6))
    x = np.arange(len(gm))
    colors = [STYLE[style_by_geometry[g]][1] for g in gm.scope_value]
    bars = ax.bar(x, gm.MAPE_pct, color=colors, edgecolor="white")
    ax.axhline(10, color="#C00000", ls="--", lw=1.2)
    ax.set_xticks(x, [f"{geometry_label(g)}\n(n={int(n)})" for g, n in zip(gm.scope_value, gm.n)], rotation=50, ha="right")
    ax.set_ylabel("MAPE (%)")
    ax.set_title("Frozen Henry + hydraulic-loss validation database: MAPE by geometry")
    ax.grid(axis="y", alpha=0.22)
    for bar, value in zip(bars, gm.MAPE_pct):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.5, f"{value:.1f}", ha="center", fontsize=8)
    fig.tight_layout()
    save_figure(fig, H0_DIR / "02_mape_by_geometry.png")

    sm = metrics[metrics.scope.eq("SOURCE_DISPLAY")].copy()
    fig, ax = plt.subplots(figsize=(11, 6.0))
    x = np.arange(len(sm))
    colors = [STYLE[key][1] for key in points.groupby("source_display").plot_style_key.first().reindex(sm.scope_value)]
    bars = ax.bar(x, sm.MAPE_pct, color=colors, edgecolor="white")
    ax.axhline(10, color="#C00000", ls="--", lw=1.2)
    ax.set_xticks(x, [f"{name}\n(n={int(n)})" for name, n in zip(sm.scope_value, sm.n)], rotation=15, ha="right")
    ax.set_ylabel("MAPE (%)")
    ax.set_title("Frozen Henry + hydraulic-loss validation database: MAPE by data source")
    ax.grid(axis="y", alpha=0.22)
    for bar, value in zip(bars, sm.MAPE_pct):
        ax.text(bar.get_x() + bar.get_width() / 2, value + 0.5, f"{value:.1f}", ha="center")
    fig.tight_layout()
    save_figure(fig, H0_DIR / "03_error_metrics_by_source.png")


def annotate_master(source: Path, registry: pd.DataFrame) -> pd.DataFrame:
    frame = pd.read_csv(source, dtype=str, keep_default_na=False)
    if source == MASTER:
        archived_source = HF_PROJECT / "data" / "archive_pre_sozzi65" / "critical_flow_master.csv"
    elif source == M0_ALL:
        archived_source = HF_PROJECT / "results" / "archive_pre_sozzi65" / "M0_all_points.csv"
    else:
        raise AssertionError(f"unsupported master table: {source}")
    archived = pd.read_csv(archived_source, dtype=str, keep_default_na=False).set_index("run_id")
    selected_ids = set(registry.run_id)
    fig5 = frame.run_id.str.startswith("SOZ_FIG5_")
    selected = frame.run_id.isin(selected_ids)
    if selected.sum() != 56:
        raise AssertionError(f"master selection matched {selected.sum()} rows instead of 56")
    # Restore all Fig. 5 source fields from the pre-promotion archive first.
    # This makes demotion of L/D=18.5 exact and keeps repeated rebuilds idempotent.
    restore_columns = ["data_grade", "inlet_state", "data_provenance", "source_warning"]
    for column in restore_columns:
        frame.loc[fig5, column] = frame.loc[fig5, "run_id"].map(archived[column])
    frame["henry_validation_role"] = np.where(selected, "PREDICTION", np.where(fig5, "HOLD_REVIEW", ""))
    frame["henry_validation_subset"] = np.where(selected, SUBSET, "")
    frame["plot_style_key"] = np.where(selected, STYLE_KEY, "")
    frame["plot_color_hex"] = np.where(selected, STYLE_COLOR, "")
    frame.loc[selected, "data_grade"] = "SECONDARY_VALIDATION_SCREENED"
    frame.loc[selected, "inlet_state"] = "SUBCOOLED_LIQUID_SCREENED"
    frame.loc[selected, "data_provenance"] = (
        "Kim 2015 Fig. 5 digitization; approved screened secondary validation subset; "
        "nominal P0 and no pointwise uncertainty"
    )
    for idx in frame.index[selected]:
        value = frame.at[idx, "source_warning"]
        value = append_warning(value, "APPROVED_SECONDARY_VALIDATION_2026-10-13")
        value = append_warning(value, "EXCLUDED_FROM_MODEL_FIT")
        frame.at[idx, "source_warning"] = value
    # Legacy M1 flags intentionally remain false for all Fig. 5 rows.
    if frame.loc[fig5, "m1_fit_default"].str.upper().eq("TRUE").any():
        raise AssertionError("Fig. 5 rows must remain excluded from model fitting")
    return frame


def write_readme(points: pd.DataFrame, metrics: pd.DataFrame) -> None:
    rows = metrics[metrics.scope.eq("SOURCE_DISPLAY")]
    lines = [
        "# Henry 1970 + hydraulic loss validation database",
        "",
        "## Database version",
        "",
        f"- Total validation points: {len(points)} (original frozen 679 + screened Sozzi Nozzle 2 Fig. 5 subset 56).",
        "- Existing 679 predictions were not rerun or numerically modified.",
        "- The new Nozzle 2 rows use nominal P0=6.56 MPa, K_entry=0, assumed roughness 0.01016 mm, Henry total length, and Darcy straight-tube length.",
        "- New rows are validation-only and excluded from model fitting.",
        f"- Plot style: `{STYLE_KEY}` / `{STYLE_COLOR}` (magenta), distinct from the original Sozzi Nozzle 3 green.",
        "",
        "## Metrics by displayed source",
        "",
        "| Source | n | MAPE (%) | Bias (%) |",
        "|---|---:|---:|---:|",
    ]
    for row in rows.itertuples():
        lines.append(f"| {row.scope_value} | {int(row.n)} | {row.MAPE_pct:.3f} | {row.bias_pct:.3f} |")
    lines.extend(
        [
            "",
            "The Nozzle 2 subset contains 7 L/D=8.5, 26 L/D=53.5, and 23 L/D=143.5 points. L/D=18.5 and 28.5 are excluded.",
            "The source plot lacks pointwise pressure and measurement uncertainty; the explicit secondary-validation tag must be retained in later analyses.",
            "Existing H1 results remain the historical 679-point experiment and were not rerun by this database rebuild.",
        ]
    )
    (H0_DIR / README_NAME).write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    EXPERIMENT.mkdir(parents=True, exist_ok=True)
    STAGING.mkdir(parents=True, exist_ok=True)
    registry = selected_registry()
    archived_points_path = ensure_archive()
    original = style_original(pd.read_csv(archived_points_path))
    new_rows = build_new_rows(registry)
    points = pd.concat([original, new_rows], ignore_index=True, sort=False)
    if len(points) != 735 or points.run_id.duplicated().any():
        raise AssertionError("rebuilt H0 database must contain 735 unique run_id values")
    old_columns = pd.read_csv(archived_points_path).columns.tolist()
    if not original[old_columns].reset_index(drop=True).equals(pd.read_csv(archived_points_path)[old_columns].reset_index(drop=True)):
        raise AssertionError("original 679 values changed during rebuild")

    metrics = build_metrics(points)
    points.to_csv(H0_DIR / POINTS_NAME, index=False, encoding="utf-8-sig")
    points.to_csv(H0_DIR / ATTEMPTS_NAME, index=False, encoding="utf-8-sig")
    metrics.to_csv(H0_DIR / METRICS_NAME, index=False, encoding="utf-8-sig")
    registry_out = registry[
        ["run_id", "geometry_id", "L_over_D_total", "h0_digitized_Jkg", "G_exp_digitized_kgm2s", "recommended_status"]
    ].copy()
    registry_out["henry_validation_subset"] = SUBSET
    registry_out["plot_style_key"] = STYLE_KEY
    registry_out["plot_color_hex"] = STYLE_COLOR
    registry_out.to_csv(EXPERIMENT / "sozzi_fig5_screened56_registry.csv", index=False, encoding="utf-8-sig")
    rebuild_plots(points, metrics)
    write_readme(points, metrics)

    staged_master = annotate_master(MASTER, registry)
    staged_m0 = annotate_master(M0_ALL, registry)
    staged_master.to_csv(STAGING / "critical_flow_master.csv", index=False, encoding="utf-8-sig")
    staged_m0.to_csv(STAGING / "M0_all_points.csv", index=False, encoding="utf-8-sig")

    manifest = {
        "database_version": "HENRY_HYDRAULIC_VALIDATION_735_2026-10-13",
        "original_frozen_points": 679,
        "added_sozzi_nozzle2_points": 56,
        "total_points": 735,
        "selection": "KEEP_SECONDARY_VALIDATION minus L/D=18.5 and L/D=28.5",
        "selected_geometry_counts": registry.groupby("L_over_D_total").size().astype(int).to_dict(),
        "plot_style_key": STYLE_KEY,
        "plot_color_hex": STYLE_COLOR,
        "legacy_m1_fit_default": False,
        "existing_H1_results_rerun": False,
        "sha256": {
            POINTS_NAME: sha256(H0_DIR / POINTS_NAME),
            METRICS_NAME: sha256(H0_DIR / METRICS_NAME),
            "sozzi_fig5_screened56_registry.csv": sha256(EXPERIMENT / "sozzi_fig5_screened56_registry.csv"),
            "staged_critical_flow_master.csv": sha256(STAGING / "critical_flow_master.csv"),
            "staged_M0_all_points.csv": sha256(STAGING / "M0_all_points.csv"),
        },
    }
    (EXPERIMENT / "database_rebuild_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
