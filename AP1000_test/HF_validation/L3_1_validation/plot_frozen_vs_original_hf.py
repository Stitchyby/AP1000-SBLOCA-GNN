"""Plot existing L3-1 predictions without rerunning or changing either model."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


HERE = Path(__file__).resolve().parent
OUTPUT = HERE / "original_hf_results" / "frozen_vs_original_hf.png"


def read_rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> None:
    frozen_summary = json.loads((HERE / "results" / "summary.json").read_text())
    nominal = frozen_summary["nominal_scenario"]
    original = read_rows(HERE / "original_hf_results" / "pointwise.csv")
    frozen_rows = [
        row for row in read_rows(HERE / "results" / "pointwise.csv")
        if row["scenario"] == nominal
    ]
    frozen = {int(row["time_s"]): row for row in frozen_rows}
    times = np.array([int(row["time_s"]) for row in original])
    assert len(frozen) == len(frozen_rows) == len(original) == 190
    assert set(times) == set(frozen)
    for row in original:
        counterpart = frozen[int(row["time_s"])]
        for field in ("P0_Pa", "T0_K", "Pb_Pa", "m_dot_exp_kg_s"):
            assert np.isclose(float(row[field]), float(counterpart[field]), rtol=1e-12)

    observed = np.array([float(row["m_dot_exp_kg_s"]) for row in original])
    hf_flow = np.array([
        float(row["m_dot_HF_ideal_nozzle_kg_s"]) if row["status"] == "OK"
        else np.nan for row in original
    ])
    frozen_flow = np.array([
        float(frozen[t]["m_dot_pred_kg_s"]) if frozen[t]["status"] == "OK"
        else np.nan for t in times
    ])
    hf_error = 100 * (hf_flow / observed - 1)
    frozen_error = 100 * (frozen_flow / observed - 1)
    primary = np.array([float(row["subcooling_K"]) >= 4 for row in original])
    assert primary.sum() == 37
    assert np.all(np.isfinite(hf_flow[primary]))
    assert np.all(np.isfinite(frozen_flow[primary]))
    hf_mape = np.mean(np.abs(hf_error[primary]))
    frozen_mape = np.mean(np.abs(frozen_error[primary]))
    assert np.isclose(frozen_mape,
                      frozen_summary["scenario_metrics"][nominal]["primary"]["MAPE_pct"])

    plt.rcParams.update({"font.size": 10, "axes.titlesize": 12})
    fig, axes = plt.subplots(2, 2, figsize=(13, 8),
                             gridspec_kw={"height_ratios": [1.25, 1]})
    for column, limits in enumerate(((6, 195), (6, 42))):
        top, bottom = axes[:, column]
        top.plot(times, observed, color="#303030", linewidth=2,
                 label="L3-1 reconstructed experiment")
        top.plot(times, hf_flow, color="#007C91", linewidth=2,
                 label="Original HF1971 / ideal nozzle")
        top.plot(times, frozen_flow, color="#C45128", linewidth=2,
                 label="Frozen Hybrid / nominal losses")
        bottom.plot(times, hf_error, color="#007C91", linewidth=2)
        bottom.plot(times, frozen_error, color="#C45128", linewidth=2)
        bottom.axhline(0, color="#303030", linewidth=0.8)
        if column == 0:
            for ax in (top, bottom):
                ax.axvspan(6, 42, color="#D9EDE1", alpha=0.65, zorder=0)
        top.set_title("Full reconstructed interval" if column == 0
                      else "Primary subcooled window (>= 4 K)")
        top.set_ylabel("Mass flow (kg/s)")
        bottom.set_ylabel("Signed error (%)")
        bottom.set_xlabel("Time (s)")
        for ax in (top, bottom):
            ax.set_xlim(*limits)
            ax.grid(alpha=0.2)
        if column == 1:
            mask = primary
            top.set_ylim(0.95 * min(hf_flow[mask].min(), frozen_flow[mask].min()),
                         1.04 * observed[mask].max())
            bottom.set_ylim(min(hf_error[mask].min(), frozen_error[mask].min()) - 4, 3)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.895),
               ncol=3, fontsize=10, frameon=False)
    axes[1, 1].text(
        0.04, 0.07,
        f"Primary-window MAPE\nOriginal HF: {hf_mape:.2f}%\n"
        f"Frozen Hybrid: {frozen_mape:.2f}%",
        transform=axes[1, 1].transAxes, fontsize=10,
        bbox={"facecolor": "white", "edgecolor": "#CCCCCC", "alpha": 0.95},
    )
    fig.suptitle("LOFT L3-1: frozen Hybrid versus original HF1971", fontsize=16, y=0.97)
    fig.text(0.5, 0.915,
             "Frozen nominal: K = 0.15, roughness = 25 um, L = 0.054 m; "
             "original HF: ideal nozzle, no hydraulic losses",
             ha="center", fontsize=10)
    fig.text(0.08, 0.025,
             "Error = 100 x (prediction / reconstructed experiment - 1). "
             "Gaps retain each model's existing state screen.\n"
             "One digitized transient; interpolated rows are not independent experiments.",
             fontsize=9, color="#444444")
    fig.subplots_adjust(top=0.81, bottom=0.12, left=0.08, right=0.98,
                        hspace=0.28, wspace=0.22)
    fig.savefig(OUTPUT, dpi=180)
    plt.close(fig)
    print(f"Saved: {OUTPUT}")
    print(f"Verified matching inputs for {len(original)} rows; primary rows: {primary.sum()}")
    print(f"Primary MAPE: original HF {hf_mape:.2f}%, frozen Hybrid {frozen_mape:.2f}%")


if __name__ == "__main__":
    main()
