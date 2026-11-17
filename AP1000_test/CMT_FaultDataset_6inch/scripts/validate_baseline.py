import csv
from pathlib import Path

import numpy as np

from dymola_mat import read_dymola_mat

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT.parent / "Baseline_246_Unified_PRHR355_20260820" / "6inch_2400" / "Baseline_6inch_2400.mat"
CANDIDATE = ROOT / "baseline_gate" / "CMTFI_Baseline_6inch_2400.mat"
OUT = ROOT / "qa" / "baseline_comparison.csv"

VARIABLES = [
    ("PZR_pressure", "PZR_pressure", "PHS.pressurizer.drum2Phase.p"),
    ("CMT_fraction", "CMT_mass_fraction_true", "PHS.CMT.liquidVolumeFraction"),
    ("CMT_flow", "CMT_flow", "PHS.CMT_OUT_Equivalent.m_flow"),
    ("ADS123_flow", "ADS123_mass_flow", "PHS.ADS123_Valve.port_a.m_flow"),
    ("ADS4_flow", "ADS4_mass_flow", "PHS.ADS4_Valve.port_a.m_flow"),
    ("ACC_flow", "ACC_mass_flow", "PHS.ACC_Valve.m_flow"),
    ("core_outlet_temperature", "core_outlet_temperature", "PHS.T_Core_Outlet.T"),
]
EVENTS = [
    ("t_trip", "t_trip", "PHS.CS.t_trip_actual"),
    ("t_S", "t_S", "PHS.CS.t_S_actual"),
    ("t_ADS1", "t_ADS1", "PHS.CS.t_ADS1_actual"),
    ("t_ADS4", "t_ADS4", "PHS.CS.t_ADS4_actual"),
]


def final_event(values):
    valid = values[np.isfinite(values) & (values < 1e30)]
    return float(valid[-1]) if valid.size else np.nan


def main():
    ref_names, ref_t, ref_series = read_dymola_mat(REFERENCE)
    new_names, new_t, new_series = read_dymola_mat(CANDIDATE)
    if ref_t[-1] < 2399.9 or new_t[-1] < 2399.9:
        raise SystemExit(f"baseline did not reach StopTime: reference={ref_t[-1]}, candidate={new_t[-1]}")
    grid = np.linspace(0, 2400, 4801)
    rows = []
    passed = True
    for label, new_var, ref_var in VARIABLES:
        if new_var not in new_names or ref_var not in ref_names:
            rows.append({"item": label, "kind": "series", "status": "MISSING"})
            passed = False
            continue
        ref = np.interp(grid, ref_t, ref_series(ref_var))
        new = np.interp(grid, new_t, new_series(new_var))
        rmse = float(np.sqrt(np.mean((new - ref) ** 2)))
        scale = max(float(np.ptp(ref)), 0.01 * float(np.max(np.abs(ref))), 1e-12)
        nrmse_pct = 100 * rmse / scale
        status = "PASS" if nrmse_pct < 0.2 else "FAIL"
        passed &= status == "PASS"
        rows.append({"item": label, "kind": "series", "rmse": rmse,
                     "nrmse_pct": nrmse_pct, "status": status})
    for label, new_var, ref_var in EVENTS:
        if new_var not in new_names or ref_var not in ref_names:
            rows.append({"item": label, "kind": "event", "status": "MISSING"})
            passed = False
            continue
        new = final_event(new_series(new_var))
        ref = final_event(ref_series(ref_var))
        delta = abs(new - ref)
        status = "PASS" if delta <= 0.5 else "FAIL"
        passed &= status == "PASS"
        rows.append({"item": label, "kind": "event", "candidate": new,
                     "reference": ref, "absolute_delta": delta, "status": status})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fields = ["item", "kind", "candidate", "reference", "absolute_delta", "rmse", "nrmse_pct", "status"]
    with OUT.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print("PASS" if passed else "FAIL")
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
