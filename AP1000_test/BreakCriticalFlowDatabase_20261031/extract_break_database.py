from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from iapws import IAPWS97


REPO_TEST_DIR = Path(r"D:\TRANSFORM_Codex\TRANSFORM\AP1000_test")
sys.path.insert(0, str(REPO_TEST_DIR))

from analyze_symmetry_mat import DymolaResult  # noqa: E402


BASELINE_DIR = REPO_TEST_DIR / "Baseline_246_Unified_PRHR355_20260820"
CASES = {
    "2-inch": BASELINE_DIR / "2inch_5400" / "Baseline_2inch_5400.mat",
    "4-inch": BASELINE_DIR / "4inch_4200" / "Baseline_4inch_4200.mat",
    "6-inch": BASELINE_DIR / "6inch_2400" / "Baseline_6inch_2400.mat",
}
BREAK_TIME_S = 400.0
PREFIX = "PHS.breakmodel1"


def trajectory(result: DymolaResult, name: str) -> np.ndarray:
    values = np.asarray(result.series(name), dtype=float)
    if values.size == result.time.size:
        return values
    if values.size == 2:
        return np.interp(result.time, [result.time[0], result.time[-1]], values)
    raise ValueError(f"Unexpected series length for {name}: {values.size}")


def classify_phase(p_pa: float, h_j_kg: float) -> tuple[str, str, int | None, float | None, float | None]:
    try:
        state = IAPWS97(P=p_pa / 1.0e6, h=h_j_kg / 1.0e3)
        region = int(state.region)
        quality = float(state.x) if state.x is not None else None
        temperature = float(state.T)
        phase = str(state.phase)
        if region == 4:
            return "两相", "两相混合物", region, quality, temperature
        if "Liquid" in phase:
            detail = "单相液体"
        elif "Vapour" in phase or "Gas" in phase:
            detail = "单相蒸汽"
        elif "Supercritical" in phase:
            detail = "超临界单相"
        else:
            detail = f"单相（{phase}）"
        return "单相", detail, region, quality, temperature
    except Exception:
        return "未知", "IF97状态求解失败", None, None, None


def finite_or_none(value: float) -> float | None:
    value = float(value)
    return value if np.isfinite(value) else None


