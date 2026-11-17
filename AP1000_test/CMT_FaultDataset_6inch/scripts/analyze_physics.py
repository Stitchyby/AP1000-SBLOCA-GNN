import csv
from pathlib import Path

import numpy as np

from dymola_mat import read_dymola_mat

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results_mat"
CONFIG = ROOT / "config" / "cases_phase1.csv"
OUT = ROOT / "qa" / "physics_comparison.csv"


def exact_event(values):
    valid = values[np.isfinite(values) & (values < 1e30)]
    return float(valid[-1]) if valid.size else np.nan


def first_crossing(time, values, threshold):
    hits = np.flatnonzero(values >= threshold)
    return float(time[hits[0]]) if hits.size else np.nan


def integrate_positive(time, values):
    return float(np.trapezoid(np.maximum(values, 0), time))


def main():
    with CONFIG.open(encoding="utf-8-sig", newline="") as stream:
        cases = list(csv.DictReader(stream))
    rows = []
    for case in cases:
        case_id = case["case_id"]
        names, time, series = read_dymola_mat(RESULTS / f"{case_id}.mat")
        mask = time >= 400
        t = time[mask]
        cmt_flow = series("CMT_flow")[mask]
        acc_flow = series("ACC_mass_flow")[mask]
        irwst_flow = series("IRWST_mass_flow")[mask]
        ads123_flow = series("ADS123_mass_flow")[mask]
        ads4_flow = series("ADS4_mass_flow")[mask]
        cmt_frac = series("CMT_mass_fraction_true")[mask]
        pzr = series("PZR_pressure")[mask] / 1e6
        core_t = series("core_outlet_temperature")[mask]
        a_open = series("AOV_A_actual_opening")[mask]
        rows.append({
            "case_id": case_id,
            "fault_mode": case["fault_mode"],
            "fault_class": case["fault_class"],
            "severity": case["fault_severity"],
            "CMT_peak_flow_kg_s": float(np.nanmax(cmt_flow)),
            "CMT_injected_mass_kg": integrate_positive(t, cmt_flow),
            "CMT_fraction_final": float(cmt_frac[-1]),
            "CMT_fraction_min": float(np.nanmin(cmt_frac)),
            "t_AOV_A_50pct": first_crossing(t, a_open, 0.5),
            "PZR_pressure_min_MPa": float(np.nanmin(pzr)),
            "PZR_pressure_final_MPa": float(pzr[-1]),
            "core_outlet_T_max_K": float(np.nanmax(core_t)),
            "ACC_injected_mass_kg": integrate_positive(t, acc_flow),
            "IRWST_injected_mass_kg": integrate_positive(t, irwst_flow),
            "ADS123_released_mass_kg": integrate_positive(t, ads123_flow),
            "ADS4_released_mass_kg": integrate_positive(t, ads4_flow),
            "t_CMT_command": exact_event(series("t_CMT_command")),
            "t_ADS1": exact_event(series("t_ADS1")),
            "t_ADS4": exact_event(series("t_ADS4")),
        })
    baseline = next(row for row in rows if row["case_id"] == "B000")
    for row in rows:
        for name in ["CMT_peak_flow_kg_s", "CMT_injected_mass_kg",
                     "PZR_pressure_min_MPa", "PZR_pressure_final_MPa",
                     "core_outlet_T_max_K", "ACC_injected_mass_kg"]:
            row[f"{name}_vs_B000_pct"] = 100 * (row[name] - baseline[name]) / baseline[name]
        row["t_ADS1_shift_s"] = row["t_ADS1"] - baseline["t_ADS1"]
        row["t_ADS4_shift_s"] = row["t_ADS4"] - baseline["t_ADS4"]
    fields = list(rows[0])
    with OUT.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
