"""Evaluate frozen H1/MLP values and derivatives on the existing 6-inch MAT trajectory."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.signal import savgol_filter


HERE = Path(__file__).resolve().parent
WORK = HERE.parent
REPO = Path(r"D:\TRANSFORM_Codex\TRANSFORM")
MAT = REPO / "AP1000_test" / "Baseline_246_Unified_PRHR355_20260820" / "6inch_2400_H1970_HYD_MLP" / "Baseline_6inch_2400_H1970_HYD_MLP.mat"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "AP1000_test" / "CMT_FaultDataset_6inch" / "scripts"))

from dymola_mat import read_dymola_mat
from phase1_diagnostics import FrozenMLP, add_errors, run_reference, training_domain


def main() -> None:
    names, raw_time, series = read_dymola_mat(MAT)
    raw_p = series("PHS.breakmodel1.p_up_raw")
    raw_h = series("PHS.breakmodel1.h_up_raw")
    raw_phase = series("PHS.coldBreak_Junction.medium.phase")
    raw_opening = series("PHS.breakmodel1.openingActual")
    raw_clamped = series("PHS.breakmodel1.inputClamped")

    # Coarse coverage before opening, dense coverage on the active single-phase interval,
    # and a few explicitly invalid points after the phase transition.
    sample_time = np.unique(np.concatenate((
        np.linspace(0.0, 400.0, 41),
        np.linspace(400.0, 497.0, 98),
        np.linspace(497.5, 500.0, 6),
    )))
    nearest = np.searchsorted(raw_time, sample_time, side="left")
    nearest = np.clip(nearest, 0, len(raw_time) - 1)
    left = np.maximum(nearest - 1, 0)
    use_left = np.abs(raw_time[left] - sample_time) < np.abs(raw_time[nearest] - sample_time)
    nearest[use_left] = left[use_left]
    trajectory = pd.DataFrame({
        "sample_id": [f"AP1000_6IN_{index:03d}" for index in range(len(sample_time))],
        "data_source": "AP1000_6IN_CURRENT_MAT",
        "time_s": sample_time,
        "P0_Pa": np.interp(sample_time, raw_time, raw_p),
        "h0_J_kg": np.interp(sample_time, raw_time, raw_h),
        "phase": raw_phase[nearest],
        "opening": np.interp(sample_time, raw_time, raw_opening),
        "inputClamped_Modelica": np.interp(sample_time, raw_time, raw_clamped),
        "D_m": 0.1524, "L_m": 0.2, "K_entry": 1.0, "epsilon_m": 2.5e-5,
    })
    trajectory["L_over_D"] = trajectory["L_m"] / trajectory["D_m"]
    trajectory["epsilon_over_D"] = trajectory["epsilon_m"] / trajectory["D_m"]

    mlp = FrozenMLP()
    input_minimum = np.asarray([5e6, 837002.4707498745, .0508, .7477449217412193, 0, 0])
    input_maximum = np.asarray([16.05e6, 1649774.05275605, .1524, 5.16838821709027, 2, .0017849165834723])
    trajectory["in_training_domain"] = trajectory.apply(training_domain, axis=1, args=(input_minimum, input_maximum))
    trajectory["state_valid_from_mat"] = trajectory["phase"].eq(1.0)

    # Only points that are both liquid and inside the actual train-axis box are sent
    # to the reference derivative worker. Other times remain explicit OOD/phase-invalid rows.
    candidates = trajectory[trajectory["in_training_domain"] & trajectory["state_valid_from_mat"]].copy()
    reference, audit = run_reference(candidates, float(mlp.x_scale[0]), float(mlp.x_scale[1]))
    audit.to_csv(WORK / "tests" / "ap1000_reference_step_convergence.csv", index=False)
    result = trajectory.merge(reference, on=["sample_id", "data_source"], how="left", validate="one_to_one")
    mlp_rows = pd.DataFrame([{"sample_id": row["sample_id"], **mlp.calculate(row.to_dict())} for _, row in trajectory.iterrows()])
    result = result.merge(mlp_rows, on="sample_id", how="left", validate="one_to_one")

    valid_mask = result["gradient_valid"].fillna(False) & result["state_valid_from_mat"] & result["in_training_domain"]
    valid = add_errors(result[valid_mask].copy())
    invalid = result[~valid_mask].copy()
    result = pd.concat([valid, invalid], ignore_index=True, sort=False).sort_values("time_s")

    # Smooth only the prescribed state trajectory, never the H1/MLP response.
    uniform_time = np.linspace(0.0, 500.0, 1001)
    uniform_p = np.interp(uniform_time, raw_time, raw_p)
    uniform_h = np.interp(uniform_time, raw_time, raw_h)
    p_smooth = savgol_filter(uniform_p, 11, 3, mode="interp")
    h_smooth = savgol_filter(uniform_h, 11, 3, mode="interp")
    dp_dt = np.gradient(p_smooth, uniform_time)
    dh_dt = np.gradient(h_smooth, uniform_time)
    result["dP0_dt"] = np.interp(result["time_s"], uniform_time, dp_dt)
    result["dh0_dt"] = np.interp(result["time_s"], uniform_time, dh_dt)
    for source in ("ref", "MLP"):
        result[f"dGc_dt_{source}"] = result[f"J11_{source}"] * result["dP0_dt"] + result[f"J12_{source}"] * result["dh0_dt"]
        result[f"dPc_dt_{source}"] = result[f"J21_{source}"] * result["dP0_dt"] + result[f"J22_{source}"] * result["dh0_dt"]
    result["directional_derivative_valid"] = (
        result["gradient_valid"].fillna(False)
        & (np.abs(result["time_s"] - 400.347229) > 2.0)
        & (result["time_s"] < 495.0)
    )
    result["dGc_dt_scaled_error"] = (
        (result["dGc_dt_MLP"] - result["dGc_dt_ref"]).abs()
        / np.maximum(result["dGc_dt_ref"].abs(), 10.0)
    )
    result["dPc_dt_scaled_error"] = (
        (result["dPc_dt_MLP"] - result["dPc_dt_ref"]).abs()
        / np.maximum(result["dPc_dt_ref"].abs(), 100.0)
    )
    result.to_csv(WORK / "04_AP1000_trajectory_diagnostics.csv", index=False)

    figures = WORK / "figures"
    valid_plot = result[result["gradient_valid"].fillna(False)]
    fig, axes = plt.subplots(2, 1, figsize=(10, 8), sharex=True)
    axes[0].plot(valid_plot["time_s"], valid_plot["Gc_ref"], label="H1")
    axes[0].plot(valid_plot["time_s"], valid_plot["Gc_MLP"], "--", label="MLP")
    axes[1].plot(valid_plot["time_s"], valid_plot["Pc_ref"] / 1e6, label="H1")
    axes[1].plot(valid_plot["time_s"], valid_plot["Pc_MLP"] / 1e6, "--", label="MLP")
    axes[0].set(ylabel="Gc (kg/m2/s)"); axes[1].set(xlabel="time (s)", ylabel="Pc (MPa)")
    for ax in axes: ax.grid(alpha=.25); ax.legend()
    fig.tight_layout(); fig.savefig(figures / "08_AP1000_value_trajectory.png", dpi=180); plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(12, 8), sharex=True)
    for ax, name in zip(axes.flat, ("Jn11", "Jn12", "Jn21", "Jn22")):
        ax.plot(valid_plot["time_s"], valid_plot[f"{name}_ref"], label="H1")
        ax.plot(valid_plot["time_s"], valid_plot[f"{name}_MLP"], "--", label="MLP")
        ax.set(title=name); ax.grid(alpha=.25)
    axes[0, 0].legend(); axes[1, 0].set(xlabel="time (s)"); axes[1, 1].set(xlabel="time (s)")
    fig.tight_layout(); fig.savefig(figures / "09_AP1000_normalized_jacobian_trajectory.png", dpi=180); plt.close(fig)

    direction = result[result["directional_derivative_valid"]]
    fig, axes = plt.subplots(2, 1, figsize=(10, 8), sharex=True)
    axes[0].plot(direction["time_s"], direction["dGc_dt_ref"], label="H1")
    axes[0].plot(direction["time_s"], direction["dGc_dt_MLP"], "--", label="MLP")
    axes[1].plot(direction["time_s"], direction["dPc_dt_ref"], label="H1")
    axes[1].plot(direction["time_s"], direction["dPc_dt_MLP"], "--", label="MLP")
    axes[0].set(ylabel="dGc/dt"); axes[1].set(xlabel="time (s)", ylabel="dPc/dt")
    for ax in axes: ax.grid(alpha=.25); ax.legend()
    fig.tight_layout(); fig.savefig(figures / "10_AP1000_directional_derivatives.png", dpi=180); plt.close(fig)

    summary = {
        "trajectory_samples": len(result),
        "single_phase_samples": int(result["state_valid_from_mat"].sum()),
        "in_training_domain_samples": int(result["in_training_domain"].sum()),
        "reference_gradient_valid": int(result["gradient_valid"].fillna(False).sum()),
        "active_valid_count": int((result["gradient_valid"].fillna(False) & result["opening"].gt(0)).sum()),
        "jacobian_scaled_frobenius": {
            "P50": float(valid_plot["normalized_jacobian_scaled_frobenius_error"].quantile(.5)),
            "P90": float(valid_plot["normalized_jacobian_scaled_frobenius_error"].quantile(.9)),
            "P95": float(valid_plot["normalized_jacobian_scaled_frobenius_error"].quantile(.95)),
            "max": float(valid_plot["normalized_jacobian_scaled_frobenius_error"].max()),
        },
        "active_interval": {
            "start_s": 400.347229,
            "single_phase_end_s": 497.472565,
        },
        "directional_derivative": {
            "count": len(direction),
            "dGc_dt_scaled_error_P90": float(direction["dGc_dt_scaled_error"].quantile(.9)),
            "dPc_dt_scaled_error_P90": float(direction["dPc_dt_scaled_error"].quantile(.9)),
        },
    }
    (WORK / "ap1000_trajectory_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
