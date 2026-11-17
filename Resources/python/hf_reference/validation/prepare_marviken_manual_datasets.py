"""Align manually digitized Marviken curves and reconstruct HF input states."""

from __future__ import annotations

import csv
import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import matplotlib
import numpy as np
from iapws import IAPWS97

matplotlib.use("Agg")
import matplotlib.pyplot as plt


SOURCE_DIR = Path(r"D:\TRANSFORM_Codex\HF\Marviken手动标注数据")
SOURCE_REPORT = Path(r"D:\TRANSFORM_Codex\HF\NUREGCR2671Marviken数据来源.pdf")
SOURCE_IMAGE_DIR = Path(r"D:\TRANSFORM_Codex\HF\Marviken实验图片")
OUTPUT_DIR = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\HF_validation\Marviken_uniform_dataset"
)


@dataclass(frozen=True)
class TestConfig:
    test_id: str
    diameter_m: float
    length_m: float
    sample_interval_s: float
    official_times_s: dict[str, float] | None = None


TESTS = {
    "Test6": TestConfig(
        test_id="Test6",
        diameter_m=0.300,
        length_m=0.290,
        sample_interval_s=1.0,
        official_times_s={"t_T": 38.5, "t_532": 49.4, "t_s": 52.2},
    ),
    "Test7": TestConfig(
        test_id="Test7", diameter_m=0.300, length_m=0.290, sample_interval_s=1.0,
        official_times_s={"t_T": 35.9, "t_s": 47.0, "t_532": 48.1},
    ),
    "Test12": TestConfig(
        test_id="Test12", diameter_m=0.300, length_m=0.895, sample_interval_s=1.0,
        official_times_s={"t_T": 43.7, "t_s": 56.1, "t_532": 56.8},
    ),
    "Test13": TestConfig(
        test_id="Test13", diameter_m=0.200, length_m=0.590, sample_interval_s=2.0,
        official_times_s={"t_T": 126.5, "t_s": 142.0, "t_532": 136.0},
    ),
    "Test14": TestConfig(
        test_id="Test14", diameter_m=0.200, length_m=0.590, sample_interval_s=2.0,
        official_times_s={"t_T": 40.0, "t_s": 73.7, "t_532": 75.0},
    ),
    "Test19": TestConfig(
        test_id="Test19", diameter_m=0.300, length_m=1.116, sample_interval_s=1.0,
        official_times_s={"t_T": 13.5, "t_s": 34.0, "t_532": 20.0},
    ),
    "Test23": TestConfig(
        test_id="Test23", diameter_m=0.500, length_m=0.166, sample_interval_s=1.0,
        official_times_s={"t_T": 4.9, "t_s": 6.8, "t_532": 12.0},
    ),
    "Test24": TestConfig(
        test_id="Test24", diameter_m=0.500, length_m=0.166, sample_interval_s=1.0,
        official_times_s={"t_T": 21.7, "t_s": 28.5, "t_532": 24.3},
    ),
    "Test25": TestConfig(
        test_id="Test25", diameter_m=0.300, length_m=0.511, sample_interval_s=1.0,
        official_times_s={"t_T": 13.0, "t_s": 35.0, "t_532": 15.0},
    ),
    "Test26": TestConfig(
        test_id="Test26", diameter_m=0.300, length_m=0.511, sample_interval_s=2.0,
        official_times_s={"t_T": 80.0, "t_s": 84.0, "t_532": 85.0},
    ),
    "Test27": TestConfig(
        test_id="Test27", diameter_m=0.500, length_m=0.730, sample_interval_s=1.0,
        official_times_s={"t_T": 25.0, "t_s": 32.2, "t_532": 26.0},
    ),
}

VARIABLES = {
    "pressure": ("压力", "kPa"),
    "density": ("密度", "kg/m3"),
    "flow": ("流量", "kg/s"),
}

REVISED_CURVES = {
    "Test24": {
        "pressure": "test24压力30-40s.csv",
        "density": "test24密度30-40s.csv",
    },
}

# Appendix E plots nozzle mass flux against universal stagnation quality.
# These files have no time axis; a local G match is a cross-check, not a
# replacement for the time-indexed Appendix C density measurement.
APPENDIX_E_CURVES = {
    "Test12": "test12综合.csv",
    "Test24": "test24综合.csv",
}
APPENDIX_E_G_WINDOW_KG_M2_S = 1000.0
APPENDIX_E_XU_DIGITIZATION_MARGIN = 0.0001
APPENDIX_E_LOCAL_XU_SPAN_LIMIT = 0.00025

# Inclusive time windows removed from the published validation database.
# Their values remain recoverable from the separate excluded-row audit; raw
# digitizations and diagnostic plots are deliberately left unchanged.
EXCLUDED_VALIDATION_WINDOWS = {
    "Test12": (54.0, 60.0, "UNCERTAIN_DENSITY_OSCILLATION_E_CROSSCHECK"),
    "Test24": (30.0, 40.0, "UNCERTAIN_DENSITY_OSCILLATION_TIME_ALIGNMENT"),
}


def validation_exclusion_reason(test_id: str, time_s: float) -> str:
    window = EXCLUDED_VALIDATION_WINDOWS.get(test_id)
    if window is None:
        return ""
    start_s, end_s, reason = window
    return reason if start_s <= time_s <= end_s else ""


def append_appendix_e_crosscheck(
    rows: list[dict[str, object]], curves: dict[str, tuple[np.ndarray, np.ndarray]]
) -> None:
    """Annotate time rows without treating the G-x plot as a time series."""
    for row in rows:
        test_id = str(row["test_id"])
        row.update({
            "E_curve_file": APPENDIX_E_CURVES.get(test_id, ""),
            "E_G_window_kg_m2_s": (
                APPENDIX_E_G_WINDOW_KG_M2_S if test_id in curves else None
            ),
            "E_candidate_count": 0,
            "E_xu_min": None,
            "E_xu_max": None,
            "E_xu_outside_envelope": None,
            "E_crosscheck_status": "NO_E_DIGITIZATION",
        })
        if test_id in curves:
            e_xu, e_g = curves[test_id]
            nearby = np.abs(e_g - float(row["G_exp_kg_m2_s"])) <= APPENDIX_E_G_WINDOW_KG_M2_S
            candidates = e_xu[nearby]
            if len(candidates):
                low, high = float(np.min(candidates)), float(np.max(candidates))
                xu = float(row["xu"])
                outside = max(low - xu, xu - high, 0.0)
                if outside > APPENDIX_E_XU_DIGITIZATION_MARGIN:
                    status = "E_ENVELOPE_DISAGREEMENT"
                elif high - low > APPENDIX_E_LOCAL_XU_SPAN_LIMIT:
                    status = "E_MULTIVALUED_G"
                else:
                    status = "E_LOCAL_CONSISTENT"
                row.update({
                    "E_candidate_count": int(len(candidates)),
                    "E_xu_min": low,
                    "E_xu_max": high,
                    "E_xu_outside_envelope": outside,
                    "E_crosscheck_status": status,
                })
            else:
                row["E_crosscheck_status"] = "E_NO_LOCAL_G_CANDIDATE"

        cautions = str(row["validation_caution"]).split(";")
        hold = any(item in cautions for item in (
            "RAPID_DENSITY_OSCILLATION_54_60S",
            "RAPID_DENSITY_OSCILLATION_DIGITIZATION_SENSITIVE",
            "XU_ABOVE_SATURATED_TABLE_8_3_MAX",
            "TABLE_8_3_NO_SATURATED_DATA",
        ))
        review = bool(row["validation_caution"]) or row["E_crosscheck_status"] in {
            "E_ENVELOPE_DISAGREEMENT", "E_MULTIVALUED_G", "E_NO_LOCAL_G_CANDIDATE"
        }
        row["validation_tier"] = "HOLD" if hold else "REVIEW" if review else "PRIMARY"


