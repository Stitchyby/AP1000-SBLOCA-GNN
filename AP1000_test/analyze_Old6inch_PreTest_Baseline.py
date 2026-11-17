import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from analyze_symmetry_mat import DymolaResult


WINDOWS = [
    (0, 800), (800, 900), (900, 1000), (1000, 1100), (1100, 1200),
    (1200, 1250), (1250, 1300), (1300, 1400), (1400, 1600),
]


def finite(value):
    return None if value is None or not math.isfinite(float(value)) else float(value)


def dynamic_series(result, name):
    values = np.asarray(result.series(name), dtype=float)
    if values.size == result.time.size:
        return values
    if values.size == 2:
        return np.interp(result.time, [result.time[0], result.time[-1]], values)
    raise ValueError(f"Unexpected series length for {name}: {values.size}")


def first_true(t, mask):
    idx = np.flatnonzero(mask)
    return finite(t[idx[0]]) if idx.size else None


def transitions(t, state, start=None, end=None):
    state = np.asarray(state, dtype=bool)
    idx = np.flatnonzero(state[1:] != state[:-1]) + 1
    times = t[idx]
    if start is not None:
        times = times[times >= start]
    if end is not None:
        times = times[times <= end]
    return [float(x) for x in times]


def duration(t, mask, start, end):
    clipped_t = np.clip(t, start, end)
    dt = np.maximum(0.0, np.diff(clipped_t))
    return float(np.sum(dt * np.asarray(mask[:-1], dtype=float)))


def true_intervals(t, mask, start=0.0, end=None):
    end = float(t[-1]) if end is None else end
    active = np.asarray(mask, dtype=bool) & (t >= start) & (t <= end)
    changes = np.flatnonzero(active[1:] != active[:-1]) + 1
    bounds = [0, *changes.tolist(), len(t) - 1]
    intervals = []
    for left, right in zip(bounds[:-1], bounds[1:]):
        if active[left]:
            intervals.append([float(max(t[left], start)), float(min(t[right], end))])
    return intervals


def phase_switch_times(t, values, start=0.0, end=None):
    phase = np.rint(values).astype(int)
    idx = np.flatnonzero(phase[1:] != phase[:-1]) + 1
    times = t[idx]
    before = phase[idx - 1]
    after = phase[idx]
    keep = times >= start
    if end is not None:
        keep &= times <= end
    return [(float(x), int(a), int(b)) for x, a, b in zip(times[keep], before[keep], after[keep])]


def first_chatter(switches, window=20.0, required=4):
    times = [item[0] for item in switches]
    left = 0
    for right, value in enumerate(times):
        while value - times[left] > window:
            left += 1
        if right - left + 1 >= required:
            return {"window_start": times[left], "detected_at": value,
                    "switches_in_window": right - left + 1}
    return None


def phase_analysis(result):
    groups = {
        "SG_primary": re.compile(r"^PHS\.steamGenerator\.tube\.mediums\[\d+\]\.phase$"),
        "hot_leg": re.compile(r"^PHS\.hotLeg\.mediums\[\d+\]\.phase$"),
        "core": re.compile(r"^PHS\.coreSubchannel\.coolantSubchannel\.mediums\[\d+\]\.phase$"),
        "cold_leg": re.compile(r"^PHS\.(?:coldleg|coldlegBroken)\.mediums\[\d+\]\.phase$"),
        "downcomer": re.compile(r"^PHS\.DownComer\.mediums\[\d+\]\.phase$"),
    }
    t = result.time
    nodes = {}
    for group, pattern in groups.items():
        for name in result.names:
            if not pattern.search(name):
                continue
            switches = phase_switch_times(t, dynamic_series(result, name))
            dry = next((x[0] for x in switches if x[1:] == (2, 1)), None)
            rewet = next((x[0] for x in switches if x[1:] == (1, 2)), None)
            nodes[name] = {
                "group": group,
                "switch_count_total": len(switches),
                "switch_count_1200_1300": sum(1200 <= x[0] <= 1300 for x in switches),
                "first_2_to_1": dry,
                "first_1_to_2": rewet,
                "first_chatter": first_chatter(switches),
                "switches": switches,
            }
    chatter_candidates = [
        (data["first_chatter"]["detected_at"], name, data["first_chatter"])
        for name, data in nodes.items() if data["first_chatter"]
    ]
    chatter_candidates.sort()
    ranking = sorted(
        ((data["switch_count_1200_1300"], name) for name, data in nodes.items()),
        reverse=True,
    )
    first_dry = sorted(
        (data["first_2_to_1"], name) for name, data in nodes.items()
        if data["first_2_to_1"] is not None
    )
    first_rewet = sorted(
        (data["first_1_to_2"], name) for name, data in nodes.items()
        if data["first_1_to_2"] is not None
    )
    return {
        "node_count": len(nodes),
        "first_2_to_1": first_dry[0] if first_dry else None,
        "first_1_to_2": first_rewet[0] if first_rewet else None,
        "first_chatter": chatter_candidates[0] if chatter_candidates else None,
        "ranking_1200_1300": ranking[:15],
        "nodes": nodes,
    }


