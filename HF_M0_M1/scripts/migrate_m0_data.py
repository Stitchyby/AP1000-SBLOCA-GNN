"""Migrate existing HF1971 predictions into the M0 master database.

This script deliberately does not call an HF solver.  Existing Park, Sozzi
Table A-1, and Marviken nozzle predictions are copied and normalized.  The
user-digitized Sozzi/Kim Fig. 5 points are included as raw-only records with
an explicit missing-prediction status; no prediction is fabricated.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from typing import Iterable


MASTER_FIELDS = [
    "source",
    "source_dataset",
    "geometry_id",
    "run_id",
    "D_m",
    "L_m",
    "L_over_D",
    "P0_Pa",
    "T0_K",
    "h0_Jkg",
    "x0_reported",
    "subcooling_K",
    "Pb_Pa",
    "G_exp_kgm2s",
    "Pc_exp_Pa",
    "Pc_exp_available",
    "inlet_state",
    "data_grade",
    "m1_applicable",
    "m1_fit_default",
    "data_provenance",
    "input_mode",
    "source_file",
    "source_warning",
]

M0_FIELDS = MASTER_FIELDS + [
    "Pc_M0_Pa",
    "G_M0_kgm2s",
    "xeq_M0",
    "N_M0",
    "eta_M0",
    "residual_M0",
    "root_count",
    "iterations",
    "G_error_M0_pct",
    "Pc_error_M0_pct",
    "M0_status",
    "M0_warning",
]


# Park runs that were identified as nonflashing/backpressure-controlled because
# the M1 HF solution places their critical pressure below standard atmosphere.
# They remain preserved in data/excluded/Park_29_nonflashing_excluded.xlsx but
# must not re-enter the HF fitting or validation database on regeneration.
PARK_NONFLASHING_EXCLUDED_RUN_IDS = {
    "PARK_RUN_009", "PARK_RUN_010", "PARK_RUN_019", "PARK_RUN_020",
    "PARK_RUN_021", "PARK_RUN_029", "PARK_RUN_030", "PARK_RUN_031",
    "PARK_RUN_032", "PARK_RUN_042", "PARK_RUN_043", "PARK_RUN_044",
    "PARK_RUN_053", "PARK_RUN_062", "PARK_RUN_063", "PARK_RUN_073",
    "PARK_RUN_080", "PARK_RUN_088", "PARK_RUN_089", "PARK_RUN_090",
    "PARK_RUN_091", "PARK_RUN_092", "PARK_RUN_102", "PARK_RUN_103",
    "PARK_RUN_116", "PARK_RUN_117", "PARK_RUN_126", "PARK_RUN_134",
    "PARK_RUN_135",
}


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _write_csv(path: Path, fields: list[str], rows: Iterable[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _num(value: str | float | int | None) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    result = float(value)
    return result if math.isfinite(result) else None


def _scaled(value: str | float | int | None, factor: float) -> float | str:
    number = _num(value)
    return "" if number is None else number * factor


def _text(*parts: object) -> str:
    return "; ".join(str(part).strip() for part in parts if str(part).strip())


def _token_mm(metres: str | float) -> str:
    value = float(metres) * 1000.0
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.6f}".rstrip("0").rstrip(".")


def _park_rows(path: Path) -> list[dict[str, object]]:
    output: list[dict[str, object]] = []
    for row in _read_csv(path):
        geometry_id = f"PARK_D{row['D_mm']}_L{row['L_mm'].rstrip('0').rstrip('.')}"
        common: dict[str, object] = {
            "source": "PARK",
            "source_dataset": "Park steady critical-flow table screenshots",
            "geometry_id": geometry_id,
            "run_id": f"PARK_RUN_{int(float(row['run_no'])):03d}",
            "D_m": row["D_m"],
            "L_m": row["L_m"],
            "L_over_D": row["L_over_D"],
            "P0_Pa": row["P0_Pa"],
            "T0_K": row["T0_K"],
            "h0_Jkg": row["h0_J_kg"],
            "x0_reported": "",
            "subcooling_K": row["subcooling_K"],
            "Pb_Pa": "",
            "G_exp_kgm2s": row["G_exp_kg_m2_s"],
            "Pc_exp_Pa": "",
            "Pc_exp_available": "FALSE",
            "inlet_state": row["state_group"],
            "data_grade": "PRIMARY_TRANSCRIBED",
            "m1_applicable": "TRUE",
            "m1_fit_default": "TRUE",
            "data_provenance": "Direct transcription of user-supplied Park tables",
            "input_mode": row["HF_input_mode"],
            "source_file": "AP1000_test/HF_validation/Park_nozzle_validation/results/park_nozzle_predictions.csv",
            "source_warning": _text(row["transcription_note"], row["model_scope_note"]),
            "Pc_M0_Pa": _scaled(row["nozzle_Pt_MPa"], 1e6),
            "G_M0_kgm2s": row["G_pred_nozzle_kg_m2_s"],
            "xeq_M0": row["nozzle_x_eq_t"],
            "N_M0": row["nozzle_N"],
            "eta_M0": row["nozzle_eta_c"],
            "residual_M0": "",
            "root_count": "",
            "iterations": "",
            "G_error_M0_pct": row["nozzle_error_pct"],
            "Pc_error_M0_pct": "",
            "M0_status": row["nozzle_status"],
            "M0_warning": _text(row["nozzle_failure"], row["nozzle_warnings"]),
        }
        output.append(common)
    return output


def _sozzi_table_rows(path: Path) -> list[dict[str, object]]:
    output: list[dict[str, object]] = []
    for row in _read_csv(path):
        liquid = row["HF_branch"] in {"subcooled_liquid", "saturated_liquid"}
        common: dict[str, object] = {
            "source": "SOZZI_SUTHERLAND",
            "source_dataset": "Sozzi-Sutherland Table A-1 Nozzle 3",
            "geometry_id": "SOZZI_NOZZLE3_D12.7_L512.7",
            "run_id": row["point_id"],
            "D_m": row["D_m"],
            "L_m": row["L_m"],
            "L_over_D": row["L_over_D"],
            "P0_Pa": row["P0_Pa"],
            "T0_K": "",
            "h0_Jkg": row["h0_J_kg"],
            "x0_reported": row["x0_reported"],
            "subcooling_K": "",
            "Pb_Pa": "",
            "G_exp_kgm2s": row["G_exp_kg_m2_s"],
            "Pc_exp_Pa": _scaled(row["Pt_exp_kPa"], 1e3),
            "Pc_exp_available": "TRUE",
            "inlet_state": row["state_group"],
            "data_grade": "PRIMARY_TRANSCRIBED",
            "m1_applicable": "TRUE" if liquid else "FALSE",
            "m1_fit_default": "TRUE" if liquid else "FALSE",
            "data_provenance": "Direct transcription of Sozzi-Sutherland Table A-1 image",
            "input_mode": row["HF_input_mode"],
            "source_file": "AP1000_test/HF_validation/Sozzi_Sutherland_nozzle_validation/results/sozzi_nozzle_predictions.csv",
            "source_warning": _text(row["input_assumption_note"], row["model_scope_note"]),
            "Pc_M0_Pa": _scaled(row["Pt_pred_MPa"], 1e6),
            "G_M0_kgm2s": row["G_pred_nozzle_kg_m2_s"],
            "xeq_M0": row["nozzle_x_eq_t"],
            "N_M0": row["nozzle_N"],
            "eta_M0": row["nozzle_eta_c"],
            "residual_M0": row["nozzle_residual"],
            "root_count": "",
            "iterations": row["nozzle_iterations"],
            "G_error_M0_pct": row["G_error_pct"],
            "Pc_error_M0_pct": row["Pt_error_pct"],
            "M0_status": row["nozzle_status"],
            "M0_warning": _text(row["nozzle_failure"], row["nozzle_warnings"]),
        }
        output.append(common)
    return output


def _marviken_rows(path: Path) -> list[dict[str, object]]:
    output: list[dict[str, object]] = []
    for row in _read_csv(path):
        liquid = "LIQUID" in row["state_group"]
        clean = not row["validation_caution"].strip()
        primary = row["validation_tier"].strip().upper() == "PRIMARY"
        geometry_id = (
            f"MARVIKEN_D{_token_mm(row['D_m'])}_L{_token_mm(row['L_m'])}"
        )
        common: dict[str, object] = {
            "source": "MARVIKEN",
            "source_dataset": "Marviken uniform nozzle-inlet time-series database",
            "geometry_id": geometry_id,
            "run_id": f"{row['test_id']}_POINT_{int(float(row['master_point_id'])):04d}",
            "D_m": row["D_m"],
            "L_m": row["L_m"],
            "L_over_D": row["L_over_D"],
            "P0_Pa": row["P0_Pa"],
            "T0_K": row["T0_K"],
            "h0_Jkg": row["h0_J_kg"],
            "x0_reported": row["xu_from_P_rho"],
            "subcooling_K": row["T_sat_minus_T0_K"],
            "Pb_Pa": "",
            "G_exp_kgm2s": row["G_exp_kg_m2_s"],
            "Pc_exp_Pa": "",
            "Pc_exp_available": "FALSE",
            "inlet_state": row["state_group"],
            "data_grade": row["validation_tier"],
            "m1_applicable": "TRUE" if liquid else "FALSE",
            "m1_fit_default": "TRUE" if liquid and primary and clean else "FALSE",
            "data_provenance": "NUREG/CR-2671 figure digitization and aligned nozzle-inlet time series",
            "input_mode": row["input_mode"],
            "source_file": "AP1000_test/HF_validation/HF1971_Marviken_short_tube_screen/results/all_states_point_predictions.csv",
            "source_warning": _text(
                row["validation_caution"],
                "TIME_ROWS_WITHIN_A_TEST_ARE_CORRELATED",
                "M0_USES_IDEAL_NOZZLE_COLUMN",
            ),
            "Pc_M0_Pa": _scaled(row["nozzle_Pt_MPa"], 1e6),
            "G_M0_kgm2s": row["G_pred_nozzle_kg_m2_s"],
            "xeq_M0": row["nozzle_x_eq_t"],
            "N_M0": row["nozzle_N"],
            "eta_M0": row["nozzle_eta_c"],
            "residual_M0": "",
            "root_count": "",
            "iterations": "",
            "G_error_M0_pct": row["nozzle_error_pct"],
            "Pc_error_M0_pct": "",
            "M0_status": row["nozzle_status"],
            "M0_warning": _text(row["nozzle_failure"], row["nozzle_warnings"]),
        }
        output.append(common)
    return output


def _sozzi_fig5_rows(path: Path) -> list[dict[str, object]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle))
    groups = [rows[0][i].strip() for i in range(0, len(rows[0]), 2)]
    output: list[dict[str, object]] = []
    for group_index, group in enumerate(groups):
        ld = float(group.removeprefix("LD"))
        point_number = 0
        for row in rows[2:]:
            xcol = 2 * group_index
            ycol = xcol + 1
            if ycol >= len(row) or not row[xcol].strip() or not row[ycol].strip():
                continue
            point_number += 1
            common: dict[str, object] = {
                "source": "SOZZI_SUTHERLAND",
                "source_dataset": "Kim 2015 Fig. 5 replot, user digitization",
                "geometry_id": f"SOZZI_NOZZLE2_D12.7_LD{ld:g}",
                "run_id": f"SOZ_FIG5_LD{ld:g}_{point_number:03d}",
                "D_m": 0.0127,
                "L_m": 0.0127 * ld,
                "L_over_D": ld,
                "P0_Pa": 6.56e6,
                "T0_K": "",
                "h0_Jkg": float(row[xcol]),
                "x0_reported": "",
                "subcooling_K": "",
                "Pb_Pa": "",
                "G_exp_kgm2s": float(row[ycol]),
                "Pc_exp_Pa": "",
                "Pc_exp_available": "FALSE",
                "inlet_state": "LIQUID_BRANCH_CANDIDATE_UNVERIFIED",
                "data_grade": "DIGITIZED_REVIEW",
                "m1_applicable": "FALSE",
                "m1_fit_default": "FALSE",
                "data_provenance": "Secondary plot digitization; P0 is nominal and pointwise uncertainty is unavailable",
                "input_mode": "P0_NOMINAL_H0_DIGITIZED",
                "source_file": "HF/Sozzi数据点/Sozzi数据点.csv",
                "source_warning": "P0_EXACT_UNKNOWN; MEASUREMENT_UNCERTAINTY_UNKNOWN; REVIEW_BEFORE_MODEL_FIT",
                "Pc_M0_Pa": "",
                "G_M0_kgm2s": "",
                "xeq_M0": "",
                "N_M0": "",
                "eta_M0": "",
                "residual_M0": "",
                "root_count": "",
                "iterations": "",
                "G_error_M0_pct": "",
                "Pc_error_M0_pct": "",
                "M0_status": "NOT_AVAILABLE_RAW_ONLY",
                "M0_warning": "Not recomputed during migration by user request",
            }
            output.append(common)
    return output


def migrate(source_root: Path, fig5_csv: Path, project_root: Path) -> dict[str, object]:
    sources = {
        "park": source_root / "AP1000_test/HF_validation/Park_nozzle_validation/results/park_nozzle_predictions.csv",
        "sozzi_table": source_root / "AP1000_test/HF_validation/Sozzi_Sutherland_nozzle_validation/results/sozzi_nozzle_predictions.csv",
        "marviken": source_root / "AP1000_test/HF_validation/HF1971_Marviken_short_tube_screen/results/all_states_point_predictions.csv",
        "sozzi_fig5": fig5_csv,
    }
    missing = [str(path) for path in sources.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError("Missing migration sources: " + ", ".join(missing))

    rows = (
        _park_rows(sources["park"])
        + _sozzi_table_rows(sources["sozzi_table"])
        + _marviken_rows(sources["marviken"])
        + _sozzi_fig5_rows(sources["sozzi_fig5"])
    )
    excluded_rows = [
        row for row in rows
        if str(row["run_id"]) in PARK_NONFLASHING_EXCLUDED_RUN_IDS
    ]
    excluded_ids_found = {str(row["run_id"]) for row in excluded_rows}
    if excluded_ids_found != PARK_NONFLASHING_EXCLUDED_RUN_IDS:
        missing_ids = sorted(PARK_NONFLASHING_EXCLUDED_RUN_IDS - excluded_ids_found)
        raise ValueError(
            "Park nonflashing exclusion list is incomplete; missing: "
            + ", ".join(missing_ids)
        )
    rows = [
        row for row in rows
        if str(row["run_id"]) not in PARK_NONFLASHING_EXCLUDED_RUN_IDS
    ]
    run_ids = [str(row["run_id"]) for row in rows]
    if len(run_ids) != len(set(run_ids)):
        raise ValueError("run_id values are not unique")

    master_path = project_root / "data/critical_flow_master.csv"
    m0_path = project_root / "results/M0_all_points.csv"
    _write_csv(master_path, MASTER_FIELDS, rows)
    _write_csv(m0_path, M0_FIELDS, rows)

    source_counts: dict[str, int] = {}
    status_counts: dict[str, int] = {}
    for row in rows:
        source_counts[str(row["source_dataset"])] = source_counts.get(str(row["source_dataset"]), 0) + 1
        status_counts[str(row["M0_status"])] = status_counts.get(str(row["M0_status"]), 0) + 1
    metadata = {
        "operation": "data migration only; no HF solver executed",
        "row_count": len(rows),
        "source_counts": source_counts,
        "M0_status_counts": status_counts,
        "m1_applicable_rows": sum(row["m1_applicable"] == "TRUE" for row in rows),
        "m1_default_fit_rows": sum(row["m1_fit_default"] == "TRUE" for row in rows),
        "excluded_from_hf": {
            "count": len(excluded_rows),
            "rule": "PARK rows with M1 critical pressure below 101325 Pa",
            "run_ids": sorted(PARK_NONFLASHING_EXCLUDED_RUN_IDS),
            "archive": "data/excluded/Park_29_nonflashing_excluded.xlsx",
            "future_use": "hydraulic-loss calibration and nonflashing/backpressure analysis only",
        },
        "source_sha256": {name: _sha256(path) for name, path in sources.items()},
        "outputs": {
            "critical_flow_master.csv": _sha256(master_path),
            "M0_all_points.csv": _sha256(m0_path),
        },
    }
    metadata_path = project_root / "results/M0_migration_metadata.json"
    metadata_path.write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return metadata


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    default_source_root = project_root.parents[0]
    default_fig5 = default_source_root.parent / "HF/Sozzi数据点/Sozzi数据点.csv"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=default_source_root)
    parser.add_argument("--fig5-csv", type=Path, default=default_fig5)
    args = parser.parse_args()
    metadata = migrate(args.source_root.resolve(), args.fig5_csv.resolve(), project_root)
    print(json.dumps(metadata, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
