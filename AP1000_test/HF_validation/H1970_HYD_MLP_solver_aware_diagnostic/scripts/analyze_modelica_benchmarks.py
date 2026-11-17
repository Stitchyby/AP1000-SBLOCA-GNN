"""Summarize the already-completed Dymola solver-aware H1 benchmarks.

This script does not translate or rerun a Modelica model.  It only parses the
archived Dymola logs/MAT files and compares the trajectories with the tightest
DASSL run.
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "modelica"
HELPER_DIR = ROOT.parents[1] / "CMT_FaultDataset_6inch" / "scripts"
sys.path.insert(0, str(HELPER_DIR))
from dymola_mat import read_dymola_mat  # noqa: E402


CASES = [
    ("DASSL", 1e-4, "ClosedVolumeMLP_Dassl_1e4"),
    ("DASSL", 1e-6, "ClosedVolumeMLP_Dassl_1e6"),
    ("DASSL", 1e-8, "ClosedVolumeMLP_Dassl_1e8"),
    ("Esdirk45a", 1e-6, "ClosedVolumeMLP_Esdirk45a_1e6"),
]


def scalar(text: str, label: str, default=np.nan) -> float:
    match = re.search(rf"{re.escape(label)}\s*:\s*([-+0-9.eE]+)", text)
    return float(match.group(1)) if match else float(default)


def load_result(stem: str):
    names, time, series = read_dymola_mat(MODEL_DIR / f"{stem}.mat")
    required = [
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
    missing = [name for name in required if name not in names]
    if missing:
        raise KeyError(f"{stem}: missing variables {missing}")
    return time, {name: np.asarray(series(name), dtype=float) for name in required}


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
        "output_grid_integrated_mass_balance_rel": float(abs(mass_residual) / max(abs(mass_out), 1.0)),
        "output_grid_integrated_energy_balance_rel": float(abs(energy_residual) / max(abs(energy_out), 1.0)),
        "mass_equation_residual_rel_max": float(
            np.max(np.abs(data["vessel.der(m)"] + data["h1Break.m_break"]))
            / max(np.max(np.abs(data["h1Break.m_break"])), 1.0)
        ),
        "energy_equation_residual_rel_max": float(
            np.max(
                np.abs(
                    data["vessel.der(U)"]
                    + data["h1Break.m_break"] * data["h1Break.h_up_raw"]
                )
            )
            / max(
                np.max(
                    np.abs(data["h1Break.m_break"] * data["h1Break.h_up_raw"])
                ),
                1.0,
            )
        ),
    }


def main():
    loaded = {stem: load_result(stem) for _, _, stem in CASES}
    ref_time, ref_data = loaded["ClosedVolumeMLP_Dassl_1e8"]
    rows = []
    for solver, tolerance, stem in CASES:
        text = (MODEL_DIR / f"{stem}_dslog.txt").read_text(
            encoding="utf-8", errors="replace"
        )
        time, data = loaded[stem]
        balance = conservation_metrics(time, data)
        rows.append(
            {
                "case": stem,
                "solver": solver,
                "tolerance": tolerance,
                "success": "SUCCESSFUL simulation" in text,
                "cpu_time_s": scalar(text, "CPU-time for integration"),
                "accepted_steps": int(scalar(text, "Number of accepted steps")),
                "rejected_steps": int(scalar(text, "Number of rejected steps", 0)),
                "f_evaluations": int(scalar(text, "Number of f-evaluations (dynamics)")),
                "crossing_evaluations": int(
                    scalar(text, "Number of crossing function evaluations")
                ),
                "jacobian_evaluations": int(
                    scalar(text, "Number of Jacobian-evaluations")
                ),
                "state_events": int(scalar(text, "Number of state events", 0)),
                "p_final_Pa": data["vessel.medium.p"][-1],
                "h_final_J_kg": data["vessel.medium.h"][-1],
                "m_break_final_kg_s": data["h1Break.m_break"][-1],
                "min_phase": np.min(data["vessel.medium.phase"]),
                "max_phase": np.max(data["vessel.medium.phase"]),
                "max_input_clamped": np.max(data["h1Break.inputClamped"]),
                "max_rel_p_vs_dassl_1e8": max_scaled_difference(
                    time,
                    data["vessel.medium.p"],
                    ref_time,
                    ref_data["vessel.medium.p"],
                    5e6,
                ),
                "max_rel_h_vs_dassl_1e8": max_scaled_difference(
                    time,
                    data["vessel.medium.h"],
                    ref_time,
                    ref_data["vessel.medium.h"],
                    5e5,
                ),
                "max_rel_m_break_vs_dassl_1e8": max_scaled_difference(
                    time,
                    data["h1Break.m_break"],
                    ref_time,
                    ref_data["h1Break.m_break"],
                    1e-3,
                ),
                **balance,
            }
        )

    output = ROOT / "06_modelica_solver_benchmark.csv"
    with output.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print(output)
    for row in rows:
        print(
            row["solver"],
            row["tolerance"],
            "steps=", row["accepted_steps"],
            "Jac=", row["jacobian_evaluations"],
            "dp=", f'{row["max_rel_p_vs_dassl_1e8"]:.3e}',
            "dm=", f'{row["max_rel_m_break_vs_dassl_1e8"]:.3e}',
        )


if __name__ == "__main__":
    main()
