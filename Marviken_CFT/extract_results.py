"""Extract and plot the Dymola result of CFT24MeasuredFlow."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.io import loadmat


ROOT = Path(__file__).resolve().parent
RESULT = ROOT / "CFT24MeasuredFlow.mat"
OUTPUT = ROOT / "results"


def variable_names(mat: dict) -> list[str]:
    matrix = mat["name"]
    return ["".join(matrix[:, i]).rstrip() for i in range(matrix.shape[1])]


def read_series(mat: dict, names: list[str], name: str) -> np.ndarray:
    index = names.index(name)
    data_set = int(mat["dataInfo"][0, index])
    row = int(mat["dataInfo"][1, index])
    if data_set == 0:
        return mat["data_2"][0, :]
    sign = 1.0 if row > 0 else -1.0
    data = mat[f"data_{data_set}"][abs(row) - 1, :]
    if data_set == 1:
        return np.full(mat["data_2"].shape[1], sign * float(data[0]))
    return sign * data


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    mat = loadmat(RESULT, chars_as_strings=False)
    names = variable_names(mat)
    time = read_series(mat, names, "Time")
    signals = {
        "p_bottom_pa": read_series(mat, names, "dischargeLine.p_bottom"),
        "p_nozzle_pa": read_series(mat, names, "dischargeLine.p_nozzle"),
        "h_bottom_j_kg": read_series(mat, names, "dischargeLine.h_bottom"),
        "h_nozzle_j_kg": read_series(mat, names, "dischargeLine.h_nozzle"),
        "x_equilibrium": read_series(mat, names, "dischargeLine.x_equilibrium"),
        "relative_dp": read_series(mat, names, "relativePressureDifference"),
        "m_flow_kg_s": read_series(mat, names, "dischargeLine.port_b.m_flow"),
    }

    grid = np.arange(2.0, 54.0 + 1.0e-9, 1.0)
    rows = []
    for t in grid:
        row = {"time_s": t}
        for name, values in signals.items():
            row[name] = float(np.interp(t, time, values))
        rows.append(row)
    with (OUTPUT / "CFT24_Modelica_nozzle_inlet.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    rel = np.asarray([row["relative_dp"] for row in rows])
    dh = np.asarray([row["h_bottom_j_kg"] - row["h_nozzle_j_kg"] for row in rows])
    summary = {
        "time_range_s": [2.0, 54.0],
        "mean_relative_pressure_difference_percent": 100.0 * float(np.mean(rel)),
        "max_relative_pressure_difference_percent": 100.0 * float(np.max(rel)),
        "time_of_max_pressure_difference_s": float(grid[int(np.argmax(rel))]),
        "points_above_5_percent": int(np.sum(rel > 0.05)),
        "max_absolute_enthalpy_difference_kj_kg": float(np.max(np.abs(dh)) / 1000.0),
        "minimum_signed_equilibrium_quality": float(min(row["x_equilibrium"] for row in rows)),
        "maximum_signed_equilibrium_quality": float(max(row["x_equilibrium"] for row in rows)),
        "note": "2-54 s statistics; 0-2 s is initialization and is excluded.",
    }
    (OUTPUT / "CFT24_Modelica_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    p_bottom = np.asarray([row["p_bottom_pa"] for row in rows]) / 1e6
    p_nozzle = np.asarray([row["p_nozzle_pa"] for row in rows]) / 1e6
    x = np.asarray([row["x_equilibrium"] for row in rows])
    fig, axes = plt.subplots(3, 1, figsize=(10.5, 10.0), sharex=True)
    axes[0].plot(grid, p_bottom, color="black", lw=2.2, label="Vessel bottom")
    axes[0].plot(grid, p_nozzle, color="#0072B2", lw=2.2, label="Nozzle inlet")
    axes[0].set_ylabel("Pressure (MPa)")
    axes[0].legend()
    axes[1].plot(grid, 100 * rel, color="#D55E00", lw=2.2)
    axes[1].axhline(5.0, color="black", ls="--", lw=1.2)
    axes[1].set_ylabel("Relative pressure difference (%)")
    axes[2].plot(grid, x, color="#009E73", lw=2.2)
    axes[2].axhline(0.0, color="black", ls="--", lw=1.0)
    axes[2].set_ylabel("Signed equilibrium quality")
    axes[2].set_xlabel("Time (s)")
    for axis in axes:
        axis.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUTPUT / "CFT24_Modelica_boundary_conversion.png", dpi=220)
    plt.close(fig)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
