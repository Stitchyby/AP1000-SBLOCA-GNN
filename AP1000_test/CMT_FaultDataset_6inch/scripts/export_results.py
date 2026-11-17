import csv
from pathlib import Path

import numpy as np

from dymola_mat import read_dymola_mat

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "cases_phase1.csv"
RESULTS = ROOT / "results_mat"
DATA = ROOT / "data_csv"
EVENTS = ROOT / "events"

VARIABLES = [
    "CMT_level_true", "CMT_level_measured", "CMT_mass_fraction_true",
    "CMT_mass_fraction_measured", "CMT_ideal_command", "CMT_faulted_command",
    "AOV_A_command", "AOV_A_actual_opening", "AOV_B_command",
    "AOV_B_actual_opening", "CMT_actual_equivalent_opening", "CMT_flow",
    "CMT_outlet_pressure", "CMT_injection_node_pressure", "CMT_pressure_difference",
    "PZR_pressure", "hot_leg_pressure", "cold_leg_pressure", "core_inlet_flow",
    "core_outlet_temperature", "core_power", "break_mass_flow", "S_signal",
    "ADS1_low_level_signal", "ADS1_signal", "ADS123_command",
    "ADS123_actual_opening", "ADS123_mass_flow", "ADS4_signal", "ADS4_command",
    "ADS4_actual_opening", "ADS4_mass_flow", "ACC_remaining_fraction",
    "ACC_mass_flow", "IRWST_command", "IRWST_actual_opening", "IRWST_mass_flow",
]
EVENT_VARS = ["t_trip", "t_S", "t_CMT_command", "t_ADS1_low_level",
              "t_ADS1", "t_ADS2", "t_ADS3", "t_ADS4"]


def exact_event(values):
    valid = values[np.isfinite(values) & (values < 1e30)]
    return float(valid[-1]) if valid.size else np.nan


def first_flow_time(time, values, threshold=1.0):
    hits = np.flatnonzero(np.abs(values) > threshold)
    return float(time[hits[0]]) if hits.size else np.nan


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    EVENTS.mkdir(parents=True, exist_ok=True)
    with CONFIG.open(encoding="utf-8-sig", newline="") as stream:
        cases = list(csv.DictReader(stream))
    event_summary = []
    for case in cases:
        case_id = case["case_id"]
        mat = RESULTS / f"{case_id}.mat"
        if not mat.exists():
            continue
        names, time, series = read_dymola_mat(mat)
        if time[-1] < 2399.9:
            continue
        grid = np.arange(0, 2400.0001, 0.5)
        available = [name for name in VARIABLES if name in names]
        with (DATA / f"{case_id}.csv").open("w", newline="", encoding="utf-8-sig") as out:
            label_fields = ["case_id", "fault_mode", "fault_class", "fault_component",
                            "fault_severity", "expected_propagation_path"]
            writer = csv.writer(out)
            writer.writerow(["time"] + available + label_fields)
            interpolated = {name: np.interp(grid, time, series(name)) for name in available}
            for idx, stamp in enumerate(grid):
                writer.writerow([stamp] + [interpolated[name][idx] for name in available] +
                                [case[key] for key in label_fields])
        event_rows = [{"event": "t_break", "time": 400.0, "definition": "configured break time"}]
        for name in EVENT_VARS:
            value = exact_event(series(name)) if name in names else np.nan
            event_rows.append({"event": name, "time": value, "definition": "model exact event time"})
        for event, variable in [("t_CMT_flow_start", "CMT_flow"),
                                ("t_ACC_start", "ACC_mass_flow"),
                                ("t_IRWST_start", "IRWST_mass_flow")]:
            value = first_flow_time(time, series(variable)) if variable in names else np.nan
            event_rows.append({"event": event, "time": value,
                               "definition": "first abs(m_flow) > 1 kg/s"})
        with (EVENTS / f"{case_id}_events.csv").open("w", newline="", encoding="utf-8-sig") as out:
            writer = csv.DictWriter(out, fieldnames=["event", "time", "definition"])
            writer.writeheader()
            writer.writerows(event_rows)
        summary = {"case_id": case_id}
        summary.update({row["event"]: row["time"] for row in event_rows})
        event_summary.append(summary)
    event_fields = ["case_id", "t_break", "t_trip", "t_S", "t_CMT_command",
                    "t_CMT_flow_start", "t_ADS1_low_level", "t_ADS1", "t_ADS2",
                    "t_ADS3", "t_ADS4", "t_ACC_start", "t_IRWST_start"]
    with (ROOT / "qa" / "event_summary.csv").open("w", newline="", encoding="utf-8-sig") as out:
        writer = csv.DictWriter(out, fieldnames=event_fields)
        writer.writeheader()
        writer.writerows(event_summary)


if __name__ == "__main__":
    main()
