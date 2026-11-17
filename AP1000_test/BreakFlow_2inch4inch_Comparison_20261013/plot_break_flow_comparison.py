from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.io import loadmat


PAPER_CSV = Path(r"D:\TRANSFORM_Codex\HF\2inch4inch的论文破口流量.csv")
BASELINE_DIR = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\AP1000_test"
    r"\Baseline_246_Unified_PRHR355_20260820"
)
MODEL_FILES = {
    "2-inch": BASELINE_DIR / "2inch_5400" / "Baseline_2inch_5400.mat",
    "4-inch": BASELINE_DIR / "4inch_4200" / "Baseline_4inch_4200.mat",
}
OUTPUT_DIR = Path(__file__).resolve().parent
BREAK_TIME_S = 400.0
WINDOW_END_S = 200.0
MODEL_VARIABLE_CANDIDATES = (
    "break_mass_flow",
    "PHS.breakmodel1.m_break",
    "PHS.breakmodel1.port_b.m_flow",
)


def decode_dymola_names(name_matrix: np.ndarray) -> list[str]:
    """Decode the column-oriented Dymola name character matrix."""
    return [
        "".join(row[column] for row in name_matrix).rstrip()
        for column in range(len(name_matrix[0]))
    ]


def read_dymola_series(mat_path: Path) -> tuple[np.ndarray, np.ndarray, str]:
    metadata = loadmat(mat_path, variable_names=["name", "dataInfo"])
    names = decode_dymola_names(metadata["name"])

    variable = next(
        (candidate for candidate in MODEL_VARIABLE_CANDIDATES if candidate in names),
        None,
    )
    if variable is None:
        raise KeyError(
            f"No break-flow variable found in {mat_path}. "
            f"Tried: {MODEL_VARIABLE_CANDIDATES}"
        )

    variable_index = names.index(variable)
    data_info = metadata["dataInfo"]
    data_set = int(data_info[0, variable_index])
    signed_row = int(data_info[1, variable_index])
    if data_set <= 0:
        raise ValueError(f"{variable} is not a trajectory variable in {mat_path}")

    matrix_name = f"data_{data_set}"
    matrix = loadmat(mat_path, variable_names=[matrix_name])[matrix_name]
    row = abs(signed_row) - 1
    sign = 1.0 if signed_row >= 0 else -1.0

    if row < matrix.shape[0]:
        time_s = np.asarray(matrix[0, :], dtype=float)
        values = sign * np.asarray(matrix[row, :], dtype=float)
    elif row < matrix.shape[1]:
        time_s = np.asarray(matrix[:, 0], dtype=float)
        values = sign * np.asarray(matrix[:, row], dtype=float)
    else:
        raise IndexError(
            f"Invalid Dymola row {row} for {matrix_name} with shape {matrix.shape}"
        )

    finite = np.isfinite(time_s) & np.isfinite(values)
    return time_s[finite], values[finite], variable


def load_paper_data() -> dict[str, pd.DataFrame]:
    raw = pd.read_csv(
        PAPER_CSV,
        skiprows=2,
        names=[
            "time_2inch_s",
            "flow_2inch_kg_s",
            "time_4inch_s",
            "flow_4inch_kg_s",
        ],
    )
    output: dict[str, pd.DataFrame] = {}
    for size in ("2inch", "4inch"):
        frame = raw[[f"time_{size}_s", f"flow_{size}_kg_s"]].copy()
        frame.columns = ["time_after_break_s", "mass_flow_kg_s"]
        frame = frame.dropna().sort_values("time_after_break_s")
        frame = frame[
            frame["time_after_break_s"].between(0.0, WINDOW_END_S, inclusive="both")
        ]
        output[size.replace("inch", "-inch")] = frame.reset_index(drop=True)
    return output


def load_model_data() -> tuple[dict[str, pd.DataFrame], dict[str, str]]:
    output: dict[str, pd.DataFrame] = {}
    variables: dict[str, str] = {}
    for case, mat_path in MODEL_FILES.items():
        time_s, flow_kg_s, variable = read_dymola_series(mat_path)
        time_after_break_s = time_s - BREAK_TIME_S
        mask = (time_after_break_s >= 0.0) & (time_after_break_s <= WINDOW_END_S)
        frame = pd.DataFrame(
            {
                "time_after_break_s": time_after_break_s[mask],
                "mass_flow_kg_s": flow_kg_s[mask],
            }
        ).sort_values("time_after_break_s", kind="stable")
        output[case] = frame.reset_index(drop=True)
        variables[case] = variable
    return output, variables


def configure_plot_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
            "axes.unicode_minus": False,
            "font.size": 11,
            "axes.labelsize": 12,
            "axes.titlesize": 14,
            "legend.fontsize": 10,
            "xtick.labelsize": 10,
            "ytick.labelsize": 10,
            "figure.dpi": 130,
            "savefig.dpi": 300,
        }
    )


