"""Validate healthy B-family simulations before they enter the final dataset."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

SCRIPT_DIR = Path(__file__).resolve().parent
FINAL_ROOT = SCRIPT_DIR.parent
LEGACY_SCRIPTS = FINAL_ROOT.parent / "CMT_FaultDataset_6inch" / "scripts"
sys.path.insert(0, str(LEGACY_SCRIPTS))
from dymola_mat import read_dymola_mat  # noqa: E402

EXPECTED = {
    "B000": (3415e6, 15_513_203.909628, 322.15),
    "B001": (0.99 * 3415e6, 15_513_203.909628, 322.15),
    "B002": (1.01 * 3415e6, 15_513_203.909628, 322.15),
    "B003": (3415e6, 0.998 * 15_513_203.909628, 322.15),
    "B004": (3415e6, 1.002 * 15_513_203.909628, 322.15),
    "B005": (3415e6, 15_513_203.909628, 321.15),
    "B006": (3415e6, 15_513_203.909628, 323.15),
}


def scalar(series, name: str) -> float:
    values = np.asarray(series(name), dtype=float)
    finite = values[np.isfinite(values) & (np.abs(values) < 1e30)]
    return float(finite[-1]) if finite.size else np.nan


def first_time(time: np.ndarray, values: np.ndarray, threshold: float) -> float:
    hits = np.flatnonzero(np.abs(values) > threshold)
    return float(time[hits[0]]) if hits.size else np.nan


def extract(case_id: str, result_file: Path, log_file: Path) -> dict[str, object]:
    names, time, series = read_dymola_mat(result_file)
    names = set(names)
    required = {
        "CMT_fault_mode",
        "AOV_A_fault_opening",
        "AOV_B_fault_opening",
        "CMT_level_sensor_bias",
        "extra_CMT_delay",
        "CMT_fault_open_time",
        "PHS.CMT_OUT_Equivalent.downstreamResistanceMultiplier",
        "PHS.data.Q_total_th",
        "PHS.data.p_nominal",
        "PHS.data.T_CMT_start",
        "PHS.CS.data.Q_total_th",
        "PHS.CS.data.p_nominal",
        "PHS.CS.t_S_actual",
        "PHS.CS.t_ADS1_actual",
        "PHS.CS.t_ADS4_actual",
        "PHS.CS.CMT_INJ_opening_cmd.y",
        "PHS.CMT_OUT_Equivalent.V014_opening_effective",
        "PHS.CMT_OUT_Equivalent.V015_opening_effective",
        "PHS.CMT_OUT_Equivalent.m_flow",
        "PHS.CMT.liquidVolumeFraction",
        "PHS.pressurizer.drum2Phase.p",
        "PHS.ACC_Valve.m_flow",
        "PHS.IRWST_Valve.port_a.m_flow",
    }
    missing = sorted(required - names)
    if missing:
        raise KeyError(f"{case_id}: missing variables: {missing}")

    t_s = scalar(series, "PHS.CS.t_S_actual")
    t_ads1 = scalar(series, "PHS.CS.t_ADS1_actual")
    t_ads4 = scalar(series, "PHS.CS.t_ADS4_actual")
    cmt_cmd = np.asarray(series("PHS.CS.CMT_INJ_opening_cmd.y"), dtype=float)
    cmt_flow = np.asarray(series("PHS.CMT_OUT_Equivalent.m_flow"), dtype=float)
    acc_flow = np.asarray(series("PHS.ACC_Valve.m_flow"), dtype=float)
    irwst_flow = np.asarray(series("PHS.IRWST_Valve.port_a.m_flow"), dtype=float)
    aov_a = np.asarray(series("PHS.CMT_OUT_Equivalent.V014_opening_effective"), dtype=float)
    aov_b = np.asarray(series("PHS.CMT_OUT_Equivalent.V015_opening_effective"), dtype=float)
    cmt_fraction = np.asarray(series("PHS.CMT.liquidVolumeFraction"), dtype=float)
    pzr = np.asarray(series("PHS.pressurizer.drum2Phase.p"), dtype=float)
    t_command = first_time(time, cmt_cmd, 0.001)
    t_flow = first_time(time, cmt_flow, 1.0)
    t_acc = first_time(time, acc_flow, 1.0)
    t_irwst = first_time(time, irwst_flow, 1.0)

    q_expected, p_expected, t_expected = EXPECTED[case_id]
    reasons: list[str] = []
    log_text = log_file.read_text(errors="replace") if log_file.exists() else ""
    if "success=true" not in log_text:
        reasons.append("run.log does not contain success=true")
    if time[-1] < 2399.9:
        reasons.append(f"simulation stopped at {time[-1]:.3f} s")
    healthy_scalars = {
        "CMT_fault_mode": 0.0,
        "AOV_A_fault_opening": 1.0,
        "AOV_B_fault_opening": 1.0,
        "CMT_level_sensor_bias": 0.0,
        "extra_CMT_delay": 0.0,
        "CMT_fault_open_time": 1.0,
        "PHS.CMT_OUT_Equivalent.downstreamResistanceMultiplier": 1.0,
    }
    for name, expected in healthy_scalars.items():
        if not np.isclose(scalar(series, name), expected, rtol=0, atol=1e-8):
            reasons.append(f"{name} is not healthy")
    for name, expected in {
        "PHS.data.Q_total_th": q_expected,
        "PHS.CS.data.Q_total_th": q_expected,
        "PHS.data.p_nominal": p_expected,
        "PHS.CS.data.p_nominal": p_expected,
        "PHS.data.T_CMT_start": t_expected,
    }.items():
        # Dymola's result reader exposes scalar parameters at result precision
        # (typically float32), so tolerate only that serialization rounding.
        if not np.isclose(scalar(series, name), expected, rtol=1e-7, atol=1e-3):
            reasons.append(f"{name} differs from the requested nuisance value")
    if min(float(np.max(aov_a)), float(np.max(aov_b))) < 0.999:
        reasons.append("one or both healthy AOVs did not fully open")
    if not all(np.isfinite(x) for x in (t_s, t_command, t_flow, t_acc, t_ads1, t_ads4)):
        reasons.append("mandatory healthy event is missing")
    elif not (t_s < t_command <= t_flow + 1.0 < t_acc < t_ads1 < t_ads4):
        reasons.append("healthy event order is invalid")
    if np.isfinite(t_ads4) and t_ads4 + 60 < time[-1]:
        if float(np.min(cmt_cmd[time >= t_ads4 + 60])) < 0.999:
            reasons.append("CMT command closed after ADS-4")

    return {
        "case_id": case_id,
        "status": "PASSED" if not reasons else "FAILED",
        "stop_time_s": float(time[-1]),
        "initial_power_W": scalar(series, "PHS.data.Q_total_th"),
        "initial_RCS_pressure_Pa": scalar(series, "PHS.data.p_nominal"),
        "CMT_initial_temperature_K": scalar(series, "PHS.data.T_CMT_start"),
        "max_AOV_A": float(np.max(aov_a)),
        "max_AOV_B": float(np.max(aov_b)),
        "t_S_s": t_s,
        "t_CMT_command_s": t_command,
        "t_CMT_flow_s": t_flow,
        "t_ACC_s": t_acc,
        "t_ADS1_s": t_ads1,
        "t_ADS4_s": t_ads4,
        "t_IRWST_flow_s": t_irwst,
        "peak_CMT_flow_kg_s": float(np.max(cmt_flow)),
        "cumulative_CMT_kg": float(np.trapezoid(np.maximum(cmt_flow, 0), time)),
        "CMT_fraction_2400": float(cmt_fraction[-1]),
        "PZR_pressure_2400_MPa": float(pzr[-1] / 1e6),
        "reasons": " | ".join(reasons),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--runs", type=Path, required=True)
    parser.add_argument("--cases", nargs="+", default=list(EXPECTED))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    rows = [extract(case, args.results / f"{case}.mat", args.runs / case / "run.log") for case in args.cases]
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    for row in rows:
        print(
            row["case_id"], row["status"],
            f"tS={row['t_S_s']:.3f}", f"ADS1={row['t_ADS1_s']:.3f}",
            f"ADS4={row['t_ADS4_s']:.3f}", f"peak={row['peak_CMT_flow_kg_s']:.3f}",
            row["reasons"],
        )
    raise SystemExit(1 if any(row["status"] != "PASSED" for row in rows) else 0)


if __name__ == "__main__":
    main()
