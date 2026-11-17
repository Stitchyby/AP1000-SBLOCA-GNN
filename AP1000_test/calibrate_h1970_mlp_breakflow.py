"""Calibrate only K_entry and L for the frozen B1 MLP against paper curves."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from scipy.io import loadmat


REPO = Path(__file__).resolve().parents[1]
HF_ROOT = Path(r"D:\TRANSFORM_Codex\HF\H1970_HYD_MLP")
MODEL_SCRIPT = HF_ROOT / "derivative_aware_ab" / "scripts" / "compare_models.py"
sys.path.insert(0, str(MODEL_SCRIPT.parent))
from compare_models import Surrogate  # noqa: E402


BASE = REPO / "AP1000_test" / "Baseline_246_Unified_PRHR355_20260820"
PAPER_CSV = (
    REPO
    / "AP1000_test"
    / "BreakFlow_2inch4inch_Comparison_20261013"
    / "break_flow_comparison_data_0_200s.csv"
)
OUTPUT = REPO / "AP1000_test" / "MLP_B1_K_L_Calibration_20261102"
WEIGHTS = HF_ROOT / "derivative_aware_ab" / "models" / "mlp_h1_derivative_lambda_0p01.pt"
BREAK_TIME_S = 400.0
EPSILON_M = 25e-6
P_DOWN_PA = 101325.0
K_VALUES = np.round(np.arange(0.1, 2.0001, 0.1), 10)
L_VALUES_M = np.round(np.arange(0.05, 0.3001, 0.01), 10)
CASES = {
    "2-inch": {
        "mat": BASE / "2inch_500_B1" / "B1_2inch_500.mat",
        "diameter_m": 0.0508,
        "window_s": 30.0,
        "prefix": "PHS.breakmodel",
    },
    "4-inch": {
        "mat": BASE / "4inch_500_B1" / "B1_4inch_500.mat",
        "diameter_m": 0.1016,
        "window_s": 10.0,
        "prefix": "PHS.breakmodel",
    },
}


def dymola_series(path: Path, requested: list[str]) -> dict[str, np.ndarray]:
    metadata = loadmat(path, variable_names=["name", "dataInfo"])
    name_matrix = metadata["name"]
    names = ["".join(row[column] for row in name_matrix).rstrip() for column in range(len(name_matrix[0]))]
    data_info = metadata["dataInfo"]
    lookup = {name: index for index, name in enumerate(names)}
    missing = [name for name in requested if name not in lookup]
    if missing:
        raise KeyError(f"Missing Dymola variables in {path}: {missing}")

    result: dict[str, np.ndarray] = {}
    datasets: dict[int, np.ndarray] = {}
    for name in requested:
        if name == "Time":
            continue
        index = lookup[name]
        data_set = int(data_info[0, index])
        signed_row = int(data_info[1, index])
        if data_set == 0:
            raise ValueError(f"Unexpected dataset 0 mapping for trajectory variable {name}")
        if data_set not in datasets:
            matrix_name = f"data_{data_set}"
            datasets[data_set] = loadmat(path, variable_names=[matrix_name])[matrix_name]
        matrix = datasets[data_set]
        row = abs(signed_row) - 1
        sign = 1.0 if signed_row >= 0 else -1.0
        if data_set == 1:
            values = np.full(datasets[2].shape[1], sign * matrix[row, 0], dtype=float)
        elif row < matrix.shape[0]:
            values = matrix[row, :]
        elif row < matrix.shape[1]:
            values = matrix[:, row]
        else:
            raise IndexError(f"Invalid row {row} for {name} in {path}")
        result[name] = sign * np.asarray(values, dtype=float)
    trajectory_matrix = datasets[2]
    result["Time"] = np.asarray(trajectory_matrix[0, :], dtype=float)
    return result


def load_case(case: str, spec: dict, paper: pd.DataFrame) -> pd.DataFrame:
    prefix = spec["prefix"]
    variables = [
        "Time",
        f"{prefix}.p_up_raw",
        f"{prefix}.h_up_raw",
        f"{prefix}.openingActual",
        f"{prefix}.Cd",
        f"{prefix}.chokedFlag",
    ]
    raw = dymola_series(spec["mat"], variables)
    after_break = raw["Time"] - BREAK_TIME_S
    mask = (after_break >= 0.0) & (after_break <= spec["window_s"])
    part = pd.DataFrame(
        {
            "case": case,
            "simulation_time_s": raw["Time"][mask],
            "time_after_break_s": after_break[mask],
            "p_up_raw_Pa": raw[f"{prefix}.p_up_raw"][mask],
            "h_up_raw_J_kg": raw[f"{prefix}.h_up_raw"][mask],
            "opening": raw[f"{prefix}.openingActual"][mask],
            "Cd": raw[f"{prefix}.Cd"][mask],
            "baseline_choked_flag": raw[f"{prefix}.chokedFlag"][mask],
        }
    )
    if part.empty:
        raise ValueError(f"No simulation points in the requested window for {case}")
    paper_case = paper.loc[paper["case"].eq(case)].sort_values("time_after_break_s")
    if paper_case.empty:
        raise ValueError(f"No paper points labeled 论文 for {case}")
    paper_t = paper_case["time_after_break_s"].to_numpy(float)
    paper_flow = paper_case["mass_flow_kg_s"].to_numpy(float)
    inside = part["time_after_break_s"].between(paper_t.min(), paper_t.max())
    part = part.loc[inside].copy()
    part["paper_flow_kg_s"] = np.interp(part["time_after_break_s"], paper_t, paper_flow)
    return part.reset_index(drop=True)


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    paper_all = pd.read_csv(PAPER_CSV)
    paper_all = paper_all.loc[paper_all["source"].eq("论文")].copy()
    model = Surrogate(WEIGHTS)
    trajectory_parts = [load_case(case, spec, paper_all) for case, spec in CASES.items()]
    trajectory = pd.concat(trajectory_parts, ignore_index=True)

    scores = []
    best_by_case: dict[str, tuple[float, float, float]] = {}
    for case, spec in CASES.items():
        points = trajectory.loc[trajectory["case"].eq(case)].copy()
        diameter = spec["diameter_m"]
        area = np.pi * diameter**2 / 4.0
        for k_entry in K_VALUES:
            for length_m in L_VALUES_M:
                frame = pd.DataFrame(
                    {
                        "P0_Pa": np.clip(points["p_up_raw_Pa"], 5e6, 16e6),
                        "h0_J_kg": np.clip(points["h_up_raw_J_kg"], 830545.9396283481, 1649665.3078723219),
                        "D_m": diameter,
                        "L_m": length_m,
                        "K_entry": k_entry,
                        "epsilon_m": EPSILON_M,
                        "L_over_D": length_m / diameter,
                        "epsilon_over_D": EPSILON_M / diameter,
                    }
                )
                predicted = model.values(frame)[:, 0]
                choked = points["p_up_raw_Pa"].to_numpy() > P_DOWN_PA
                flow = (
                    points["opening"].to_numpy()
                    * points["Cd"].to_numpy()
                    * area
                    * predicted
                    * choked
                )
                target = points["paper_flow_kg_s"].to_numpy()
                relative = (flow - target) / target
                scores.append(
                    {
                        "case": case,
                        "K_entry": k_entry,
                        "L_m": length_m,
                        "n_points": len(points),
                        "MAPE_percent": 100.0 * np.mean(np.abs(relative)),
                        "RMSE_kg_s": float(np.sqrt(np.mean((flow - target) ** 2))),
                        "bias_percent": 100.0 * np.mean(relative),
                        "max_abs_error_percent": 100.0 * np.max(np.abs(relative)),
                    }
                )
    scores_frame = pd.DataFrame(scores)
    scores_frame.to_csv(OUTPUT / "parameter_grid_scores.csv", index=False, encoding="utf-8-sig")

    selected = []
    for case in CASES:
        best = scores_frame.loc[scores_frame["case"].eq(case)].sort_values(
            ["MAPE_percent", "RMSE_kg_s", "K_entry", "L_m"], kind="stable"
        ).iloc[0]
        best_by_case[case] = (float(best["K_entry"]), float(best["L_m"]), float(best["MAPE_percent"]))
        selected.append(best)
    pd.DataFrame(selected).to_csv(OUTPUT / "best_parameters.csv", index=False, encoding="utf-8-sig")

    for case, spec in CASES.items():
        points = trajectory.loc[trajectory["case"].eq(case)].copy()
        k_entry, length_m, _ = best_by_case[case]
        frame = pd.DataFrame(
            {
                "P0_Pa": np.clip(points["p_up_raw_Pa"], 5e6, 16e6),
                "h0_J_kg": np.clip(points["h_up_raw_J_kg"], 830545.9396283481, 1649665.3078723219),
                "D_m": spec["diameter_m"],
                "L_m": length_m,
                "K_entry": k_entry,
                "epsilon_m": EPSILON_M,
                "L_over_D": length_m / spec["diameter_m"],
                "epsilon_over_D": EPSILON_M / spec["diameter_m"],
            }
        )
        points["Gc_kg_m2_s"] = model.values(frame)[:, 0]
        points["MLP_flow_kg_s"] = (
            points["opening"]
            * points["Cd"]
            * (np.pi * spec["diameter_m"] ** 2 / 4.0)
            * points["Gc_kg_m2_s"]
            * (points["p_up_raw_Pa"] > P_DOWN_PA)
        )
        points["relative_error_percent"] = 100.0 * (
            points["MLP_flow_kg_s"] / points["paper_flow_kg_s"] - 1.0
        )
        points.to_csv(OUTPUT / f"{case.replace('-', '')}_best_fit.csv", index=False, encoding="utf-8-sig")

    fig, axes = plt.subplots(2, 1, figsize=(9.0, 7.0), sharex=False, constrained_layout=True)
    for ax, case in zip(axes, CASES):
        points = pd.read_csv(OUTPUT / f"{case.replace('-', '')}_best_fit.csv")
        ax.plot(points["time_after_break_s"], points["paper_flow_kg_s"], "o--", color="#202020", markersize=4, label="Paper")
        ax.plot(points["time_after_break_s"], points["MLP_flow_kg_s"], color="#147d64", linewidth=2, label="B1 MLP best fit")
        k_entry, length_m, mape = best_by_case[case]
        ax.set_title(f"{case}: K={k_entry:.1f}, L={length_m:.2f} m, MAPE={mape:.2f}%")
        ax.set_xlabel("Time after break (s)")
        ax.set_ylabel("Break mass flow (kg/s)")
        ax.grid(True, alpha=0.3)
        ax.legend()
    fig.savefig(OUTPUT / "best_fit_comparison.png", dpi=220)
    plt.close(fig)

    combined = scores_frame.copy()
    case_best = combined.sort_values("MAPE_percent").groupby("case", as_index=False).first()
    print(case_best.to_string(index=False))
    print(f"Output: {OUTPUT}")


if __name__ == "__main__":
    main()