def plot_appendix_e_overlay(
    rows: list[dict[str, object]], curves: dict[str, tuple[np.ndarray, np.ndarray]],
    output_path: Path,
) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.3), constrained_layout=True)
    colors = {"PRIMARY": "#2563a6", "REVIEW": "#e39b21", "HOLD": "#c33b3b"}
    for axis, test_id in zip(axes, APPENDIX_E_CURVES):
        e_xu, e_g = curves[test_id]
        axis.scatter(e_xu, e_g / 1000.0, s=22, facecolors="none",
                     edgecolors="black", linewidths=0.8, label="Appendix E digitized")
        test_rows = [row for row in rows if row["test_id"] == test_id]
        for tier, color in colors.items():
            selected = [row for row in test_rows if row["validation_tier"] == tier]
            axis.scatter([float(row["xu"]) for row in selected],
                         [float(row["G_exp_kg_m2_s"]) / 1000.0 for row in selected],
                         s=16, color=color, alpha=0.75, label=f"B/C/D {tier}")
        marker_time = 57.0 if test_id == "Test12" else 33.0
        marked = next(row for row in test_rows if float(row["time_s"]) == marker_time)
        axis.annotate(f"{marker_time:g} s", xy=(float(marked["xu"]),
                      float(marked["G_exp_kg_m2_s"]) / 1000.0),
                      xytext=(8, 10), textcoords="offset points", fontsize=9,
                      arrowprops={"arrowstyle": "-", "color": "#555555"})
        axis.set_title(test_id)
        axis.set_xlabel("Universal stagnation quality $x_u$")
        axis.set_ylabel("Nozzle mass flux $G$ (10³ kg m⁻² s⁻¹)")
        axis.grid(alpha=0.2)
        axis.legend(fontsize=7, loc="upper right")
    fig.suptitle("Appendix E versus time-aligned B/C/D reconstruction\n"
                 "G-x comparison does not identify a unique time or density", fontsize=12)
    fig.savefig(output_path, dpi=200)
    plt.close(fig)


def read_curve(path: Path) -> tuple[np.ndarray, np.ndarray]:
    rows: list[tuple[float, float]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        for line_number, row in enumerate(csv.reader(stream), start=1):
            if not row or all(not item.strip() for item in row):
                continue
            if len(row) < 2:
                raise ValueError(f"{path.name}:{line_number} does not have two columns")
            try:
                time_s = float(row[0].strip())
                value = float(row[1].strip())
            except ValueError as error:
                raise ValueError(f"{path.name}:{line_number} contains non-numeric data") from error
            if math.isfinite(time_s) and math.isfinite(value):
                rows.append((time_s, value))
    if not rows:
        raise ValueError(f"{path.name} contains no valid points")
    values = np.asarray(rows, dtype=float)
    return values[:, 0], values[:, 1]


def clean_curve(
    time_s: np.ndarray, values: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, int]]:
    order = np.argsort(time_s, kind="stable")
    sorted_time = time_s[order]
    sorted_values = values[order]
    unique_time: list[float] = []
    mean_values: list[float] = []
    counts: list[int] = []
    index = 0
    while index < len(sorted_time):
        end = index + 1
        while end < len(sorted_time) and sorted_time[end] == sorted_time[index]:
            end += 1
        unique_time.append(float(sorted_time[index]))
        mean_values.append(float(np.mean(sorted_values[index:end])))
        counts.append(end - index)
        index = end
    audit = {
        "raw_points": int(len(time_s)),
        "clean_points": int(len(unique_time)),
        "out_of_order_steps": int(np.sum(np.diff(time_s) <= 0)),
        "duplicate_time_groups": int(np.sum(np.asarray(counts) > 1)),
        "duplicate_points_merged": int(len(time_s) - len(unique_time)),
    }
    return (
        np.asarray(unique_time),
        np.asarray(mean_values),
        np.asarray(counts, dtype=int),
        audit,
    )


def interpolate_with_brackets(
    query_time: np.ndarray, source_time: np.ndarray, source_values: np.ndarray
) -> dict[str, np.ndarray]:
    if query_time.min() < source_time.min() or query_time.max() > source_time.max():
        raise ValueError("Interpolation request would require extrapolation")
    result = np.interp(query_time, source_time, source_values)
    right_index = np.searchsorted(source_time, query_time, side="left")
    exact = (right_index < len(source_time)) & np.isclose(
        source_time[np.minimum(right_index, len(source_time) - 1)],
        query_time,
        rtol=0.0,
        atol=1.0e-12,
    )
    left_index = np.where(exact, right_index, right_index - 1)
    right_index = np.where(exact, right_index, right_index)
    if np.any(left_index < 0) or np.any(right_index >= len(source_time)):
        raise ValueError("Failed to identify an interpolation bracket")
    left_time = source_time[left_index]
    right_time = source_time[right_index]
    return {
        "value": result,
        "left_time": left_time,
        "right_time": right_time,
        "gap": right_time - left_time,
        "exact": exact,
    }


def bisect_temperature(pressure_mpa: float, target_rho: float, low: float, high: float) -> float:
    def residual(temperature: float) -> float:
        return IAPWS97(P=pressure_mpa, T=temperature).rho - target_rho

    f_low = residual(low)
    f_high = residual(high)
    if f_low == 0:
        return low
    if f_high == 0:
        return high
    if f_low * f_high > 0:
        raise ValueError(
            f"Density root is not bracketed at P={pressure_mpa:.6g} MPa, rho={target_rho:.6g}"
        )
    for _ in range(90):
        middle = 0.5 * (low + high)
        f_middle = residual(middle)
        if abs(f_middle) < 1.0e-8 or high - low < 1.0e-9:
            return middle
        if f_low * f_middle <= 0:
            high = middle
        else:
            low = middle
            f_low = f_middle
    return 0.5 * (low + high)


