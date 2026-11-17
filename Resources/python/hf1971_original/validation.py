"""Reproducible qualitative checks against Henry--Fauske (1971) Figs. 5/6.

The N=0/1 curves are diagnostic limits of the proposed HF equation, not
exact independent homogeneous-frozen/equilibrium models from the paper.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .solver import HF1971Solver


PSI_TO_PA = 6894.757293168


def reproduce_figures(output_dir: str | Path | None = None, *, points: int = 36
                      ) -> dict[str, object]:
    """Create SI-unit Fig. 5/6 qualitative curves and a machine-readable table."""
    if points < 8:
        raise ValueError("at least eight points are required")
    target = Path(output_dir) if output_dir is not None else Path(__file__).parent / "validation_outputs"
    target.mkdir(parents=True, exist_ok=True)
    solver = HF1971Solver()
    P0 = 500 * PSI_TO_PA
    qualities = np.geomspace(0.001, 0.2, points)
    variants = (("HF1971 proposed", None), ("N=1 diagnostic", 1.0),
                ("N=0 diagnostic", 0.0))
    curves: dict[str, list[dict[str, float]]] = {}
    rows: list[dict[str, float | str]] = []
    for label, override in variants:
        curve = []
        for x0 in qualities:
            result = solver.solve(P0, x0=float(x0), N_override=override)
            point = {"x0": float(x0), "eta_c": result.eta_c,
                     "Pt_Pa": result.Pt, "Gc_kg_m2_s": result.Gc,
                     "N": float(result.N)}
            curve.append(point)
            rows.append({"variant": label, **point})
        curves[label] = curve

    csv_path = target / "HF1971_Fig5_Fig6_500psia_curves.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    styles = {"HF1971 proposed": ("#153a66", "-"),
              "N=1 diagnostic": ("#e68a2e", "--"),
              "N=0 diagnostic": ("#57849e", ":")}
    fig5, ax5 = plt.subplots(figsize=(7.4, 4.7), dpi=170)
    fig6, ax6 = plt.subplots(figsize=(7.4, 4.7), dpi=170)
    for label, curve in curves.items():
        color, linestyle = styles[label]
        x = [p["x0"] for p in curve]
        ax5.plot(x, [p["Gc_kg_m2_s"] for p in curve], label=label,
                 color=color, linestyle=linestyle, linewidth=2)
        ax6.plot([100 * value for value in x], [p["eta_c"] for p in curve],
                 label=label, color=color, linestyle=linestyle, linewidth=2)
    ax5.set(xscale="log", xlabel="Stagnation quality $x_0$",
            ylabel="Critical mass flux $G_c$ (kg m$^{-2}$ s$^{-1}$)",
            title="HF1971 Fig. 5 qualitative check - 500 psia")
    ax6.set(xlabel="Stagnation quality $x_0$ (%)",
            ylabel="Critical pressure ratio $P_t/P_0$",
            title="HF1971 Fig. 6 qualitative check - 500 psia")
    ax6.set_ylim(0, 1)
    for fig, ax in ((fig5, ax5), (fig6, ax6)):
        ax.grid(True, alpha=0.28)
        ax.legend(fontsize=8)
        fig.tight_layout()
    fig5_path = target / "HF1971_Fig5_mass_flux_500psia.png"
    fig6_path = target / "HF1971_Fig6_pressure_ratio_500psia.png"
    fig5.savefig(fig5_path)
    fig6.savefig(fig6_path)
    plt.close(fig5)
    plt.close(fig6)

    proposed = curves["HF1971 proposed"]
    report = {
        "source": "Henry and Fauske, Journal of Heat Transfer 93(2), 1971, Figs. 5-6",
        "P0_Pa": P0,
        "x0_min": float(qualities[0]),
        "x0_max": float(qualities[-1]),
        "points_per_curve": points,
        "qualitative_result": "proposed mass flux and critical pressure ratio decline with x0",
        "N_limits_note": "N=0/1 diagnostics are not the independent HFM/HEM models plotted in the paper",
        "proposed_first": proposed[0],
        "proposed_last": proposed[-1],
        "outputs": [str(csv_path), str(fig5_path), str(fig6_path)],
    }
    report_path = target / "HF1971_Fig5_Fig6_summary.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(reproduce_figures(), indent=2))
