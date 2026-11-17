"""Patch N20 only for Marviken rows affected by the unstable-K policy.

The existing N20 table is retained.  D500-L166 is recalculated because its K
changes to the top-three median.  D300-L290 keeps identical numerical values
because its former highest-subcooling K already equals the top-three median;
only the two additional calibration roles are updated there.  No unrelated
N20 prediction is solved again.
"""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from HF_M0_M1.baseline.model_hf1971 import hf_N_original
from HF_M0_M1.m2_h1.solver_hf_m2h1 import HF1971M2H1Solver
from HF_M0_M1.scripts._common import PROJECT_ROOT, number
from HF_M0_M1.scripts.run_m2_h1 import _input_kwargs


OUTPUT_DIR = PROJECT_ROOT / "results" / "n20"
POINTS = OUTPUT_DIR / "N20_prediction_points.csv"
METRICS = OUTPUT_DIR / "N20_metrics.csv"
FIGURE = OUTPUT_DIR / "N20_predicted_vs_experimental.png"
BOXPLOT = OUTPUT_DIR / "N20_error_by_geometry.png"
SUMMARY = OUTPUT_DIR / "N20_summary.md"
VALIDATION = OUTPUT_DIR / "N20_patch_validation.json"
M2H1R = PROJECT_ROOT / "results" / "m2_h1r" / "M2H1R_all_points.csv"

UNSTABLE_GEOMETRIES = {"MARVIKEN_D300_L290", "MARVIKEN_D500_L166"}
NUMERICALLY_CHANGED_GEOMETRY = "MARVIKEN_D500_L166"
NEW_K = 0.0682583809798672
UNCHANGED_MEDIAN_K = 0.05090066976116985
NUMERIC_FIELDS = (
    "G_N20_kgm2s", "error_N20_pct", "Pc_N20_Pa", "xeq_N20", "N_N20"
)


