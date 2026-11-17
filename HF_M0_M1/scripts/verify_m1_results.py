"""Verify migration preservation, M1 status logic, and result arithmetic."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_ROW_COUNT = 1058
EXPECTED_M1_OK = 670
EXPECTED_M1_NOT_APPLICABLE = 388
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


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--m1",
        type=Path,
        default=PROJECT_ROOT / "results/M0_M1_all_points.csv",
        help="Pointwise M1 result file to verify.",
    )
    args = parser.parse_args()
    results = PROJECT_ROOT / "results"
    m0_path = results / "M0_all_points.csv"
    m1_path = args.m1
    zeta_path = results / "M1_geometry_zeta.csv"
    metrics_path = results / "M0_M1_metrics_by_geometry.csv"
    dependency_path = results / "M0_M1_dependency_metrics.csv"

    m0_rows = read_csv(m0_path)
    m1_rows = read_csv(m1_path)
    zeta_rows = read_csv(zeta_path)
    checks: dict[str, object] = {}
    checks["row_count_match"] = len(m0_rows) == len(m1_rows) == EXPECTED_ROW_COUNT
    checks["run_id_order_match"] = [r["run_id"] for r in m0_rows] == [r["run_id"] for r in m1_rows]
    present_run_ids = {row["run_id"] for row in m1_rows}
    checks["park_nonflashing_points_excluded"] = not (
        present_run_ids & PARK_NONFLASHING_EXCLUDED_RUN_IDS
    )
    checks["no_park_m0_critical_pressure_below_atmosphere"] = all(
        row["source"] != "PARK"
        or not row["Pc_M0_Pa"]
        or float(row["Pc_M0_Pa"]) >= 101325.0
        for row in m0_rows
    )
    m0_fields = list(m0_rows[0].keys())
    checks["m0_columns_preserved_exactly"] = all(
        all(before[field] == after[field] for field in m0_fields)
        for before, after in zip(m0_rows, m1_rows)
    )

    status_counts: dict[str, int] = {}
    for row in m1_rows:
        status_counts[row["M1_status"]] = status_counts.get(row["M1_status"], 0) + 1
    checks["status_counts"] = status_counts
    checks["all_applicable_succeeded"] = status_counts == {
        "OK": EXPECTED_M1_OK,
        "NOT_APPLICABLE_THIS_STAGE": EXPECTED_M1_NOT_APPLICABLE,
    }

    ok_rows = [row for row in m1_rows if row["M1_status"] == "OK"]
    checks["all_ok_states_physical"] = all(
        0.0 < float(row["Pc_M1_Pa"]) < float(row["P0_Pa"])
        and float(row["G_M1_kgm2s"]) > 0.0
        and math.isfinite(float(row["xeq_M1"]))
        and 0.0 < float(row["N_M1"]) <= 1.0
        for row in ok_rows
    )
    max_g_error_difference = max(
        abs(
            float(row["G_error_M1_pct"])
            - 100.0
            * (float(row["G_M1_kgm2s"]) - float(row["G_exp_kgm2s"]))
            / float(row["G_exp_kgm2s"])
        )
        for row in ok_rows
    )
    checks["max_G_error_recalculation_difference_pct"] = max_g_error_difference
    checks["G_error_formula_verified"] = max_g_error_difference < 1e-10

    non_applicable = [
        row for row in m1_rows if row["M1_status"] == "NOT_APPLICABLE_THIS_STAGE"
    ]
    checks["non_applicable_outputs_blank"] = all(
        not row["G_M1_kgm2s"] and not row["Pc_M1_Pa"] and not row["fitted_zeta_h"]
        for row in non_applicable
    )

    zeta_map = {row["geometry_id"]: row["zeta_h"] for row in zeta_rows}
    checks["zeta_geometry_count"] = len(zeta_map)
    checks["one_zeta_per_geometry"] = all(
        len({row["fitted_zeta_h"] for row in ok_rows if row["geometry_id"] == geometry_id}) == 1
        for geometry_id in zeta_map
    )
    checks["zeta_matches_fit_table"] = all(
        all(row["fitted_zeta_h"] == zeta for row in ok_rows if row["geometry_id"] == geometry_id)
        for geometry_id, zeta in zeta_map.items()
    )
    checks["fit_status_all_ok"] = all(row["fit_status"] == "OK" for row in zeta_rows)
    checks["fit_flags_all_clear"] = all(not row["fit_flag"] for row in zeta_rows)

    required_outputs = [m1_path, zeta_path, metrics_path, dependency_path, results / "M0_M1_summary.md"]
    checks["required_outputs_present"] = all(path.is_file() and path.stat().st_size > 0 for path in required_outputs)
    checks["output_sha256"] = {path.name: sha256(path) for path in required_outputs}

    boolean_checks = [value for value in checks.values() if isinstance(value, bool)]
    report = {
        "overall_status": "PASS" if all(boolean_checks) else "FAIL",
        "checks": checks,
        "notes": [
            "M1 results are in-sample geometry-level calibration outputs.",
            "Marviken time rows are correlated and are not independent experiments.",
            "Kim 2015 Fig. 5 raw-only points remain excluded from M1.",
            "The 29 Park nonflashing/low-pressure points are archived separately and excluded from HF training and validation.",
        ],
    }
    output = results / "M1_validation.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["overall_status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