def valve_analysis(result):
    t = result.time
    end = float(t[-1])
    acc_flow = dynamic_series(result, "PHS.ACC_Valve.m_flow")
    acc_on = np.abs(acc_flow) >= 0.01
    acc_dp = dynamic_series(result, "PHS.ACC_Valve.dp")
    acc_opening = dynamic_series(result, "PHS.ACC_Valve.opening")
    acc_command = dynamic_series(result, "PHS.CS.ACC_opening_cmd.y")
    acc_switches = transitions(t, acc_on)
    dp_threshold_name = "PHS.CS.dp_ACC_check_effective"
    dp_threshold = finite(dynamic_series(result, dp_threshold_name)[-1]) \
        if dp_threshold_name in result.lookup else None
    p_acc_start = finite(dynamic_series(result, "PHS.data.p_ACC_start")[-1])
    p_rcs = dynamic_series(result, "PHS.CS.p_pressurizer_bus.y")
    logical_margin = p_acc_start - dp_threshold - p_rcs

    ads = {}
    for label, prefix in (("ADS123", "PHS.ADS123_Valve"), ("ADS4", "PHS.ADS4_Valve")):
        opening = dynamic_series(result, prefix + ".opening")
        flow = dynamic_series(result, prefix + ".m_flow")
        p_in = dynamic_series(result, prefix + ".p_in")
        p_out = dynamic_series(result, prefix + ".p_out")
        abnormal = (opening > 1e-6) & (p_in > p_out) & (np.abs(flow) < 0.01)
        ads[label] = {
            "first_open": first_true(t, opening > 1e-6),
            "first_nonzero_flow": first_true(t, np.abs(flow) >= 0.01),
            "abnormal_first": first_true(t, abnormal),
            "abnormal_duration": duration(t, abnormal, 0, end),
            "abnormal_duration_1200_end": duration(t, abnormal, 1200, end),
            "abnormal_fraction_1200_end": duration(t, abnormal, 1200, end) / max(end - 1200, 1e-12),
            "abnormal_intervals_1200_end": true_intervals(t, abnormal, 1200, end),
            "final": {
                "opening": finite(opening[-1]), "m_flow": finite(flow[-1]),
                "pin": finite(p_in[-1]), "pout": finite(p_out[-1]),
                "dp": finite((p_in - p_out)[-1]),
            },
        }

    command = dynamic_series(result, "PHS.CS.ADS123_relief_opening_cmd.y")
    event_times = {
        "ADS1_opening": first_true(t, command > 1e-6),
        "ADS2_opening": first_true(t, command > (1.0 / 3.0 + 1e-6)),
        "ADS3_opening": first_true(t, command > (2.0 / 3.0 + 1e-6)),
        "ADS4_opening": first_true(t, dynamic_series(result, "PHS.CS.ADS4_opening_cmd.y") > 1e-6),
    }
    return {
        "ACC": {
            "first_on": first_true(t, acc_on),
            "switch_count_total": len(acc_switches),
            "switch_count_1200_end": sum(1200 <= x <= end for x in acc_switches),
            "switches_1200_end": [x for x in acc_switches if 1200 <= x <= end],
            "on_duration_1200_end": duration(t, acc_on, 1200, end),
            "dp_threshold": dp_threshold,
            "logical_margin_minmax_1200_end": [finite(np.min(logical_margin[t >= 1200])),
                                                 finite(np.max(logical_margin[t >= 1200]))],
            "logical_margin_sign_switches_1200_end": len(transitions(t, logical_margin > 0, 1200, end)),
            "dp_min_1200_end": finite(np.min(acc_dp[t >= 1200])),
            "dp_max_1200_end": finite(np.max(acc_dp[t >= 1200])),
            "valve_dp_near_zero_fraction_1200_end": duration(
                t, np.abs(acc_dp) <= 1e4, 1200, end) / max(end - 1200, 1e-12),
            "valve_dp_sign_switches_1200_end": len(transitions(t, acc_dp > 0, 1200, end)),
            "command_minmax_1200_end": [finite(np.min(acc_command[t >= 1200])),
                                         finite(np.max(acc_command[t >= 1200]))],
            "opening_minmax_1200_end": [finite(np.min(acc_opening[t >= 1200])),
                                         finite(np.max(acc_opening[t >= 1200]))],
            "final_mass_fraction": finite(dynamic_series(result, "PHS.ACC.massFraction")[-1]),
        },
        "ADS": ads,
        "ADS_stage_openings": event_times,
    }


