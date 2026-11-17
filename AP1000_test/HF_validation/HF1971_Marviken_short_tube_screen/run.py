"""Screen Marviken states and compare them with the unchanged HF1971 solver.

This is a prediction/diagnostic exercise, not parameter fitting.  The
published Marviken nozzles have rounded inlets, while HF1971 Eq. (47) assumes
a sharp-edged orifice/short tube; results from that branch are extrapolations.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT / "Resources" / "python"))

from hf1971_original import HF1971Solver  # noqa: E402


SOURCE_DIR = (
    PROJECT_ROOT / "AP1000_test" / "HF_validation"
    / "Marviken_uniform_dataset"
)
PUBLISHED = SOURCE_DIR / "marviken_HF_validation_dataset.csv"
PREVIOUSLY_EXCLUDED = SOURCE_DIR / "marviken_excluded_uncertain_rows.csv"
SOLVER_FILE = PROJECT_ROOT / "Resources" / "python" / "hf1971_original" / "solver.py"
RESULTS = Path(__file__).resolve().parent / "results"

# NUREG/CR-2671 (MXC-301), Table 8:3, PDF p. 90: maximum *saturated*
# universal stagnation quality. A zero means the report lists no positive
# saturated quality for that test; None means no saturated data are listed.
OFFICIAL_SATURATED_X_MAX = {
    "Test6": 6.0e-4,
    "Test7": 8.0e-4,
    "Test12": 15.0e-4,
    "Test13": None,
    "Test14": 0.0,
    "Test19": 0.0,
    "Test23": 60.0e-4,
    "Test24": 29.4e-4,
    "Test25": 0.0,
    "Test26": 0.0,
    "Test27": None,
}
# These tests meet the nominal nozzle-inlet P/rho two-phase test, but the
# report provides no positive saturated-x maximum (Test13/27) or rounds it
# to zero (Test14). Keep them identifiable as exploratory, not report-backed.
EXPLORATORY_NO_POSITIVE_REPORT_X = {"Test13", "Test14", "Test27"}
# This is a sensitivity split for quality inferred from digitized density,
# NOT an HF1971 physical applicability threshold.
NEAR_ZERO_X_CUTOFF = 1.0e-4
PA_PER_MPA = 1.0e6
MATCH_PRESSURE_TOL_MPA = 0.2
MATCH_QUALITY_TOL = 1.0e-4


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path: Path, rows: list[dict[str, object]], columns: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def selection_reason(row: dict[str, str]) -> str:
    test_id = row["test_id"]
    accepted_review_test12 = (
        test_id == "Test12"
        and row["validation_tier"] == "REVIEW"
        and row["validation_caution"] == "TABLE_8_3_OSCILLATORY_SATURATED_FLOW"
    )
    accepted_review_test24 = (
        test_id == "Test24"
        and row["validation_tier"] == "REVIEW"
        and not row["validation_caution"]
    )
    accepted_hold_test13 = (
        test_id == "Test13"
        and row["validation_tier"] == "HOLD"
        and row["validation_caution"] == "TABLE_8_3_NO_SATURATED_DATA"
    )
    if (row["validation_tier"] != "PRIMARY" and not accepted_review_test12
            and not accepted_review_test24 and not accepted_hold_test13):
        return "SOURCE_REVIEW_OR_HOLD"
    maximum = OFFICIAL_SATURATED_X_MAX.get(test_id)
    if (maximum is None or maximum <= 0) and test_id not in EXPLORATORY_NO_POSITIVE_REPORT_X:
        return "NO_OFFICIAL_POSITIVE_SATURATED_QUALITY"
    if row["regime"] != "SATURATED":
        return "NOT_OFFICIAL_SATURATED_PERIOD"
    if row["thermo_region"] != "EQUILIBRIUM_TWO_PHASE":
        return "NOT_TWO_PHASE_FROM_NOZZLE_INLET_P_RHO"
    x0 = float(row["xu"])
    if not math.isfinite(x0) or not 0 < x0 < 1:
        return "NOT_POSITIVE_TWO_PHASE_QUALITY"
    if maximum is not None and maximum > 0 and x0 > maximum:
        return "ABOVE_TABLE_8_3_SATURATED_X_MAX"
    diameter = float(row["D_m"])
    length = float(row["L_m"])
    if not 0 < length / diameter <= 4:
        return "NOT_MARVIKEN_SHORT_PIPE_LD_LE_4"
    if not float(row["P0_Pa"]) > 0 or not float(row["G_exp_kg_m2_s"]) > 0:
        return "INVALID_PRESSURE_OR_MEASURED_FLUX"
    if accepted_hold_test13:
        return "SELECTED_TEST13_HOLD_EXPLORATORY"
    if test_id == "Test14":
        return "SELECTED_TEST14_REPORT_X_MAX_ZERO_EXPLORATORY"
    if accepted_review_test24:
        return "SELECTED_TEST24_REVIEW_EXPLORATORY"
    if test_id == "Test27":
        return "SELECTED_TEST27_NO_TABLE_8_3_EXPLORATORY"
    return "SELECTED_TEST12_REVIEW_ACCEPTED" if accepted_review_test12 else "SELECTED_PRIMARY"


def summarize(rows: list[dict[str, object]], group_fields: list[str],
              sample: str, initial_by_test: dict[str, dict[str, float]]) -> list[dict[str, object]]:
    groups: dict[tuple[object, ...], list[dict[str, object]]] = {}
    for row in rows:
        if row["status"] != "OK":
            continue
        if sample == "main_x_ge_1e-4" and row["quality_sensitivity_tier"] != "MAIN":
            continue
        key = tuple(row[field] for field in group_fields)
        groups.setdefault(key, []).append(row)
    output = []
    for key, group in sorted(groups.items()):
        errors = [float(row["short_tube_error_pct"]) for row in group]
        nozzle_errors = [float(row["ideal_nozzle_error_pct"]) for row in group]
        item: dict[str, object] = dict(zip(group_fields, key))
        earliest_selected = min(group, key=lambda row: float(row["time_s"]))
        initial = initial_by_test[group[0]["test_id"]] if "test_id" in group_fields else None
        item.update({
            "sample": sample,
            "n_points": len(group),
            "n_distinct_tests": len({row["test_id"] for row in group}),
            "time_min_s": min(float(row["time_s"]) for row in group),
            "time_max_s": max(float(row["time_s"]) for row in group),
            "initial_source_time_s": initial["time_s"] if initial else "",
            "initial_source_P0_MPa": initial["P0_MPa"] if initial else "",
            "P0_at_first_selected_time_MPa": (
                float(earliest_selected["P0_MPa"])
                if len({row["test_id"] for row in group}) == 1 else ""
            ),
            "P0_min_MPa": min(float(row["P0_MPa"]) for row in group),
            "P0_max_MPa": max(float(row["P0_MPa"]) for row in group),
            "x0_min": min(float(row["x0_from_xu"]) for row in group),
            "x0_max": max(float(row["x0_from_xu"]) for row in group),
            "G_exp_mean_kg_m2_s": statistics.mean(
                float(row["G_exp_kg_m2_s"]) for row in group
            ),
            "G_pred_short_tube_mean_kg_m2_s": statistics.mean(
                float(row["G_pred_short_tube_kg_m2_s"]) for row in group
            ),
            "short_tube_mean_signed_error_pct": statistics.mean(errors),
            "short_tube_median_signed_error_pct": statistics.median(errors),
            "short_tube_mape_pct": statistics.mean(map(abs, errors)),
            "ideal_nozzle_mean_signed_error_pct": statistics.mean(nozzle_errors),
            "ideal_nozzle_mape_pct": statistics.mean(map(abs, nozzle_errors)),
        })
        output.append(item)
    return output


def state_match_count(rows: list[dict[str, object]]) -> int:
    """Diagnostic overlap count, not a matched causal estimator."""
    core = [row for row in rows if row["quality_sensitivity_tier"] == "MAIN"
            and row["status"] == "OK"]
    short = [row for row in core if float(row["L_over_D"]) < 0.5]
    longer = [row for row in core if 0.5 <= float(row["L_over_D"]) < 1.5]
    return sum(
        abs(float(a["P0_MPa"]) - float(b["P0_MPa"])) <= MATCH_PRESSURE_TOL_MPA
        and abs(float(a["x0_from_xu"]) - float(b["x0_from_xu"])) <= MATCH_QUALITY_TOL
        for a in short for b in longer
    )


def matched_test12_vs_6_7(rows: list[dict[str, object]]) -> tuple[list[dict[str, object]], int]:
    """Nearest descriptive state matches, not independent/causal estimates."""
    core = [row for row in rows if row["status"] == "OK"
            and row["quality_sensitivity_tier"] == "MAIN"]
    long_group = [row for row in core if row["test_id"] == "Test12"]
    references = [row for row in core if row["test_id"] in {"Test6", "Test7"}]
    output: list[dict[str, object]] = []
    pair_count = 0
    for a in long_group:
        candidates = []
        for b in references:
            if not math.isclose(float(a["D_m"]), float(b["D_m"])):
                continue
            if a["outlet_design"] != b["outlet_design"]:
                continue
            dp = float(a["P0_MPa"]) - float(b["P0_MPa"])
            dx = float(a["x0_from_xu"]) - float(b["x0_from_xu"])
            if abs(dp) <= MATCH_PRESSURE_TOL_MPA and abs(dx) <= MATCH_QUALITY_TOL:
                pair_count += 1
                distance = math.hypot(dp / MATCH_PRESSURE_TOL_MPA,
                                      dx / MATCH_QUALITY_TOL)
                candidates.append((distance, b, dp, dx))
        if not candidates:
            continue
        distance, b, dp, dx = min(candidates, key=lambda item: item[0])
        output.append({
            "test12_master_point_id": a["master_point_id"],
            "test12_time_s": a["time_s"],
            "test12_L_over_D": a["L_over_D"],
            "test12_P0_MPa": a["P0_MPa"],
            "test12_x0": a["x0_from_xu"],
            "test12_G_exp_kg_m2_s": a["G_exp_kg_m2_s"],
            "test12_G_pred_kg_m2_s": a["G_pred_short_tube_kg_m2_s"],
            "test12_error_pct": a["short_tube_error_pct"],
            "reference_test_id": b["test_id"],
            "reference_master_point_id": b["master_point_id"],
            "reference_time_s": b["time_s"],
            "reference_L_over_D": b["L_over_D"],
            "reference_P0_MPa": b["P0_MPa"],
            "reference_x0": b["x0_from_xu"],
            "reference_G_exp_kg_m2_s": b["G_exp_kg_m2_s"],
            "reference_G_pred_kg_m2_s": b["G_pred_short_tube_kg_m2_s"],
            "reference_error_pct": b["short_tube_error_pct"],
            "delta_P_MPa": dp,
            "delta_x0": dx,
            "normalized_state_distance": distance,
            "test12_minus_reference_error_pct_points": (
                float(a["short_tube_error_pct"]) - float(b["short_tube_error_pct"])
            ),
            "G_exp_test12_over_reference": (
                float(a["G_exp_kg_m2_s"]) / float(b["G_exp_kg_m2_s"])
            ),
        })
    return output, pair_count


def plot_results(rows: list[dict[str, object]], path: Path) -> None:
    valid = [row for row in rows if row["status"] == "OK"]
    fig, axes = plt.subplots(1, 3, figsize=(14.2, 4.3), dpi=160,
                             constrained_layout=True)
    colors = {"Test6": "#2563a6", "Test7": "#30a98d",
              "Test12": "#7b58a3", "Test13": "#bf83ba",
              "Test14": "#bc5272", "Test23": "#d07a26",
              "Test24": "#dc623c", "Test27": "#377d50"}
    for test_id, color in colors.items():
        group = [row for row in valid if row["test_id"] == test_id]
        if not group:
            continue
        label = f"{test_id} (L/D={float(group[0]['L_over_D']):.3f})"
        x = [float(row["x0_from_xu"]) for row in group]
        axes[0].scatter(x, [float(row["short_tube_error_pct"]) for row in group],
                        color=color, s=23, alpha=0.78, label=label)
        axes[1].scatter(x, [float(row["P0_MPa"]) for row in group],
                        color=color, s=23, alpha=0.78, label=label)
        axes[2].scatter([float(row["G_exp_kg_m2_s"]) / 1000 for row in group],
                        [float(row["G_pred_short_tube_kg_m2_s"]) / 1000 for row in group],
                        color=color, s=23, alpha=0.78, label=label)
    axes[0].axhline(0, color="#444444", linewidth=0.8)
    axes[0].set(xlabel="Inferred inlet quality x0", ylabel="Short-tube error (%)",
                title="Prediction residual")
    axes[1].set(xlabel="Inferred inlet quality x0", ylabel="Inlet P0 (MPa)",
                title="State overlap between L/D groups")
    parity_limit = 1.08 * max(
        max(float(row["G_exp_kg_m2_s"]),
            float(row["G_pred_short_tube_kg_m2_s"])) / 1000
        for row in valid
    )
    axes[2].plot([0, parity_limit], [0, parity_limit],
                 color="#444444", linewidth=0.8)
    axes[2].set(xlabel="Measured G (10^3 kg m^-2 s^-1)",
                ylabel="Predicted G (10^3 kg m^-2 s^-1)",
                title="HF1971 Eq. 47 parity")
    for axis in axes[:2]:
        axis.set_xscale("log")
    axes[2].set_aspect("equal", adjustable="box")
    axes[2].set_xlim(0, parity_limit)
    axes[2].set_ylim(0, parity_limit)
    for axis in axes:
        axis.grid(True, alpha=0.25)
    axes[0].legend(fontsize=8, loc="best")
    fig.savefig(path)
    plt.close(fig)


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    source_rows = read_csv(PUBLISHED)
    prior_excluded = read_csv(PREVIOUSLY_EXCLUDED)
    initial_by_test: dict[str, dict[str, float]] = {}
    for row in source_rows:
        test_id = row["test_id"]
        time_s = float(row["time_s"])
        if test_id not in initial_by_test or time_s < initial_by_test[test_id]["time_s"]:
            initial_by_test[test_id] = {
                "time_s": time_s,
                "P0_MPa": float(row["P0_MPa"]),
            }
    audit: list[dict[str, object]] = []
    selected: list[dict[str, str]] = []
    for row in source_rows:
        reason = selection_reason(row)
        audit.append({
            "source": PUBLISHED.name,
            "test_id": row["test_id"], "master_point_id": row["master_point_id"],
            "time_s": row["time_s"], "validation_tier": row["validation_tier"],
            "regime": row["regime"], "thermo_region": row["thermo_region"],
            "validation_caution": row["validation_caution"],
            "E_crosscheck_status": row["E_crosscheck_status"],
            "xu": row["xu"], "L_over_D": row["L_over_D"],
            "selection_reason": reason,
        })
        if reason.startswith("SELECTED_"):
            selected.append(row)
    for row in prior_excluded:
        audit.append({
            "source": PREVIOUSLY_EXCLUDED.name,
            "test_id": row["test_id"], "master_point_id": row["master_point_id"],
            "time_s": row["time_s"], "validation_tier": row["validation_tier"],
            "regime": row["regime"], "thermo_region": row["thermo_region"],
            "validation_caution": row["validation_caution"],
            "E_crosscheck_status": row["E_crosscheck_status"],
            "xu": row["xu"], "L_over_D": row["L_over_D"],
            "selection_reason": "PREVIOUSLY_EXCLUDED_UNCERTAIN_INTERVAL",
        })
    write_csv(RESULTS / "selection_audit.csv", audit, list(audit[0]))

    solver = HF1971Solver()
    predictions: list[dict[str, object]] = []
    for index, row in enumerate(selected, 1):
        x0 = float(row["xu"])
        pressure = float(row["P0_Pa"])
        measured = float(row["G_exp_kg_m2_s"])
        diameter = float(row["D_m"])
        length = float(row["L_m"])
        area = float(row["nozzle_area_m2"])
        if not math.isclose(area, math.pi * diameter * diameter / 4, rel_tol=1e-10):
            raise ValueError(f"Inconsistent area: {row['test_id']} at {row['time_s']} s")
        if not math.isclose(measured, float(row["m_flow_exp_kg_s"]) / area,
                            rel_tol=1e-10):
            raise ValueError(f"Inconsistent measured flux: {row['test_id']}")
        if not math.isclose(float(row["L_over_D"]), length / diameter,
                            rel_tol=1e-10):
            raise ValueError(f"Inconsistent L/D: {row['test_id']}")
        item: dict[str, object] = {
            "test_id": row["test_id"],
            "master_point_id": row["master_point_id"],
            "time_s": float(row["time_s"]),
            "D_m": diameter, "L_m": length, "L_over_D": length / diameter,
            "outlet_design": (
                "FLARED_OUTLET_TESTS_1_TO_12" if int(row["test_id"][4:]) <= 12
                else "FIG_3_1_TESTS_13_14" if row["test_id"] in {"Test13", "Test14"}
                else "CONSTANT_AREA_OUTLET_TESTS_15_TO_27"
            ),
            "P0_Pa": pressure, "P0_MPa": pressure / PA_PER_MPA,
            "rho0_kg_m3": float(row["rho0_kg_m3"]),
            "x0_from_xu": x0,
            "quality_sensitivity_tier": (
                "MAIN" if x0 >= NEAR_ZERO_X_CUTOFF else "NEAR_ZERO_X"
            ),
            "G_exp_kg_m2_s": measured,
            "m_flow_exp_kg_s": float(row["m_flow_exp_kg_s"]),
            "pressure_interp_gap_s": float(row["pressure_interp_gap_s"]),
            "rho_interp_gap_s": float(row["rho_interp_gap_s"]),
            "flow_interp_gap_s": float(row["flow_interp_gap_s"]),
            "validation_tier": row["validation_tier"],
            "validation_caution": row["validation_caution"],
            "E_crosscheck_status": row["E_crosscheck_status"],
            "selection_reason": selection_reason(row),
            "status": "OK", "failure": "",
        }
        try:
            short = solver.solve(pressure, x0=x0, geometry="orifice_short_tube")
            nozzle = solver.solve(pressure, x0=x0, geometry="ideal_nozzle")
        except (ValueError, ArithmeticError, RuntimeError) as exc:
            item["status"] = "MODEL_FAILED"
            item["failure"] = f"{type(exc).__name__}: {exc}"
        else:
            item.update({
                "G_pred_short_tube_kg_m2_s": short.Gc,
                "short_tube_error_pct": 100 * (short.Gc - measured) / measured,
                "eta_short_tube": short.eta_c,
                "N_short_tube": short.N,
                "G_pred_ideal_nozzle_kg_m2_s": nozzle.Gc,
                "ideal_nozzle_error_pct": 100 * (nozzle.Gc - measured) / measured,
                "eta_ideal_nozzle": nozzle.eta_c,
                "short_to_nozzle_predicted_ratio": short.Gc / nozzle.Gc,
            })
        predictions.append(item)
        if index % 20 == 0 or index == len(selected):
            print(f"Solved {index}/{len(selected)} rows", flush=True)

    result_columns = list(predictions[0])
    for field in (
        "G_pred_short_tube_kg_m2_s", "short_tube_error_pct", "eta_short_tube",
        "N_short_tube", "G_pred_ideal_nozzle_kg_m2_s",
        "ideal_nozzle_error_pct", "eta_ideal_nozzle",
        "short_to_nozzle_predicted_ratio",
    ):
        if field not in result_columns:
            result_columns.append(field)
    write_csv(RESULTS / "point_predictions.csv", predictions, result_columns)

    summary_rows: list[dict[str, object]] = []
    for sample in ("all_selected", "main_x_ge_1e-4"):
        summary_rows.extend(summarize(predictions, ["test_id", "L_over_D", "D_m",
                                                    "L_m", "outlet_design"], sample,
                                      initial_by_test))
    summary_rows.sort(key=lambda row: (
        0 if row["sample"] == "all_selected" else 1,
        float(row["L_over_D"]), int(str(row["test_id"])[4:]),
    ))
    write_csv(RESULTS / "summary_by_test.csv", summary_rows, list(summary_rows[0]))
    ld_rows: list[dict[str, object]] = []
    for sample in ("all_selected", "main_x_ge_1e-4"):
        ld_rows.extend(summarize(predictions, ["L_over_D", "D_m", "L_m",
                                                "outlet_design"], sample,
                                 initial_by_test))
    write_csv(RESULTS / "summary_by_LD.csv", ld_rows, list(ld_rows[0]))

    matches, match_pair_count = matched_test12_vs_6_7(predictions)
    if matches:
        write_csv(RESULTS / "matched_states_test12_vs_test6_7.csv",
                  matches, list(matches[0]))

    plot_results(predictions, RESULTS / "diagnostic.png")
    reason_counts: dict[str, int] = {}
    for row in audit:
        reason = str(row["selection_reason"])
        reason_counts[reason] = reason_counts.get(reason, 0) + 1
    metadata = {
        "purpose": "HF1971 original-code prediction screen, no fitting or parameter change",
        "source": str(PUBLISHED),
        "source_sha256": sha256(PUBLISHED),
        "previous_exclusions_sha256": sha256(PREVIOUSLY_EXCLUDED),
        "solver_sha256": sha256(SOLVER_FILE),
        "selection_reason_counts": reason_counts,
        "selected_rows": len(selected),
        "solved_rows": sum(row["status"] == "OK" for row in predictions),
        "main_rows_x_ge_1e_4": sum(row["quality_sensitivity_tier"] == "MAIN"
                                   for row in predictions),
        "test23_vs_test6_7_candidate_pairs_P_within_0_2MPa_x_within_1e_4": state_match_count(predictions),
        "test12_vs_test6_7_same_D_outlet_candidate_pairs": match_pair_count,
        "test12_vs_test6_7_nearest_matched_rows": len(matches),
        "test12_vs_test6_7_unique_reference_rows": len({
            (row["reference_test_id"], row["reference_master_point_id"])
            for row in matches
        }),
        "test12_vs_test6_7_median_error_difference_pct_points": (
            statistics.median(float(row["test12_minus_reference_error_pct_points"])
                              for row in matches) if matches else None
        ),
        "test12_vs_test6_7_median_measured_G_ratio": (
            statistics.median(float(row["G_exp_test12_over_reference"])
                              for row in matches) if matches else None
        ),
        "official_saturated_x_max": OFFICIAL_SATURATED_X_MAX,
        "exploratory_no_positive_report_x_tests": sorted(EXPLORATORY_NO_POSITIVE_REPORT_X),
        "near_zero_x_cutoff_is_sensitivity_only": NEAR_ZERO_X_CUTOFF,
        "geometry_note": "Marviken rounded entrance differs from sharp-edge Eq. 47; Eq. 47 is exploratory.",
        "quality_note": "Set HF actual x0=xu reconstructed from nozzle-inlet P,rho under equilibrium/homogeneous specific-volume interpretation.",
        "test12_note": "Test12 official-saturated, P-rho-two-phase REVIEW rows accepted at user request; report flags oscillatory saturated flow and Appendix E is multivalued. Seven previously excluded Test12 rows remain excluded.",
        "test13_14_note": "Test13 has one nominal two-phase point at the reported saturation boundary, but Table 8:3 says NO DATA. Test14 nominal positive x is only 0.8e-6 to 61.7e-6, while Table 8:3 rounds its saturated maximum to zero. Both are exploratory near-zero-x points, not robust report-confirmed two-phase validation.",
        "test24_note": "Only four nominal two-phase REVIEW rows at 41-44 s are included. The uncertain 30-40 s window remains excluded; REVIEW is not promoted to PRIMARY.",
        "test27_note": "New 1 s interpolated nozzle-inlet P/rho/flow data are included only after reported final saturation at 32.2 s and positive reconstructed x. Table 8:3 does not list Test27; no report x cap was imposed. Two later officially saturated compressed-liquid rows are excluded.",
        "test25_26_note": "Not calculated: both have zero maximum saturated quality in Table 8:3 and no positive-x two-phase inlet rows in the current dataset.",
        "correlation_note": "Time rows within one test are not independent experiments. Test12 and Test6/7 share D and outlet design but retain inlet-state, experiment and oscillation differences; matches reuse reference rows. Geometry differences are recorded but not used as an exclusion rule.",
    }
    (RESULTS / "run_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({k: metadata[k] for k in (
        "selected_rows", "solved_rows", "main_rows_x_ge_1e_4",
        "test23_vs_test6_7_candidate_pairs_P_within_0_2MPa_x_within_1e_4",
        "test12_vs_test6_7_same_D_outlet_candidate_pairs",
        "test12_vs_test6_7_nearest_matched_rows",
        "selection_reason_counts",
    )}, indent=2), flush=True)


if __name__ == "__main__":
    main()
