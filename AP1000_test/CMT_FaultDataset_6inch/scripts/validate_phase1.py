import csv
from datetime import date
from pathlib import Path

import numpy as np

from dymola_mat import read_dymola_mat

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "cases_phase1.csv"
RESULTS = ROOT / "results_mat"
RUNS = ROOT / "runs"
QA = ROOT / "qa"


def close(a, b, tolerance=2e-3):
    return np.isfinite(a) and abs(a - b) <= tolerance


def exact_event(values):
    valid = values[np.isfinite(values) & (values < 1e30)]
    return float(valid[-1]) if valid.size else np.nan


def check_case(case):
    case_id = case["case_id"]
    mat = RESULTS / f"{case_id}.mat"
    log = RUNS / case_id / "run.log"
    reasons = []
    success_flag = log.exists() and "success=true" in log.read_text(errors="replace")
    if not success_flag:
        reasons.append("run.log does not report success=true")
    if not mat.exists():
        return "FAILED", ["result MAT missing"] + reasons, np.nan
    try:
        names, time, series = read_dymola_mat(mat)
    except Exception as exc:
        return "FAILED", reasons + [f"MAT read error: {exc}"], np.nan
    stop_time = float(time[-1])
    if stop_time < 2399.9:
        reasons.append(f"ended at {stop_time:.6g} s")
    required = ["CMT_mass_fraction_true", "CMT_mass_fraction_measured",
                "AOV_A_actual_opening", "AOV_B_actual_opening", "CMT_flow"]
    missing = [name for name in required if name not in names]
    if missing:
        reasons.append("missing variables: " + ";".join(missing))
        return "FAILED", reasons, stop_time
    values = {name: series(name) for name in required}
    if any(not np.all(np.isfinite(value)) for value in values.values()):
        reasons.append("NaN or Inf in required variables")
    for name in ["CMT_mass_fraction_true", "CMT_mass_fraction_measured",
                 "AOV_A_actual_opening", "AOV_B_actual_opening"]:
        if np.nanmin(values[name]) < -1e-7 or np.nanmax(values[name]) > 1 + 1e-7:
            reasons.append(f"{name} outside [0,1]")
    mode = int(case["fault_mode"])
    max_a = float(np.nanmax(values["AOV_A_actual_opening"]))
    max_b = float(np.nanmax(values["AOV_B_actual_opening"]))
    expected_a = float(case["AOV_A_opening"])
    expected_b = float(case["AOV_B_opening"])
    if mode in (1, 2) and not close(max_a, expected_a):
        reasons.append(f"AOV A max {max_a:.6g} != {expected_a:.6g}")
    if mode == 1 and not close(max_b, 1.0):
        reasons.append(f"F1 AOV B max {max_b:.6g} != 1")
    if mode == 2 and not close(max_b, expected_b):
        reasons.append(f"F2 AOV B max {max_b:.6g} != {expected_b:.6g}")
    if mode == 3 and (not close(max_a, 1.0) or not close(max_b, 1.0)):
        reasons.append("F3 valve openings changed")
    if mode == 4:
        bias = float(case["sensor_bias"])
        expected = np.clip(values["CMT_mass_fraction_true"] + bias, 0, 1)
        error = float(np.nanmax(np.abs(values["CMT_mass_fraction_measured"] - expected)))
        if error > 2e-6:
            reasons.append(f"sensor equation max error {error:.6g}")
    if mode == 5 and all(name in names for name in ["t_S", "t_CMT_command"]):
        delay = exact_event(series("t_CMT_command")) - exact_event(series("t_S"))
        expected_delay = 2 + float(case["extra_command_delay"])
        if abs(delay - expected_delay) > 1e-3:
            reasons.append(f"command delay {delay:.6g} != {expected_delay:.6g}")
    if mode == 6 and all(name in names for name in ["CMT_ideal_command", "CMT_faulted_command"]):
        if np.nanmax(np.abs(series("CMT_ideal_command") - series("CMT_faulted_command"))) > 1e-7:
            reasons.append("F6 command timing differs from baseline command")
    return ("PASSED" if not reasons else "FAILED"), reasons, stop_time


def main():
    QA.mkdir(parents=True, exist_ok=True)
    with CONFIG.open(encoding="utf-8-sig", newline="") as stream:
        cases = list(csv.DictReader(stream))
        fields = list(cases[0])
    if "expected_propagation_path" not in fields:
        fields.append("expected_propagation_path")
    propagation = {
        "0": "NORMAL: no injected CMT fault",
        "1": "V014 equivalent valve-group capacity down -> CMT flow down -> CMT depletion and ADS timing change -> RCS/ACC response change",
        "2": "V014/V015 equivalent valve-group capacity down -> CMT injection strongly reduced -> ADS timing change or non-actuation -> RCS/ACC response change",
        "3": "CMT injection resistance up -> pressure-flow relation changes -> CMT flow down -> CMT depletion/ADS timing change -> RCS/ACC response change",
        "4": "CMT level measurement biased -> ADS inventory signal biased -> ADS timing change -> RCS pressure and ACC/IRWST timing change",
        "5": "CMT command delayed -> CMT opening and flow delayed -> RCS depressurization/inventory response changes -> ADS/ACC timing change",
        "6": "CMT command on time but actuator slow -> CMT flow builds slowly -> RCS inventory response changes -> ADS/ACC timing change",
    }
    summaries = []
    failures = []
    today = date.today().isoformat()
    for case in cases:
        case["expected_propagation_path"] = propagation[case["fault_mode"]]
        status, reasons, stop_time = check_case(case)
        case["simulation_status"] = status
        case["result_file"] = str(RESULTS / f"{case['case_id']}.mat") if status == "PASSED" else ""
        case["simulation_date"] = today
        row = {"case_id": case["case_id"], "status": status,
               "stop_time_reached": stop_time, "reasons": " | ".join(reasons)}
        summaries.append(row)
        if status != "PASSED":
            failures.append(row)
    with CONFIG.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(cases)
    for filename, rows in [("case_summary.csv", summaries), ("failure_cases.csv", failures)]:
        with (QA / filename).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=["case_id", "status", "stop_time_reached", "reasons"])
            writer.writeheader()
            writer.writerows(rows)
    print(f"passed={len(cases) - len(failures)} failed={len(failures)}")
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