def main() -> None:
    output_dir = Path(__file__).resolve().parent
    records: list[dict[str, object]] = []
    summaries: list[dict[str, object]] = []

    for case, mat_path in CASES.items():
        result = DymolaResult(mat_path)
        time_s = np.asarray(result.time, dtype=float)
        keep = time_s > BREAK_TIME_S
        selected = np.flatnonzero(keep)

        series = {
            "diameter": trajectory(result, f"{PREFIX}.diameter"),
            "area": trajectory(result, f"{PREFIX}.area"),
            "Cd": trajectory(result, f"{PREFIX}.Cd"),
            "opening": trajectory(result, f"{PREFIX}.openingActual"),
            "p_raw": trajectory(result, f"{PREFIX}.p_up_raw"),
            "h_raw": trajectory(result, f"{PREFIX}.h_up_raw"),
            "p_used": trajectory(result, f"{PREFIX}.p_up"),
            "h_used": trajectory(result, f"{PREFIX}.h_up"),
            "clamped": trajectory(result, f"{PREFIX}.inputClamped"),
            "Pc": trajectory(result, f"{PREFIX}.Pc"),
            "G": trajectory(result, f"{PREFIX}.G_ideal"),
            "m_break": trajectory(result, f"{PREFIX}.m_break"),
            "xc": trajectory(result, f"{PREFIX}.xc"),
            "choked": trajectory(result, f"{PREFIX}.chokedFlag"),
            "confidence": trajectory(result, f"{PREFIX}.confidence"),
        }

        phase_counts: Counter[str] = Counter()
        case_records: list[dict[str, object]] = []
        for ordinal, idx in enumerate(selected, start=1):
            p_raw = float(series["p_raw"][idx])
            h_raw = float(series["h_raw"][idx])
            phase_category, phase_detail, if97_region, quality, temperature = classify_phase(
                p_raw, h_raw
            )
            phase_counts[phase_category] += 1
            record = {
                "record_id": f"{case.replace('-', '')}-{ordinal:05d}",
                "case": case,
                "break_size_in": int(case.split("-")[0]),
                "source_result_file": str(mat_path),
                "source_sample_index": int(idx),
                "simulation_time_s": float(time_s[idx]),
                "time_after_break_s": float(time_s[idx] - BREAK_TIME_S),
                "break_diameter_m": float(series["diameter"][idx]),
                "break_area_m2": float(series["area"][idx]),
                "discharge_coefficient_Cd": float(series["Cd"][idx]),
                "opening_fraction": float(series["opening"][idx]),
                "upstream_pressure_raw_Pa": p_raw,
                "upstream_pressure_raw_MPa": p_raw / 1.0e6,
                "upstream_enthalpy_raw_J_kg": h_raw,
                "upstream_enthalpy_raw_kJ_kg": h_raw / 1.0e3,
                "upstream_phase_category": phase_category,
                "upstream_phase_detail": phase_detail,
                "upstream_IF97_region": if97_region,
                "upstream_quality": quality,
                "upstream_temperature_K": temperature,
                "model_input_pressure_Pa": float(series["p_used"][idx]),
                "model_input_enthalpy_J_kg": float(series["h_used"][idx]),
                "input_clamped_flag": int(series["clamped"][idx] > 0.5),
                "critical_pressure_Pa": float(series["Pc"][idx]),
                "critical_pressure_MPa": float(series["Pc"][idx]) / 1.0e6,
                "critical_mass_flux_kg_m2_s": float(series["G"][idx]),
                "critical_mass_flow_kg_s": float(series["m_break"][idx]),
                "critical_throat_quality": float(series["xc"][idx]),
                "choked_flag": int(series["choked"][idx] > 0.5),
                "RBF_confidence": float(series["confidence"][idx]),
            }
            case_records.append(record)
            records.append(record)

        summaries.append(
            {
                "case": case,
                "source_result_file": str(mat_path),
                "record_count": len(case_records),
                "start_time_s": min(r["simulation_time_s"] for r in case_records),
                "end_time_s": max(r["simulation_time_s"] for r in case_records),
                "single_phase_count": phase_counts.get("单相", 0),
                "two_phase_count": phase_counts.get("两相", 0),
                "unknown_phase_count": phase_counts.get("未知", 0),
                "p_up_min_MPa": min(r["upstream_pressure_raw_MPa"] for r in case_records),
                "p_up_max_MPa": max(r["upstream_pressure_raw_MPa"] for r in case_records),
                "h_up_min_kJ_kg": min(r["upstream_enthalpy_raw_kJ_kg"] for r in case_records),
                "h_up_max_kJ_kg": max(r["upstream_enthalpy_raw_kJ_kg"] for r in case_records),
                "critical_flow_min_kg_s": min(r["critical_mass_flow_kg_s"] for r in case_records),
                "critical_flow_max_kg_s": max(r["critical_mass_flow_kg_s"] for r in case_records),
                "critical_pressure_min_MPa": min(r["critical_pressure_MPa"] for r in case_records),
                "critical_pressure_max_MPa": max(r["critical_pressure_MPa"] for r in case_records),
            }
        )

    payload = {
        "metadata": {
            "break_time_s": BREAK_TIME_S,
            "filter": "simulation_time_s > 400",
            "phase_method": "IAPWS-IF97 using raw upstream pressure and specific enthalpy; region 4 is two-phase",
            "critical_mass_flow_definition": "m_break = openingActual * Cd * area * G_ideal",
            "source_model": "TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_Final.Examples.AP1000_SBLOCA_Top",
            "source_git_tag": "ap1000-sbloca-246-baseline-20260820",
        },
        "summaries": summaries,
        "records": records,
    }
    output_path = output_dir / "break_database_intermediate.json"
    output_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"records": len(records), "summaries": summaries}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
