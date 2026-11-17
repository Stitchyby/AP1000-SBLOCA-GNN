"""Build the no-L3 paper metrics table and strict-Henry pointwise comparison."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


WORKSPACE = Path(__file__).resolve().parents[2]
HF_PARENT = Path(r"D:\TRANSFORM_Codex\HF")
if str(HF_PARENT) not in sys.path:
    sys.path.insert(0, str(HF_PARENT))

from HF_M0_M1.baseline.solver_hf1971 import HF1971Config  # noqa: E402
from HF_M0_M1.m2_ehf_henry1970 import Henry1970EHFSolver  # noqa: E402


OUT = (
    WORKSPACE
    / "AP1000_test"
    / "HF_validation"
    / "Henry1970_hydraulic_marviken_k_tuned_2026-10-13"
)
SOURCE = OUT / "henry1970_marviken_k_tuned_prediction_points.csv"
POINTWISE_OUT = OUT / "henry1970_marviken_k_tuned_prediction_points_with_henry_only_no_l3.csv"
SUMMARY_OUT = OUT / "paper_validation_metrics_no_l3.csv"
JSON_OUT = OUT / "paper_validation_metrics_no_l3.json"
PNG_OUT = OUT / "paper_validation_metrics_no_l3.png"
PDF_OUT = OUT / "paper_validation_metrics_no_l3.pdf"


GROUPS = [
    ("Full database", None),
    ("Marviken", "MARVIKEN"),
    ("Park", "PARK"),
    ("Sozzi", "SOZZI_SUTHERLAND"),
]
MODELS = [
    ("Henry (1970)", "relative_error_H1970_ONLY_pct"),
    (
        "Henry (1970) + hydraulic loss",
        "relative_error_pct",
    ),
]


def add_strict_henry(frame: pd.DataFrame) -> pd.DataFrame:
    """Evaluate the original Henry entrance-loss closure without explicit hydraulics."""
    solver = Henry1970EHFSolver(config=HF1971Config(scan_points=60))
    records: list[dict[str, object]] = []
    for index, row in enumerate(frame.itertuples(index=False), start=1):
        try:
            result = solver.solve(
                float(row.P0_Pa),
                Pb=float(row.Pb_Pa),
                D=float(row.D_m),
                L=float(row.L_m),
                entrance=str(row.entrance),
                T0=float(row.T0_K),
            )
            g_exp = float(row.G_exp_kgm2s)
            records.append(
                {
                    "G_H1970_ONLY_kgm2s": result.Gc,
                    "relative_error_H1970_ONLY_pct": 100.0 * (result.Gc / g_exp - 1.0),
                    "Pc_H1970_ONLY_Pa": result.Pt,
                    "zeta_H1970_ONLY": result.zeta_h,
                    "status_H1970_ONLY": "OK",
                    "warning_H1970_ONLY": "; ".join(result.warnings),
                }
            )
        except Exception as exc:  # preserve failed rows for an explicit completeness check
            records.append(
                {
                    "G_H1970_ONLY_kgm2s": np.nan,
                    "relative_error_H1970_ONLY_pct": np.nan,
                    "Pc_H1970_ONLY_Pa": np.nan,
                    "zeta_H1970_ONLY": np.nan,
                    "status_H1970_ONLY": "FAILED",
                    "warning_H1970_ONLY": f"{type(exc).__name__}: {exc}",
                }
            )
        if index % 100 == 0:
            print(f"strict Henry solved {index}/{len(frame)}")
    return pd.concat([frame.reset_index(drop=True), pd.DataFrame(records)], axis=1)


def metrics(error: pd.Series) -> dict[str, float | int]:
    e = error.dropna().astype(float)
    ae = e.abs()
    return {
        "n": int(len(e)),
        "MAPE_pct": float(ae.mean()),
        "Bias_pct": float(e.mean()),
        "RMSE_pct": float(np.sqrt(np.mean(e**2))),
        "Median_AE_pct": float(ae.median()),
        "P90_AE_pct": float(ae.quantile(0.90)),
        "Within_10pct_pct": float(100.0 * ae.le(10.0).mean()),
        "Within_20pct_pct": float(100.0 * ae.le(20.0).mean()),
    }


def build_summary(frame: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for model, error_col in MODELS:
        for dataset, source in GROUPS:
            subset = frame if source is None else frame[frame.source.eq(source)]
            rows.append({"Model": model, "Dataset": dataset, **metrics(subset[error_col])})
    return pd.DataFrame(rows)


def draw_table(summary: pd.DataFrame) -> None:
    display = summary.copy()
    columns = [
        "Model",
        "Dataset",
        "n",
        "MAPE_pct",
        "Bias_pct",
        "RMSE_pct",
        "Median_AE_pct",
        "P90_AE_pct",
        "Within_10pct_pct",
        "Within_20pct_pct",
    ]
    display = display[columns]
    labels = [
        "Model",
        "Dataset",
        "n",
        "MAPE (%)",
        "Bias (%)",
        "RMSE (%)",
        "Median |error| (%)",
        "P90 |error| (%)",
        "Within ±10% (%)",
        "Within ±20% (%)",
    ]
    cell_text: list[list[str]] = []
    for row in display.itertuples(index=False):
        values = list(row)
        cell_text.append(
            [str(values[0]), str(values[1]), f"{int(values[2])}"]
            + [f"{float(value):.2f}" for value in values[3:]]
        )

    fig, ax = plt.subplots(figsize=(15.2, 6.0))
    ax.axis("off")
    table = ax.table(
        cellText=cell_text,
        colLabels=labels,
        cellLoc="center",
        colLoc="center",
        loc="upper center",
        bbox=[0.0, 0.25, 1.0, 0.70],
        colWidths=[0.18, 0.105, 0.045, 0.075, 0.07, 0.075, 0.105, 0.095, 0.105, 0.105],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(9.2)
    table.scale(1.0, 1.45)
    for (row, col), cell in table.get_celld().items():
        cell.set_edgecolor("#7A7A7A")
        cell.set_linewidth(0.55)
        if row == 0:
            cell.set_facecolor("#2F5597")
            cell.set_text_props(color="white", weight="bold")
        elif row in {1, 5}:
            cell.set_facecolor("#D9E2F3")
        elif row % 2 == 0:
            cell.set_facecolor("#F4F6F8")
        else:
            cell.set_facecolor("white")
        if col in {0, 1} and row > 0:
            cell.set_text_props(ha="left")

    ax.set_title(
        "Critical-flow prediction accuracy by dataset (LOFT L3-1 excluded)",
        fontsize=14,
        weight="bold",
        pad=14,
    )
    fig.text(
        0.01,
        0.12,
        r"Error = 100($G_{pred}/G_{exp}-1$). Full-database metrics are point-weighted. "
        r"The hydraulic-loss model uses the accepted Marviken K-tuned database; Park and Sozzi settings are unchanged."
        "\nMarviken K values were tuned against these same residuals; Marviken and full-database results therefore describe calibration performance, not independent validation.",
        fontsize=9.2,
        ha="left",
        va="center",
    )
    fig.savefig(PNG_OUT, dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(PDF_OUT, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    frame = pd.read_csv(SOURCE)
    frame = frame[~frame.source.str.contains("L3", case=False, na=False)].copy()
    expected = {"MARVIKEN": 546, "PARK": 106, "SOZZI_SUTHERLAND": 62}
    actual = frame.groupby("source").size().to_dict()
    if actual != expected or len(frame) != 714:
        raise AssertionError(f"unexpected no-L3 population: {actual}, total={len(frame)}")

    if POINTWISE_OUT.exists():
        cached = pd.read_csv(POINTWISE_OUT)
        required = {
            "G_H1970_ONLY_kgm2s",
            "relative_error_H1970_ONLY_pct",
            "Pc_H1970_ONLY_Pa",
            "zeta_H1970_ONLY",
            "status_H1970_ONLY",
            "warning_H1970_ONLY",
        }
        enriched = cached if len(cached) == len(frame) and required.issubset(cached.columns) else add_strict_henry(frame)
    else:
        enriched = add_strict_henry(frame)
    if not enriched.status_H1970_ONLY.eq("OK").all():
        failures = enriched.loc[
            ~enriched.status_H1970_ONLY.eq("OK"),
            ["source", "geometry_id", "run_id", "warning_H1970_ONLY"],
        ]
        raise AssertionError(f"strict Henry failures:\n{failures.to_string(index=False)}")

    summary = build_summary(enriched)
    if not summary.n.eq(summary.Dataset.map({"Full database": 714, "Marviken": 546, "Park": 106, "Sozzi": 62})).all():
        raise AssertionError("summary counts do not match the no-L3 source population")

    enriched.to_csv(POINTWISE_OUT, index=False, encoding="utf-8-sig")
    summary.to_csv(SUMMARY_OUT, index=False, encoding="utf-8-sig")
    JSON_OUT.write_text(
        json.dumps(
            {
                "summary": json.loads(summary.to_json(orient="records")),
                "pointwise_columns": list(enriched.columns),
                "pointwise": json.loads(enriched.to_json(orient="records")),
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    draw_table(summary)
    print(summary.to_string(index=False))
    print(f"wrote {POINTWISE_OUT}")
    print(f"wrote {SUMMARY_OUT}")
    print(f"wrote {PNG_OUT}")
    print(f"wrote {PDF_OUT}")


if __name__ == "__main__":
    main()
