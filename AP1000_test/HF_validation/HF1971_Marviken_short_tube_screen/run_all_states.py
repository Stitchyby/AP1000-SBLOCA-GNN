"""Predict every retained Marviken inlet state without changing HF1971.

The liquid short-tube column is a transparent C*G nozzle proxy, not Eq. (47).
The original two-phase-only screen and its files remain available separately.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
import statistics
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


PROJECT_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(PROJECT_ROOT / "Resources" / "python"))

from hf1971_original import HF1971Solver  # noqa: E402


SOURCE_DIR = PROJECT_ROOT / "AP1000_test" / "HF_validation" / "Marviken_uniform_dataset"
SOURCE = SOURCE_DIR / "marviken_HF_validation_dataset.csv"
EXCLUDED = SOURCE_DIR / "marviken_excluded_uncertain_rows.csv"
SOLVER_FILE = PROJECT_ROOT / "Resources" / "python" / "hf1971_original" / "solver.py"
RESULTS = Path(__file__).resolve().parent / "results"
PREVIOUS_SCREEN = RESULTS / "point_predictions.csv"

# Descriptive sensitivity bins, not experimental phase boundaries.
NEAR_SAT_LIQUID_DELTA_T_K = 1.0
NEAR_ZERO_TWO_PHASE_X = 1.0e-4
# Eq. (47) uses C=0.84 inside a two-phase root. Multiplying the liquid-nozzle
# result by the same number is only a deliberately simple engineering proxy.
LIQUID_SHORT_TUBE_PROXY_FACTOR = 0.84

STATE_ORDER = (
    "SUBCOOLED_LIQUID_DT_GT_1K",
    "NEAR_SATURATED_LIQUID_DT_LE_1K",
    "NEAR_ZERO_QUALITY_TWO_PHASE_X_LT_1E-4",
    "TWO_PHASE_X_GE_1E-4",
)


def n_formula_branch(n: float | None) -> str:
    """Label which side of the original Eq. (30) minimum was selected."""
    if n is None:
        return ""
    return "CAPPED_N_EQ_1" if n == 1.0 else "X_EQ_T_OVER_0.14"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path: Path, rows: list[dict[str, object]], columns: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def classify_state(row: dict[str, str]) -> str:
    region = row["thermo_region"]
    xu = float(row["xu"])
    if region == "COMPRESSED_LIQUID":
        if not xu < 0:
            raise ValueError(f"inconsistent liquid quality: {row['test_id']} {row['time_s']}")
        delta_t = float(row["T_sat_minus_T0_K"])
        if not delta_t > 0:
            raise ValueError(f"nonpositive liquid subcooling: {row['test_id']} {row['time_s']}")
        return STATE_ORDER[1] if delta_t <= NEAR_SAT_LIQUID_DELTA_T_K else STATE_ORDER[0]
    if region == "EQUILIBRIUM_TWO_PHASE":
        if not 0 < xu < 1:
            raise ValueError(f"invalid two-phase quality: {row['test_id']} {row['time_s']}")
        return STATE_ORDER[2] if xu < NEAR_ZERO_TWO_PHASE_X else STATE_ORDER[3]
    raise ValueError(f"unsupported thermodynamic region: {region}")


def predict(row: dict[str, str], solver: HF1971Solver,
            prior_keys: set[tuple[str, str]]) -> dict[str, object]:
    state = classify_state(row)
    is_liquid = state in STATE_ORDER[:2]
    pressure = float(row["P0_Pa"])
    measured = float(row["G_exp_kg_m2_s"])
    diameter = float(row["D_m"])
    area = float(row["nozzle_area_m2"])
    if not pressure > 0 or not measured > 0:
        raise ValueError("pressure and experimental mass flux must be positive")
    if not math.isclose(area, math.pi * diameter**2 / 4, rel_tol=1e-10):
        raise ValueError(f"inconsistent nozzle area: {row['test_id']} {row['time_s']}")
    if not math.isclose(measured, float(row["m_flow_exp_kg_s"]) / area, rel_tol=1e-10):
        raise ValueError(f"inconsistent experimental mass flux: {row['test_id']} {row['time_s']}")

    result: dict[str, object] = {
        "test_id": row["test_id"],
        "master_point_id": row["master_point_id"],
        "time_s": float(row["time_s"]),
        "state_group": state,
        "official_regime": row["regime"],
        "thermo_region": row["thermo_region"],
        "validation_tier": row["validation_tier"],
        "validation_caution": row["validation_caution"],
        "phase_thermo_disagreement": row["phase_thermo_disagreement"],
        "E_crosscheck_status": row["E_crosscheck_status"],
        "previous_two_phase_screen_selected": (
            row["test_id"], row["master_point_id"]
        ) in prior_keys,
        "D_m": diameter,
        "L_m": float(row["L_m"]),
        "L_over_D": float(row["L_over_D"]),
        "P0_MPa": float(row["P0_MPa"]),
        "P0_Pa": pressure,
        "rho0_kg_m3": float(row["rho0_kg_m3"]),
        "T0_K": float(row["T0_K"]),
        "h0_J_kg": float(row["h0_J_kg"]),
        "xu_from_P_rho": float(row["xu"]),
        "T_sat_minus_T0_K": float(row["T_sat_minus_T0_K"]),
        "m_flow_exp_kg_s": float(row["m_flow_exp_kg_s"]),
        "G_exp_kg_m2_s": measured,
        "pressure_interp_gap_s": float(row["pressure_interp_gap_s"]),
        "rho_interp_gap_s": float(row["rho_interp_gap_s"]),
        "flow_interp_gap_s": float(row["flow_interp_gap_s"]),
        "input_mode": "P0_H0_LIQUID" if is_liquid else "P0_XU_TWO_PHASE",
        "short_method": (
            "C084_TIMES_LIQUID_NOZZLE_PROXY" if is_liquid else "HF1971_EQ47_TWO_PHASE"
        ),
        "short_formula_status": (
            "EXPLORATORY_NOT_HF1971_EQ47" if is_liquid else "HF1971_EQ47_TWO_PHASE"
        ),
        "nozzle_status": "NOT_RUN",
        "short_status": "NOT_RUN",
        "nozzle_failure": "",
        "short_failure": "",
        "G_pred_nozzle_kg_m2_s": "",
        "nozzle_error_pct": "",
        "nozzle_eta_c": "",
        "nozzle_Pt_MPa": "",
        "nozzle_x_eq_t": "",
        "nozzle_N": "",
        "nozzle_N_formula_branch": "",
        "G_pred_short_or_proxy_kg_m2_s": "",
        "short_or_proxy_error_pct": "",
        "short_eta_c": "",
        "short_Pt_MPa": "",
        "short_x_eq_t": "",
        "short_N": "",
        "short_N_formula_branch": "",
        "nozzle_warnings": "",
        "short_warnings": "",
    }

    try:
        nozzle = (
            solver.solve(pressure, h0=float(row["h0_J_kg"]), geometry="ideal_nozzle")
            if is_liquid else
            solver.solve(pressure, x0=float(row["xu"]), geometry="ideal_nozzle")
        )
    except (ValueError, ArithmeticError, RuntimeError) as error:
        result["nozzle_status"] = "MODEL_FAILED"
        result["nozzle_failure"] = f"{type(error).__name__}: {error}"
    else:
        result.update({
            "nozzle_status": "OK",
            "G_pred_nozzle_kg_m2_s": nozzle.Gc,
            "nozzle_error_pct": 100.0 * (nozzle.Gc - measured) / measured,
            "nozzle_eta_c": nozzle.eta_c,
            "nozzle_Pt_MPa": nozzle.Pt * 1.0e-6,
            "nozzle_x_eq_t": nozzle.x_eq_t,
            "nozzle_N": nozzle.N,
            "nozzle_N_formula_branch": n_formula_branch(nozzle.N),
            "nozzle_warnings": ";".join(nozzle.warnings),
        })

    if is_liquid:
        if result["nozzle_status"] == "OK":
            # There is no liquid-inlet short-tube equation in this HF1971 solver.
            proxy = LIQUID_SHORT_TUBE_PROXY_FACTOR * float(result["G_pred_nozzle_kg_m2_s"])
            result.update({
                "short_status": "PROXY_OK",
                "G_pred_short_or_proxy_kg_m2_s": proxy,
                "short_or_proxy_error_pct": 100.0 * (proxy - measured) / measured,
                "short_eta_c": "",
            })
        else:
            result["short_status"] = "UNAVAILABLE_NOZZLE_FAILED"
    else:
        try:
            short = solver.solve(
                pressure, x0=float(row["xu"]), geometry="orifice_short_tube"
            )
        except (ValueError, ArithmeticError, RuntimeError) as error:
            result["short_status"] = "MODEL_FAILED"
            result["short_failure"] = f"{type(error).__name__}: {error}"
        else:
            result.update({
                "short_status": "OK",
                "G_pred_short_or_proxy_kg_m2_s": short.Gc,
                "short_or_proxy_error_pct": 100.0 * (short.Gc - measured) / measured,
                "short_eta_c": short.eta_c,
                "short_Pt_MPa": short.Pt * 1.0e-6,
                "short_x_eq_t": short.x_eq_t,
                "short_N": short.N,
                "short_N_formula_branch": n_formula_branch(short.N),
                "short_warnings": ";".join(short.warnings),
            })
    return result


def summary_rows(rows: list[dict[str, object]], fields: tuple[str, ...]
                 ) -> list[dict[str, object]]:
    grouped: dict[tuple[object, ...], list[dict[str, object]]] = defaultdict(list)
    for row in rows:
        grouped[tuple(row[field] for field in fields)].append(row)
    output: list[dict[str, object]] = []
    for key, group in grouped.items():
        nozzle = [float(row["nozzle_error_pct"]) for row in group
                  if row["nozzle_status"] == "OK"]
        short = [float(row["short_or_proxy_error_pct"]) for row in group
                 if row["short_status"] in {"OK", "PROXY_OK"}]
        item: dict[str, object] = dict(zip(fields, key))
        item.update({
            "n_source_rows": len(group),
            "n_tests": len({row["test_id"] for row in group}),
            "n_primary": sum(row["validation_tier"] == "PRIMARY" for row in group),
            "n_review": sum(row["validation_tier"] == "REVIEW" for row in group),
            "n_hold": sum(row["validation_tier"] == "HOLD" for row in group),
            "n_nozzle_ok": len(nozzle),
            "n_short_or_proxy_ok": len(short),
            "n_liquid_proxy": sum(row["short_status"] == "PROXY_OK" for row in group),
            "n_short_eq47": sum(row["short_status"] == "OK" for row in group),
            "n_nozzle_N_linear": sum(
                row["nozzle_N_formula_branch"] == "X_EQ_T_OVER_0.14" for row in group
            ),
            "n_nozzle_N_capped": sum(
                row["nozzle_N_formula_branch"] == "CAPPED_N_EQ_1" for row in group
            ),
            "n_short_N_linear": sum(
                row["short_N_formula_branch"] == "X_EQ_T_OVER_0.14" for row in group
            ),
            "n_short_N_capped": sum(
                row["short_N_formula_branch"] == "CAPPED_N_EQ_1" for row in group
            ),
            "nozzle_x_eq_t_min": min(
                (float(row["nozzle_x_eq_t"]) for row in group
                 if row["nozzle_N_formula_branch"]), default=""
            ),
            "nozzle_x_eq_t_max": max(
                (float(row["nozzle_x_eq_t"]) for row in group
                 if row["nozzle_N_formula_branch"]), default=""
            ),
            "nozzle_x_eq_t_mean": statistics.mean(
                float(row["nozzle_x_eq_t"]) for row in group
                if row["nozzle_N_formula_branch"]
            ) if any(row["nozzle_N_formula_branch"] for row in group) else "",
            "nozzle_Pt_min_MPa": min(
                (float(row["nozzle_Pt_MPa"]) for row in group
                 if row["nozzle_N_formula_branch"]), default=""
            ),
            "nozzle_Pt_max_MPa": max(
                (float(row["nozzle_Pt_MPa"]) for row in group
                 if row["nozzle_N_formula_branch"]), default=""
            ),
            "nozzle_N_min": min(
                (float(row["nozzle_N"]) for row in group
                 if row["nozzle_N_formula_branch"]), default=""
            ),
            "nozzle_N_max": max(
                (float(row["nozzle_N"]) for row in group
                 if row["nozzle_N_formula_branch"]), default=""
            ),
            "nozzle_mean_error_pct": statistics.mean(nozzle) if nozzle else "",
            "nozzle_median_error_pct": statistics.median(nozzle) if nozzle else "",
            "nozzle_mape_pct": statistics.mean(map(abs, nozzle)) if nozzle else "",
            "short_or_proxy_mean_error_pct": statistics.mean(short) if short else "",
            "short_or_proxy_median_error_pct": statistics.median(short) if short else "",
            "short_or_proxy_mape_pct": statistics.mean(map(abs, short)) if short else "",
            "P0_min_MPa": min(float(row["P0_MPa"]) for row in group),
            "P0_max_MPa": max(float(row["P0_MPa"]) for row in group),
            "time_min_s": min(float(row["time_s"]) for row in group),
            "time_max_s": max(float(row["time_s"]) for row in group),
        })
        if "test_id" in fields:
            item.update({
                "D_m": group[0]["D_m"],
                "L_m": group[0]["L_m"],
                "L_over_D": group[0]["L_over_D"],
            })
        output.append(item)
    output.sort(key=lambda row: (
        int(str(row["test_id"])[4:]) if "test_id" in fields else -1,
        STATE_ORDER.index(str(row["state_group"])),
        str(row.get("official_regime", "")),
    ))
    return output


def plot_state_summary(rows: list[dict[str, object]], path: Path) -> None:
    lookup = {str(row["state_group"]): row for row in rows}
    labels = ["Subcooled liquid\ndT > 1 K", "Near-sat liquid\ndT <= 1 K",
              "Near-zero two-phase\nx < 1e-4", "Two-phase\nx >= 1e-4"]
    positions = list(range(len(STATE_ORDER)))
    nozzle = [float(lookup[name]["nozzle_mean_error_pct"] or "nan") for name in STATE_ORDER]
    short = [float(lookup[name]["short_or_proxy_mean_error_pct"] or "nan") for name in STATE_ORDER]
    counts = [int(lookup[name]["n_source_rows"]) for name in STATE_ORDER]
    fig, ax = plt.subplots(figsize=(10.5, 5.5), constrained_layout=True)
    ax.bar([x - 0.19 for x in positions], nozzle, 0.38,
           label="HF1971 nozzle", color="#356aa0")
    ax.bar([x + 0.19 for x in positions], short, 0.38,
           label="Eq.47 (two-phase) / 0.84×nozzle proxy (liquid)", color="#e68a39")
    ax.axhline(0, color="#444444", linewidth=0.8)
    ax.set_xticks(positions, [f"{label}\nn={n}" for label, n in zip(labels, counts)])
    ax.set_ylabel("Mean signed error vs measured mass flux (%)")
    ax.set_title("Marviken: prediction errors separated by inlet state")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(loc="best", fontsize=9)
    fig.savefig(path, dpi=180)
    plt.close(fig)


def main() -> None:
    source = read_csv(SOURCE)
    excluded = read_csv(EXCLUDED)
    old = read_csv(PREVIOUS_SCREEN)
    prior_keys = {(row["test_id"], row["master_point_id"]) for row in old}
    source_keys = {(row["test_id"], row["master_point_id"]) for row in source}
    excluded_keys = {(row["test_id"], row["master_point_id"]) for row in excluded}
    if not source or not prior_keys or not prior_keys <= source_keys:
        raise AssertionError("source data must contain the previous two-phase screen")
    if len(source_keys) != len(source):
        raise AssertionError("duplicate test/point identifiers in source dataset")
    if source_keys & excluded_keys:
        raise AssertionError("previously excluded rows appear in the published dataset")

    solver = HF1971Solver()
    predictions: list[dict[str, object]] = []
    for index, row in enumerate(source, 1):
        predictions.append(predict(row, solver, prior_keys))
        if index % 25 == 0 or index == len(source):
            print(f"Solved {index}/{len(source)} source rows", flush=True)

    by_state = summary_rows(predictions, ("state_group",))
    by_test_state = summary_rows(predictions, ("test_id", "state_group"))
    by_regime_state = summary_rows(predictions, ("official_regime", "state_group"))
    audit = [{
        "source": SOURCE.name,
        "test_id": row["test_id"],
        "master_point_id": row["master_point_id"],
        "time_s": row["time_s"],
        "database_status": "INCLUDED",
        "state_group": pred["state_group"],
        "validation_tier": row["validation_tier"],
        "official_regime": row["regime"],
        "nozzle_status": pred["nozzle_status"],
        "short_status": pred["short_status"],
        "reason": "RETAINED_UNIFORM_DATASET",
    } for row, pred in zip(source, predictions, strict=True)]
    audit.extend({
        "source": EXCLUDED.name,
        "test_id": row["test_id"],
        "master_point_id": row["master_point_id"],
        "time_s": row["time_s"],
        "database_status": "EXCLUDED",
        "state_group": "",
        "validation_tier": row["validation_tier"],
        "official_regime": row["regime"],
        "nozzle_status": "NOT_RUN",
        "short_status": "NOT_RUN",
        "reason": row["exclusion_reason"],
    } for row in excluded)

    RESULTS.mkdir(parents=True, exist_ok=True)
    write_csv(RESULTS / "all_states_point_predictions.csv", predictions, list(predictions[0]))
    throat_columns = [
        "test_id", "master_point_id", "time_s", "state_group", "validation_tier",
        "P0_MPa", "xu_from_P_rho", "nozzle_Pt_MPa", "nozzle_x_eq_t",
        "nozzle_N", "nozzle_N_formula_branch", "G_exp_kg_m2_s",
        "G_pred_nozzle_kg_m2_s", "nozzle_error_pct", "short_method",
        "short_Pt_MPa", "short_x_eq_t", "short_N", "short_N_formula_branch",
    ]
    write_csv(RESULTS / "all_states_throat_diagnostics.csv", predictions, throat_columns)
    write_csv(RESULTS / "all_states_summary_by_state.csv", by_state, list(by_state[0]))
    write_csv(RESULTS / "all_states_summary_by_test_state.csv", by_test_state,
              list(by_test_state[0]))
    write_csv(RESULTS / "all_states_summary_by_official_regime_state.csv",
              by_regime_state, list(by_regime_state[0]))
    write_csv(RESULTS / "all_states_selection_audit.csv", audit, list(audit[0]))
    plot_state_summary(by_state, RESULTS / "all_states_error_by_state.png")

    metadata = {
        "purpose": "All retained inlet states, no fitting and no change to original HF1971 solver",
        "source": str(SOURCE),
        "source_sha256": sha256(SOURCE),
        "previous_screen_sha256": sha256(PREVIOUS_SCREEN),
        "solver_sha256": sha256(SOLVER_FILE),
        "source_rows": len(source),
        "previously_excluded_rows_not_reintroduced": len(excluded),
        "previous_two_phase_screen_rows": len(prior_keys),
        "state_counts": dict(Counter(str(row["state_group"]) for row in predictions)),
        "nozzle_status_counts": dict(Counter(str(row["nozzle_status"]) for row in predictions)),
        "short_status_counts": dict(Counter(str(row["short_status"]) for row in predictions)),
        "near_saturated_liquid_delta_t_limit_K": NEAR_SAT_LIQUID_DELTA_T_K,
        "near_zero_two_phase_quality_limit": NEAR_ZERO_TWO_PHASE_X,
        "liquid_short_tube_proxy_factor": LIQUID_SHORT_TUBE_PROXY_FACTOR,
        "N_rule": "HF1971 Eq.(30): N=min(x_eq_t/0.14,1); x_eq_t is throat equilibrium quality, not inlet xu",
        "nozzle_N_formula_branch_counts": dict(Counter(
            str(row["nozzle_N_formula_branch"]) for row in predictions
        )),
        "short_N_formula_branch_counts": dict(Counter(
            str(row["short_N_formula_branch"]) for row in predictions
        )),
        "liquid_method": "HF1971 original liquid nozzle Eq.(45)/(46) with upstream P0,h0 reconstructed from nozzle-inlet P0,rho0",
        "liquid_short_method": "Exploratory 0.84 times liquid-nozzle Gc; NOT the HF1971 two-phase Eq.(47), not a validated short-tube liquid model",
        "two_phase_method": "HF1971 original two-phase ideal-nozzle Eq.(33) and short-tube Eq.(47); actual x0 approximated by xu reconstructed from nozzle-inlet P0,rho0",
        "summary_note": "Time rows are correlated within tests; pooled state means weight tests by point count and are descriptive, not independent-experiment estimates.",
    }
    (RESULTS / "all_states_run_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({key: metadata[key] for key in (
        "source_rows", "previously_excluded_rows_not_reintroduced", "state_counts",
        "nozzle_status_counts", "short_status_counts",
    )}, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
