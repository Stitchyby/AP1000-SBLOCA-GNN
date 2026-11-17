"""Migrate Sozzi and Marviken tables to the project atmospheric-Pb assumption.

This is a metadata-only migration. It asserts that every non-backpressure
calculation field is unchanged and that all existing inferred critical
pressures remain above 101325 Pa.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


ATMOSPHERIC_BACKPRESSURE_PA = "101325.0"
SOURCES = {"SOZZI_SUTHERLAND", "MARVIKEN"}
SOZZI_BASIS = "STANDARD_ATMOSPHERE_SOZZI_LITERATURE_SUPPORTED"
MARVIKEN_BASIS = "STANDARD_ATMOSPHERE_MARVIKEN_UNIFICATION_ASSUMPTION"


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def write_csv(path: Path, fields: list[str], rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def insert_after(fields: list[str], existing: str, added: str) -> list[str]:
    if added in fields:
        return fields
    result = list(fields)
    result.insert(result.index(existing) + 1, added)
    return result


def basis(source: str) -> str:
    return SOZZI_BASIS if source == "SOZZI_SUTHERLAND" else MARVIKEN_BASIS


def append_note(existing: str, note: str) -> str:
    parts = [item.strip() for item in existing.split(";") if item.strip()]
    if note not in parts:
        parts.append(note)
    return "; ".join(parts)


def remove_flag(existing: str, removed: str) -> str:
    return "; ".join(
        item.strip() for item in existing.split(";")
        if item.strip() and item.strip() != removed
    )


def assert_only_allowed_changes(
    before: list[dict[str, str]],
    after: list[dict[str, str]],
    *,
    allowed: set[str],
    label: str,
) -> None:
    if len(before) != len(after):
        raise AssertionError(f"{label}: row count changed")
    for index, (old, new) in enumerate(zip(before, after, strict=True), start=2):
        for field, value in old.items():
            if field not in allowed and new.get(field, "") != value:
                raise AssertionError(f"{label}: unexpected change in row {index}, field {field}")


def migrate_master(path: Path) -> int:
    fields, rows = read_csv(path)
    before = [dict(row) for row in rows]
    count = 0
    for row in rows:
        source = row["source"]
        if source not in SOURCES:
            continue
        row["Pb_Pa"] = ATMOSPHERIC_BACKPRESSURE_PA
        note = (
            "PBACK_ASSUMED_101325_PA; SOZZI_LITERATURE_DISCHARGE_TO_ATMOSPHERE"
            if source == "SOZZI_SUTHERLAND"
            else "PBACK_ASSUMED_101325_PA_FOR_UNIFICATION; MARVIKEN_ACTUAL_CONTAINMENT_BACKPRESSURE_TIME_DEPENDENT"
        )
        for item in note.split("; "):
            row["source_warning"] = append_note(row.get("source_warning", ""), item)
        count += 1
    assert_only_allowed_changes(
        before, rows, allowed={"Pb_Pa", "source_warning"}, label="critical_flow_master"
    )
    write_csv(path, fields, rows)
    return count


def migrate_m2h1r(path: Path) -> int:
    fields, rows = read_csv(path)
    fields = insert_after(fields, "Pb_M2H1R_Pa", "Pb_basis_M2H1R")
    before = [dict(row) for row in rows]
    count = 0
    for row in rows:
        source = row["source"]
        if source not in SOURCES:
            row["Pb_basis_M2H1R"] = (
                "STANDARD_ATMOSPHERE_PARK_MODEL_ASSUMPTION"
                if source == "PARK" and row.get("Pb_M2H1R_Pa")
                else row.get("Pb_basis_M2H1R", "")
            )
            continue
        row["Pb_Pa"] = ATMOSPHERIC_BACKPRESSURE_PA
        row["Pb_M2H1R_Pa"] = ATMOSPHERIC_BACKPRESSURE_PA
        row["Pb_basis_M2H1R"] = basis(source)
        note = (
            "PBACK_ASSUMED_101325_PA; SOZZI_LITERATURE_DISCHARGE_TO_ATMOSPHERE"
            if source == "SOZZI_SUTHERLAND"
            else "PBACK_ASSUMED_101325_PA_FOR_UNIFICATION; MARVIKEN_ACTUAL_CONTAINMENT_BACKPRESSURE_TIME_DEPENDENT"
        )
        for item in note.split("; "):
            row["source_warning"] = append_note(row.get("source_warning", ""), item)
        count += 1
    assert_only_allowed_changes(
        before,
        rows,
        allowed={"Pb_Pa", "Pb_M2H1R_Pa", "Pb_basis_M2H1R", "source_warning"},
        label="M2H1R_all_points",
    )
    write_csv(path, fields, rows)
    return count


def migrate_m2d1(path: Path) -> tuple[int, float, float]:
    fields, rows = read_csv(path)
    fields = insert_after(fields, "Pb_available", "Pb_basis")
    before = [dict(row) for row in rows]
    count = 0
    min_pc_n = float("inf")
    min_pc_zeta = float("inf")
    for row in rows:
        source = row["source"]
        if source not in SOURCES:
            row.setdefault("Pb_basis", "STANDARD_ATMOSPHERE_PARK_MODEL_ASSUMPTION")
            continue
        min_pc_n = min(min_pc_n, float(row["Pc_N_required"]))
        min_pc_zeta = min(min_pc_zeta, float(row["Pc_zeta_required"]))
        row["Pb_Pa"] = ATMOSPHERIC_BACKPRESSURE_PA
        row["Pb_available"] = "TRUE"
        row["Pb_basis"] = basis(source)
        row["Pc_N_lower_bound"] = ATMOSPHERIC_BACKPRESSURE_PA
        row["Pc_N_lower_bound_source"] = basis(source)
        row["Pc_zeta_lower_bound"] = ATMOSPHERIC_BACKPRESSURE_PA
        row["Pc_zeta_lower_bound_source"] = basis(source)
        row["N_inversion_flag"] = remove_flag(
            row.get("N_inversion_flag", ""),
            "BACKPRESSURE_UNAVAILABLE_USED_MODEL_PRESSURE_FLOOR",
        )
        row["zeta_inversion_flag"] = remove_flag(
            row.get("zeta_inversion_flag", ""),
            "BACKPRESSURE_UNAVAILABLE_USED_MODEL_PRESSURE_FLOOR",
        )
        count += 1
    if min_pc_n <= float(ATMOSPHERIC_BACKPRESSURE_PA):
        raise AssertionError("an existing Pc_N_required is not above atmospheric pressure")
    if min_pc_zeta <= float(ATMOSPHERIC_BACKPRESSURE_PA):
        raise AssertionError("an existing Pc_zeta_required is not above atmospheric pressure")
    assert_only_allowed_changes(
        before,
        rows,
        allowed={
            "Pb_Pa", "Pb_available", "Pb_basis",
            "Pc_N_lower_bound", "Pc_N_lower_bound_source", "N_inversion_flag",
            "Pc_zeta_lower_bound", "Pc_zeta_lower_bound_source", "zeta_inversion_flag",
        },
        label="M2D1_diagnostics_all_points",
    )
    write_csv(path, fields, rows)
    return count, min_pc_n, min_pc_zeta


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, required=True)
    args = parser.parse_args()
    root = args.project_root
    master_count = migrate_master(root / "data/critical_flow_master.csv")
    m2h1r_count = migrate_m2h1r(root / "results/m2_h1r/M2H1R_all_points.csv")
    m2d1_count, min_pc_n, min_pc_zeta = migrate_m2d1(
        root / "results/m2_d1/M2D1_diagnostics_all_points.csv"
    )
    report = {
        "overall_status": "PASS",
        "migration_type": "BACKPRESSURE_METADATA_ONLY_NO_HF_RERUN",
        "assumed_backpressure_Pa": float(ATMOSPHERIC_BACKPRESSURE_PA),
        "updated_rows": {
            "critical_flow_master": master_count,
            "M2H1R_all_points": m2h1r_count,
            "M2D1_diagnostics_all_points": m2d1_count,
        },
        "minimum_existing_inferred_pressure_Pa": {
            "Pc_N_required_Sozzi_Marviken": min_pc_n,
            "Pc_zeta_required_Sozzi_Marviken": min_pc_zeta,
        },
        "calculation_columns_unchanged": True,
        "notes": [
            "Sozzi: standard atmosphere is supported by later literature describing discharge to atmosphere.",
            "Marviken: standard atmosphere is a project unification assumption, not a pointwise measurement; actual containment pressure was time-dependent.",
            "All existing inferred critical pressures remain above the new lower bound, so HF and M2-D1 numerical results are unchanged.",
        ],
    }
    output = root / "results/m2_d1/BACKPRESSURE_migration_validation.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
