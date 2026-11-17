"""Diagnose inverse-K stability over the five highest-subcooling states."""

from __future__ import annotations

import csv
import math
from pathlib import Path
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from HF_M0_M1.m2_h1.k_calibration import calibrate_k_high_subcooling_proxy
from HF_M0_M1.m2_h1.solver_hf_m2h1 import HF1971M2H1Solver
from HF_M0_M1.scripts._common import PROJECT_ROOT, number, read_csv, truthy, write_csv
from HF_M0_M1.scripts.run_m2_h1 import _input_kwargs


TARGET_GEOMETRIES = {"MARVIKEN_D300_L290", "MARVIKEN_D500_L166"}


def main() -> None:
    input_path = PROJECT_ROOT / "results" / "M0_M1_all_points.csv"
    output_dir = PROJECT_ROOT / "results" / "m2_h1r"
    rows = read_csv(input_path)
    solver = HF1971M2H1Solver()
    detail: list[dict[str, object]] = []
    summary: list[dict[str, object]] = []

    for geometry in sorted(TARGET_GEOMETRIES):
        candidates = [
            row for row in rows
            if row["source"] == "MARVIKEN"
            and row["geometry_id"] == geometry
            and truthy(row.get("m1_applicable"))
            and truthy(row.get("m1_fit_default"))
        ]
        ordered = sorted(
            candidates,
            key=lambda row: (-float(row.get("subcooling_K") or "-inf"), row["run_id"]),
        )
        top5 = ordered[:5]
        if len(top5) != 5:
            raise RuntimeError(f"{geometry}: expected five eligible states")

        values: list[float] = []
        for rank, row in enumerate(top5, start=1):
            K = calibrate_k_high_subcooling_proxy(
                solver,
                P0=float(row["P0_Pa"]),
                G_exp=float(row["G_exp_kgm2s"]),
                D=float(row["D_m"]),
                L=float(row["L_m"]),
                epsilon=25e-6,
                eta_hint=number(row, "eta_M0"),
                **_input_kwargs(row),
            )
            values.append(K)
            detail.append(
                {
                    "geometry_id": geometry,
                    "rank_by_subcooling": rank,
                    "run_id": row["run_id"],
                    "subcooling_K": row["subcooling_K"],
                    "P0_Pa": row["P0_Pa"],
                    "G_exp_kgm2s": row["G_exp_kgm2s"],
                    "K_proxy": K,
                }
            )

        ordered_k = sorted(values)
        mean = statistics.mean(values)
        median = statistics.median(values)
        std_population = statistics.pstdev(values)
        mad = statistics.median(abs(value - median) for value in values)
        summary.append(
            {
                "geometry_id": geometry,
                "n": len(values),
                "K_values_by_subcooling_rank": ";".join(f"{value:.16g}" for value in values),
                "K_mean": mean,
                "K_median": median,
                "K_std_population": std_population,
                "K_CV_population": std_population / abs(mean) if mean else math.inf,
                "K_min": min(values),
                "K_max": max(values),
                "K_relative_range": (max(values) - min(values)) / abs(mean) if mean else math.inf,
                "K_MAD": mad,
                "K_second_smallest": ordered_k[1],
                "K_second_largest": ordered_k[-2],
            }
        )

    write_csv(
        output_dir / "MARVIKEN_K_top5_diagnostic.csv",
        list(detail[0]),
        detail,
    )
    write_csv(
        output_dir / "MARVIKEN_K_top5_summary.csv",
        list(summary[0]),
        summary,
    )
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.5), constrained_layout=True)
    for ax, geometry in zip(axes, sorted(TARGET_GEOMETRIES)):
        selected = [row for row in detail if row["geometry_id"] == geometry]
        selected_summary = next(row for row in summary if row["geometry_id"] == geometry)
        x = [float(row["subcooling_K"]) for row in selected]
        y = [float(row["K_proxy"]) for row in selected]
        ax.plot(x, y, "o-", color="#2563EB", linewidth=1.2, markersize=5)
        ax.axhline(
            float(selected_summary["K_median"]),
            color="#DC2626", linestyle="--", linewidth=1.1,
            label=f"top-5 median = {float(selected_summary['K_median']):.5f}",
        )
        ax.axhline(0.0, color="#6B7280", linewidth=0.8)
        for row in selected:
            ax.annotate(
                str(row["rank_by_subcooling"]),
                (float(row["subcooling_K"]), float(row["K_proxy"])),
                xytext=(4, 4), textcoords="offset points", fontsize=8,
            )
        ax.set_title(geometry)
        ax.set_xlabel("Upstream subcooling (K)")
        ax.set_ylabel("Inverse proxy K")
        ax.grid(alpha=0.2)
        ax.legend(fontsize=8)
    fig.suptitle("Marviken: inverse K from five highest-subcooling states")
    fig.savefig(output_dir / "MARVIKEN_K_top5_diagnostic.png", dpi=220, facecolor="white")
    plt.close(fig)
    print({"detail_rows": len(detail), "summary": summary})


if __name__ == "__main__":
    main()
