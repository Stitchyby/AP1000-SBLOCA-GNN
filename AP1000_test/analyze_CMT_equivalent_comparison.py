import json
import sys
from pathlib import Path

import numpy as np

from analyze_symmetry_mat import DymolaResult


BREAK_TIME = 400.0


def first_time(time, condition):
    indices = np.flatnonzero(condition)
    return float(time[indices[0]]) if indices.size else None


def summarize(path):
    result = DymolaResult(path)
    time = result.time

    cmt_flow = result.series("PHS.CMT_OUT_Equivalent.m_flow")
    if "PHS.CMT1_OUT_Equivalent.m_flow" in result.lookup:
        cmt_flow = cmt_flow + result.series("PHS.CMT1_OUT_Equivalent.m_flow")

    cmt_fraction = result.series("PHS.CMT_MassFraction.y")
    acc_flow = result.series("PHS.ACC_Valve.m_flow")
    irwst_flow = result.series("PHS.IRWST_Valve.m_flow")
    ads123 = result.series("PHS.CS.ADS123_relief_opening_cmd.y")
    ads4 = result.series("PHS.CS.ADS4_opening_cmd.y")

    absolute = {
        "trip": first_time(time, result.series("PHS.CS.tripSignal") > 0.5),
        "S_signal": first_time(time, result.series("PHS.CS.S_signal") > 0.5),
        "CMT_injection": first_time(time, cmt_flow > 0.01),
        "ACC_injection": first_time(time, acc_flow > 0.01),
        "CMT_low_67p5": first_time(time, cmt_fraction <= 0.675),
        "ADS1": first_time(time, ads123 > 1e-6),
        "ADS2": first_time(time, ads123 > 1.0 / 3.0 + 1e-6),
        "ADS3": first_time(time, ads123 > 2.0 / 3.0 + 1e-6),
        "ADS4": first_time(time, ads4 > 1e-6),
        "IRWST_injection": first_time(time, irwst_flow > 0.01),
    }

    # Use the controller's latched event times when available. These are not
    # limited by the 1.667 s output grid used for the 2400 s run.
    if "PHS.CS.t_ADS1_low_level" in result.lookup:
        low_level = float(result.series("PHS.CS.t_ADS1_low_level")[-1])
        ads1 = float(result.series("PHS.CS.t_ADS1_actual")[-1])
        ads4_time = float(result.series("PHS.CS.t_ADS4_actual")[-1])
        ads2_delay = float(result.series(
            "PHS.CS.ADS2_delay_after_ADS1_effective")[-1])
        ads3_delay = float(result.series(
            "PHS.CS.ADS3_delay_after_ADS2_effective")[-1])
        irwst_delay = float(result.series(
            "PHS.CS.IRWST_delay_after_ADS4_effective")[-1])
        absolute.update({
            "CMT_low_67p5": low_level,
            "ADS1": ads1,
            "ADS2": ads1 + ads2_delay,
            "ADS3": ads1 + ads2_delay + ads3_delay,
            "ADS4": ads4_time,
            "IRWST_injection": ads4_time + irwst_delay,
        })
    relative = {
        key: None if value is None else value - BREAK_TIME
        for key, value in absolute.items()
    }

    return {
        "path": str(Path(path).resolve()),
        "accepted_end": float(time[-1]),
        "result_points": int(time.size),
        "events_absolute_s": absolute,
        "events_after_break_s": relative,
        "CMT_final_fraction": float(cmt_fraction[-1]),
        "CMT_peak_flow_kg_s": float(np.max(cmt_flow[time >= BREAK_TIME])),
        "ACC_peak_flow_kg_s": float(np.max(acc_flow[time >= BREAK_TIME])),
        "IRWST_peak_flow_kg_s": float(np.max(irwst_flow[time >= BREAK_TIME])),
    }


def main():
    summaries = {Path(path).stem: summarize(path) for path in sys.argv[1:]}
    print(json.dumps(summaries, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
