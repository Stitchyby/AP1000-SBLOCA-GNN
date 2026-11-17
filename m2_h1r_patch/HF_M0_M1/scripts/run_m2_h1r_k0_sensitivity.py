"""Run the K=0 sensitivity case for M2-H1R geometries with negative fixed K."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from HF_M0_M1.m2_h1.solver_hf_m2h1 import HF1971M2H1Solver
from HF_M0_M1.scripts._common import PROJECT_ROOT, number, read_csv, write_csv
from HF_M0_M1.scripts.run_m2_h1 import _input_kwargs


OUTPUT_FIELDS = [
    "source", "geometry_id", "run_id", "evaluation_role",
    "sensitivity_case", "sensitivity_status", "sensitivity_warning",
    "P0_Pa", "T0_K", "h0_Jkg", "D_m", "L_m", "L_over_D", "epsilon_m",
    "K_primary", "K_primary_flag", "K_sensitivity",
    "G_exp_kgm2s",
    "Pc_primary_Pa", "G_primary_kgm2s", "G_error_primary_pct",
    "mu0_K0_Pas", "Re_K0", "f_D_K0", "zeta_friction_K0", "zeta_total_K0",
    "Pc_K0_Pa", "G_K0_kgm2s", "xeq_K0", "N_K0", "eta_K0",
    "G_error_K0_pct", "Delta_G_K0_minus_primary_kgm2s",
    "Delta_G_K0_minus_primary_pct", "Delta_abs_error_K0_minus_primary_pct_point",
]


def select_negative_geometry_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Select successful prediction rows whose formal geometry-level K is negative."""
    return [
        row
        for row in rows
        if row.get("source") == "PARK"
        and row.get("M2H1R_status") == "OK"
        and row.get("evaluation_role") == "PREDICTION"
        and row.get("K_geometry_flag") == "K_GEOMETRY_UNPHYSICAL"
        and number(row, "K_fixed") is not None
        and float(row["K_fixed"]) < 0.0
    ]


