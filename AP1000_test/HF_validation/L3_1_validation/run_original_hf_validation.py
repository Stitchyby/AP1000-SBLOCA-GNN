"""Compare the frozen original HF1971 liquid-nozzle equations with LOFT L3-1.

This is deliberately separate from the hydraulic-loss validation.  The
original HF liquid branch is evaluated as an ideal nozzle (Eqs. 45-46): no
pipe friction, entrance K, roughness, or neural-network correction is used.
Backpressure is recorded only as an after-the-fact choking screen.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sys

import numpy as np
from iapws.iapws97 import _TSat_P


HERE = Path(__file__).resolve().parent
HF_ROOT = Path(r"D:\TRANSFORM_Codex\HF")
INPUT = HERE.parent / "L3_1_uniform_dataset" / "L3_1_complete_6_195s_1s.csv"
OUTPUT = HERE / "original_hf_results"
AREA_M2 = 205.9e-6

sys.path.insert(0, str(HF_ROOT))
from HF_M0_M1.baseline.solver_hf1971 import HF1971Solver  # noqa: E402


FIELDS = (
    "time_s", "P0_Pa", "T0_K", "Tsat_K", "subcooling_K", "Pb_Pa",
    "G_exp_kg_m2_s", "m_dot_exp_kg_s", "G_HF_ideal_nozzle_kg_m2_s",
    "m_dot_HF_ideal_nozzle_kg_s", "relative_error_pct", "Pc_HF_Pa",
    "Pc_minus_Pb_Pa", "is_choked_by_backpressure", "eta_c", "branch",
    "x_eq_t", "N", "screen", "status", "error",
)


def _summary(rows: list[dict], screen: str | None = None) -> dict:
    valid = [
        row for row in rows
        if row["status"] == "OK" and (screen is None or row["screen"] == screen)
    ]
    if not valid:
        return {"count": 0}
    errors = np.asarray([float(row["relative_error_pct"]) for row in valid])
    return {
        "count": len(valid),
        "time_start_s": int(min(float(row["time_s"]) for row in valid)),
        "time_end_s": int(max(float(row["time_s"]) for row in valid)),
        "MAPE_pct": float(np.mean(np.abs(errors))),
        "bias_pct": float(np.mean(errors)),
        "median_absolute_error_pct": float(np.median(np.abs(errors))),
        "P90_absolute_error_pct": float(np.percentile(np.abs(errors), 90)),
        "first_point_error_pct": float(errors[0]),
        "last_point_error_pct": float(errors[-1]),
    }


def main() -> None:
    with INPUT.open(encoding="utf-8", newline="") as handle:
        source = list(csv.DictReader(handle))
    solver = HF1971Solver()
    rows: list[dict] = []

    for raw in source:
        p0 = float(raw["P_upstream_Pa"])
        t0 = float(raw["T_upstream_K"])
        pb = float(raw["Pb_Pa"])
        g_exp = float(raw["G_exp_kg_m2_s"])
        if not np.all(np.isfinite([p0, t0, pb, g_exp])) or g_exp <= 0:
            raise ValueError(f"Invalid input at time {raw['time_s']}")
        if not np.isclose(float(raw["A_break_m2"]), AREA_M2, rtol=1e-10, atol=0):
            raise ValueError("Input break area differs from declared 205.9 mm2")
        if not np.isclose(float(raw["m_dot_kg_s"]), g_exp * AREA_M2, rtol=1e-10):
            raise ValueError("Input mass flow and mass flux are inconsistent")
        tsat = float(_TSat_P(p0 * 1e-6))
        subcooling = tsat - t0
        row = {
            "time_s": int(float(raw["time_s"])), "P0_Pa": p0, "T0_K": t0,
            "Tsat_K": tsat, "subcooling_K": subcooling, "Pb_Pa": pb,
            "G_exp_kg_m2_s": g_exp, "m_dot_exp_kg_s": g_exp * AREA_M2,
            "screen": "", "status": "NOT_APPLICABLE", "error": "",
        }
        if subcooling < 0:
            row["screen"] = "OUTSIDE_SUBCOOLED_LIQUID_DOMAIN"
            row["status"] = "OUTSIDE_DOMAIN"
            rows.append(row)
            continue
        row["screen"] = (
            "PRIMARY_SUBCOOLED" if subcooling >= 4.0
            else "NEAR_SATURATION_SUBCOOLED"
        )
        try:
            result = solver.solve(p0, T0=t0, geometry="ideal_nozzle")
            g_hf = float(result.Gc)
            pc = float(result.Pt)
            row.update({
                "G_HF_ideal_nozzle_kg_m2_s": g_hf,
                "m_dot_HF_ideal_nozzle_kg_s": g_hf * AREA_M2,
                "relative_error_pct": 100.0 * (g_hf / g_exp - 1.0),
                "Pc_HF_Pa": pc, "Pc_minus_Pb_Pa": pc - pb,
                "is_choked_by_backpressure": bool(pb < pc),
                "eta_c": result.eta_c, "branch": result.branch,
                "x_eq_t": result.x_eq_t, "N": result.N, "status": "OK",
            })
        except (ArithmeticError, ValueError, RuntimeError) as exc:
            row["status"] = "SOLVER_FAILED"
            row["error"] = f"{type(exc).__name__}: {exc}"
        rows.append(row)

    OUTPUT.mkdir(exist_ok=True)
    with (OUTPUT / "pointwise.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    valid = [row for row in rows if row["status"] == "OK"]
    primary = _summary(rows, "PRIMARY_SUBCOOLED")
    near_sat = _summary(rows, "NEAR_SATURATION_SUBCOOLED")
    summary = {
        "method": "Frozen original Henry-Fauske 1971 liquid branch, ideal nozzle",
        "equations": "Original HF1971 Eqs. 45-46; no hydraulic loss or geometry correction",
        "input": str(INPUT), "break_area_m2": AREA_M2,
        "rows_total": len(rows), "rows_valid": len(valid),
        "rows_outside_subcooled_domain": sum(r["status"] == "OUTSIDE_DOMAIN" for r in rows),
        "rows_solver_failed": sum(r["status"] == "SOLVER_FAILED" for r in rows),
        "all_valid_subcooled": _summary(rows),
        "primary_subcooling_ge_4K": primary,
        "near_saturation_subcooling_0_to_4K": near_sat,
        "all_valid_choked_by_backpressure": sum(
            bool(r.get("is_choked_by_backpressure")) for r in valid
        ),
        "all_valid_not_choked_by_backpressure": sum(
            not bool(r.get("is_choked_by_backpressure")) for r in valid
        ),
        "interpretation": (
            "L3-1 rows are interpolated points from one transient, not independent "
            "experiments. Backpressure is not an input to the original HF thermodynamic "
            "solution; it is used only for the post-processing choking screen."
        ),
    }
    (OUTPUT / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
    )
    plot_comparison(rows)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


def plot_comparison(rows: list[dict]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    times = [row["time_s"] for row in rows]
    observed = [row["m_dot_exp_kg_s"] for row in rows]
    predicted = [row.get("m_dot_HF_ideal_nozzle_kg_s", np.nan) for row in rows]
    errors = [row.get("relative_error_pct", np.nan) for row in rows]
    fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True,
                             constrained_layout=True)
    axes[0].plot(times, observed, color="#333333", label="L3-1 reconstructed flow")
    axes[0].plot(times, predicted, color="#007C91", label="Original HF ideal nozzle")
    axes[0].set_ylabel("Mass flow (kg/s)")
    axes[0].set_title("LOFT L3-1: original HF1971, no hydraulic losses")
    axes[0].legend(loc="upper right")
    axes[1].plot(times, errors, color="#007C91")
    axes[1].axhline(0, color="#333333", linewidth=0.8)
    axes[1].set_ylabel("Prediction error (%)")
    axes[1].set_xlabel("Time (s)")
    for ax in axes:
        ax.axvspan(6, 42, color="#D9EDE1", alpha=0.7, zorder=0)
        ax.grid(alpha=0.2)
        ax.set_xlim(6, 195)
    axes[0].text(0.01, 0.04, "Shaded: subcooling >= 4 K (6-42 s)",
                 transform=axes[0].transAxes, fontsize=9)
    axes[1].text(0.01, 0.94, "Gaps: inlet outside subcooled-liquid domain",
                 transform=axes[1].transAxes, va="top", fontsize=9)
    fig.savefig(OUTPUT / "original_hf_comparison.png", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    main()
