"""Audit that the 18 deleted Test 19 rows were the same physical points."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal


ROOT = Path(r"D:\TRANSFORM_Codex\TRANSFORM")
DATABASE_CURRENT = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\data"
    r"\paper_critical_flow_experimental_database.csv"
)
DATABASE_BACKUP = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\data"
    r"\paper_critical_flow_experimental_database.backup_before_test19_exclusion_20261030_203434.csv"
)
HENRY_CURRENT = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\result\reprediction_20261028_tau2p25"
    r"\01_henry1970_original_predictions.csv"
)
HENRY_BACKUP = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\result\reprediction_20261028_tau2p25"
    r"\01_henry1970_original_predictions.backup_before_test19_exclusion_20261030_203434.csv"
)
M11 = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\result"
    r"\full_database_validation_p3_tau1p79_20261030"
    r"\ponset095_time_response_predictions.csv"
)
EXCLUSION_LIST = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\result"
    r"\full_database_validation_p3_tau1p79_20261030\four_model_figures"
    r"\test19_excluded_points_18.csv"
)
OUTPUT_DIR = ROOT / "analysis_outputs" / "test19_deletion_identity_audit_20261030"

TEXT_FIELDS = ["source", "geometry_id", "run_id", "inlet_state"]
NUMERIC_FIELDS = [
    "D_m",
    "L_m",
    "L_over_D",
    "P0_Pa",
    "T0_K",
    "h0_Jkg",
    "subcooling_K",
    "Pb_Pa",
    "G_exp_kgm2s",
    "Pc_exp_Pa",
    "K_entry",
    "epsilon_m",
]
ABS_TOLERANCE = {
    "D_m": 1e-12,
    "L_m": 1e-12,
    "L_over_D": 1e-10,
    "P0_Pa": 1e-6,
    "T0_K": 1e-9,
    "h0_Jkg": 1e-6,
    "subcooling_K": 1e-9,
    "Pb_Pa": 1e-6,
    "G_exp_kgm2s": 1e-8,
    "Pc_exp_Pa": 1e-6,
    "K_entry": 1e-12,
    "epsilon_m": 1e-15,
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def value_equal(left: object, right: object, field: str) -> tuple[bool, float | None]:
    if pd.isna(left) and pd.isna(right):
        return True, 0.0
    if pd.isna(left) or pd.isna(right):
        return False, None
    if field in NUMERIC_FIELDS:
        difference = abs(float(left) - float(right))
        passed = bool(
            np.isclose(
                float(left),
                float(right),
                rtol=1e-12,
                atol=ABS_TOLERANCE[field],
            )
        )
        return passed, difference
    return str(left) == str(right), None


def compare_sources(
    left: pd.DataFrame,
    right: pd.DataFrame,
    ids: list[str],
    left_name: str,
    right_name: str,
) -> list[dict[str, object]]:
    left_indexed = left.set_index("run_id", drop=False)
    right_indexed = right.set_index("run_id", drop=False)
    common_fields = [
        field
        for field in TEXT_FIELDS + NUMERIC_FIELDS
        if field in left.columns and field in right.columns
    ]
    rows: list[dict[str, object]] = []
    for run_id in ids:
        for field in common_fields:
            left_value = left_indexed.at[run_id, field]
            right_value = right_indexed.at[run_id, field]
            passed, difference = value_equal(left_value, right_value, field)
            rows.append(
                {
                    "run_id": run_id,
                    "comparison": f"{left_name}_vs_{right_name}",
                    "field": field,
                    "left_value": left_value,
                    "right_value": right_value,
                    "absolute_difference": difference,
                    "tolerance": ABS_TOLERANCE.get(field),
                    "passed": passed,
                }
            )
    return rows


def main() -> None:
    database_current = pd.read_csv(DATABASE_CURRENT)
    database_backup = pd.read_csv(DATABASE_BACKUP)
    henry_current = pd.read_csv(HENRY_CURRENT)
    henry_backup = pd.read_csv(HENRY_BACKUP)
    m11 = pd.read_csv(M11)
    exclusions = pd.read_csv(EXCLUSION_LIST)

    ids = sorted(exclusions["run_id"].astype(str).tolist())
    if len(ids) != 18 or len(set(ids)) != 18:
        raise RuntimeError("Exclusion list is not 18 unique run_id values")

    database_removed = set(database_backup["run_id"]) - set(database_current["run_id"])
    henry_removed = set(henry_backup["run_id"]) - set(henry_current["run_id"])
    expected_ids = set(ids)
    if database_removed != expected_ids:
        raise RuntimeError(
            f"Database removed set mismatch: extra={sorted(database_removed-expected_ids)}, "
            f"missing={sorted(expected_ids-database_removed)}"
        )
    if henry_removed != expected_ids:
        raise RuntimeError(
            f"Henry removed set mismatch: extra={sorted(henry_removed-expected_ids)}, "
            f"missing={sorted(expected_ids-henry_removed)}"
        )

    expected_database = database_backup.loc[
        ~database_backup["run_id"].isin(expected_ids)
    ].reset_index(drop=True)
    expected_henry = henry_backup.loc[
        ~henry_backup["run_id"].isin(expected_ids)
    ].reset_index(drop=True)
    assert_frame_equal(
        expected_database,
        database_current.reset_index(drop=True),
        check_dtype=False,
        check_exact=False,
        rtol=1e-12,
        atol=1e-12,
    )
    assert_frame_equal(
        expected_henry,
        henry_current.reset_index(drop=True),
        check_dtype=False,
        check_exact=False,
        rtol=1e-12,
        atol=1e-12,
    )

    sources = {
        "database_backup": database_backup,
        "henry_backup": henry_backup,
        "m11": m11,
        "exclusion_list": exclusions,
    }
    for name, frame in sources.items():
        matches = frame.loc[frame["run_id"].isin(expected_ids)]
        if len(matches) != 18 or set(matches["run_id"].astype(str)) != expected_ids:
            raise RuntimeError(f"{name} does not contain the exact 18 points")
        if "source" in matches and not matches["source"].eq("MARVIKEN").all():
            raise RuntimeError(f"{name} contains a non-Marviken point")
        if not matches["run_id"].str.startswith("Test19_").all():
            raise RuntimeError(f"{name} contains a non-Test19 point")

    comparisons: list[dict[str, object]] = []
    comparisons += compare_sources(
        database_backup, henry_backup, ids, "database_backup", "henry_backup"
    )
    comparisons += compare_sources(
        database_backup, m11, ids, "database_backup", "m11"
    )
    comparisons += compare_sources(
        database_backup, exclusions, ids, "database_backup", "exclusion_list"
    )
    detail = pd.DataFrame(comparisons)
    failed = detail.loc[~detail["passed"].astype(bool)]
    if not failed.empty:
        raise RuntimeError(
            "Point identity field mismatch: "
            + str(failed.head(20).to_dict("records"))
        )

    point_summary = (
        detail.groupby("run_id", as_index=False)
        .agg(
            comparisons_checked=("passed", "size"),
            comparisons_passed=("passed", "sum"),
            identity_pass=("passed", "all"),
        )
    )
    database_points = database_backup.loc[
        database_backup["run_id"].isin(expected_ids),
        [field for field in ["run_id"] + TEXT_FIELDS + NUMERIC_FIELDS if field in database_backup],
    ].copy()
    database_points = database_points.loc[:, ~database_points.columns.duplicated()]
    point_summary = point_summary.merge(database_points, on="run_id", validate="one_to_one")

    audit = {
        "overall_status": "PASS",
        "deleted_point_count": 18,
        "database_rows_before": int(len(database_backup)),
        "database_rows_after": int(len(database_current)),
        "henry_rows_before": int(len(henry_backup)),
        "henry_rows_after": int(len(henry_current)),
        "database_removed_ids_exact_match": database_removed == expected_ids,
        "henry_removed_ids_exact_match": henry_removed == expected_ids,
        "database_remaining_rows_unchanged": True,
        "henry_remaining_rows_unchanged": True,
        "point_identity_comparisons": int(len(detail)),
        "point_identity_failures": int(len(failed)),
        "fields_compared": sorted(detail["field"].unique().tolist()),
        "source_hashes": {
            "database_current": sha256(DATABASE_CURRENT),
            "database_backup": sha256(DATABASE_BACKUP),
            "henry_current": sha256(HENRY_CURRENT),
            "henry_backup": sha256(HENRY_BACKUP),
            "m11": sha256(M11),
            "exclusion_list": sha256(EXCLUSION_LIST),
        },
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    detail.to_csv(
        OUTPUT_DIR / "test19_deleted_18_field_comparison_audit.csv",
        index=False,
        encoding="utf-8-sig",
    )
    point_summary.to_csv(
        OUTPUT_DIR / "test19_deleted_18_point_identity_summary.csv",
        index=False,
        encoding="utf-8-sig",
    )
    (OUTPUT_DIR / "test19_deletion_identity_audit.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(audit, ensure_ascii=False, indent=2))
    print(point_summary.to_string(index=False))


if __name__ == "__main__":
    main()