def other_events(result):
    t = result.time
    events = {}
    bool_or_positive = {
        "break_signal": ("PHS.CS.breakSignal", lambda x: x > 0.5),
        "trip_signal": ("PHS.CS.tripSignal", lambda x: x > 0.5),
        "S_signal": ("PHS.CS.S_signal", lambda x: x > 0.5),
        "CMT_opening": ("PHS.CS.CMT_INJ_opening_cmd.y", lambda x: x > 1e-6),
        "CMT_nonzero_flow": ("PHS.CMT_INJ_Valve.m_flow", lambda x: np.abs(x) >= 0.01),
        "PRHR_opening": ("PHS.PRHR.opening", lambda x: x > 1e-6),
        "RCP_flow_reduction": ("PHS.RCP_flow_command.y", lambda x: x < 0.999 * x[0]),
    }
    for label, (name, predicate) in bool_or_positive.items():
        if name in result.lookup:
            values = dynamic_series(result, name)
            events[label] = first_true(t, predicate(values))
    events["CMT_final_mass_fraction"] = finite(dynamic_series(result, "PHS.CMT_MassFraction.y")[-1])
    events["break_final_flow"] = finite(dynamic_series(result, "PHS.breakmodel1.port_b.m_flow")[-1])
    events["RCP_final_command"] = finite(dynamic_series(result, "PHS.RCP_flow_command.y")[-1])
    events["PRHR_final_Q_removed"] = finite(dynamic_series(result, "PHS.PRHR.Q_removed")[-1])
    return events


def pzr_summary(result):
    names = [
        "PHS.pressurizer.reliefPort.p", "PHS.pressurizer.reliefPort.m_flow",
        "PHS.pressurizer.drum2Phase.T_vapor", "PHS.pressurizer.drum2Phase.state_vapor.phase",
        "PHS.pressurizer.drum2Phase.drumType.V_liquid", "PHS.pressurizer.drum2Phase.p",
        "PHS.pressurizer.surgePort.m_flow", "PHS.pressurizer.drum2Phase.W_steam",
    ]
    return {name: finite(dynamic_series(result, name)[-1]) for name in names if name in result.lookup}


