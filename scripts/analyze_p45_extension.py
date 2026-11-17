"""Extend the L3-1/Sozzi short-tube p-tau scan to p=4 and p=5."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import time
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from scripts import analyze_p_tau_selection_l3_sozzi_short as base


DEFAULT_PREVIOUS = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\result"
    r"\p_tau_selection_L3_Sozzi_short_20261028"
)
DEFAULT_OUTPUT = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\analysis_outputs"
    r"\p_tau_selection_p1_p5_L3_Sozzi_short_20261028"
)
NEW_P_VALUES = (4.0, 5.0)


def _best_summary(objective: pd.DataFrame, metrics: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for p_value, group in objective.groupby("p", sort=True):
        best = group.sort_values(["equal_facility_mean_MAPE_pct", "tau_star_ms"]).iloc[0]
        tau = float(best["tau_star_ms"])
        at_best = metrics.loc[metrics["p"].eq(p_value) & metrics["tau_star_ms"].eq(tau)].set_index(
            "experiment_group"
        )
        l3 = at_best.loc["L3-1 Formal21"]
        sozzi = at_best.loc["Sozzi short tube L/D=8.5"]
        l3_best = group.sort_values(["L3_MAPE_pct", "tau_star_ms"]).iloc[0]
        sozzi_best = group.sort_values(["Sozzi_MAPE_pct", "tau_star_ms"]).iloc[0]
        rows.append(
            {
                "p": float(p_value),
                "equal_mean_best_tau_ms": tau,
                "equal_mean_min_MAPE_pct": float(best["equal_facility_mean_MAPE_pct"]),
                "L3_MAPE_at_equal_best_pct": float(l3["MAPE_pct"]),
                "L3_Bias_at_equal_best_pct": float(l3["Bias_pct"]),
                "L3_RMSE_at_equal_best_pct": float(l3["RMSE_pct"]),
                "Sozzi_MAPE_at_equal_best_pct": float(sozzi["MAPE_pct"]),
                "Sozzi_Bias_at_equal_best_pct": float(sozzi["Bias_pct"]),
                "Sozzi_RMSE_at_equal_best_pct": float(sozzi["RMSE_pct"]),
                "L3_individual_best_tau_ms": float(l3_best["tau_star_ms"]),
                "L3_individual_min_MAPE_pct": float(l3_best["L3_MAPE_pct"]),
                "Sozzi_individual_best_tau_ms": float(sozzi_best["tau_star_ms"]),
                "Sozzi_individual_min_MAPE_pct": float(sozzi_best["Sozzi_MAPE_pct"]),
            }
        )
    return pd.DataFrame(rows)


def _plot(objective: pd.DataFrame, output: Path) -> None:
    colors = {1.0: "#4C78A8", 2.0: "#E45756", 3.0: "#72B7B2", 4.0: "#F58518", 5.0: "#B279A2"}
    fig, ax = plt.subplots(figsize=(8.3, 5.3), constrained_layout=True)
    for p_value, group in objective.groupby("p", sort=True):
        ax.plot(
            group["tau_star_ms"],
            group["equal_facility_mean_MAPE_pct"],
            linewidth=2.0,
            color=colors[float(p_value)],
            label=rf"$p={p_value:g}$",
        )
        best = group.sort_values(["equal_facility_mean_MAPE_pct", "tau_star_ms"]).iloc[0]
        ax.scatter(
            best["tau_star_ms"],
            best["equal_facility_mean_MAPE_pct"],
            s=45,
            color=colors[float(p_value)],
            edgecolor="white",
            linewidth=0.7,
            zorder=5,
        )
    ax.set(
        xlabel=r"Characteristic time, $\tau_*$ (ms)",
        ylabel="Equal-facility mean MAPE (%)",
        title="Exponent sensitivity using L3-1 and Sozzi short-tube data",
        xlim=(0, 10),
    )
    ax.grid(alpha=0.25)
    ax.legend(frameon=False, ncol=2)
    fig.savefig(output / "p1_p5_equal_facility_mape.png", dpi=400, bbox_inches="tight")
    fig.savefig(output / "p1_p5_equal_facility_mape.pdf", bbox_inches="tight")
    plt.close(fig)


def _markdown(frame: pd.DataFrame) -> str:
    shown = frame.copy()
    for col in shown.columns:
        if col != "p":
            shown[col] = shown[col].map(lambda value: f"{float(value):.3f}")
    shown["p"] = shown["p"].map(lambda value: f"{float(value):.0f}")
    lines = [
        "| " + " | ".join(shown.columns) + " |",
        "| " + " | ".join("---" for _ in shown.columns) + " |",
    ]
    lines.extend("| " + " | ".join(map(str, row)) + " |" for row in shown.itertuples(index=False, name=None))
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-csv", type=Path, default=base.DEFAULT_DATA)
    parser.add_argument("--model-py", type=Path, default=base.DEFAULT_MODEL)
    parser.add_argument("--previous-dir", type=Path, default=DEFAULT_PREVIOUS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=max(1, min(6, (os.cpu_count() or 2) - 1)))
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    selected = base._prepare_input(args.data_csv)
    records = selected.to_dict(orient="records")
    tasks = [(row, p_value, tau) for p_value in NEW_P_VALUES for tau in base.TAUS_MS for row in records]
    start = time.perf_counter()
    print(f"Running {len(tasks)} new predictions for p=4,5", flush=True)
    results: list[dict[str, Any]] = []
    with ProcessPoolExecutor(
        max_workers=args.workers,
        initializer=base._worker_init,
        initargs=(str(args.model_py),),
    ) as pool:
        for index, result in enumerate(pool.map(base._solve_one, tasks, chunksize=4), start=1):
            results.append(result)
            if index % 200 == 0 or index == len(tasks):
                print(f"completed {index}/{len(tasks)}", flush=True)

    points_new = pd.DataFrame(results)
    metrics_new = (
        points_new.groupby(["p", "tau_star_ms", "experiment_group"], dropna=False, sort=True)
        .apply(base._metrics, include_groups=False)
        .reset_index()
    )
    objective_new = base._objective_table(metrics_new)

    metrics_old = pd.read_csv(args.previous_dir / "p_tau_facility_metrics.csv")
    objective_old = pd.read_csv(args.previous_dir / "p_tau_objective_grid.csv")
    metrics = pd.concat([metrics_old, metrics_new], ignore_index=True).sort_values(
        ["p", "tau_star_ms", "experiment_group"]
    )
    objective = pd.concat([objective_old, objective_new], ignore_index=True).sort_values(["p", "tau_star_ms"])
    summary = _best_summary(objective, metrics)
    elapsed = time.perf_counter() - start

    if not points_new["success"].astype(bool).all():
        failures = int((~points_new["success"].astype(bool)).sum())
        raise RuntimeError(f"{failures} of {len(points_new)} new predictions failed")

    points_new.to_csv(args.output_dir / "p45_pointwise_predictions.csv", index=False, encoding="utf-8-sig")
    metrics_new.to_csv(args.output_dir / "p45_facility_metrics.csv", index=False, encoding="utf-8-sig")
    objective_new.to_csv(args.output_dir / "p45_objective_grid.csv", index=False, encoding="utf-8-sig")
    objective.to_csv(args.output_dir / "p1_p5_objective_grid.csv", index=False, encoding="utf-8-sig")
    summary.to_csv(args.output_dir / "p1_p5_best_summary.csv", index=False, encoding="utf-8-sig")
    _plot(objective, args.output_dir)

    best = summary.sort_values(["equal_mean_min_MAPE_pct", "p"]).iloc[0]
    report_cols = [
        "p",
        "equal_mean_best_tau_ms",
        "equal_mean_min_MAPE_pct",
        "L3_MAPE_at_equal_best_pct",
        "Sozzi_MAPE_at_equal_best_pct",
        "L3_individual_best_tau_ms",
        "L3_individual_min_MAPE_pct",
        "Sozzi_individual_best_tau_ms",
        "Sozzi_individual_min_MAPE_pct",
    ]
    report = [
        "# p=4、5扩展扫描：L3-1与Sozzi短管",
        "",
        "- 数据：L3-1 Formal21 21点；Sozzi Nozzle 2短管L/D=8.5共7点。",
        "- Park未参与参数扫描。",
        "- tau_star范围0–10 ms，步长0.25 ms。",
        "- 主目标为两个实验等权平均MAPE。",
        "",
        "## p=1–5结果",
        "",
        _markdown(summary[report_cols]),
        "",
        f"最低等权平均MAPE出现在p={best.p:g}、tau_star={best.equal_mean_best_tau_ms:.2f} ms，MAPE={best.equal_mean_min_MAPE_pct:.3f}%。",
        "",
        "![p=1–5扫描](p1_p5_equal_facility_mape.png)",
        "",
        f"p=4、5新增计算耗时：{elapsed:.1f} s。",
    ]
    (args.output_dir / "p45_extension_report_CN.md").write_text("\n".join(report), encoding="utf-8-sig")
    metadata = {
        "data_csv": str(args.data_csv),
        "model_py": str(args.model_py),
        "previous_dir": str(args.previous_dir),
        "new_p_values": list(NEW_P_VALUES),
        "tau_star_ms": list(base.TAUS_MS),
        "sample_counts": selected["experiment_group"].value_counts().to_dict(),
        "new_prediction_count": len(points_new),
        "new_success_count": int(points_new["success"].astype(bool).sum()),
        "elapsed_s": elapsed,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
    }
    (args.output_dir / "run_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(summary.to_string(index=False), flush=True)
    print(f"WROTE {args.output_dir}", flush=True)


if __name__ == "__main__":
    main()