def reconstruct_state(pressure_pa: float, density: float) -> dict[str, float | str]:
    pressure_mpa = pressure_pa * 1.0e-6
    liquid = IAPWS97(P=pressure_mpa, x=0)
    vapor = IAPWS97(P=pressure_mpa, x=1)
    specific_volume = 1.0 / density
    v_liquid = 1.0 / liquid.rho
    v_vapor = 1.0 / vapor.rho
    if specific_volume < v_liquid:
        temperature = bisect_temperature(
            pressure_mpa,
            density,
            273.15,
            liquid.T - 1.0e-6,
        )
        state = IAPWS97(P=pressure_mpa, T=temperature)
        enthalpy_kj_kg = state.h
        thermo_region = "COMPRESSED_LIQUID"
    elif specific_volume <= v_vapor:
        quality = (specific_volume - v_liquid) / (v_vapor - v_liquid)
        enthalpy_kj_kg = liquid.h + quality * (vapor.h - liquid.h)
        temperature = liquid.T
        thermo_region = "EQUILIBRIUM_TWO_PHASE"
    else:
        temperature = bisect_temperature(
            pressure_mpa,
            density,
            vapor.T + 1.0e-6,
            1073.15,
        )
        state = IAPWS97(P=pressure_mpa, T=temperature)
        enthalpy_kj_kg = state.h
        thermo_region = "SUPERHEATED_VAPOR"
    # NUREG/CR-2671, p. 59 / PDF p. 75 defines universal stagnation quality
    # from specific volume, including the subcooled (negative) region.
    xu = (specific_volume - v_liquid) / (v_vapor - v_liquid)
    return {
        "T0_K": temperature,
        "h0_kJ_kg": enthalpy_kj_kg,
        "h0_J_kg": enthalpy_kj_kg * 1.0e3,
        "xu": xu,
        "rho_sat_liq_kg_m3": liquid.rho,
        "rho_minus_sat_liq_kg_m3": density - liquid.rho,
        "rho_minus_sat_liq_pct": 100.0 * (density - liquid.rho) / liquid.rho,
        "T_sat_minus_T0_K": liquid.T - temperature,
        "h_sat_liq_minus_h0_kJ_kg": liquid.h - enthalpy_kj_kg,
        "thermo_region": thermo_region,
    }


def classify_regime(config: TestConfig, time_s: float, xu: float) -> tuple[str, str]:
    if config.official_times_s:
        if time_s < config.official_times_s["t_T"]:
            return "SUBCOOLED", "MARVIKEN_OFFICIAL_TIME"
        if time_s < config.official_times_s["t_s"]:
            return "TRANSITION", "MARVIKEN_OFFICIAL_TIME"
        return "SATURATED", "MARVIKEN_OFFICIAL_TIME"
    return (
        ("SUBCOOLED" if xu < 0.0 else "SATURATED"),
        "THERMODYNAMIC_XU_SIGN_NO_OFFICIAL_TIME_AVAILABLE",
    )