def dslog_analysis(path):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    current_time = None
    records = []
    time_re = re.compile(r"(?:at time:|Time:)\s*([0-9.+\-Ee]+)", re.I)
    keywords = {
        "IF97": re.compile(r"IF97|waterBaseProp|regFun3", re.I),
        "Newton/nonlinear": re.compile(r"Newton|nonlinear system", re.I),
        "fixed-point fallback": re.compile(r"fixed.?point|fallback", re.I),
        "step-size reduction": re.compile(r"step.?size reduction|reduce.*step", re.I),
        "event iteration": re.compile(r"event iteration", re.I),
        "singular/ill-conditioned": re.compile(r"singular|ill.?conditioned", re.I),
    }
    component_patterns = {
        "SG primary": re.compile(r"PHS\.steamGenerator\.(?:tube|U_tube)", re.I),
        "hot leg": re.compile(r"PHS\.hotLeg", re.I),
        "core": re.compile(r"PHS\.coreSubchannel", re.I),
        "ACC": re.compile(r"PHS\.ACC", re.I),
        "ADS": re.compile(r"PHS\.ADS", re.I),
        "PZR": re.compile(r"PHS\.pressurizer", re.I),
        "cold leg/downcomer": re.compile(r"PHS\.(?:coldleg|coldLeg|DownComer)", re.I),
    }
    for line in lines:
        match = time_re.search(line)
        if match:
            try:
                current_time = float(match.group(1))
            except ValueError:
                pass
        found_keywords = [name for name, pattern in keywords.items() if pattern.search(line)]
        found_components = [name for name, pattern in component_patterns.items() if pattern.search(line)]
        if found_keywords or found_components:
            records.append((current_time, found_keywords, found_components))

    error_blocks = []
    newton_blocks = []
    error_header = re.compile(r"Error: The following error was detected at time:\s*([0-9.+\-Ee]+)", re.I)
    for index, line in enumerate(lines):
        match = error_header.search(line)
        if match:
            sim_time = float(match.group(1))
            block_lines = []
            for following in lines[index + 1:index + 30]:
                if error_header.search(following) or following.startswith("Warning:"):
                    break
                block_lines.append(following)
            block = "\n".join(block_lines)
            components = [name for name, pattern in component_patterns.items() if pattern.search(block)]
            error_blocks.append((sim_time, components))
        if "Failed to solve nonlinear system using Newton solver" in line:
            sim_time = None
            for following in lines[index + 1:index + 7]:
                match_time = time_re.search(following)
                if match_time:
                    sim_time = float(match_time.group(1))
                    break
            if sim_time is not None:
                newton_blocks.append(sim_time)

    by_window = {}
    for start, end in WINDOWS:
        key = f"{start}-{end}"
        kcount = Counter()
        ccount = Counter()
        for sim_time, found_keywords, found_components in records:
            if sim_time is None or not (start <= sim_time < end):
                continue
            kcount.update(found_keywords)
            ccount.update(found_components)
        block_components = Counter()
        distinct_errors = 0
        for sim_time, components in error_blocks:
            if start <= sim_time < end:
                distinct_errors += 1
                block_components.update(components)
        by_window[key] = {
            "keyword_line_mentions": dict(kcount),
            "component_line_mentions": dict(ccount),
            "error_blocks": distinct_errors,
            "newton_warning_blocks": sum(start <= value < end for value in newton_blocks),
            "error_block_components": dict(block_components),
        }
    return {"line_count": len(lines), "by_window": by_window}


def main():
    mat_path = Path(sys.argv[1])
    dslog_path = Path(sys.argv[2])
    status_path = Path(sys.argv[3])
    output_path = Path(sys.argv[4])
    result = DymolaResult(mat_path)
    status = json.loads(status_path.read_text(encoding="utf-8"))
    summary = {
        "model": "TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.Examples.AP1000_SBLOCA_Top",
        "mat": str(mat_path.resolve()),
        "dslog": str(dslog_path.resolve()),
        "accepted_end": float(result.time[-1]),
        "result_points": int(result.time.size),
        "wall_status": status,
        "phase": phase_analysis(result),
        "valves": valve_analysis(result),
        "events": other_events(result),
        "pzr_final": pzr_summary(result),
        "dslog_analysis": dslog_analysis(dslog_path),
    }
    output_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "accepted_end": summary["accepted_end"],
        "phase_first_chatter": summary["phase"]["first_chatter"],
        "phase_ranking": summary["phase"]["ranking_1200_1300"][:5],
        "acc": summary["valves"]["ACC"],
        "ads": summary["valves"]["ADS"],
        "ads_stages": summary["valves"]["ADS_stage_openings"],
        "events": summary["events"],
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