class N20Solver(HF1971M2H1Solver):
    @staticmethod
    def _N(x_eq_t: float, override: float | None) -> float:
        hf_N_original(x_eq_t)
        if override is not None:
            return override
        return min(20.0 * x_eq_t, 1.0)


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def write_csv(path: Path, fields: list[str], rows: list[dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def metric_row(scope: str, value: str, rows: list[dict[str, str]]) -> dict[str, object]:
    relative = np.array(
        [
            (float(row["G_N20_kgm2s"]) - float(row["G_exp_kgm2s"]))
            / float(row["G_exp_kgm2s"])
            for row in rows
        ],
        dtype=float,
    )
    return {
        "scope": scope,
        "scope_value": value,
        "model": "M2-N20",
        "n": len(rows),
        "MAPE_pct": 100.0 * float(np.mean(np.abs(relative))),
        "median_absolute_relative_error_pct": 100.0 * float(np.median(np.abs(relative))),
        "bias_pct": 100.0 * float(np.mean(relative)),
        "relative_RMSE": float(math.sqrt(np.mean(relative**2))),
        "P90_absolute_relative_error_pct": 100.0 * float(np.percentile(np.abs(relative), 90)),
    }


def draw_scatter(predictions: list[dict[str, str]]) -> None:
    colors = {
        "MARVIKEN": "#4C91C3",
        "PARK": "#F28E3B",
        "SOZZI_SUTHERLAND": "#4FAE69",
    }
    fig, ax = plt.subplots(figsize=(7.2, 6.4), constrained_layout=True)
    for source in ("MARVIKEN", "PARK", "SOZZI_SUTHERLAND"):
        group = [row for row in predictions if row["source"] == source]
        ax.scatter(
            [float(row["G_exp_kgm2s"]) for row in group],
            [float(row["G_N20_kgm2s"]) for row in group],
            s=24, alpha=0.72, edgecolors="none", color=colors[source],
            label=source, zorder=3,
        )
    values = [
        value for row in predictions
        for value in (float(row["G_exp_kgm2s"]), float(row["G_N20_kgm2s"]))
    ]
    lower = math.floor(min(values) / 5000.0) * 5000.0
    upper = math.ceil(max(values) / 5000.0) * 5000.0
    margin = 0.02 * (upper - lower)
    ax.plot([lower, upper], [lower, upper], "k--", linewidth=1.15, alpha=0.85)
    ax.set_xlim(lower - margin, upper + margin)
    ax.set_ylim(lower - margin, upper + margin)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel(r"Experimental mass flux (kg m$^{-2}$ s$^{-1}$)")
    ax.set_ylabel(r"M2-N20 mass flux (kg m$^{-2}$ s$^{-1}$)")
    ax.grid(True, color="#D5DADF", linewidth=0.7, alpha=0.55)
    ax.legend(loc="upper left", frameon=True, fontsize=9)
    fig.savefig(FIGURE, dpi=320, facecolor="white")
    plt.close(fig)


def draw_boxplot(predictions: list[dict[str, str]]) -> None:
    grouped: dict[str, list[float]] = {}
    for row in predictions:
        grouped.setdefault(row["geometry_id"], []).append(float(row["error_N20_pct"]))
    ordered = sorted(grouped, key=lambda geometry: float(np.median(grouped[geometry])), reverse=True)
    fig, ax = plt.subplots(figsize=(12.0, 5.8), constrained_layout=True)
    ax.boxplot([grouped[geometry] for geometry in ordered], tick_labels=ordered, showfliers=False)
    ax.axhline(0.0, color="#6B7280", linewidth=0.8)
    ax.set_title("M2-N20: Pointwise relative-error distribution by geometry")
    ax.set_xlabel("Geometry")
    ax.set_ylabel("Relative error (%)")
    ax.tick_params(axis="x", labelrotation=55, labelsize=8)
    ax.grid(axis="y", alpha=0.2)
    fig.savefig(BOXPLOT, dpi=240, facecolor="white")
    plt.close(fig)


def main() -> None:
    point_fields, points = read_csv(POINTS)
    _, baseline = read_csv(M2H1R)
    baseline_ok = {row["run_id"]: row for row in baseline if row["M2H1R_status"] == "OK"}
    point_by_run = {row["run_id"]: row for row in points}
    target_baseline = [
        row for row in baseline_ok.values()
        if row["geometry_id"] in UNSTABLE_GEOMETRIES
    ]
    if len(target_baseline) != 116:
        raise RuntimeError(f"Expected 116 unstable-geometry rows, found {len(target_baseline)}")
    if {row["run_id"] for row in target_baseline} - set(point_by_run):
        raise RuntimeError("N20 table is missing unstable-geometry run IDs")

    d300_k = {float(row["K_fixed"]) for row in target_baseline if row["geometry_id"] == "MARVIKEN_D300_L290"}
    d500_k = {float(row["K_fixed"]) for row in target_baseline if row["geometry_id"] == "MARVIKEN_D500_L166"}
    if d300_k != {UNCHANGED_MEDIAN_K} or d500_k != {NEW_K}:
        raise RuntimeError(f"Unexpected formal K values: D300={d300_k}, D500={d500_k}")

    unchanged_numeric_before = {
        row["run_id"]: tuple(row[field] for field in NUMERIC_FIELDS)
        for row in points if row["geometry_id"] != NUMERICALLY_CHANGED_GEOMETRY
    }
    role_before = {row["run_id"]: row["evaluation_role"] for row in points}
    final_prediction_ids = {
        row["run_id"] for row in target_baseline if row["evaluation_role"] == "PREDICTION"
    }
    d500_before_common = [
        dict(point_by_run[run_id]) for run_id in final_prediction_ids
        if point_by_run[run_id]["geometry_id"] == NUMERICALLY_CHANGED_GEOMETRY
    ]

    solver = N20Solver()
    recomputed = 0
    for source_row in target_baseline:
        point = point_by_run[source_row["run_id"]]
        point["evaluation_role"] = source_row["evaluation_role"]
        if source_row["geometry_id"] != NUMERICALLY_CHANGED_GEOMETRY:
            continue
        result = solver.solve(
            float(source_row["P0_Pa"]),
            D=float(source_row["D_m"]),
            L=float(source_row["L_m"]),
            epsilon=float(source_row["epsilon_m"]),
            K_entry=float(source_row["K_fixed"]),
            eta_hint=number(source_row, "eta_M0"),
            **_input_kwargs(source_row),
        )
        experimental = float(source_row["G_exp_kgm2s"])
        point.update(
            {
                "G_N20_kgm2s": result.Gc,
                "error_N20_pct": 100.0 * (result.Gc - experimental) / experimental,
                "Pc_N20_Pa": result.Pt,
                "xeq_N20": result.x_eq_t,
                "N_N20": result.N,
            }
        )
        recomputed += 1

    unchanged_numeric_after = {
        row["run_id"]: tuple(row[field] for field in NUMERIC_FIELDS)
        for row in points if row["geometry_id"] != NUMERICALLY_CHANGED_GEOMETRY
    }
    if unchanged_numeric_before != unchanged_numeric_after:
        raise RuntimeError("A non-D500-L166 numerical N20 result changed")

    role_changes = sum(role_before[row["run_id"]] != row["evaluation_role"] for row in points)
    if recomputed != 27 or role_changes != 5:
        raise RuntimeError(f"Unexpected patch scope: recomputed={recomputed}, role_changes={role_changes}")
    write_csv(POINTS, point_fields, points)

    predictions = [row for row in points if row["evaluation_role"] == "PREDICTION"]
    metrics = [metric_row("all", "ALL", predictions)]
    for source in ("MARVIKEN", "PARK", "SOZZI_SUTHERLAND"):
        metrics.append(metric_row("source", source, [row for row in predictions if row["source"] == source]))
    write_csv(METRICS, list(metrics[0]), metrics)
    draw_scatter(predictions)
    draw_boxplot(predictions)

    d500_after = [row for row in predictions if row["geometry_id"] == NUMERICALLY_CHANGED_GEOMETRY]
    d300_after = [row for row in predictions if row["geometry_id"] == "MARVIKEN_D300_L290"]
    d500_before_metric = metric_row("geometry", NUMERICALLY_CHANGED_GEOMETRY, d500_before_common)
    d500_after_metric = metric_row("geometry", NUMERICALLY_CHANGED_GEOMETRY, d500_after)
    d300_metric = metric_row("geometry", "MARVIKEN_D300_L290", d300_after)
    overall = metrics[0]
    marviken = next(row for row in metrics if row["scope_value"] == "MARVIKEN")
    validation = {
        "patch_method": "RECALCULATE_ONLY_NUMERICALLY_CHANGED_MARVIKEN_GEOMETRY",
        "unstable_K_rule": "ONE_KELVIN_BELOW_MAX_SUBCOOLING_WINDOW_MEDIAN_IF_TOP3_UNSTABLE",
        "K_values": {
            "MARVIKEN_D300_L290": UNCHANGED_MEDIAN_K,
            "MARVIKEN_D500_L166": NEW_K,
        },
        "total_rows": len(points),
        "prediction_rows": len(predictions),
        "calibration_rows": len(points) - len(predictions),
        "numerically_recomputed_rows": recomputed,
        "evaluation_role_changes": role_changes,
        "unchanged_numerical_rows": len(points) - recomputed,
        "non_D500_L166_numerical_values_unchanged": unchanged_numeric_before == unchanged_numeric_after,
        "D500_L166_common_holdout_before": d500_before_metric,
        "D500_L166_after": d500_after_metric,
        "D300_L290_after": d300_metric,
        "overall_after": overall,
        "Marviken_after": marviken,
    }
    VALIDATION.write_text(json.dumps(validation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    SUMMARY.write_text(
        "\n".join(
            [
                "# M2-N20 Marviken 不稳定 K 局部更新摘要",
                "",
                "本次没有重新计算 N20 全数据集。稳定的 Marviken 几何以及 Park、Sozzi 均保持原数值。",
                "",
                "- `MARVIKEN_D300_L290`：采用最高过冷度以下 1 K 窗口内5点中位数；结果仍为 `0.05090066976116985`，因此预测数值不变。",
                "- `MARVIKEN_D500_L166`：采用同一窗口内2点中位数，K 从 `0.07094653591633247` 改为 `0.0682583809798672`，仅重算该几何的27行。",
                "- 所有参与窗口中位数的点均标为 `CALIBRATION`；Marviken 共12个标定点、546个预测点。",
                "- `MARVIKEN_D300_L511` 及其他稳定几何的 K 未修改。",
                "",
                f"D500-L166 相同24个留出点：MAPE由 {d500_before_metric['MAPE_pct']:.3f}% 变为 {d500_after_metric['MAPE_pct']:.3f}%，bias由 {d500_before_metric['bias_pct']:.3f}% 变为 {d500_after_metric['bias_pct']:.3f}%。",
                f"D300-L290 最终86个预测点：MAPE={d300_metric['MAPE_pct']:.3f}%，bias={d300_metric['bias_pct']:.3f}%。",
                f"Marviken 546个预测点：MAPE={marviken['MAPE_pct']:.3f}%，bias={marviken['bias_pct']:.3f}%。",
                f"全部658个预测点：MAPE={overall['MAPE_pct']:.3f}%，bias={overall['bias_pct']:.3f}%。",
            ]
        ) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(validation, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
