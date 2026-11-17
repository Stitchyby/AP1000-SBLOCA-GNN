import json
import re
from pathlib import Path

import numpy as np

from analyze_symmetry_mat import DymolaResult


ROOT = Path(__file__).resolve().parent
WINDOWS = [(0, 400), (400, 450), (450, 470), (470, 490), (490, 520)]


def transitions(result, name, start=400.0):
    time = result.time
    state = (result.series(name) > 1.5).astype(int) + 1
    mask = time >= start
    time, state = time[mask], state[mask]
    changed = np.flatnonzero(state[1:] != state[:-1]) + 1
    return [{"time": float(time[i]), "from": int(state[i - 1]),
             "to": int(state[i])} for i in changed]


def value(result, name, when):
    return float(np.interp(when, result.time, result.series(name)))


def dslog(path):
    text = path.read_text(encoding="utf-8", errors="replace")
    starts = list(re.finditer(
        r"^Error: The following error was detected at time:\s*([0-9.eE+-]+)",
        text, re.MULTILINE))
    blocks = []
    for i, match in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        body = text[match.start():end]
        blocks.append({
            "time": float(match.group(1)),
            "if97": bool(re.search(r"IF97|waterBaseProp_ph", body)),
            "regfun3": "regFun3()" in body,
            "newton": "Failed to solve nonlinear system using Newton solver" in body,
            "gave_up": "Non-linear solver gave up" in body,
            "fixed_point": bool(re.search(r"fixed.point", body, re.I)),
        })
    def count(items):
        keys = ("if97", "regfun3", "newton", "gave_up", "fixed_point")
        return {key: sum(block[key] for block in items) for key in keys}
    windows = {}
    for lo, hi in WINDOWS:
        selected = [block for block in blocks
                    if lo <= block["time"] < hi]
        windows[f"{lo}-{hi}"] = count(selected) | {"all_error_blocks": len(selected)}
    return {"total": count(blocks) | {"all_error_blocks": len(blocks)},
            "windows": windows}


def analyse(label, mat_name, log_name, symmetric):
    result = DymolaResult(ROOT / mat_name)
    break_name = "m_break_total" if symmetric else "PHS.breakmodel.m_break"
    prhr_name = "Q_PRHR_total" if symmetric else "PHS.PRHR.Q_removed"
    hot_names = {
        "right_1": "PHS.hotLeg.mediums[1].phase",
        "right_2": "PHS.hotLeg.mediums[2].phase",
        "left_1": "PHS.hotLeg1.mediums[1].phase",
        "left_2": "PHS.hotLeg1.mediums[2].phase",
    }
    sg_events = {}
    for side, component in (("right", "steamGenerator"),
                            ("left", "steamGenerator1")):
        for i in range(1, 21):
            events = transitions(result,
                f"PHS.{component}.U_tube.tube.mediums[{i}].phase")
            if events:
                sg_events[f"{side}_{i}"] = events
    samples = {}
    for t in (400, 450, 470, 480, 490):
        samples[str(t)] = {
            "p_pressurizer_Pa": value(result, "PHS.pressurizer.reliefPort.p", t),
            "hotLeg_right_T1_K": value(result, "PHS.hotLeg.mediums[1].T", t),
            "hotLeg_right_T2_K": value(result, "PHS.hotLeg.mediums[2].T", t),
            "hotLeg_left_T1_K": value(result, "PHS.hotLeg1.mediums[1].T", t),
            "hotLeg_left_T2_K": value(result, "PHS.hotLeg1.mediums[2].T", t),
            "core_flow_kgs": value(result, "PHS.coreSubchannel.port_a.m_flow", t),
            "RCP_right_flow_kgs": value(result, "PHS.RCP_pump.RCP_m_flow", t),
            "RCP_left_flow_kgs": value(result, "PHS.RCP_pump1.RCP_m_flow", t),
            "break_total_flow_kgs": value(result, break_name, t),
            "CMT_total_flow_kgs": value(result, "PHS.CMT_OUT_Equivalent.m_flow", t)
                + value(result, "PHS.CMT1_OUT_Equivalent.m_flow", t),
            "ACC_total_flow_kgs": -value(result, "PHS.ACC_Valve.port_b.m_flow", t)
                - value(result, "PHS.ACC_Valve1.port_b.m_flow", t),
            "PRHR_total_power_W": value(result, prhr_name, t),
            "SG_right_two_phase_nodes": sum(value(result,
                f"PHS.steamGenerator.U_tube.tube.mediums[{i}].phase", t) > 1.5
                for i in range(1, 21)),
            "SG_left_two_phase_nodes": sum(value(result,
                f"PHS.steamGenerator1.U_tube.tube.mediums[{i}].phase", t) > 1.5
                for i in range(1, 21)),
        }
    return {
        "label": label,
        "accepted_end_s": float(result.time[-1]),
        "hotleg_phase_transitions": {k: transitions(result, v)
                                      for k, v in hot_names.items()},
        "sg_phase_transitions": sg_events,
        "sg_transition_count": sum(map(len, sg_events.values())),
        "sg_reverse_count": sum(e["to"] == 1 for events in sg_events.values()
                                for e in events),
        "samples": samples,
        "dslog": dslog(ROOT / log_name),
    }


def main():
    output = [
        analyse("Baseline", "Symmetry_Baseline_2inch_520.mat",
                "Symmetry_GoNoGo_Baseline_dslog.txt", False),
        analyse("MaxSimplification", "Symmetry_MaxSimplification_GoNoGo_520.mat",
                "Symmetry_MaxSimplification_GoNoGo_dslog.txt", True),
    ]
    (ROOT / "Symmetry_MaxSimplification_GoNoGo_analysis.json").write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    for case in output:
        print(case["label"], case["accepted_end_s"], case["dslog"]["total"])
        print("hotleg", case["hotleg_phase_transitions"])
        print("SG transition/reverse", case["sg_transition_count"],
              case["sg_reverse_count"])
        print("490", case["samples"]["490"])


if __name__ == "__main__":
    main()
