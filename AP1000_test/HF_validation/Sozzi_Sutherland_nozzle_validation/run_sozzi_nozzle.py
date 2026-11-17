"""Predict Sozzi--Sutherland Table A-1 with the original HF1971 nozzle.

The user-supplied screenshot is the data authority. Positive reported X0 values
are used as saturated-mixture mass quality for the HF two-phase nozzle branch.
Rows with X0 <= 0 use the reported stagnation enthalpy in the HF liquid branch.
The long-tube geometry is retained as metadata only: no short-tube Eq. (47),
friction, L/D correction, fitted coefficient, or RBF is used here.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
import statistics
import sys


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Resources" / "python"))

from hf1971_original import HF1971Solver  # noqa: E402


DATA_PATH = (
    ROOT / "AP1000_test" / "HF_validation" / "references"
    / "Sozzi_Sutherland_Table_A1_24points.csv"
)
SOURCE_IMAGE = Path(r"D:\TRANSFORM_Codex\HF\Sozzi数据点D为12.7mm.png")
OUT_DIR = Path(__file__).resolve().parent / "results"
D_MM = 12.7
L_MM = 512.7
NOZZLE_NO = 3


def read_source() -> list[dict[str, object]]:
    if not SOURCE_IMAGE.is_file():
        raise FileNotFoundError(SOURCE_IMAGE)
    with DATA_PATH.open("r", encoding="utf-8-sig", newline="") as stream:
        raw = list(csv.DictReader(stream))
    if len(raw) != 24:
        raise ValueError(f"expected 24 Sozzi points, found {len(raw)}")
    expected_ids = [f"SOZ-{i:02d}" for i in range(1, 25)]
    if [row["point_id"] for row in raw] != expected_ids:
        raise ValueError("point_id order must be SOZ-01 through SOZ-24")

    rows: list[dict[str, object]] = []
    for row in raw:
        converted = {
            "point_id": row["point_id"],
            "nozzle_no": NOZZLE_NO,
            "D_mm": D_MM,
            "L_mm": L_MM,
            "L_over_D": L_MM / D_MM,
            "P0_kPa": float(row["p0_kPa"]),
            "h0_kJ_kg": float(row["h0_kJ_kg"]),
            "x0_reported": float(row["x0"]),
            "G_exp_kg_m2_s": float(row["g_exp_kg_m2_s"]),
            "Pt_exp_kPa": float(row["pt_kPa"]),
            "Xt_exp": float(row["xt"]),
            "source_image": SOURCE_IMAGE.name,
            "input_location": "REPORTED_STAGNATION",
            "x0_source_definition": "(v0-vf(P0))/vfg(P0), derived",
        }
        if not (
            0 < converted["P0_kPa"] < 22_064
            and converted["h0_kJ_kg"] > 0
            and converted["G_exp_kg_m2_s"] > 0
            and converted["Pt_exp_kPa"] > 0
            and -1 < converted["x0_reported"] < 1
            and 0 <= converted["Xt_exp"] < 1
        ):
            raise ValueError(f"invalid source value at {converted['point_id']}")
        rows.append(converted)
    return rows


def predict(source: dict[str, object], solver: HF1971Solver) -> dict[str, object]:
    row = dict(source)
    P0 = float(row["P0_kPa"]) * 1e3
    h0 = float(row["h0_kJ_kg"]) * 1e3
    x0_reported = float(row["x0_reported"])
    sat_liquid = solver.properties.sat_liquid(P0)
    sat_vapor = solver.properties.sat_vapor(P0)
    h_quality = (h0 - sat_liquid.h) / (sat_vapor.h - sat_liquid.h)

    row.update({
        "D_m": D_MM * 1e-3,
        "L_m": L_MM * 1e-3,
        "P0_Pa": P0,
        "h0_J_kg": h0,
        "h_quality_check": h_quality,
        "state_group": "",
        "HF_input_mode": "",
        "input_assumption_note": "",
        "nozzle_status": "NOT_RUN",
        "nozzle_failure": "",
        "HF_branch": "",
        "G_pred_nozzle_kg_m2_s": "",
        "G_error_pct": "",
        "G_abs_error_pct": "",
        "nozzle_eta_c": "",
        "Pt_pred_MPa": "",
        "Pt_error_pct": "",
        "nozzle_x_eq_t": "",
        "Xt_error": "",
        "nozzle_N": "",
        "nozzle_N_formula_branch": "",
        "nozzle_residual": "",
        "nozzle_iterations": "",
        "nozzle_warnings": "",
        "model_scope_note": (
            "LONG_HORIZONTAL_TUBE_LD_40.37; HF_IDEAL_NOZZLE_HAS_NO_LD_OR_FRICTION"
        ),
    })

    if x0_reported > 0:
        row["state_group"] = "POSITIVE_SOURCE_QUALITY_TWO_PHASE"
        row["HF_input_mode"] = "P0_X0_SOURCE_DERIVED"
        row["input_assumption_note"] = (
            "Table X0 is derived from specific volume and is used as HF inlet "
            "mass quality for the saturated-mixture nozzle branch"
        )
        solve_args = {"x0": x0_reported}
    else:
        row["state_group"] = "SUBCOOLED_LIQUID_X0_LE_0"
        row["HF_input_mode"] = "P0_H0_LIQUID"
        row["input_assumption_note"] = (
            "Negative derived X0 is not passed to HF; reported P0 and h0 use "
            "the dedicated liquid nozzle branch"
        )
        solve_args = {"h0": h0}

    try:
        result = solver.solve(P0, geometry="ideal_nozzle", **solve_args)
    except (ValueError, ArithmeticError, RuntimeError) as error:
        row["nozzle_status"] = "MODEL_FAILED"
        row["nozzle_failure"] = f"{type(error).__name__}: {error}"
        return row

    measured_G = float(row["G_exp_kg_m2_s"])
    measured_Pt = float(row["Pt_exp_kPa"]) * 1e3
    measured_Xt = float(row["Xt_exp"])
    G_error = 100.0 * (result.Gc - measured_G) / measured_G
    Pt_error = 100.0 * (result.Pt - measured_Pt) / measured_Pt
    row.update({
        "nozzle_status": "OK",
        "HF_branch": result.branch,
        "G_pred_nozzle_kg_m2_s": result.Gc,
        "G_error_pct": G_error,
        "G_abs_error_pct": abs(G_error),
        "nozzle_eta_c": result.eta_c,
        "Pt_pred_MPa": result.Pt * 1e-6,
        "Pt_error_pct": Pt_error,
        "nozzle_x_eq_t": result.x_eq_t if result.x_eq_t is not None else "",
        "Xt_error": (
            result.x_eq_t - measured_Xt if result.x_eq_t is not None else ""
        ),
        "nozzle_N": result.N if result.N is not None else "",
        "nozzle_N_formula_branch": (
            "CAPPED_N_EQ_1" if result.N == 1.0 else "X_EQ_T_OVER_0.14"
            if result.N is not None else ""
        ),
        "nozzle_residual": result.residual,
        "nozzle_iterations": result.iterations,
        "nozzle_warnings": "; ".join(result.warnings),
    })
    return row


def metrics(group: list[dict[str, object]], label: str) -> dict[str, object]:
    good = [row for row in group if row["nozzle_status"] == "OK"]
    g_errors = [float(row["G_error_pct"]) for row in good]
    pt_errors = [float(row["Pt_error_pct"]) for row in good]
    xt_errors = [float(row["Xt_error"]) for row in good]
    return {
        "state_group": label,
        "D_mm": D_MM,
        "L_mm": L_MM,
        "L_over_D": L_MM / D_MM,
        "n_source": len(group),
        "n_nozzle_ok": len(good),
        "n_unpredicted": len(group) - len(good),
        "P0_min_MPa": min(float(row["P0_kPa"]) for row in group) * 1e-3,
        "P0_max_MPa": max(float(row["P0_kPa"]) for row in group) * 1e-3,
        "x0_min": min(float(row["x0_reported"]) for row in group),
        "x0_max": max(float(row["x0_reported"]) for row in group),
        "G_mean_error_pct": statistics.mean(g_errors) if g_errors else "",
        "G_median_error_pct": statistics.median(g_errors) if g_errors else "",
        "G_MAPE_pct": statistics.mean(abs(value) for value in g_errors) if g_errors else "",
        "Pt_mean_error_pct": statistics.mean(pt_errors) if pt_errors else "",
        "Pt_MAPE_pct": statistics.mean(abs(value) for value in pt_errors) if pt_errors else "",
        "Xt_mean_error": statistics.mean(xt_errors) if xt_errors else "",
        "Xt_MAE": statistics.mean(abs(value) for value in xt_errors) if xt_errors else "",
    }


def summarize(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    groups: dict[str, list[dict[str, object]]] = defaultdict(list)
    for row in rows:
        groups[str(row["state_group"])].append(row)
    ordered = [metrics(rows, "ALL_STATES")]
    for label in sorted(groups):
        ordered.append(metrics(groups[label], label))
    return ordered


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        raise ValueError("cannot write empty CSV")
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    source = read_source()
    solver = HF1971Solver()
    predicted = [predict(row, solver) for row in source]
    summary = summarize(predicted)
    ok_count = sum(row["nozzle_status"] == "OK" for row in predicted)
    if ok_count != 24:
        raise AssertionError(f"expected 24 nozzle solutions, found {ok_count}")
    if summary[0]["n_source"] != 24 or summary[0]["n_nozzle_ok"] != 24:
        raise AssertionError("overall summary count mismatch")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(OUT_DIR / "sozzi_source_transcribed.csv", source)
    write_csv(OUT_DIR / "sozzi_nozzle_predictions.csv", predicted)
    write_csv(OUT_DIR / "sozzi_nozzle_summary_by_state.csv", summary)
    (OUT_DIR / "workbook_payload.json").write_text(
        json.dumps({"points": predicted, "summary": summary}, ensure_ascii=False),
        encoding="utf-8",
    )
    audit = {
        "source_image": str(SOURCE_IMAGE),
        "source_image_sha256": hashlib.sha256(SOURCE_IMAGE.read_bytes()).hexdigest(),
        "source_count": len(source),
        "status_counts": {
            status: sum(row["nozzle_status"] == status for row in predicted)
            for status in sorted(set(row["nozzle_status"] for row in predicted))
        },
        "branch_counts": {
            branch: sum(row["HF_branch"] == branch for row in predicted)
            for branch in sorted(set(str(row["HF_branch"]) for row in predicted))
        },
        "prediction_geometry": "ideal_nozzle",
        "short_tube_eq47_used": False,
        "length_or_friction_correction_used": False,
        "fitted_parameters_used": False,
        "model_file": str(ROOT / "Resources" / "python" / "hf1971_original" / "solver.py"),
        "model_file_sha256": hashlib.sha256(
            (ROOT / "Resources" / "python" / "hf1971_original" / "solver.py").read_bytes()
        ).hexdigest(),
        "input_rule": (
            "x0_reported>0: P0+x0 two-phase branch; "
            "x0_reported<=0: P0+h0 liquid branch"
        ),
        "overall_metrics": summary[0],
        "source_corrections_after_image_review": {
            "SOZ-01.h0_kJ_kg": [1267.347, 1267.349],
            "SOZ-06.Pt_exp_kPa": [3123.599, 3123.299],
            "SOZ-12.P0_kPa": [6439.649, 6439.647],
            "SOZ-16.Pt_exp_kPa": [3571.454, 3571.494],
            "SOZ-19.h0_kJ_kg": [1261.979, 1261.999],
        },
    }
    (OUT_DIR / "processing_audit.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(audit, ensure_ascii=False, indent=2))
    for row in summary:
        print(row)


if __name__ == "__main__":
    main()
