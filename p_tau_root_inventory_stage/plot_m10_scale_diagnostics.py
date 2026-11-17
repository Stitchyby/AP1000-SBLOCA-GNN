"""Recompute M10 on the database and plot three residual diagnostics.

M10 is the current hydraulic/onset solver with its rational time factor
disabled exactly by tau_star_s=0. Root selection is unchanged.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from rational_model import RationalDerivativeSolver
from run_selected_database import case_from_row
from scan_park_sozzi import DATA

SHORT_GEOMETRIES = (
    "L3_1_FORMAL21_D16p191_L54",
    "PARK_D3.4_L100",
    "PARK_D7.1_L100",
    "SOZZI_NOZZLE2_D12.7_LD8.5",
)
FACILITY = {
    "LOFT_L3_1_FORMAL21": "L3-1",
    "PARK": "Park",
    "SOZZI_SUTHERLAND": "Sozzi",
    "MARVIKEN": "Marviken",
}
STYLE = {
    "L3-1": ("#CC6677", "o"),
    "Park": ("#4477AA", "s"),
    "Sozzi": ("#228833", "^"),
    "Marviken": ("#AA7744", "D"),
}
SHORT_STYLE = {
    "L3_1_FORMAL21_D16p191_L54": ("L3-1", "#CC6677", "o"),
    "PARK_D3.4_L100": ("Park, D=3.4 mm", "#4477AA", "s"),
    "PARK_D7.1_L100": ("Park, D=7.1 mm", "#77AADD", "D"),
    "SOZZI_NOZZLE2_D12.7_LD8.5": ("Sozzi, D=12.7 mm", "#228833", "^"),
}


def predict_one(task: tuple[int, dict]) -> dict:
    row_index, row = task
    record = {
        "row_index": row_index,
        "source": row["source"],
        "facility": FACILITY[row["source"]],
        "geometry_id": row["geometry_id"],
        "run_id": row["run_id"],
        "G_exp_kgm2s": float(row["G_exp_kgm2s"]),
        "subcooling_K": float(row["subcooling_K"]),
        "P0_Pa": float(row["P0_Pa"]),
        "T0_K": float(row["T0_K"]),
        "D_m": float(row["D_m"]),
        "L_m": float(row["L_m"]),
        "status": "FAILED_EXCEPTION",
        "warning": "",
        "G_M10_kgm2s": math.nan,
        "Pc_M10_Pa": math.nan,
        "error_M10_pct": math.nan,
        "internal_root_count": math.nan,
        "inlet_root_count": math.nan,
        "outlet_available": math.nan,
        "l_n_raw_m": math.nan,
        "l_n_used_m": math.nan,
        "L_dev_m": math.nan,
        "L_dev_over_D": math.nan,
        "rho_l0_kgm3": math.nan,
        "tau_dev_M10_ms": math.nan,
        "tau_dev_Gexp_ms": math.nan,
        "Phi_R": math.nan,
    }
    try:
        case = case_from_row(row)
        solver = RationalDerivativeSolver(p=2, tau_star_s=0)
        selected, inventory = solver.solve_with_inventory(
            case, G_initial=50000., Pc_initial=case.P0*.7,
            variant="SEG", grid_scale=2,
        )
        record.update(
            status=selected.status,
            warning=selected.warning,
            internal_root_count=len(inventory.internal),
            inlet_root_count=len(inventory.inlet_clamped),
            outlet_available=inventory.outlet.trial is not None,
        )
        trial = selected.trial
        if trial is not None:
            diagnostics = solver.diagnostics(case, trial)
            rho = float(diagnostics["rho_l0_kgm3"])
            L_dev = float(trial.L_dev)
            record.update(
                G_M10_kgm2s=trial.G,
                Pc_M10_Pa=trial.Pc,
                error_M10_pct=100*(trial.G/record["G_exp_kgm2s"]-1),
                l_n_raw_m=trial.l_n_raw,
                l_n_used_m=trial.l_n_used,
                L_dev_m=L_dev,
                L_dev_over_D=L_dev/case.D,
                rho_l0_kgm3=rho,
                tau_dev_M10_ms=1000*rho*L_dev/trial.G,
                tau_dev_Gexp_ms=1000*rho*L_dev/record["G_exp_kgm2s"],
                Phi_R=float(diagnostics["Phi_R"]),
            )
    except Exception as exc:
        record["status"] = "FAILED_EXCEPTION"
        record["warning"] = f"{type(exc).__name__}: {exc}"
    return record


def plot_panel(data: pd.DataFrame, out: Path, *, short: bool) -> None:
    valid = data[data.error_M10_pct.notna()].copy()
    fig, axes = plt.subplots(1, 3, figsize=(14.8, 4.9), layout="constrained",
                             sharey=True)
    fields = (
        ("tau_dev_M10_ms", r"(a) M10 flashing development time, $\tau_{\mathrm{dev}}$ (ms)"),
        ("L_dev_over_D", r"(b) Effective development length, $L_{\mathrm{dev}}/D$"),
        ("subcooling_K", r"(c) Inlet subcooling, $\Delta T_{\mathrm{sub}}$ (K)"),
    )
    for ax, (field, xlabel) in zip(axes, fields):
        if short:
            groups = [(valid[valid.geometry_id.eq(geometry)], label, color, marker)
                      for geometry, (label, color, marker) in SHORT_STYLE.items()]
        else:
            groups = [(valid[valid.facility.eq(facility)], facility, *STYLE[facility])
                      for facility in ("L3-1", "Park", "Sozzi", "Marviken")]
        for subset, label, color, marker in groups:
            if subset.empty:
                continue
            ax.scatter(subset[field], subset.error_M10_pct,
                       s=29 if short else 18, marker=marker, c=color,
                       alpha=.82 if short else .55, linewidths=0,
                       label=f"{label} (n={len(subset)})", rasterized=True)
        ax.axhline(0, color="0.3", linewidth=.8, linestyle="--", zorder=0)
        ax.set_xlabel(xlabel, fontsize=10)
        ax.grid(alpha=.18)
    axes[0].set_ylabel(r"M10 signed relative error, $e_{\mathrm{M10}}$ (%)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(.5, 1.05),
               ncol=len(labels), frameon=False, fontsize=10)
    fig.suptitle("M10 residuals across time, geometry and thermodynamic scales"
                 + (" — four short-tube geometries" if short else " — full database"),
                 y=1.105, fontsize=12)
    fig.savefig(out, dpi=220, bbox_inches="tight")
    plt.close(fig)


def correlation_table(data: pd.DataFrame) -> pd.DataFrame:
    fields = ("tau_dev_M10_ms", "tau_dev_Gexp_ms", "L_dev_over_D", "subcooling_K")
    rows = []
    for label, group in [("ALL", data)] + list(data.groupby("facility", sort=True)):
        for field in fields:
            subset = group[[field, "error_M10_pct"]].dropna()
            rows.append({"facility": label, "x": field, "n": len(subset),
                         "Spearman_rho": subset[field].corr(subset.error_M10_pct, method="spearman")
                         if len(subset) >= 3 and subset[field].nunique() > 1 else math.nan})
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-csv", type=Path, default=DATA)
    ap.add_argument("--output-dir", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0, help="Pilot only; final figure requires all rows")
    args = ap.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = args.output_dir/"case_cache"
    cache_dir.mkdir(exist_ok=True)
    data = pd.read_csv(args.data_csv)
    if args.limit:
        data = data.head(args.limit)
    tasks = []
    for index, row in data.to_dict("index").items():
        path = cache_dir/f"row_{index:04d}.csv"
        if not path.exists():
            tasks.append((int(index), row))
    if tasks:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = {pool.submit(predict_one, task): task[0] for task in tasks}
            for done, future in enumerate(as_completed(futures), 1):
                result = future.result()
                pd.DataFrame([result]).to_csv(
                    cache_dir/f"row_{result['row_index']:04d}.csv", index=False,
                    encoding="utf-8-sig")
                if done % 25 == 0 or done == len(tasks):
                    print(f"computed {done}/{len(tasks)} new rows", flush=True)
    rows = pd.concat((pd.read_csv(cache_dir/f"row_{int(index):04d}.csv")
                      for index in data.index), ignore_index=True)
    rows = rows.sort_values("row_index")
    rows.to_csv(args.output_dir/"m10_full_database_predictions.csv", index=False,
                encoding="utf-8-sig")
    short = rows[rows.geometry_id.isin(SHORT_GEOMETRIES)].copy()
    short.to_csv(args.output_dir/"m10_four_short_tubes_predictions.csv", index=False,
                 encoding="utf-8-sig")
    if args.limit:
        print(rows.groupby(["facility", "status"]).size().to_string())
        return
    if len(rows) != 574 or len(short) != 68:
        raise RuntimeError(f"Unexpected dataset scope: all={len(rows)}, four short tubes={len(short)}")
    plot_panel(short, args.output_dir/"m10_four_short_tubes_three_scales.png", short=True)
    plot_panel(rows, args.output_dir/"m10_full_database_three_scales.png", short=False)
    correlations = pd.concat([
        correlation_table(short).assign(scope="FOUR_SHORT_TUBES"),
        correlation_table(rows).assign(scope="FULL_DATABASE"),
    ], ignore_index=True)
    correlations.to_csv(args.output_dir/"m10_scale_correlations.csv", index=False,
                        encoding="utf-8-sig")
    summary = rows.groupby("facility", sort=True).agg(
        n=("row_index", "size"), n_valid=("error_M10_pct", "count"),
        MAPE_pct=("error_M10_pct", lambda s: s.abs().mean()),
        Bias_pct=("error_M10_pct", "mean"),
        tau_min_ms=("tau_dev_M10_ms", "min"),
        tau_median_ms=("tau_dev_M10_ms", "median"),
        tau_max_ms=("tau_dev_M10_ms", "max"),
    ).reset_index()
    summary.to_csv(args.output_dir/"m10_facility_summary.csv", index=False,
                   encoding="utf-8-sig")
    print(rows.groupby(["facility", "status"]).size().to_string())
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
