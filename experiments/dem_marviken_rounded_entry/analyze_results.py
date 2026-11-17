"""Create paired old-vs-rounded and per-test Marviken summaries."""

from __future__ import annotations

import json
from pathlib import Path
import re

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
NEW_PATH = RESULTS / "marviken_rounded_algebraic_reg0.0001.csv"
OLD_PATH = Path(r"D:\TRANSFORM_Codex\HF\DEM_2017_Reproduction\results\comparison_all.csv")
MASTER_PATH = Path(r"D:\TRANSFORM_Codex\HF\HF_M0_M1\data\critical_flow_master.csv")


def metric(frame: pd.DataFrame, prediction: str) -> dict[str, float | int]:
    rel = (frame[prediction] - frame["G_exp_kgm2s"]) / frame["G_exp_kgm2s"]
    return {
        "n": len(frame),
        "MAPE_pct": 100.0 * rel.abs().mean(),
        "mean_signed_error_pct": 100.0 * rel.mean(),
        "median_abs_error_pct": 100.0 * rel.abs().median(),
        "P90_abs_error_pct": 100.0 * rel.abs().quantile(0.90),
        "within_10pct_pct": 100.0 * (rel.abs() <= 0.10).mean(),
        "within_20pct_pct": 100.0 * (rel.abs() <= 0.20).mean(),
    }


def main() -> None:
    new = pd.read_csv(NEW_PATH)
    old = pd.read_csv(OLD_PATH)
    old = old.loc[old["source"] == "MARVIKEN", ["case_id", "G_DEM", "p_crit_DEM", "error_DEM_pct"]]
    old = old.rename(
        columns={
            "G_DEM": "G_DEM_old_constant_only_kgm2s",
            "p_crit_DEM": "p_crit_old_constant_only_Pa",
            "error_DEM_pct": "error_old_constant_only_pct",
        }
    )
    master = pd.read_csv(MASTER_PATH, low_memory=False)
    master = master.loc[
        master["source"] == "MARVIKEN",
        ["run_id", "x0_reported", "subcooling_K", "inlet_state", "data_grade"],
    ].rename(columns={"run_id": "case_id"})

    paired = new.merge(old, on="case_id", how="left", validate="one_to_one")
    paired = paired.merge(master, on="case_id", how="left", validate="one_to_one")
    paired["test_id"] = paired["case_id"].str.extract(r"^(Test\d+)", expand=False)
    paired["abs_error_reduction_percentage_points"] = (
        paired["error_old_constant_only_pct"].abs() - paired["error_DEM_pct"].abs()
    )
    paired.to_csv(RESULTS / "marviken_old_vs_rounded_paired.csv", index=False)

    rows: list[dict] = []
    for grouping, grouped in (
        ("overall", [("ALL", paired)]),
        ("test_id", paired.groupby("test_id", sort=True)),
        ("geometry_id", paired.groupby("geometry_id", sort=True)),
        ("inlet_state", paired.groupby("inlet_state", sort=True)),
    ):
        for group, frame in grouped:
            row = {"grouping": grouping, "group": group}
            row.update({f"rounded_{k}": v for k, v in metric(frame, "G_DEM_constant_section_kgm2s").items()})
            row.update({f"old_{k}": v for k, v in metric(frame, "G_DEM_old_constant_only_kgm2s").items()})
            rows.append(row)
    metrics = pd.DataFrame(rows)
    metrics.to_csv(RESULTS / "marviken_old_vs_rounded_metrics.csv", index=False)

    overall = metrics.loc[(metrics["grouping"] == "overall") & (metrics["group"] == "ALL")].iloc[0]
    summary = {
        "rows": len(paired),
        "all_success": bool(paired["success"].all()),
        "all_critical_pressure_above_backpressure": bool(paired["critical_flow_applicable"].all()),
        "inlet_state_counts": paired["inlet_state"].value_counts().to_dict(),
        "rounded_MAPE_pct": float(overall["rounded_MAPE_pct"]),
        "old_constant_only_MAPE_pct": float(overall["old_MAPE_pct"]),
        "MAPE_reduction_percentage_points": float(overall["old_MAPE_pct"] - overall["rounded_MAPE_pct"]),
        "rounded_mean_signed_error_pct": float(overall["rounded_mean_signed_error_pct"]),
        "rounded_within_20pct_pct": float(overall["rounded_within_20pct_pct"]),
    }
    (RESULTS / "marviken_old_vs_rounded_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print("\nPer-test metrics")
    columns = [
        "group",
        "rounded_n",
        "rounded_MAPE_pct",
        "rounded_mean_signed_error_pct",
        "rounded_within_20pct_pct",
        "old_MAPE_pct",
    ]
    print(metrics.loc[metrics["grouping"] == "test_id", columns].to_string(index=False))


if __name__ == "__main__":
    main()
