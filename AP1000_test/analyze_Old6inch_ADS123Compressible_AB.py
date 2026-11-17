import json
import sys
from pathlib import Path

import numpy as np

import analyze_Old6inch_PreTest_Baseline as baseline_tools
from analyze_Old6inch_PreTest_Baseline import (
    DymolaResult,
    dslog_analysis,
    duration,
    dynamic_series,
    finite,
    first_true,
    other_events,
    phase_analysis,
    pzr_summary,
    transitions,
    true_intervals,
)


def valve_data(result, prefix):
    t = result.time
    end = float(t[-1])
    opening = dynamic_series(result, prefix + ".opening")
    flow = dynamic_series(result, prefix + ".m_flow")
    p_a = dynamic_series(result, prefix + ".port_a.p")
    p_b = dynamic_series(result, prefix + ".port_b.p")
    raw_dp = p_a - p_b
    abnormal = (opening > 1e-6) & (raw_dp > 0) & (np.abs(flow) < 0.01)
    return {
        "first_open": first_true(t, opening > 1e-6),
        "first_nonzero_flow": first_true(t, np.abs(flow) >= 0.01),
        "positive_dp_near_zero_flow_first": first_true(t, abnormal),
        "positive_dp_near_zero_flow_duration_total": duration(t, abnormal, 0, end),
        "positive_dp_near_zero_flow_duration_1200_end": duration(t, abnormal, 1200, end),
        "positive_dp_near_zero_flow_intervals_1200_end": true_intervals(t, abnormal, 1200, end),
        "raw_dp_minmax_1200_end": [
            finite(np.min(raw_dp[t >= 1200])), finite(np.max(raw_dp[t >= 1200]))
        ],
        "final": {
            "opening": finite(opening[-1]),
            "m_flow": finite(flow[-1]),
            "p_a": finite(p_a[-1]),
            "p_b": finite(p_b[-1]),
            "raw_dp": finite(raw_dp[-1]),
        },
    }


def valves(result):
    t = result.time
    end = float(t[-1])
    acc_flow = dynamic_series(result, "PHS.ACC_Valve.m_flow")
    acc_dp = dynamic_series(result, "PHS.ACC_Valve.dp")
    acc_on = np.abs(acc_flow) >= 0.01
    command = dynamic_series(result, "PHS.CS.ADS123_relief_opening_cmd.y")
    ads4_command = dynamic_series(result, "PHS.CS.ADS4_opening_cmd.y")
    return {
        "ACC": {
            "switch_count_1200_end": len(transitions(t, acc_on, 1200, end)),
            "dp_sign_switches_1200_end": len(transitions(t, acc_dp > 0, 1200, end)),
            "flow_minmax_1200_end": [
                finite(np.min(acc_flow[t >= 1200])), finite(np.max(acc_flow[t >= 1200]))
            ],
            "dp_minmax_1200_end": [
                finite(np.min(acc_dp[t >= 1200])), finite(np.max(acc_dp[t >= 1200]))
            ],
        },
        "ADS123": valve_data(result, "PHS.ADS123_Valve"),
        "ADS4": valve_data(result, "PHS.ADS4_Valve"),
        "stage_openings": {
            "ADS1": first_true(t, command > 1e-6),
            "ADS2": first_true(t, command > (1.0 / 3.0 + 1e-6)),
            "ADS3": first_true(t, command > (2.0 / 3.0 + 1e-6)),
            "ADS4": first_true(t, ads4_command > 1e-6),
        },
    }


def milestone_speeds(status):
    points = sorted((float(k), float(v)) for k, v in status["milestones"].items())
    rows = []
    for (sim0, wall0), (sim1, wall1) in zip(points[:-1], points[1:]):
        wall_delta = wall1 - wall0
        rows.append({
            "simulation_window": [sim0, sim1],
            "wall_seconds": wall_delta,
            "simulation_seconds_per_wall_second":
                None if wall_delta <= 0 else (sim1 - sim0) / wall_delta,
        })
    return rows


