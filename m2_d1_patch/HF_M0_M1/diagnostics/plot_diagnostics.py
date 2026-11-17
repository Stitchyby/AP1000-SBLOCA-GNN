"""Create the required M2-D1 mechanism-diagnostic figures."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from HF_M0_M1.scripts._common import PROJECT_ROOT


COLORS = {
    "PARK": "#F59E0B",
    "SOZZI_SUTHERLAND": "#16A34A",
    "MARVIKEN": "#2563EB",
}


def _numeric(df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "P0_Pa", "subcooling_K", "D_m", "L_over_D", "xeq_N_required",
        "N_required", "N_ratio_required_to_HF", "xeq_zeta_required", "zeta_extra",
    ]
    for column in columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    return df


def _save(fig: plt.Figure, path: Path) -> None:
    fig.tight_layout()
    fig.savefig(path, dpi=180, bbox_inches="tight")
    plt.close(fig)


def _scatter(
    frame: pd.DataFrame,
    *,
    x: str,
    y: str,
    xlabel: str,
    ylabel: str,
    output: Path,
    hline: float | None = None,
    yscale: str = "linear",
) -> None:
    clean = frame.dropna(subset=[x, y])
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    for source, group in clean.groupby("source"):
        ax.scatter(group[x], group[y], s=18, alpha=0.55, label=source, color=COLORS.get(source))
    if hline is not None:
        ax.axhline(hline, color="black", lw=1, ls="--")
    ax.set_yscale(yscale)
    ax.set(xlabel=xlabel, ylabel=ylabel)
    ax.grid(alpha=0.2)
    ax.legend(fontsize=8)
    _save(fig, output)


def _nreq_vs_xeq(frame: pd.DataFrame, output: Path) -> None:
    clean = frame.dropna(subset=["xeq_N_required", "N_required"])
    fig, ax = plt.subplots(figsize=(7.5, 5.5))
    for source, group in clean.groupby("source"):
        ax.scatter(
            group["xeq_N_required"], group["N_required"],
            s=18, alpha=0.55, label=source, color=COLORS.get(source),
        )
    xmax = max(0.02, 1.05 * float(clean["xeq_N_required"].max()))
    x = np.linspace(0.0, xmax, 500)
    ax.plot(x, np.minimum(x / 0.14, 1.0), "k--", lw=1.5, label="Original HF N(x_E)")
    ax.set(xlabel="x_E at N inversion pressure", ylabel="N_required")
    ax.grid(alpha=0.2)
    ax.legend(fontsize=8)
    _save(fig, output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "results/m2_d1/M2D1_diagnostics_all_points.csv")
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "results/m2_d1/plots")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    df = _numeric(pd.read_csv(args.input))
    prediction = df[df["diagnostic_role"] == "PREDICTION"].copy()
    n_ok = prediction[prediction["N_inversion_status"] == "OK"]
    zeta_ok = prediction[prediction["zeta_inversion_status"] == "OK"]

    _nreq_vs_xeq(n_ok, args.output_dir / "Nreq_vs_xeq.png")
    _scatter(n_ok, x="xeq_N_required", y="N_ratio_required_to_HF", xlabel="x_E at N inversion pressure", ylabel="N_required / N_HF", output=args.output_dir / "Nratio_vs_xeq.png", hline=1.0, yscale="log")
    _scatter(n_ok, x="subcooling_K", y="N_required", xlabel="Upstream subcooling (K)", ylabel="N_required", output=args.output_dir / "Nreq_vs_subcooling.png")
    n_p = n_ok.copy(); n_p["P0_MPa"] = n_p["P0_Pa"] * 1e-6
    _scatter(n_p, x="P0_MPa", y="N_required", xlabel="Upstream pressure (MPa)", ylabel="N_required", output=args.output_dir / "Nreq_vs_P0.png")
    n_d = n_ok.copy(); n_d["D_mm"] = n_d["D_m"] * 1e3
    _scatter(n_d, x="D_mm", y="N_required", xlabel="Diameter (mm)", ylabel="N_required", output=args.output_dir / "Nreq_vs_D.png")
    _scatter(n_ok, x="L_over_D", y="N_required", xlabel="L/D", ylabel="N_required", output=args.output_dir / "Nreq_vs_LD.png")

    _scatter(zeta_ok, x="xeq_zeta_required", y="zeta_extra", xlabel="x_E at zeta inversion pressure", ylabel="zeta_extra", output=args.output_dir / "zeta_extra_vs_xeq.png", hline=0.0)
    _scatter(zeta_ok, x="subcooling_K", y="zeta_extra", xlabel="Upstream subcooling (K)", ylabel="zeta_extra", output=args.output_dir / "zeta_extra_vs_subcooling.png", hline=0.0)
    _scatter(zeta_ok, x="L_over_D", y="zeta_extra", xlabel="L/D", ylabel="zeta_extra", output=args.output_dir / "zeta_extra_vs_LD.png", hline=0.0)
    z_d = zeta_ok.copy(); z_d["D_mm"] = z_d["D_m"] * 1e3
    _scatter(z_d, x="D_mm", y="zeta_extra", xlabel="Diameter (mm)", ylabel="zeta_extra", output=args.output_dir / "zeta_extra_vs_D.png", hline=0.0)

    has_lsat = any(column in df.columns for column in ("L_sat_over_L", "L_sat_m", "flashing_location_m"))
    if has_lsat:
        print("L_sat/flashing-location field detected; dedicated plotting requires explicit field definition review")
    else:
        print("No L_sat/L or flashing-location field; skipped zeta_extra vs two-phase length plot")
    print(f"wrote ten M2-D1 diagnostic figures to {args.output_dir}")


if __name__ == "__main__":
    main()
