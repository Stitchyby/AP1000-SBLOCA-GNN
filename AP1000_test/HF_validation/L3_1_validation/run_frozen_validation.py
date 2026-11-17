"""Read-only L3-1 comparison against the frozen physical Hybrid model."""

from __future__ import annotations

import csv
import json
import math
from pathlib import Path
import sys

import numpy as np
from iapws.iapws97 import _TSat_P


HERE = Path(__file__).resolve().parent
HF_VALIDATION = HERE.parent
HF_ROOT = Path(r"D:\TRANSFORM_Codex\HF")
sys.path.insert(0, str(HF_VALIDATION))
sys.path.insert(0, str(HF_ROOT))

from HF_M0_M1.baseline.solver_hf1971 import HF1971Config  # noqa: E402
from HF_M0_M1.m2_ehf_h1.solver_ehf_h1 import (  # noqa: E402
    DarcyHydraulicModel,
    FastIAPWS97WaterProperties,
    M2EHFH1Solver,
)
from HF_M0_M1.scripts.patch_n20_marviken_unstable_k import N20Solver  # noqa: E402
from HF_surrogate_round1.reference_outputs import hybrid_critical_outputs  # noqa: E402


INPUT = HF_VALIDATION / "L3_1_uniform_dataset" / "L3_1_complete_6_195s_1s.csv"
OUTPUT = HERE / "results"
FIELDS = (
    "scenario", "time_s", "P0_Pa", "T0_K", "subcooling_K", "Pb_Pa",
    "K_entry", "epsilon_m", "D_m", "L_m", "G_exp_kg_m2_s", "G_pred_kg_m2_s",
    "m_dot_exp_kg_s", "m_dot_pred_kg_s", "relative_error_pct", "Pc_N20_Pa",
    "Pc_EHF_Pa", "Pc_blend_Pa", "zeta_h_EHF", "f_D_EHF", "w_EHF",
    "screen", "status", "error",
)


def scenarios(assumptions: dict) -> list[tuple[str, float, float]]:
    hydraulic = assumptions["hydraulic_assumptions"]
    items = [
        (f"rounded_K{k:g}_eps{epsilon * 1e6:g}um", k, epsilon)
        for k in hydraulic["K_entry_rounded_scenarios"]
        for epsilon in hydraulic["epsilon_m_scenarios"]
    ]
    items.append((
        "sharp_edge_stress_only", hydraulic["sharp_edge_stress_K_entry"],
        hydraulic["sharp_edge_stress_epsilon_m"],
    ))
    return items


def summarize(rows: list[dict], screen: str) -> dict:
    valid = [row for row in rows if row["screen"] == screen and row["status"] == "OK"]
    if not valid:
        return {"count": 0}
    errors = np.array([float(row["relative_error_pct"]) for row in valid])
    return {
        "count": len(valid),
        "time_start_s": min(int(row["time_s"]) for row in valid),
        "time_end_s": max(int(row["time_s"]) for row in valid),
        "MAPE_pct": float(np.mean(np.abs(errors))),
        "bias_pct": float(np.mean(errors)),
        "median_absolute_error_pct": float(np.median(np.abs(errors))),
        "P90_absolute_error_pct": float(np.percentile(np.abs(errors), 90)),
    }


def main() -> None:
    assumptions = json.loads((HERE / "assumptions.json").read_text(encoding="utf-8"))
    source = list(csv.DictReader(INPUT.open(encoding="utf-8", newline="")))
    geometry = assumptions["geometry"]
    area = geometry["break_area_m2"]
    diameter = math.sqrt(4.0 * area / math.pi)
    length = geometry["constant_area_length_m"]
    screen = assumptions["state_screen"]
    config = HF1971Config(scan_points=60)
    n20_solver = N20Solver(properties=FastIAPWS97WaterProperties(), config=config)
    ehf_solver = M2EHFH1Solver(config=config)
    predictions = []

    for name, k_entry, epsilon in scenarios(assumptions):
        hydraulic = DarcyHydraulicModel(
            D=diameter, L=length, epsilon=epsilon, K_entry=k_entry,
        )
        for raw in source:
            time_s = int(raw["time_s"])
            p0 = float(raw["P_upstream_Pa"])
            t0 = float(raw["T_upstream_K"])
            pb = float(raw["Pb_Pa"])
            g_exp = float(raw["G_exp_kg_m2_s"])
            subcooling = _TSat_P(p0 * 1e-6) - t0
            row = {
                "scenario": name, "time_s": time_s, "P0_Pa": p0, "T0_K": t0,
                "subcooling_K": subcooling, "Pb_Pa": pb, "K_entry": k_entry,
                "epsilon_m": epsilon, "D_m": diameter, "L_m": length,
                "G_exp_kg_m2_s": g_exp, "m_dot_exp_kg_s": g_exp * area,
                "screen": "", "status": "NOT_APPLICABLE", "error": "",
            }
            if subcooling < screen["extended_min_subcooling_K"]:
                row["screen"] = "OUTSIDE_LIQUID_DOMAIN"
                predictions.append(row)
                continue
            row["screen"] = (
                "PRIMARY" if subcooling >= screen["primary_min_subcooling_K"]
                else "NEAR_SATURATION_SECONDARY"
            )
            try:
                n20 = n20_solver.solve(
                    p0, D=diameter, L=length, epsilon=epsilon, K_entry=k_entry, T0=t0,
                )
                ehf = ehf_solver.solve(
                    p0, Pb=pb, D=diameter, hydraulic_model=hydraulic, T0=t0,
                )
                if min(n20.Pt, ehf.Pt) <= pb:
                    row["screen"] = "NOT_CHOKED_BY_BOTH_BRANCHES"
                    predictions.append(row)
                    continue
                combined = hybrid_critical_outputs(
                    ehf.Gc, ehf.Pt, n20.Gc, n20.Pt,
                    ehf.subcooling_K, p0, pb,
                )
                gc = float(combined["Gc"])
                row.update({
                    "G_pred_kg_m2_s": gc,
                    "m_dot_pred_kg_s": gc * area,
                    "relative_error_pct": 100.0 * (gc / g_exp - 1.0),
                    "Pc_N20_Pa": n20.Pt,
                    "Pc_EHF_Pa": ehf.Pt,
                    "Pc_blend_Pa": float(combined["Pc"]),
                    "zeta_h_EHF": ehf.zeta_h,
                    "f_D_EHF": ehf.f_D,
                    "w_EHF": float(combined["w_EHF"]),
                    "status": "OK",
                })
            except (ArithmeticError, ValueError, RuntimeError) as exc:
                row["status"] = "SOLVER_FAILED"
                row["error"] = f"{type(exc).__name__}: {exc}"
            predictions.append(row)

    OUTPUT.mkdir(exist_ok=True)
    with (OUTPUT / "pointwise.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(predictions)
    summary = {
        "method": "Frozen M2-HYB-1-2K4K physical model, no L3-1 flow calibration",
        "nominal_scenario": "rounded_K0.15_eps25um",
        "scenario_metrics": {
            name: {
                "primary": summarize([row for row in predictions if row["scenario"] == name], "PRIMARY"),
                "near_saturation_secondary": summarize(
                    [row for row in predictions if row["scenario"] == name],
                    "NEAR_SATURATION_SECONDARY",
                ),
            }
            for name, _, _ in scenarios(assumptions)
        },
        "note": "Error rows are correlated samples from one transient, not independent test runs",
    }
    (OUTPUT / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