def hf_break_summary(result):
    prefix = "PHS.breakmodel1"
    if prefix + ".confidence" not in result.lookup:
        return None
    t = result.time
    active = t >= 400
    opening = dynamic_series(result, prefix + ".openingActual")
    flow = dynamic_series(result, prefix + ".m_break")
    confidence = dynamic_series(result, prefix + ".confidence")
    clamped = dynamic_series(result, prefix + ".inputClamped") > 0.5
    choked = dynamic_series(result, prefix + ".chokedFlag") > 0.5
    p_raw = dynamic_series(result, prefix + ".p_up_raw")
    p_used = dynamic_series(result, prefix + ".p_up")
    h_raw = dynamic_series(result, prefix + ".h_up_raw")
    h_used = dynamic_series(result, prefix + ".h_up")
    g_ideal = dynamic_series(result, prefix + ".G_ideal")
    return {
        "first_open": first_true(t, opening > 1e-6),
        "first_nonzero_flow": first_true(t, flow >= 0.01),
        "flow_minmax_400_end": [finite(np.min(flow[active])), finite(np.max(flow[active]))],
        "flow_final": finite(flow[-1]),
        "released_mass_400_end": finite(np.trapezoid(flow[active], t[active])),
        "confidence_minmean_400_end": [
            finite(np.min(confidence[active])), finite(np.mean(confidence[active]))
        ],
        "confidence_below_0p5_fraction_400_end": finite(
            np.mean(confidence[active] < 0.5)
        ),
        "input_clamped_duration_400_end": duration(t, clamped, 400, float(t[-1])),
        "input_clamped_fraction_400_end": duration(
            t, clamped, 400, float(t[-1])
        ) / max(float(t[-1]) - 400, 1e-12),
        "choked_fraction_400_end": duration(
            t, choked, 400, float(t[-1])
        ) / max(float(t[-1]) - 400, 1e-12),
        "p_up_raw_minmax_400_end": [
            finite(np.min(p_raw[active])), finite(np.max(p_raw[active]))
        ],
        "p_up_used_minmax_400_end": [
            finite(np.min(p_used[active])), finite(np.max(p_used[active]))
        ],
        "h_up_raw_minmax_400_end": [
            finite(np.min(h_raw[active])), finite(np.max(h_raw[active]))
        ],
        "h_up_used_minmax_400_end": [
            finite(np.min(h_used[active])), finite(np.max(h_used[active]))
        ],
        "G_ideal_minmax_400_end": [
            finite(np.min(g_ideal[active])), finite(np.max(g_ideal[active]))
        ],
    }


def main():
    mat_path = Path(sys.argv[1])
    dslog_path = Path(sys.argv[2])
    status_path = Path(sys.argv[3])
    baseline_path = Path(sys.argv[4])
    output_path = Path(sys.argv[5])

    baseline_tools.WINDOWS = [
        (0, 800), (800, 900), (900, 1000), (1000, 1100), (1100, 1200),
        (1200, 1250), (1250, 1300), (1300, 1400), (1400, 1600),
        (1600, 1800), (1800, 2001),
    ]
    result = DymolaResult(mat_path)
    status = json.loads(status_path.read_text(encoding="utf-8"))
    old = json.loads(baseline_path.read_text(encoding="utf-8"))
    new_valves = valves(result)
    ads4_type = (
        "ValveVaporizing"
        if "PHS.ADS4_Valve.p_in" in result.lookup
        else "ValveCompressible"
    )
    summary = {
        "model": "TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_Final.Examples.AP1000_SBLOCA_Top",
        "change": (
            "ADS123 ValveVaporizing -> ValveCompressible; "
            f"ADS4 type: {ads4_type}"
        ),
        "accepted_end": float(result.time[-1]),
        "result_points": int(result.time.size),
        "wall_status": status,
        "milestone_speeds": milestone_speeds(status),
        "phase": phase_analysis(result),
        "valves": new_valves,
        "events": other_events(result),
        "hf_break": hf_break_summary(result),
        "pzr_final": pzr_summary(result),
        "dslog_analysis": dslog_analysis(dslog_path),
        "comparison": {
            "baseline_accepted_end": old["accepted_end"],
            "new_accepted_end": float(result.time[-1]),
            "baseline_wall_seconds": old["wall_status"]["wall_elapsed"],
            "new_wall_seconds": status["wall_elapsed"],
            "baseline_ADS123_positive_dp_near_zero_flow_duration_1200_end":
                old["valves"]["ADS"]["ADS123"]["abnormal_duration_1200_end"],
            "new_ADS123_positive_dp_near_zero_flow_duration_1200_end":
                new_valves["ADS123"]["positive_dp_near_zero_flow_duration_1200_end"],
            "baseline_ACC_switches_1200_end": old["valves"]["ACC"]["switch_count_1200_end"],
            "new_ACC_switches_1200_end": new_valves["ACC"]["switch_count_1200_end"],
            "baseline_phase_first_chatter": old["phase"]["first_chatter"],
            "new_phase_first_chatter": phase_analysis(result)["first_chatter"],
        },
    }
    output_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary["comparison"], indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