def write_csv(path: Path, rows: list[dict[str, object]], columns: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def plot_alignment(
    config: TestConfig,
    raw: dict[str, tuple[np.ndarray, np.ndarray]],
    rows: list[dict[str, object]],
    output_path: Path,
) -> None:
    aligned_t = np.asarray([float(row["time_s"]) for row in rows])
    aligned = {
        "pressure": np.asarray([float(row["P0_kPa"]) for row in rows]),
        "density": np.asarray([float(row["rho0_kg_m3"]) for row in rows]),
        "flow": np.asarray([float(row["m_flow_exp_kg_s"]) for row in rows]),
    }
    labels = {
        "pressure": ("Pressure", "kPa"),
        "density": ("Density", "kg/m3"),
        "flow": ("Mass flow", "kg/s"),
    }
    fig, axes = plt.subplots(3, 1, figsize=(10, 10), sharex=True, constrained_layout=True)
    for axis, variable in zip(axes, ("pressure", "density", "flow"), strict=True):
        raw_t, raw_y = raw[variable]
        raw_order = np.argsort(raw_t, kind="stable")
        axis.plot(
            raw_t[raw_order],
            raw_y[raw_order],
            color="#a8b7c8",
            linewidth=1.0,
            label="active digitized curve (time-sorted)",
        )
        axis.scatter(raw_t, raw_y, s=15, color="#1f4e79", label="active source points", zorder=3)
        axis.scatter(
            aligned_t,
            aligned[variable],
            s=15,
            color="#e67e22",
            marker="x",
            label=f"uniform {config.sample_interval_s:g} s samples",
            zorder=4,
        )
        axis.set_ylabel(f"{labels[variable][0]}\n({labels[variable][1]})")
        axis.grid(alpha=0.25)
        axis.legend(loc="best", fontsize=8)
    axes[-1].set_xlabel("Time (s)")
    fig.suptitle(
        f"{config.test_id}: active digitized points and uniform linear resampling"
    )
    fig.savefig(output_path, dpi=220)
    plt.close(fig)


def plot_pressure_density_alignment(
    config: TestConfig,
    active_points: dict[str, tuple[np.ndarray, np.ndarray]],
    rows: list[dict[str, object]],
    output_path: Path,
    zoom_window_s: tuple[float, float] | None = None,
) -> None:
    """Show actual interpolation knots and retained 1 s points, without smoothing."""
    master_time = np.asarray([float(row["time_s"]) for row in rows])
    settings = (
        ("pressure", "P0_kPa", "Nozzle-inlet pressure (kPa)"),
        ("density", "rho0_kg_m3", "Nozzle-inlet density (kg/m³)"),
    )
    fig, axes = plt.subplots(2, 1, figsize=(13.5, 8.5), sharex=True,
                             constrained_layout=True)
    for axis, (variable, column, ylabel) in zip(axes, settings, strict=True):
        source_time, source_value = active_points[variable]
        retained_value = np.asarray([float(row[column]) for row in rows])
        reproduced = np.interp(master_time, source_time, source_value)
        if not np.allclose(reproduced, retained_value, rtol=0.0, atol=1.0e-8):
            raise AssertionError(
                f"{config.test_id} {variable}: plotted knots do not reproduce saved dataset"
            )
        axis.plot(source_time, source_value, color="#a7b8cb", linewidth=1.25,
                  label="piecewise-linear interpolation", zorder=1)

        revised_name = REVISED_CURVES.get(config.test_id, {}).get(variable)
        if revised_name:
            revised_time, _ = read_curve(SOURCE_DIR / revised_name)
            revised_mask = np.isin(source_time, revised_time)
        else:
            revised_mask = np.zeros(len(source_time), dtype=bool)
        base_mask = ~revised_mask
        axis.scatter(source_time[base_mask], source_value[base_mask],
                     s=24, color="#204f78", label="manual digitized points",
                     zorder=3)
        if np.any(revised_mask):
            axis.scatter(source_time[revised_mask], source_value[revised_mask],
                         s=43, facecolors="none", edgecolors="#bd2e2e",
                         linewidths=1.35, label="re-digitized 30–40 s points",
                         zorder=4)
        axis.scatter(master_time, retained_value, s=33, marker="x",
                     color="#ea801d", linewidths=1.35,
                     label="retained 1 s points", zorder=5)
        if zoom_window_s is None:
            focus = (54.0, 60.0) if config.test_id == "Test12" else (30.0, 40.0)
            axis.axvspan(*focus, color="#f5d9d3", alpha=0.35,
                         label="excluded validation window", zorder=0)
        else:
            lo, hi = zoom_window_s
            source_local = source_value[(source_time >= lo) & (source_time <= hi)]
            retained_local = retained_value[(master_time >= lo) & (master_time <= hi)]
            visible = np.concatenate((source_local, retained_local))
            span = float(np.ptp(visible))
            pad = max(0.08 * span, 0.002 * float(np.mean(np.abs(visible))), 0.5)
            axis.set_ylim(float(visible.min() - pad), float(visible.max() + pad))
            axis.set_xlim(lo, hi)
        axis.set_ylabel(ylabel)
        axis.grid(alpha=0.22)
        axis.legend(loc="best", fontsize=8, ncol=2)

    if zoom_window_s is not None:
        axes[-1].set_xticks(np.arange(math.ceil(zoom_window_s[0]),
                                          math.floor(zoom_window_s[1]) + 1))
    axes[-1].set_xlabel("Time (s)")
    focus_label = ("detail" if zoom_window_s is not None else "full record")
    fig.suptitle(
        f"{config.test_id}: nozzle-inlet pressure and density ({focus_label})\n"
        "Active manual points, straight-line segments, and retained 1 s grid",
        fontsize=15,
    )
    fig.savefig(output_path, dpi=200)
    plt.close(fig)


def plot_hf_inputs(config: TestConfig, rows: list[dict[str, object]], output_path: Path) -> None:
    time_s = np.asarray([float(row["time_s"]) for row in rows])
    series = [
        ("P0_MPa", "P0 (MPa)"),
        ("rho0_kg_m3", "rho0 (kg/m3)"),
        ("h0_kJ_kg", "h0 (kJ/kg)"),
        ("G_exp_kg_m2_s", "G_exp (kg/m2/s)"),
    ]
    fig, axes = plt.subplots(4, 1, figsize=(10, 11), sharex=True, constrained_layout=True)
    for axis, (column, label) in zip(axes, series, strict=True):
        values = np.asarray([float(row[column]) for row in rows])
        axis.plot(time_s, values, color="#1f4e79", marker="o", markersize=2.5, linewidth=1.1)
        axis.set_ylabel(label)
        axis.grid(alpha=0.25)
        if config.official_times_s:
            for name, marker_time in config.official_times_s.items():
                color = {"t_T": "#d62728", "t_532": "#9467bd", "t_s": "#2ca02c"}[name]
                axis.axvline(marker_time, color=color, linestyle="--", linewidth=0.9, label=name)
    if config.official_times_s:
        axes[0].legend(ncols=3, fontsize=8, loc="best")
    axes[-1].set_xlabel("Time (s)")
    fig.suptitle(f"{config.test_id}: reconstructed HF validation inputs")
    fig.savefig(output_path, dpi=220)
    plt.close(fig)


def plot_appendix_e_crosscheck(
    config: TestConfig, rows: list[dict[str, object]], output_path: Path
) -> None:
    """Plot our computed variables in Appendix E's coordinate pairs, not trace E."""
    colors = {"SUBCOOLED": "#1f77b4", "TRANSITION": "#e69f00", "SATURATED": "#2ca02c"}
    fig, axes = plt.subplots(1, 2, figsize=(12, 5), constrained_layout=True)
    for regime, color in colors.items():
        subset = [row for row in rows if row["regime"] == regime]
        if not subset:
            continue
        xu = [float(row["xu"]) for row in subset]
        axes[0].scatter(
            xu, [float(row["G_exp_kg_m2_s"]) / 1000.0 for row in subset],
            s=14, color=color, label=regime, alpha=0.75,
        )
        axes[1].scatter(
            xu, [float(row["P0_kPa"]) for row in subset],
            s=14, color=color, label=regime, alpha=0.75,
        )
    axes[0].set_ylabel("Nozzle mass flux (Mg/m²/s)")
    axes[1].set_ylabel("Nozzle inlet pressure (kPa)")
    for axis in axes:
        axis.axvline(0.0, color="#555555", linewidth=1.0, linestyle="--")
        axis.set_xlabel("Universal stagnation quality xu (specific-volume definition)")
        axis.grid(alpha=0.25)
    axes[0].legend(fontsize=8)
    fig.suptitle(f"{config.test_id}: reconstructed quantities for Appendix E visual cross-check")
    fig.savefig(output_path, dpi=190)
    plt.close(fig)


def process_test(config: TestConfig) -> tuple[list[dict[str, object]], dict[str, object]]:
    numeric_test_id = config.test_id.removeprefix("Test")
    raw: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    cleaned: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
    variable_audit: dict[str, dict[str, object]] = {}
    for variable, (suffix, unit) in VARIABLES.items():
        path = SOURCE_DIR / f"test{numeric_test_id}{suffix}.csv"
        raw_time, raw_values = read_curve(path)
        clean_time, clean_values, duplicate_counts, audit = clean_curve(raw_time, raw_values)
        revised_name = REVISED_CURVES.get(config.test_id, {}).get(variable)
        revised_audit: dict[str, object] = {}
        if revised_name:
            revised_path = SOURCE_DIR / revised_name
            revised_raw_time, revised_raw_values = read_curve(revised_path)
            revised_time, revised_values, _, revised_clean_audit = clean_curve(
                revised_raw_time, revised_raw_values
            )
            revised_start, revised_end = float(revised_time[0]), float(revised_time[-1])
            if not (revised_start < 33.0 < revised_end):
                raise ValueError(f"{revised_name} does not cover the Test 24 33 s check")
            keep = (clean_time < revised_start) | (clean_time > revised_end)
            replaced_points = int(np.sum(~keep))
            merged_time = np.concatenate((clean_time[keep], revised_time))
            merged_values = np.concatenate((clean_values[keep], revised_values))
            order = np.argsort(merged_time, kind="stable")
            clean_time, clean_values, duplicate_counts, _ = clean_curve(
                merged_time[order], merged_values[order]
            )
            audit = {
                "raw_points": int(audit["raw_points"] + revised_clean_audit["raw_points"]),
                "clean_points": int(len(clean_time)),
                "out_of_order_steps": int(
                    audit["out_of_order_steps"] + revised_clean_audit["out_of_order_steps"]
                ),
                "duplicate_time_groups": int(
                    audit["duplicate_time_groups"]
                    + revised_clean_audit["duplicate_time_groups"]
                ),
                "duplicate_points_merged": int(
                    audit["duplicate_points_merged"]
                    + revised_clean_audit["duplicate_points_merged"]
                ),
            }
            revised_audit = {
                "revised_source_file": str(revised_path),
                "revised_start_s": revised_start,
                "revised_end_s": revised_end,
                "base_clean_points_replaced": replaced_points,
                "revised_clean_points_added": int(len(revised_time)),
            }
        raw[variable] = (clean_time, clean_values)
        cleaned[variable] = (clean_time, clean_values, duplicate_counts)
        variable_audit[variable] = {
            **audit,
            **revised_audit,
            "unit": unit,
            "source_file": str(path),
            "time_min_s": float(clean_time.min()),
            "time_max_s": float(clean_time.max()),
        }

    t_start = max(cleaned[name][0].min() for name in VARIABLES)
    t_end = min(cleaned[name][0].max() for name in VARIABLES)
    interval_s = config.sample_interval_s
    grid_start = math.ceil((float(t_start) - 1.0e-12) / interval_s) * interval_s
    grid_end = math.floor((float(t_end) + 1.0e-12) / interval_s) * interval_s
    sample_count = int(round((grid_end - grid_start) / interval_s)) + 1
    if sample_count <= 0:
        raise ValueError(f"{config.test_id} has no uniform samples in the common time range")
    master_time = grid_start + np.arange(sample_count, dtype=float) * interval_s

    aligned: dict[str, dict[str, np.ndarray]] = {}
    for variable in VARIABLES:
        aligned[variable] = interpolate_with_brackets(
            master_time, cleaned[variable][0], cleaned[variable][1]
        )

    area_m2 = math.pi * config.diameter_m**2 / 4.0
    length_over_diameter = config.length_m / config.diameter_m
    rows: list[dict[str, object]] = []
    for index, time_s in enumerate(master_time):
        pressure_kpa = float(aligned["pressure"]["value"][index])
        density = float(aligned["density"]["value"][index])
        mass_flow = float(aligned["flow"]["value"][index])
        state = reconstruct_state(pressure_kpa * 1.0e3, density)
        regime, regime_basis = classify_regime(
            config, float(time_s), float(state["xu"])
        )
        phase_thermo_disagreement = (
            (regime == "SATURATED" and float(state["xu"]) < 0.0)
            or (regime == "SUBCOOLED" and float(state["xu"]) >= 0.0)
        )
        validation_cautions: list[str] = []
        if phase_thermo_disagreement:
            validation_cautions.append("OFFICIAL_PHASE_VS_RECONSTRUCTED_XU")
        if config.test_id == "Test13" and regime == "SATURATED":
            validation_cautions.append("TABLE_8_3_NO_SATURATED_DATA")
        if config.test_id == "Test12" and regime == "SATURATED":
            validation_cautions.append("TABLE_8_3_OSCILLATORY_SATURATED_FLOW")
        if config.test_id == "Test12" and 54.0 <= float(time_s) <= 60.0:
            validation_cautions.append("RAPID_DENSITY_OSCILLATION_54_60S")
        if config.test_id == "Test12" and regime == "SATURATED" and float(state["xu"]) > 0.0015:
            validation_cautions.append("XU_ABOVE_SATURATED_TABLE_8_3_MAX")
        if config.test_id == "Test24" and 30.0 <= float(time_s) <= 40.0:
            validation_cautions.append("RAPID_DENSITY_OSCILLATION_DIGITIZATION_SENSITIVE")
        def interpolation_source(variable: str) -> str:
            detail = variable_audit[variable]
            if "revised_start_s" not in detail:
                return "LINEAR_INTERPOLATION"
            lower, upper = detail["revised_start_s"], detail["revised_end_s"]
            left = float(aligned[variable]["left_time"][index])
            right = float(aligned[variable]["right_time"][index])
            if lower <= left <= upper or lower <= right <= upper:
                return "REVISED_30_40S_LINEAR"
            return "LINEAR_INTERPOLATION"

        pressure_source = interpolation_source("pressure")
        density_source = interpolation_source("density")
        row: dict[str, object] = {
            "test_id": config.test_id,
            "master_point_id": index + 1,
            "time_s": float(time_s),
            "sample_interval_s": interval_s,
            "time_grid_source": "UNIFORM_INTEGER_SECOND_GRID",
            "P0_kPa": pressure_kpa,
            "P0_Pa": pressure_kpa * 1.0e3,
            "P0_MPa": pressure_kpa * 1.0e-3,
            "rho0_kg_m3": density,
            "T0_K": state["T0_K"],
            "h0_J_kg": state["h0_J_kg"],
            "h0_kJ_kg": state["h0_kJ_kg"],
            "m_flow_exp_kg_s": mass_flow,
            "G_exp_kg_m2_s": mass_flow / area_m2,
            "D_m": config.diameter_m,
            "L_m": config.length_m,
            "L_over_D": length_over_diameter,
            "nozzle_area_m2": area_m2,
            "t_T_s": config.official_times_s["t_T"] if config.official_times_s else None,
            "t_s_s": config.official_times_s["t_s"] if config.official_times_s else None,
            "t_532_s": config.official_times_s["t_532"] if config.official_times_s else None,
            "xu": state["xu"],
            "rho_sat_liq_kg_m3": state["rho_sat_liq_kg_m3"],
            "rho_minus_sat_liq_kg_m3": state["rho_minus_sat_liq_kg_m3"],
            "rho_minus_sat_liq_pct": state["rho_minus_sat_liq_pct"],
            "T_sat_minus_T0_K": state["T_sat_minus_T0_K"],
            "h_sat_liq_minus_h0_kJ_kg": state["h_sat_liq_minus_h0_kJ_kg"],
            "thermo_region": state["thermo_region"],
            "regime": regime,
            "regime_basis": regime_basis,
            "phase_thermo_disagreement": phase_thermo_disagreement,
            "validation_caution": ";".join(validation_cautions),
            "pressure_original": False,
            "pressure_interpolated": True,
            "density_interpolated": True,
            "flow_interpolated": True,
            "pressure_source": pressure_source,
            "density_source": density_source,
            "flow_source": "LINEAR_INTERPOLATION",
            "pressure_exact_time_match": bool(aligned["pressure"]["exact"][index]),
            "density_exact_time_match": bool(aligned["density"]["exact"][index]),
            "flow_exact_time_match": bool(aligned["flow"]["exact"][index]),
            "pressure_left_time_s": float(aligned["pressure"]["left_time"][index]),
            "pressure_right_time_s": float(aligned["pressure"]["right_time"][index]),
            "density_left_time_s": float(aligned["density"]["left_time"][index]),
            "density_right_time_s": float(aligned["density"]["right_time"][index]),
            "flow_left_time_s": float(aligned["flow"]["left_time"][index]),
            "flow_right_time_s": float(aligned["flow"]["right_time"][index]),
            "pressure_interp_gap_s": float(aligned["pressure"]["gap"][index]),
            "rho_interp_gap_s": float(aligned["density"]["gap"][index]),
            "flow_interp_gap_s": float(aligned["flow"]["gap"][index]),
        }
        rows.append(row)

    plot_alignment(
        config,
        raw,
        rows,
        OUTPUT_DIR / f"{config.test_id}_original_and_interpolated_timeseries.png",
    )
    if config.test_id in {"Test12", "Test24"}:
        plot_pressure_density_alignment(
            config, raw, rows,
            OUTPUT_DIR / f"{config.test_id}_pressure_density_linear_alignment.png",
        )
        focus_window = (51.0, 63.0) if config.test_id == "Test12" else (28.0, 42.0)
        plot_pressure_density_alignment(
            config, raw, rows,
            OUTPUT_DIR / f"{config.test_id}_pressure_density_linear_alignment_detail.png",
            zoom_window_s=focus_window,
        )
    plot_hf_inputs(
        config,
        rows,
        OUTPUT_DIR / f"{config.test_id}_HF_input_dataset.png",
    )
    plot_appendix_e_crosscheck(
        config,
        rows,
        OUTPUT_DIR / f"{config.test_id}_Appendix_E_crosscheck.png",
    )

    regimes = Counter(str(row["regime"]) for row in rows)
    thermo_regions = Counter(str(row["thermo_region"]) for row in rows)
    saturated_rows = [row for row in rows if row["regime"] == "SATURATED"]
    saturated_negative_x_rows = [row for row in saturated_rows if float(row["xu"]) < 0.0]
    phase_discrepancy = {
        "official_saturated_rows": len(saturated_rows),
        "negative_x_rows": len(saturated_negative_x_rows),
        "negative_x_share_pct": (
            100.0 * len(saturated_negative_x_rows) / len(saturated_rows)
            if saturated_rows else 0.0
        ),
        "negative_x_abs_max": max(
            (-float(row["xu"]) for row in saturated_negative_x_rows), default=0.0
        ),
        "negative_x_abs_median": (
            float(np.median([-float(row["xu"]) for row in saturated_negative_x_rows]))
            if saturated_negative_x_rows else 0.0
        ),
        "rho_above_sat_liq_max_kg_m3": max(
            (float(row["rho_minus_sat_liq_kg_m3"]) for row in saturated_negative_x_rows),
            default=0.0,
        ),
        "rho_above_sat_liq_max_pct": max(
            (float(row["rho_minus_sat_liq_pct"]) for row in saturated_negative_x_rows),
            default=0.0,
        ),
        "T_below_sat_max_K": max(
            (float(row["T_sat_minus_T0_K"]) for row in saturated_negative_x_rows),
            default=0.0,
        ),
        "h_below_sat_liq_max_kJ_kg": max(
            (float(row["h_sat_liq_minus_h0_kJ_kg"]) for row in saturated_negative_x_rows),
            default=0.0,
        ),
        "worst_negative_x_time_s": (
            float(min(saturated_negative_x_rows, key=lambda row: float(row["xu"]))["time_s"])
            if saturated_negative_x_rows else None
        ),
    }
    audit: dict[str, object] = {
        "test_id": config.test_id,
        "time_axis_type": "uniform_integer_second_grid",
        "sampling_interval_s": interval_s,
        "sampling_interval_basis": (
            "1_s_for_short_to_medium_duration_test"
            if interval_s == 1.0
            else "2_s_for_long_duration_test_to_balance_per_test_sample_counts"
        ),
        "common_time_start_s": float(t_start),
        "common_time_end_s": float(t_end),
        "uniform_grid_start_s": float(grid_start),
        "uniform_grid_end_s": float(grid_end),
        "uniform_sample_rows": len(rows),
        "D_m": config.diameter_m,
        "L_m": config.length_m,
        "L_over_D": length_over_diameter,
        "nozzle_area_m2": area_m2,
        "official_times_s": config.official_times_s,
        "source_report": str(SOURCE_REPORT),
        "source_composite_image": str(SOURCE_IMAGE_DIR / f"test{numeric_test_id}综合.png"),
        "source_report_table_8_1_pdf_page": 88,
        "source_report_table_8_3_pdf_page": 90,
        "source_report_appendix_pdf_pages": {
            "B_pressure": 170 + int(numeric_test_id),
            "C_density": 200 + int(numeric_test_id),
            "D_mass_flow": 230 + int(numeric_test_id),
            "E_quality_pressure_mass_flux_crosscheck": 260 + int(numeric_test_id),
        },
        "regime_counts": dict(regimes),
        "thermo_region_counts": dict(thermo_regions),
        "phase_discrepancy": phase_discrepancy,
        "phase_thermo_disagreement_rows": sum(
            bool(row["phase_thermo_disagreement"]) for row in rows
        ),
        "validation_caution_rows": sum(bool(row["validation_caution"]) for row in rows),
        "max_pressure_interp_gap_s": max(
            float(row["pressure_interp_gap_s"]) for row in rows
        ),
        "max_rho_interp_gap_s": max(float(row["rho_interp_gap_s"]) for row in rows),
        "max_flow_interp_gap_s": max(float(row["flow_interp_gap_s"]) for row in rows),
        "variables": variable_audit,
    }
    if config.test_id == "Test24":
        density_time, density_values, _ = cleaned["density"]
        local_ranges: list[dict[str, float]] = []
        for row in rows:
            center = float(row["time_s"])
            if not 30.0 <= center <= 40.0:
                continue
            lower, upper = center - 0.5, center + 0.5
            local_knots = density_time[(density_time >= lower) & (density_time <= upper)]
            probe_times = np.concatenate(([lower], local_knots, [upper]))
            probe_values = np.interp(probe_times, density_time, density_values)
            local_ranges.append({
                "time_s": center,
                "rho_local_min_kg_m3": float(probe_values.min()),
                "rho_local_max_kg_m3": float(probe_values.max()),
                "rho_local_span_kg_m3": float(np.ptp(probe_values)),
            })
        audit["revised_window_sampling_sensitivity"] = {
            "interpretation": "piecewise-linear density range within +/-0.5 s; not a measurement uncertainty bound",
            "max_local_span_kg_m3": max(
                point["rho_local_span_kg_m3"] for point in local_ranges
            ),
            "rows": local_ranges,
        }
    return rows, audit


def main() -> None:
    if not SOURCE_REPORT.is_file():
        raise FileNotFoundError(SOURCE_REPORT)
    expected_files = {
        f"test{test_id.removeprefix('Test')}{suffix}.csv"
        for test_id in TESTS
        for suffix, _ in VARIABLES.values()
    }
    allowed_excluded_files = {
        f"test1{suffix}.csv" for suffix, _ in VARIABLES.values()
    }
    allowed_revised_files = {
        revised_name
        for revisions in REVISED_CURVES.values()
        for revised_name in revisions.values()
    }
    allowed_appendix_e_files = set(APPENDIX_E_CURVES.values())
    # HF1971 figure digitizations share this folder but are not Marviken tests.
    actual_files = {
        path.name for path in SOURCE_DIR.glob("*.csv")
        if path.name.lower().startswith("test")
    }
    unknown_files = (
        actual_files - expected_files - allowed_excluded_files
        - allowed_revised_files - allowed_appendix_e_files
    )
    missing_files = (expected_files | allowed_appendix_e_files) - actual_files
    if missing_files or unknown_files:
        raise ValueError(
            f"Source CSV inventory differs from configured tests: "
            f"missing={sorted(missing_files)}, "
            f"unprocessed={sorted(unknown_files)}"
        )
    appendix_e_curves = {
        test_id: read_curve(SOURCE_DIR / file_name)
        for test_id, file_name in APPENDIX_E_CURVES.items()
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    old_test24_path = OUTPUT_DIR / "test24_HF_validation_dataset.csv"
    baseline_path = OUTPUT_DIR / "test24_before_reannotation_30_40s.csv"
    if old_test24_path.is_file() and not baseline_path.is_file():
        with old_test24_path.open("r", encoding="utf-8-sig", newline="") as stream:
            old_reader = csv.DictReader(stream)
            old_columns = list(old_reader.fieldnames or [])
            baseline_rows = [
                row for row in old_reader if 30.0 <= float(row["time_s"]) <= 40.0
            ]
        write_csv(baseline_path, baseline_rows, old_columns)
    aligned_columns = [
        "test_id",
        "master_point_id",
        "time_s",
        "sample_interval_s",
        "time_grid_source",
        "P0_kPa",
        "P0_Pa",
        "P0_MPa",
        "rho0_kg_m3",
        "m_flow_exp_kg_s",
        "pressure_source",
        "density_source",
        "flow_source",
        "pressure_exact_time_match",
        "density_exact_time_match",
        "flow_exact_time_match",
        "pressure_left_time_s",
        "pressure_right_time_s",
        "density_left_time_s",
        "density_right_time_s",
        "flow_left_time_s",
        "flow_right_time_s",
        "pressure_interp_gap_s",
        "rho_interp_gap_s",
        "flow_interp_gap_s",
    ]
    hf_columns = [
        "test_id",
        "master_point_id",
        "time_s",
        "sample_interval_s",
        "time_grid_source",
        "P0_Pa",
        "P0_MPa",
        "rho0_kg_m3",
        "T0_K",
        "h0_J_kg",
        "h0_kJ_kg",
        "m_flow_exp_kg_s",
        "G_exp_kg_m2_s",
        "D_m",
        "L_m",
        "L_over_D",
        "nozzle_area_m2",
        "t_T_s",
        "t_s_s",
        "t_532_s",
        "xu",
        "rho_sat_liq_kg_m3",
        "rho_minus_sat_liq_kg_m3",
        "rho_minus_sat_liq_pct",
        "T_sat_minus_T0_K",
        "h_sat_liq_minus_h0_kJ_kg",
        "thermo_region",
        "regime",
        "regime_basis",
        "phase_thermo_disagreement",
        "validation_caution",
        "E_curve_file",
        "E_G_window_kg_m2_s",
        "E_candidate_count",
        "E_xu_min",
        "E_xu_max",
        "E_xu_outside_envelope",
        "E_crosscheck_status",
        "validation_tier",
        "pressure_original",
        "pressure_interpolated",
        "density_interpolated",
        "flow_interpolated",
        "pressure_source",
        "density_source",
        "flow_source",
        "pressure_exact_time_match",
        "density_exact_time_match",
        "flow_exact_time_match",
        "pressure_left_time_s",
        "pressure_right_time_s",
        "density_left_time_s",
        "density_right_time_s",
        "flow_left_time_s",
        "flow_right_time_s",
        "pressure_interp_gap_s",
        "rho_interp_gap_s",
        "flow_interp_gap_s",
    ]
    all_rows: list[dict[str, object]] = []
    published_rows: list[dict[str, object]] = []
    excluded_rows: list[dict[str, object]] = []
    audits: list[dict[str, object]] = []
    for config in TESTS.values():
        rows, audit = process_test(config)
        append_appendix_e_crosscheck(rows, appendix_e_curves)
        for row in rows:
            reason = validation_exclusion_reason(config.test_id, float(row["time_s"]))
            row["database_status"] = "EXCLUDED" if reason else "INCLUDED"
            row["exclusion_reason"] = reason
        kept = [row for row in rows if row["database_status"] == "INCLUDED"]
        removed = [row for row in rows if row["database_status"] == "EXCLUDED"]
        audit["published_dataset_rows"] = len(kept)
        audit["excluded_dataset_rows"] = len(removed)
        audit["validation_tier_counts"] = dict(Counter(
            str(row["validation_tier"]) for row in kept
        ))
        audit["appendix_E_status_counts"] = dict(Counter(
            str(row["E_crosscheck_status"]) for row in rows
        ))
        all_rows.extend(rows)
        published_rows.extend(kept)
        excluded_rows.extend(removed)
        audits.append(audit)
        test_name = config.test_id.lower()
        write_csv(
            OUTPUT_DIR / f"{test_name}_aligned_experimental_data.csv",
            kept,
            aligned_columns,
        )
        write_csv(
            OUTPUT_DIR / f"{test_name}_HF_validation_dataset.csv",
            kept,
            hf_columns,
        )
    if len(excluded_rows) != 18 or len(published_rows) + len(excluded_rows) != len(all_rows):
        raise AssertionError("Published/removed Marviken rows do not match the 18-row exclusion rule")
    plot_appendix_e_overlay(
        all_rows, appendix_e_curves, OUTPUT_DIR / "appendix_E_crosscheck_test12_test24.png"
    )
    combined_path = OUTPUT_DIR / "marviken_HF_validation_dataset.csv"
    try:
        write_csv(combined_path, published_rows, hf_columns)
    except PermissionError:
        combined_path = OUTPUT_DIR / "marviken_HF_validation_dataset_updated.csv"
        write_csv(combined_path, published_rows, hf_columns)
    excluded_columns = ["exclusion_reason", *hf_columns]
    write_csv(
        OUTPUT_DIR / "marviken_excluded_uncertain_rows.csv",
        excluded_rows, excluded_columns,
    )
    primary_rows = [row for row in published_rows if row["validation_tier"] == "PRIMARY"]
    write_csv(OUTPUT_DIR / "marviken_primary_validation_dataset.csv", primary_rows, hf_columns)
    appendix_e_columns = [
        "test_id", "time_s", "P0_MPa", "rho0_kg_m3", "G_exp_kg_m2_s", "xu",
        "E_curve_file", "E_G_window_kg_m2_s", "E_candidate_count",
        "E_xu_min", "E_xu_max", "E_xu_outside_envelope",
        "E_crosscheck_status", "validation_tier", "validation_caution",
        "database_status", "exclusion_reason",
    ]
    write_csv(
        OUTPUT_DIR / "appendix_E_crosscheck_test12_test24.csv",
        [row for row in all_rows if row["test_id"] in APPENDIX_E_CURVES],
        appendix_e_columns,
    )
    if baseline_path.is_file():
        with baseline_path.open("r", encoding="utf-8-sig", newline="") as stream:
            old_rows = {
                float(row["time_s"]): row for row in csv.DictReader(stream)
            }
        new_rows = {
            float(row["time_s"]): row
            for row in all_rows
            if row["test_id"] == "Test24" and 30.0 <= float(row["time_s"]) <= 40.0
        }
        local_ranges = {
            point["time_s"]: point
            for audit in audits if audit["test_id"] == "Test24"
            for point in audit["revised_window_sampling_sensitivity"]["rows"]
        }
        comparison_columns = [
            "time_s", "P0_old_MPa", "P0_revised_MPa", "P0_change_MPa",
            "rho_old_kg_m3", "rho_revised_kg_m3", "rho_change_kg_m3",
            "h0_old_kJ_kg", "h0_revised_kJ_kg", "h0_change_kJ_kg",
            "xu_old", "xu_revised", "rho_minus_sat_liq_old_kg_m3",
            "rho_minus_sat_liq_revised_kg_m3", "phase_disagreement_old",
            "phase_disagreement_revised", "rho_local_min_kg_m3",
            "rho_local_max_kg_m3", "rho_local_span_kg_m3",
        ]
        comparison_rows: list[dict[str, object]] = []
        for time_s in sorted(old_rows.keys() & new_rows.keys()):
            old, new = old_rows[time_s], new_rows[time_s]
            local = local_ranges[time_s]
            comparison_rows.append({
                "time_s": time_s,
                "P0_old_MPa": float(old["P0_MPa"]),
                "P0_revised_MPa": float(new["P0_MPa"]),
                "P0_change_MPa": float(new["P0_MPa"]) - float(old["P0_MPa"]),
                "rho_old_kg_m3": float(old["rho0_kg_m3"]),
                "rho_revised_kg_m3": float(new["rho0_kg_m3"]),
                "rho_change_kg_m3": float(new["rho0_kg_m3"]) - float(old["rho0_kg_m3"]),
                "h0_old_kJ_kg": float(old["h0_kJ_kg"]),
                "h0_revised_kJ_kg": float(new["h0_kJ_kg"]),
                "h0_change_kJ_kg": float(new["h0_kJ_kg"]) - float(old["h0_kJ_kg"]),
                "xu_old": float(old["xu"]),
                "xu_revised": float(new["xu"]),
                "rho_minus_sat_liq_old_kg_m3": float(old["rho_minus_sat_liq_kg_m3"]),
                "rho_minus_sat_liq_revised_kg_m3": float(new["rho_minus_sat_liq_kg_m3"]),
                "phase_disagreement_old": old["phase_thermo_disagreement"],
                "phase_disagreement_revised": new["phase_thermo_disagreement"],
                "rho_local_min_kg_m3": local["rho_local_min_kg_m3"],
                "rho_local_max_kg_m3": local["rho_local_max_kg_m3"],
                "rho_local_span_kg_m3": local["rho_local_span_kg_m3"],
            })
        write_csv(
            OUTPUT_DIR / "test24_30_40s_reannotation_comparison.csv",
            comparison_rows, comparison_columns,
        )
    with (OUTPUT_DIR / "processing_audit.json").open("w", encoding="utf-8") as stream:
        json.dump(
            {
                "source_directory": str(SOURCE_DIR),
                "source_report": str(SOURCE_REPORT),
                "source_image_directory": str(SOURCE_IMAGE_DIR),
                "output_directory": str(OUTPUT_DIR),
                "active_combined_dataset_file": str(combined_path),
                "published_dataset_rows": len(published_rows),
                "excluded_dataset_rows": len(excluded_rows),
                "excluded_dataset_file": str(OUTPUT_DIR / "marviken_excluded_uncertain_rows.csv"),
                "exclusion_windows_inclusive_s": EXCLUDED_VALIDATION_WINDOWS,
                "time_axis": "uniform_integer_second_grid_per_test",
                "published_time_axis_note": "Uniform source grid with the listed exclusion windows removed; do not interpolate across the resulting gaps",
                "interpolation": "piecewise_linear_no_extrapolation",
                "thermodynamic_model": "IAPWS-IF97_P_rho_equilibrium_reconstruction",
                "universal_quality_definition": "(1/rho0 - v_f(P0)) / (v_g(P0) - v_f(P0)); NUREG/CR-2671 PDF p. 75",
                "duplicate_time_policy": "stable_sort_then_arithmetic_mean_at_exact_duplicate_times",
                "appendix_E_method": {
                    "input_files": APPENDIX_E_CURVES,
                    "G_window_kg_m2_s": APPENDIX_E_G_WINDOW_KG_M2_S,
                    "xu_digitization_margin": APPENDIX_E_XU_DIGITIZATION_MARGIN,
                    "local_xu_span_limit": APPENDIX_E_LOCAL_XU_SPAN_LIMIT,
                    "meaning": "G-x curve has no time index; candidate min/max is not a confidence interval",
                    "source_limitation": "Appendix E is replotted from the same experiment, not independent measurement; some plotted outliers are absent from digitized CSV",
                },
                "validation_tier_rule": "HOLD: selected oscillatory/unsupported intervals; REVIEW: other existing cautions or ambiguous/disagreeing E check; PRIMARY: neither. Tier is a screening label, not measured uncertainty.",
                "tests": audits,
            },
            stream,
            ensure_ascii=False,
            indent=2,
        )
    summary_columns = [
        "test_id",
        "time_axis_type",
        "sampling_interval_s",
        "common_time_start_s",
        "common_time_end_s",
        "uniform_grid_start_s",
        "uniform_grid_end_s",
        "uniform_sample_rows",
        "published_dataset_rows",
        "excluded_dataset_rows",
        "D_m",
        "L_m",
        "L_over_D",
        "max_pressure_interp_gap_s",
        "max_rho_interp_gap_s",
        "max_flow_interp_gap_s",
        "phase_thermo_disagreement_rows",
        "validation_caution_rows",
        "regime_counts",
        "thermo_region_counts",
    ]
    summary_rows = [
        {
            **audit,
            "regime_counts": json.dumps(audit["regime_counts"], ensure_ascii=False),
            "thermo_region_counts": json.dumps(
                audit["thermo_region_counts"], ensure_ascii=False
            ),
        }
        for audit in audits
    ]
    write_csv(OUTPUT_DIR / "processing_summary.csv", summary_rows, summary_columns)
    phase_summary_columns = [
        "test_id", "official_saturated_rows", "negative_x_rows",
        "negative_x_share_pct", "negative_x_abs_max", "negative_x_abs_median",
        "rho_above_sat_liq_max_kg_m3", "rho_above_sat_liq_max_pct",
        "T_below_sat_max_K", "h_below_sat_liq_max_kJ_kg",
        "worst_negative_x_time_s", "source_composite_image",
    ]
    phase_summary_rows = [
        {"test_id": audit["test_id"], **audit["phase_discrepancy"],
         "source_composite_image": audit["source_composite_image"]}
        for audit in audits
    ]
    write_csv(
        OUTPUT_DIR / "phase_discrepancy_summary.csv",
        phase_summary_rows,
        phase_summary_columns,
    )
    with (OUTPUT_DIR / "workbook_payload.json").open("w", encoding="utf-8") as stream:
        json.dump(
            {
                "hf_columns": hf_columns,
                "aligned_columns": aligned_columns,
                "all_rows": published_rows,
                "primary_rows": primary_rows,
                "excluded_rows": excluded_rows,
                "excluded_columns": excluded_columns,
                "appendix_e_columns": appendix_e_columns,
                "appendix_e_rows": [
                    row for row in all_rows if row["test_id"] in APPENDIX_E_CURVES
                ],
                "test_rows": {
                    config.test_id: [
                        row for row in published_rows if row["test_id"] == config.test_id
                    ]
                    for config in TESTS.values()
                },
                "audits": audits,
            },
            stream,
            ensure_ascii=False,
        )
    print(json.dumps(audits, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
