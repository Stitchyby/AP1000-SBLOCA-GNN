"""Compare the frozen baseline MLP (A) and derivative-aware B1 in Dymola.

The simulations are already complete.  This script only reads the archived
Dymola MAT/log files, so rerunning it cannot change either model or benchmark.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
BASE_ROOT = ROOT.parent / "H1970_HYD_MLP_solver_aware_diagnostic"
A_DIR = BASE_ROOT / "modelica"
B_DIR = ROOT / "modelica"
HELPER_DIR = ROOT.parents[1] / "CMT_FaultDataset_6inch" / "scripts"
sys.path.insert(0, str(HELPER_DIR))
from dymola_mat import read_dymola_mat  # noqa: E402


CASES = [
    ("DASSL", 1e-4, "ClosedVolumeMLP_Dassl_1e4", "B1_ClosedVolume_Dassl_1e4"),
    ("DASSL", 1e-6, "ClosedVolumeMLP_Dassl_1e6", "B1_ClosedVolume_Dassl_1e6"),
    ("DASSL", 1e-8, "ClosedVolumeMLP_Dassl_1e8", "B1_ClosedVolume_Dassl_1e8"),
    (
        "Esdirk45a",
        1e-6,
        "ClosedVolumeMLP_Esdirk45a_1e6",
        "B1_ClosedVolume_Esdirk45a_1e6",
    ),
]

REQUIRED = [
    "vessel.medium.p",
    "vessel.medium.h",
    "vessel.medium.phase",
    "h1Break.Gc",
    "h1Break.Pc",
    "h1Break.m_break",
    "h1Break.h_up_raw",
    "h1Break.inputClamped",
    "storedMass",
    "storedInternalEnergy",
    "vessel.der(m)",
    "vessel.der(U)",
]


def scalar(text: str, label: str, default=np.nan) -> float:
    match = re.search(rf"{re.escape(label)}\s*:\s*([-+0-9.eE]+)", text)
    return float(match.group(1)) if match else float(default)


def load_result(directory: Path, stem: str):
    names, time, series = read_dymola_mat(directory / f"{stem}.mat")
    missing = [name for name in REQUIRED if name not in names]
    if missing:
        raise KeyError(f"{stem}: missing variables {missing}")
    return np.asarray(time, dtype=float), {
        name: np.asarray(series(name), dtype=float) for name in REQUIRED
    }


def parse_stats(directory: Path, stem: str) -> dict[str, float | int | bool]:
    text = (directory / f"{stem}_dslog.txt").read_text(
        encoding="utf-8", errors="replace"
    )
    return {
        "success": "SUCCESSFUL simulation" in text,
        "cpu_time_s": scalar(text, "CPU-time for integration"),
        "accepted_steps": int(scalar(text, "Number of accepted steps")),
        "rejected_steps": int(scalar(text, "Number of rejected steps", 0)),
        "f_evaluations": int(scalar(text, "Number of f-evaluations (dynamics)")),
        "crossing_evaluations": int(
            scalar(text, "Number of crossing function evaluations")
        ),
        "jacobian_evaluations": int(scalar(text, "Number of Jacobian-evaluations")),
        "state_events": int(scalar(text, "Number of state events", 0)),
    }


def max_scaled_difference(time, values, ref_time, ref_values, scale_floor):
    ref_on_grid = np.interp(time, ref_time, ref_values)
    denom = np.maximum(np.abs(ref_on_grid), scale_floor)
    return float(np.max(np.abs(values - ref_on_grid) / denom))


def conservation_metrics(time, data):
    mass_out = np.trapezoid(data["h1Break.m_break"], time)
    energy_out = np.trapezoid(
        data["h1Break.m_break"] * data["h1Break.h_up_raw"], time
    )
    mass_residual = data["storedMass"][-1] - data["storedMass"][0] + mass_out
    energy_residual = (
        data["storedInternalEnergy"][-1]
        - data["storedInternalEnergy"][0]
        + energy_out
    )
    return {
        "mass_balance_rel": float(abs(mass_residual) / max(abs(mass_out), 1.0)),
        "energy_balance_rel": float(abs(energy_residual) / max(abs(energy_out), 1.0)),
    }


def main():
    loaded_a = {a: load_result(A_DIR, a) for _, _, a, _ in CASES}
    loaded_b = {b: load_result(B_DIR, b) for _, _, _, b in CASES}
    a_ref_t, a_ref = loaded_a["ClosedVolumeMLP_Dassl_1e8"]
    b_ref_t, b_ref = loaded_b["B1_ClosedVolume_Dassl_1e8"]

    rows = []
    for solver, tolerance, a_stem, b_stem in CASES:
        a_t, a = loaded_a[a_stem]
        b_t, b = loaded_b[b_stem]
        a_stats = parse_stats(A_DIR, a_stem)
        b_stats = parse_stats(B_DIR, b_stem)
        a_balance = conservation_metrics(a_t, a)
        b_balance = conservation_metrics(b_t, b)

        row = {
            "solver": solver,
            "tolerance": tolerance,
            "a_success": a_stats["success"],
            "b1_success": b_stats["success"],
            "a_cpu_time_s": a_stats["cpu_time_s"],
            "b1_cpu_time_s": b_stats["cpu_time_s"],
            "b1_cpu_over_a": b_stats["cpu_time_s"] / a_stats["cpu_time_s"],
            "a_accepted_steps": a_stats["accepted_steps"],
            "b1_accepted_steps": b_stats["accepted_steps"],
            "b1_steps_minus_a": b_stats["accepted_steps"] - a_stats["accepted_steps"],
            "a_f_evaluations": a_stats["f_evaluations"],
            "b1_f_evaluations": b_stats["f_evaluations"],
            "b1_f_eval_minus_a": b_stats["f_evaluations"] - a_stats["f_evaluations"],
            "a_jacobian_evaluations": a_stats["jacobian_evaluations"],
            "b1_jacobian_evaluations": b_stats["jacobian_evaluations"],
            "b1_jac_eval_minus_a": b_stats["jacobian_evaluations"] - a_stats["jacobian_evaluations"],
            "a_state_events": a_stats["state_events"],
            "b1_state_events": b_stats["state_events"],
            "a_p_final_Pa": float(a["vessel.medium.p"][-1]),
            "b1_p_final_Pa": float(b["vessel.medium.p"][-1]),
            "a_h_final_J_kg": float(a["vessel.medium.h"][-1]),
            "b1_h_final_J_kg": float(b["vessel.medium.h"][-1]),
            "a_m_break_final_kg_s": float(a["h1Break.m_break"][-1]),
            "b1_m_break_final_kg_s": float(b["h1Break.m_break"][-1]),
            "max_rel_p_b1_vs_a": max_scaled_difference(
                b_t, b["vessel.medium.p"], a_t, a["vessel.medium.p"], 5e6
            ),
            "max_rel_h_b1_vs_a": max_scaled_difference(
                b_t, b["vessel.medium.h"], a_t, a["vessel.medium.h"], 5e5
            ),
            "max_rel_Gc_b1_vs_a": max_scaled_difference(
                b_t, b["h1Break.Gc"], a_t, a["h1Break.Gc"], 1.0
            ),
            "max_rel_Pc_b1_vs_a": max_scaled_difference(
                b_t, b["h1Break.Pc"], a_t, a["h1Break.Pc"], 1e5
            ),
            "max_rel_m_break_b1_vs_a": max_scaled_difference(
                b_t, b["h1Break.m_break"], a_t, a["h1Break.m_break"], 1e-3
            ),
            "a_self_max_rel_p_vs_tight": max_scaled_difference(
                a_t, a["vessel.medium.p"], a_ref_t, a_ref["vessel.medium.p"], 5e6
            ),
            "b1_self_max_rel_p_vs_tight": max_scaled_difference(
                b_t, b["vessel.medium.p"], b_ref_t, b_ref["vessel.medium.p"], 5e6
            ),
            "a_self_max_rel_m_break_vs_tight": max_scaled_difference(
                a_t, a["h1Break.m_break"], a_ref_t, a_ref["h1Break.m_break"], 1e-3
            ),
            "b1_self_max_rel_m_break_vs_tight": max_scaled_difference(
                b_t, b["h1Break.m_break"], b_ref_t, b_ref["h1Break.m_break"], 1e-3
            ),
            "a_min_phase": float(np.min(a["vessel.medium.phase"])),
            "a_max_phase": float(np.max(a["vessel.medium.phase"])),
            "b1_min_phase": float(np.min(b["vessel.medium.phase"])),
            "b1_max_phase": float(np.max(b["vessel.medium.phase"])),
            "a_max_input_clamped": float(np.max(a["h1Break.inputClamped"])),
            "b1_max_input_clamped": float(np.max(b["h1Break.inputClamped"])),
            "a_mass_balance_rel": a_balance["mass_balance_rel"],
            "b1_mass_balance_rel": b_balance["mass_balance_rel"],
            "a_energy_balance_rel": a_balance["energy_balance_rel"],
            "b1_energy_balance_rel": b_balance["energy_balance_rel"],
        }
        rows.append(row)

    csv_path = ROOT / "05_modelica_ab_v2.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    summary = {
        "all_a_success": all(row["a_success"] for row in rows),
        "all_b1_success": all(row["b1_success"] for row in rows),
        "all_single_phase": all(
            row["a_min_phase"] == row["a_max_phase"] == 1.0
            and row["b1_min_phase"] == row["b1_max_phase"] == 1.0
            for row in rows
        ),
        "all_unclamped": all(
            row["a_max_input_clamped"] == 0.0
            and row["b1_max_input_clamped"] == 0.0
            for row in rows
        ),
        "max_b1_cpu_over_a": max(row["b1_cpu_over_a"] for row in rows),
        "max_abs_b1_steps_minus_a": max(abs(row["b1_steps_minus_a"]) for row in rows),
        "max_abs_b1_jac_eval_minus_a": max(
            abs(row["b1_jac_eval_minus_a"]) for row in rows
        ),
        "max_rel_p_b1_vs_a": max(row["max_rel_p_b1_vs_a"] for row in rows),
        "max_rel_h_b1_vs_a": max(row["max_rel_h_b1_vs_a"] for row in rows),
        "max_rel_m_break_b1_vs_a": max(
            row["max_rel_m_break_b1_vs_a"] for row in rows
        ),
        "max_b1_self_p_error": max(row["b1_self_max_rel_p_vs_tight"] for row in rows),
        "max_b1_self_m_break_error": max(
            row["b1_self_max_rel_m_break_vs_tight"] for row in rows
        ),
    }
    json_path = ROOT / "modelica_ab_summary_v2.json"
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(csv_path)
    print(json_path)
    print(json.dumps(summary, indent=2))
    for row in rows:
        print(
            row["solver"],
            row["tolerance"],
            "steps A/B1=",
            f'{row["a_accepted_steps"]}/{row["b1_accepted_steps"]}',
            "Jac A/B1=",
            f'{row["a_jacobian_evaluations"]}/{row["b1_jacobian_evaluations"]}',
            "max dp=",
            f'{row["max_rel_p_b1_vs_a"]:.3e}',
        )


if __name__ == "__main__":
    main()