def _metrics(
    rows: list[dict[str, object]],
    prediction: str,
    label: str,
    *,
    scope: str,
    scope_value: str,
) -> dict[str, object]:
    relative = [
        float(row[prediction]) / float(row["G_exp_kgm2s"]) - 1.0
        for row in rows
    ]
    absolute = sorted(abs(value) for value in relative)
    n = len(relative)
    median_abs = absolute[n // 2] if n % 2 else 0.5 * (absolute[n // 2 - 1] + absolute[n // 2])
    p90_index = 0.9 * (n - 1)
    low = math.floor(p90_index)
    high = math.ceil(p90_index)
    p90_abs = absolute[low] if low == high else absolute[low] + (absolute[high] - absolute[low]) * (p90_index - low)
    return {
        "scope": scope,
        "scope_value": scope_value,
        "model": label,
        "n": n,
        "MAPE_pct": 100.0 * sum(absolute) / n,
        "median_absolute_relative_error_pct": 100.0 * median_abs,
        "bias_pct": 100.0 * sum(relative) / n,
        "relative_RMSE": math.sqrt(sum(value * value for value in relative) / n),
        "P90_absolute_relative_error_pct": 100.0 * p90_abs,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "results/m2_h1r/M2H1R_all_points.csv")
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "results/m2_h1r")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    all_rows = read_csv(args.input)
    selected = select_negative_geometry_rows(all_rows)
    if not selected:
        raise ValueError("no M2-H1R prediction geometry has a negative fixed K")
    solver = HF1971M2H1Solver()
    output: list[dict[str, object]] = []
    for source_row in selected:
        experimental = float(source_row["G_exp_kgm2s"])
        primary_G = float(source_row["G_M2H1R_kgm2s"])
        primary_error = 100.0 * (primary_G - experimental) / experimental
        row: dict[str, object] = {
            "source": source_row["source"],
            "geometry_id": source_row["geometry_id"],
            "run_id": source_row["run_id"],
            "evaluation_role": source_row["evaluation_role"],
            "sensitivity_case": "K_ZERO_FOR_NEGATIVE_FIXED_K_GEOMETRY",
            "sensitivity_status": "",
            "sensitivity_warning": "",
            "P0_Pa": source_row["P0_Pa"],
            "T0_K": source_row["T0_K"],
            "h0_Jkg": source_row["h0_Jkg"],
            "D_m": source_row["D_m"],
            "L_m": source_row["L_m"],
            "L_over_D": source_row["L_over_D"],
            "epsilon_m": source_row["epsilon_m"],
            "K_primary": source_row["K_fixed"],
            "K_primary_flag": source_row["K_geometry_flag"],
            "K_sensitivity": 0.0,
            "G_exp_kgm2s": experimental,
            "Pc_primary_Pa": source_row["Pc_M2H1R_Pa"],
            "G_primary_kgm2s": primary_G,
            "G_error_primary_pct": primary_error,
        }
        try:
            result = solver.solve(
                float(source_row["P0_Pa"]),
                D=float(source_row["D_m"]),
                L=float(source_row["L_m"]),
                epsilon=float(source_row["epsilon_m"]),
                K_entry=0.0,
                eta_hint=number(source_row, "eta_M0"),
                **_input_kwargs(source_row),
            )
            k0_error = 100.0 * (result.Gc - experimental) / experimental
            row.update(
                {
                    "mu0_K0_Pas": result.mu0_Pas,
                    "Re_K0": result.Re,
                    "f_D_K0": result.f_D,
                    "zeta_friction_K0": result.zeta_friction,
                    "zeta_total_K0": result.zeta_H1,
                    "Pc_K0_Pa": result.Pt,
                    "G_K0_kgm2s": result.Gc,
                    "xeq_K0": result.x_eq_t,
                    "N_K0": result.N,
                    "eta_K0": result.eta_c,
                    "G_error_K0_pct": k0_error,
                    "Delta_G_K0_minus_primary_kgm2s": result.Gc - primary_G,
                    "Delta_G_K0_minus_primary_pct": 100.0 * (result.Gc - primary_G) / primary_G,
                    "Delta_abs_error_K0_minus_primary_pct_point": abs(k0_error) - abs(primary_error),
                    "sensitivity_status": "OK",
                    "sensitivity_warning": "; ".join(result.warnings),
                }
            )
        except Exception as exc:
            row["sensitivity_status"] = "FAILED"
            row["sensitivity_warning"] = f"{type(exc).__name__}: {exc}"
        output.append(row)

    write_csv(args.output_dir / "PARK_K0_sensitivity_all_points.csv", OUTPUT_FIELDS, output)
    ok = [row for row in output if row["sensitivity_status"] == "OK"]
    if len(ok) != len(output):
        raise RuntimeError("one or more K=0 sensitivity predictions failed")
    selected_geometry = str(ok[0]["geometry_id"])
    park_primary: list[dict[str, object]] = [
        dict(row)
        for row in all_rows
        if row.get("source") == "PARK"
        and row.get("M2H1R_status") == "OK"
        and row.get("evaluation_role") == "PREDICTION"
    ]
    k0_by_run = {str(row["run_id"]): float(row["G_K0_kgm2s"]) for row in ok}
    park_hybrid: list[dict[str, object]] = []
    for row in park_primary:
        item = dict(row)
        item["G_PARK_K0_SENSITIVITY_kgm2s"] = k0_by_run.get(
            str(row["run_id"]), float(row["G_M2H1R_kgm2s"])
        )
        park_hybrid.append(item)
    metric_rows = [
        _metrics(
            ok,
            "G_primary_kgm2s",
            "M2-H1R_PRIMARY_NEGATIVE_K",
            scope="geometry",
            scope_value=selected_geometry,
        ),
        _metrics(
            ok,
            "G_K0_kgm2s",
            "M2-H1R_K0_SENSITIVITY",
            scope="geometry",
            scope_value=selected_geometry,
        ),
        _metrics(
            park_primary,
            "G_M2H1R_kgm2s",
            "M2-H1R_PRIMARY_ALL_PARK",
            scope="source",
            scope_value="PARK",
        ),
        _metrics(
            park_hybrid,
            "G_PARK_K0_SENSITIVITY_kgm2s",
            "M2-H1R_K0_FOR_NEGATIVE_GEOMETRY_ONLY",
            scope="source",
            scope_value="PARK",
        ),
    ]
    write_csv(args.output_dir / "PARK_K0_sensitivity_metrics.csv", list(metric_rows[0].keys()), metric_rows)

    geometries = sorted({str(row["geometry_id"]) for row in ok})
    validation = {
        "overall_status": "PASS",
        "checks": {
            "selected_geometry_count": len(geometries) == 1,
            "selected_geometry": geometries,
            "row_count": len(ok),
            "all_primary_k_negative": all(float(row["K_primary"]) < 0.0 for row in ok),
            "all_sensitivity_k_zero": all(float(row["K_sensitivity"]) == 0.0 for row in ok),
            "all_predictions_finite": all(
                math.isfinite(float(row["G_K0_kgm2s"])) and math.isfinite(float(row["Pc_K0_Pa"]))
                for row in ok
            ),
            "primary_results_preserved": all(str(row["K_primary_flag"]) == "K_GEOMETRY_UNPHYSICAL" for row in ok),
        },
        "notes": [
            "This is a sensitivity case only and does not replace the formal negative median K in M2-H1R.",
            "Only prediction rows belonging to a geometry with K_GEOMETRY_UNPHYSICAL are recalculated.",
        ],
    }
    if not all(value for value in validation["checks"].values() if isinstance(value, bool)):
        validation["overall_status"] = "FAIL"
    (args.output_dir / "PARK_K0_sensitivity_validation.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print({"rows": len(ok), "geometries": geometries, "metrics": metric_rows, "validation": validation["overall_status"]})
    if validation["overall_status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
