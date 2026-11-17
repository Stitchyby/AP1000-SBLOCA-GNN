import json
from pathlib import Path

import numpy as np

from analyze_symmetry_mat import DymolaResult


ROOT = Path(__file__).resolve().parent
CASES = [
    ("Case1_Baseline", "Symmetry_Baseline_2inch_520.mat",
     "PHS.breakmodel.m_break", "PHS.PRHR.Q_removed", None),
    ("Case2_BreakSym", "Symmetry_DualBreak_2inch_520.mat",
     "m_break_total", "PHS.PRHR.Q_removed", None),
    ("Case3_PRHRSym", "Symmetry_PRHRSym_2inch_520.mat",
     "m_break_total", "Q_PRHR_left", "Q_PRHR_right"),
    ("Case4_FullSym", "Symmetry_FullSym_2inch_520.mat",
     "m_break_total", "Q_PRHR_left", "Q_PRHR_right"),
]


def integrate(result, name, t0, t1):
    grid = np.arange(t0, t1 + 0.00001, 0.1)
    return float(np.trapezoid(np.interp(grid, result.time,
                                       result.series(name)), grid))


def transitions(result, name, start=400.0):
    t = result.time
    v = np.asarray(result.series(name))
    mask = t >= start
    t, states = t[mask], (v[mask] > 1.5).astype(int) + 1
    indices = np.flatnonzero(states[1:] != states[:-1]) + 1
    return [{"time": float(t[i]), "from": int(states[i - 1]),
             "to": int(states[i])} for i in indices]


def value(result, name, when):
    return float(np.interp(when, result.time, result.series(name)))


def snapshot(result, when):
    def diff(base):
        return value(result, f"PHS.hotLeg.{base}", when) - value(
            result, f"PHS.hotLeg1.{base}", when)
    return {
        "dp_hotLeg_Pa": diff("mediums[1].p"),
        "dh_hotLeg_Jkg": diff("mediums[1].h"),
        "dT_hotLeg_K": diff("mediums[1].T"),
        "dm_hotLeg_kgs": diff("port_a.m_flow"),
        "SG_right_two_phase_nodes": sum(
            value(result,
                  f"PHS.steamGenerator.U_tube.tube.mediums[{i}].phase",
                  when) > 1.5 for i in range(1, 21)),
        "SG_left_two_phase_nodes": sum(
            value(result,
                  f"PHS.steamGenerator1.U_tube.tube.mediums[{i}].phase",
                  when) > 1.5 for i in range(1, 21)),
    }


def analyse_case(label, filename, break_name, q_left, q_right):
    result = DymolaResult(ROOT / filename)
    q_names = [q_left] + ([q_right] if q_right else [])
    hot_names = {
        "right_node1": "PHS.hotLeg.mediums[1].phase",
        "right_node2": "PHS.hotLeg.mediums[2].phase",
        "left_node1": "PHS.hotLeg1.mediums[1].phase",
        "left_node2": "PHS.hotLeg1.mediums[2].phase",
    }
    sg = {}
    for side, component in (("right", "steamGenerator"),
                            ("left", "steamGenerator1")):
        for i in range(1, 21):
            name = f"PHS.{component}.U_tube.tube.mediums[{i}].phase"
            events = transitions(result, name)
            if events:
                sg[f"{side}_{i}"] = events
    return {
        "label": label,
        "mat": filename,
        "accepted_end_s": float(result.time[-1]),
        "break_mass_400_460_kg": integrate(result, break_name, 400, 460),
        "prhr_energy_400_490_J": sum(integrate(result, q, 400, 490)
                                        for q in q_names),
        "prhr_power_W": {
            str(t): sum(value(result, q, t) for q in q_names)
            for t in (430, 450, 470, 480, 490)
        },
        "hotleg_phase_transitions": {
            key: transitions(result, name) for key, name in hot_names.items()
        },
        "sg_phase_transitions": sg,
        "sg_transition_count": sum(len(events) for events in sg.values()),
        "sg_reverse_transition_count": sum(
            event["from"] == 2 and event["to"] == 1
            for events in sg.values() for event in events),
        "snapshots": {str(t): snapshot(result, t) for t in (470, 478, 490)},
    }


def main():
    output = [analyse_case(*case) for case in CASES]
    baseline_energy = output[0]["prhr_energy_400_490_J"]
    baseline_mass = output[0]["break_mass_400_460_kg"]
    for case in output:
        case["prhr_energy_difference_vs_baseline_pct"] = 100 * (
            case["prhr_energy_400_490_J"] / baseline_energy - 1)
        case["break_mass_difference_vs_baseline_pct"] = 100 * (
            case["break_mass_400_460_kg"] / baseline_mass - 1)
    path = ROOT / "Symmetry_PRHR_2x2_analysis.json"
    path.write_text(json.dumps(output, ensure_ascii=False, indent=2),
                    encoding="utf-8")
    for case in output:
        print(case["label"], "end", case["accepted_end_s"],
              "mass", case["break_mass_400_460_kg"],
              "energy", case["prhr_energy_400_490_J"],
              "dE%", case["prhr_energy_difference_vs_baseline_pct"],
              "SG transitions/reverse", case["sg_transition_count"],
              case["sg_reverse_transition_count"])


if __name__ == "__main__":
    main()
