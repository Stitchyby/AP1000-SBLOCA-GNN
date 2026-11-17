"""Patch M2-D1 only for the final Marviken unstable-K policy."""

from __future__ import annotations

import json

from HF_M0_M1.scripts._common import PROJECT_ROOT, read_csv, write_csv
from HF_M0_M1.scripts.run_m2_d1 import OUTPUT_FIELDS, _diagnose_row


M2H1R = PROJECT_ROOT / "results" / "m2_h1r" / "M2H1R_all_points.csv"
ROOT = PROJECT_ROOT / "results" / "m2_d1"
DIAGNOSTICS = ROOT / "M2D1_diagnostics_all_points.csv"
VALIDATION = ROOT / "MARVIKEN_window_K_patch_validation.json"
ROLE_TARGETS = {"MARVIKEN_D300_L290", "MARVIKEN_D500_L166"}
NUMERIC_TARGET = "MARVIKEN_D500_L166"


def main() -> None:
    baseline = {
        row["run_id"]: row for row in read_csv(M2H1R)
        if row["M2H1R_status"] == "OK"
    }
    rows = read_csv(DIAGNOSTICS)
    original_by_run = {row["run_id"]: row for row in rows}
    output: list[dict[str, object]] = []
    recomputed = 0
    role_changes = 0
    for row in rows:
        source = baseline[row["run_id"]]
        geometry = row["geometry_id"]
        if geometry == NUMERIC_TARGET:
            updated = _diagnose_row(source)
            recomputed += 1
        else:
            updated = dict(row)
            if geometry in ROLE_TARGETS:
                updated["diagnostic_role"] = source["evaluation_role"]
        if row["diagnostic_role"] != updated["diagnostic_role"]:
            role_changes += 1
        output.append(updated)

    if recomputed != 27:
        raise RuntimeError(f"Expected 27 recomputed rows, found {recomputed}")
    unchanged = all(
        output[index] == original_by_run[row["run_id"]]
        for index, row in enumerate(rows)
        if row["geometry_id"] not in ROLE_TARGETS
    )
    if not unchanged:
        raise RuntimeError("A non-target M2-D1 row changed")
    write_csv(DIAGNOSTICS, OUTPUT_FIELDS, output)
    prediction = sum(row["diagnostic_role"] == "PREDICTION" for row in output)
    calibration = sum(row["diagnostic_role"] == "CALIBRATION" for row in output)
    report = {
        "patch_method": "RECOMPUTE_D500_L166_AND_UPDATE_TARGET_ROLES_ONLY",
        "numerically_recomputed_rows": recomputed,
        "evaluation_role_changes_from_input_table": role_changes,
        "non_target_rows_unchanged": unchanged,
        "prediction_rows": prediction,
        "calibration_rows": calibration,
    }
    VALIDATION.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
