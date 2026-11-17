"""Representative fixed-enthalpy pressure scans for H1 and its frozen MLP.

The scan reuses the validated multi-step derivative routine from phase 1.  It
does not change the reference solver, database, network, or checkpoint.
"""

from __future__ import annotations

from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from phase1_diagnostics import FrozenMLP, add_errors, run_reference  # noqa: E402


def scan_rows() -> pd.DataFrame:
    specifications = [
        {
            "name": "LOW_PRESSURE_SMALL_BREAK",
            "pressures": np.linspace(5.5e6, 9.0e6, 20),
            "h0_J_kg": 1.00e6,
            "D_m": 0.0508,
            "L_m": 0.20,
        },
        {
            "name": "HIGH_PRESSURE_LARGE_BREAK",
            "pressures": np.linspace(10.0e6, 16.0e6, 20),
            "h0_J_kg": 1.20e6,
            "D_m": 0.1524,
            "L_m": 0.20,
        },
    ]
    rows = []
    for specification in specifications:
        for index, pressure in enumerate(specification["pressures"]):
            rows.append(
                {
                    "sample_id": f'{specification["name"]}_{index:02d}',
                    "data_source": specification["name"],
                    "P0_Pa": pressure,
                    "h0_J_kg": specification["h0_J_kg"],
                    "D_m": specification["D_m"],
                    "L_m": specification["L_m"],
                    "K_entry": 1.0,
                    "epsilon_m": 2.5e-5,
                }
            )
    return pd.DataFrame(rows)


def main():
    rows = scan_rows()
    mlp = FrozenMLP()
    reference, audit = run_reference(rows, mlp.x_scale[0], mlp.x_scale[1])
    mlp_rows = pd.DataFrame(
        [
            {"sample_id": row["sample_id"], **mlp.calculate(row.to_dict(), gradient=True)}
            for _, row in rows.iterrows()
        ]
    )
    combined = rows.merge(reference, on=["sample_id", "data_source"]).merge(
        mlp_rows, on="sample_id"
    )
    valid = add_errors(combined[combined["gradient_valid"]].copy())
    valid.to_csv(ROOT / "05_representative_pressure_scan.csv", index=False)
    audit.to_csv(ROOT / "tests" / "representative_pressure_scan_step_audit.csv", index=False)
    if len(valid) < 30:
        raise RuntimeError(f"only {len(valid)}/40 pressure-scan gradients are valid")

    figures = ROOT / "figures"
    figures.mkdir(exist_ok=True)
    colors = {"H1": "#1f77b4", "MLP": "#d62728"}
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    for source, group in valid.groupby("data_source"):
        label = source.replace("_", " ").title()
        order = group.sort_values("P0_Pa")
        axes[0].plot(order["P0_Pa"] / 1e6, order["Gc_ref"], color=colors["H1"], lw=2, label=f"H1 — {label}")
        axes[0].plot(order["P0_Pa"] / 1e6, order["Gc_MLP"], color=colors["MLP"], ls="--", lw=1.6, label=f"MLP — {label}")
        axes[1].plot(order["P0_Pa"] / 1e6, order["Pc_ref"] / 1e6, color=colors["H1"], lw=2, label=f"H1 — {label}")
        axes[1].plot(order["P0_Pa"] / 1e6, order["Pc_MLP"] / 1e6, color=colors["MLP"], ls="--", lw=1.6, label=f"MLP — {label}")
    axes[0].set(xlabel="P0 (MPa)", ylabel="Gc (kg m$^{-2}$ s$^{-1}$)", title="Fixed-h pressure scan: critical mass flux")
    axes[1].set(xlabel="P0 (MPa)", ylabel="Pc (MPa)", title="Fixed-h pressure scan: critical pressure")
    for ax in axes:
        ax.grid(alpha=0.25)
    axes[1].legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(figures / "11_representative_pressure_scan_values.png", dpi=180)
    plt.close(fig)

    derivative_pairs = [
        ("J11", "dGc/dP0"),
        ("J12", "dGc/dh0"),
        ("J21", "dPc/dP0"),
        ("J22", "dPc/dh0"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.5))
    for ax, (column, title) in zip(axes.flat, derivative_pairs):
        for source, group in valid.groupby("data_source"):
            label = source.replace("_", " ").title()
            order = group.sort_values("P0_Pa")
            ax.plot(order["P0_Pa"] / 1e6, order[f"{column}_ref"], color=colors["H1"], lw=2, label=f"H1 — {label}")
            ax.plot(order["P0_Pa"] / 1e6, order[f"{column}_MLP"], color=colors["MLP"], ls="--", lw=1.6, label=f"MLP — {label}")
        ax.set(xlabel="P0 (MPa)", ylabel=title, title=title)
        ax.grid(alpha=0.25)
    axes[1, 1].legend(fontsize=7, ncol=2)
    fig.tight_layout()
    fig.savefig(figures / "12_representative_pressure_scan_derivatives.png", dpi=180)
    plt.close(fig)

    summary = valid.groupby("data_source").agg(
        points=("sample_id", "count"),
        gc_mape=("Gc_value_abs_rel_error", "mean"),
        pc_mape=("Pc_value_abs_rel_error", "mean"),
        jacobian_p90=("normalized_jacobian_scaled_frobenius_error", lambda x: x.quantile(0.9)),
        jacobian_max=("normalized_jacobian_scaled_frobenius_error", "max"),
    )
    print(summary.to_string())


if __name__ == "__main__":
    main()