COLORS = {"2-inch": "#1f77b4", "4-inch": "#d95f02"}
MARKERS = {"2-inch": "o", "4-inch": "s"}


def finish_axes(ax: plt.Axes, title: str) -> None:
    ax.set_title(title, pad=10)
    ax.set_xlabel("破口后时间 (s)")
    ax.set_ylabel("破口质量流量 (kg/s)")
    ax.set_xlim(0, WINDOW_END_S)
    ax.set_ylim(bottom=0)
    ax.grid(True, which="major", color="#d9d9d9", linewidth=0.8, alpha=0.8)
    ax.minorticks_on()
    ax.grid(True, which="minor", color="#eeeeee", linewidth=0.5, alpha=0.6)
    ax.legend(frameon=True, framealpha=0.95)


def plot_combined(
    paper: dict[str, pd.DataFrame], model: dict[str, pd.DataFrame]
) -> None:
    fig, ax = plt.subplots(figsize=(9.2, 5.8), constrained_layout=True)
    for case in ("2-inch", "4-inch"):
        p = paper[case]
        m = model[case]
        color = COLORS[case]
        ax.plot(
            m["time_after_break_s"],
            m["mass_flow_kg_s"],
            color=color,
            linewidth=2.2,
            label=f"{case} 模型",
            zorder=2,
        )
        ax.plot(
            p["time_after_break_s"],
            p["mass_flow_kg_s"],
            color=color,
            linestyle="--",
            linewidth=1.4,
            marker=MARKERS[case],
            markersize=4.8,
            markerfacecolor="white",
            markeredgewidth=1.1,
            label=f"{case} 论文",
            zorder=3,
        )
    finish_axes(ax, "2-inch 与 4-inch 破口质量流量对比")
    fig.savefig(OUTPUT_DIR / "break_flow_comparison_2inch_4inch.png", bbox_inches="tight")
    fig.savefig(OUTPUT_DIR / "break_flow_comparison_2inch_4inch.pdf", bbox_inches="tight")
    plt.close(fig)


def plot_single(
    case: str, paper: dict[str, pd.DataFrame], model: dict[str, pd.DataFrame]
) -> None:
    fig, ax = plt.subplots(figsize=(8.2, 5.4), constrained_layout=True)
    p = paper[case]
    m = model[case]
    color = COLORS[case]
    ax.plot(
        m["time_after_break_s"],
        m["mass_flow_kg_s"],
        color=color,
        linewidth=2.2,
        label="模型结果",
        zorder=2,
    )
    ax.plot(
        p["time_after_break_s"],
        p["mass_flow_kg_s"],
        color="#222222",
        linestyle="--",
        linewidth=1.4,
        marker=MARKERS[case],
        markersize=5.0,
        markerfacecolor="white",
        markeredgewidth=1.1,
        label="论文数据",
        zorder=3,
    )
    finish_axes(ax, f"{case} 破口质量流量对比")
    stem = case.replace("-", "")
    fig.savefig(OUTPUT_DIR / f"break_flow_comparison_{stem}.png", bbox_inches="tight")
    fig.savefig(OUTPUT_DIR / f"break_flow_comparison_{stem}.pdf", bbox_inches="tight")
    plt.close(fig)


def export_long_data(
    paper: dict[str, pd.DataFrame],
    model: dict[str, pd.DataFrame],
    variables: dict[str, str],
) -> None:
    frames: list[pd.DataFrame] = []
    for case in ("2-inch", "4-inch"):
        for source, frame in (("论文", paper[case]), ("Modelica模型", model[case])):
            part = frame.copy()
            part.insert(0, "source", source)
            part.insert(0, "case", case)
            part["model_variable"] = variables[case] if source == "Modelica模型" else ""
            frames.append(part)
    result = pd.concat(frames, ignore_index=True)
    result.to_csv(
        OUTPUT_DIR / "break_flow_comparison_data_0_200s.csv",
        index=False,
        encoding="utf-8-sig",
    )


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    configure_plot_style()
    paper = load_paper_data()
    model, variables = load_model_data()

    plot_combined(paper, model)
    plot_single("2-inch", paper, model)
    plot_single("4-inch", paper, model)
    export_long_data(paper, model, variables)

    for case in ("2-inch", "4-inch"):
        p = paper[case]
        m = model[case]
        print(
            f"{case}: paper={len(p)} points, model={len(m)} points, "
            f"paper range={p['mass_flow_kg_s'].min():.3f}..{p['mass_flow_kg_s'].max():.3f} kg/s, "
            f"model range={m['mass_flow_kg_s'].min():.3f}..{m['mass_flow_kg_s'].max():.3f} kg/s, "
            f"variable={variables[case]}"
        )


if __name__ == "__main__":
    main()
