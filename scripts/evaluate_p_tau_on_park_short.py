"""Evaluate L3/Sozzi-selected p,tau candidates on the two 100 mm Park tubes."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analyze_p_tau_selection_l3_sozzi_short import DEFAULT_MODEL, _metrics, _solve_one, _worker_init


DEFAULT_DATA = Path(r"D:\TRANSFORM_Codex\HF\paper_need\data\paper_critical_flow_experimental_database.csv")
DEFAULT_OUTPUT = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\analysis_outputs"
    r"\park_short_external_check_p123_20261028"
)

CANDIDATES = (
    ("SEG baseline", 2.0, 0.0, "BASELINE_TAU0"),
    ("p=1, tau*=6.50 ms", 1.0, 6.50, "L3_SOZZI_EQUAL_WEIGHT_OPTIMUM"),
    ("p=2, tau*=2.75 ms", 2.0, 2.75, "L3_SOZZI_EQUAL_WEIGHT_OPTIMUM"),
    ("p=3, tau*=1.75 ms", 3.0, 1.75, "L3_SOZZI_EQUAL_WEIGHT_OPTIMUM"),
    ("p=2, tau*=2.25 ms", 2.0, 2.25, "FINAL_L3_LT10_BOTH_IMPROVE"),
    ("p=3, tau*=2.00 ms", 3.0, 2.00, "L3_LT10_BOTH_IMPROVE"),
)


def _prepare(path: Path) -> pd.DataFrame:
    data = pd.read_csv(path)
    data.insert(0, "input_row_id", np.arange(1, len(data) + 1, dtype=int))
    geometries = {
        "PARK_D3.4_L100": "Park D3.4/L100",
        "PARK_D7.1_L100": "Park D7.1/L100",
    }
    selected = data.loc[data["source"].eq("PARK") & data["geometry_id"].isin(geometries)].copy()
    selected["experiment_group"] = selected["geometry_id"].map(geometries)
    counts = selected.groupby("geometry_id").size().to_dict()
    expected = {"PARK_D3.4_L100": 21, "PARK_D7.1_L100": 19}
    if counts != expected:
        raise RuntimeError(f"unexpected Park sample {counts}; expected {expected}")
    return selected.reset_index(drop=True)


def _candidate_metrics(points: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    geometry = (
        points.groupby(["candidate", "candidate_basis", "p", "tau_star_ms", "experiment_group"], sort=False)
        .apply(_metrics, include_groups=False)
        .reset_index()
    )
    combined = (
        points.groupby(["candidate", "candidate_basis", "p", "tau_star_ms"], sort=False)
        .apply(_metrics, include_groups=False)
        .reset_index()
    )
    combined.insert(4, "experiment_group", "Park two short tubes combined")
    all_metrics = pd.concat([geometry, combined], ignore_index=True)
    base = all_metrics.loc[all_metrics["candidate"].eq("SEG baseline"), ["experiment_group", "MAPE_pct"]].rename(
        columns={"MAPE_pct": "MAPE_tau0_pct"}
    )
    all_metrics = all_metrics.merge(base, on="experiment_group", how="left", validate="many_to_one")
    all_metrics["MAPE_change_vs_tau0_pp"] = all_metrics["MAPE_pct"] - all_metrics["MAPE_tau0_pct"]
    all_metrics["MAPE_reduction_vs_tau0_pct"] = 100.0 * (
        1.0 - all_metrics["MAPE_pct"] / all_metrics["MAPE_tau0_pct"]
    )
    profile = all_metrics.loc[
        all_metrics["candidate_basis"].isin(["BASELINE_TAU0", "L3_SOZZI_EQUAL_WEIGHT_OPTIMUM"])
    ].copy()
    return all_metrics, profile


def _plot(metrics: pd.DataFrame, output: Path) -> None:
    profile = metrics.loc[
        metrics["candidate_basis"].isin(["BASELINE_TAU0", "L3_SOZZI_EQUAL_WEIGHT_OPTIMUM"])
    ].copy()
    order = [
        "SEG baseline",
        "p=1, tau*=6.50 ms",
        "p=2, tau*=2.75 ms",
        "p=3, tau*=1.75 ms",
    ]
    groups = ["Park D3.4/L100", "Park D7.1/L100", "Park two short tubes combined"]
    colors = ["#9A9A9A", "#4C78A8", "#E45756", "#72B7B2"]
    fig, ax = plt.subplots(figsize=(10.6, 5.6), constrained_layout=True)
    x = np.arange(len(groups), dtype=float)
    width = 0.19
    for index, candidate in enumerate(order):
        values = (
            profile.loc[profile["candidate"].eq(candidate)]
            .set_index("experiment_group")
            .reindex(groups)["MAPE_pct"]
            .to_numpy()
        )
        positions = x + (index - 1.5) * width
        bars = ax.bar(positions, values, width=width, color=colors[index], label=candidate)
        ax.bar_label(bars, fmt="%.2f", fontsize=8, padding=2)
    ax.set_xticks(x, groups)
    ax.set_ylabel("MAPE (%)")
    ax.set_title("External check on the two Park 100-mm tubes")
    ax.grid(axis="y", alpha=0.22)
    ax.legend(frameon=False, ncol=2, fontsize=9)
    fig.savefig(output / "park_short_p123_external_check.png", dpi=400, bbox_inches="tight")
    fig.savefig(output / "park_short_p123_external_check.pdf", bbox_inches="tight")
    fig.savefig(output / "park_short_p123_external_check.svg", bbox_inches="tight")
    plt.close(fig)


def _table(frame: pd.DataFrame, columns: list[str]) -> str:
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    for row in frame.loc[:, columns].itertuples(index=False, name=None):
        cells = []
        for value in row:
            if pd.isna(value):
                cells.append("")
            elif isinstance(value, (float, np.floating)):
                cells.append(f"{float(value):.4f}")
            else:
                cells.append(str(value))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _write_report(metrics: pd.DataFrame, output: Path, elapsed: float) -> None:
    profile = metrics.loc[
        metrics["candidate_basis"].isin(["BASELINE_TAU0", "L3_SOZZI_EQUAL_WEIGHT_OPTIMUM"])
    ].copy()
    constrained = metrics.loc[
        metrics["candidate_basis"].isin(["FINAL_L3_LT10_BOTH_IMPROVE", "L3_LT10_BOTH_IMPROVE"])
    ].copy()
    combined = profile.loc[profile["experiment_group"].eq("Park two short tubes combined")].set_index("candidate")
    columns = [
        "candidate", "experiment_group", "n_total", "MAPE_pct", "Bias_pct", "RMSE_pct",
        "Within_20pct_rate_pct", "MAPE_reduction_vs_tau0_pct",
    ]
    lines = [
        "# L3-1/Sozzi参数在Park两根短管上的外部检查",
        "",
        "## 口径",
        "",
        "- Park只使用D3.4/L100（21点）和D7.1/L100（19点），合计40点。",
        "- 主要比较L3-1与Sozzi短管等设施权重目标得到的三个p对应最优tau_star。",
        "- 同时补充最终采用的p=2、tau_star=2.25 ms，以及p=3约束候选tau_star=2.00 ms。",
        "- Park未参与p或tau_star的选择，只作为外部检查。",
        "",
        "## p=1、2、3等权最优参数的Park结果",
        "",
        _table(profile, columns),
        "",
        "两根Park短管合并后，tau_star=0基准MAPE为"
        f"{combined.loc['SEG baseline', 'MAPE_pct']:.3f}%；p=1、p=2、p=3等权最优候选分别为"
        f"{combined.loc['p=1, tau*=6.50 ms', 'MAPE_pct']:.3f}%、"
        f"{combined.loc['p=2, tau*=2.75 ms', 'MAPE_pct']:.3f}%和"
        f"{combined.loc['p=3, tau*=1.75 ms', 'MAPE_pct']:.3f}%。Park上的排序为p=1优于p=2优于p=3，与L3-1/Sozzi标定集上的排序相反。",
        "",
        "## L3<10%且两组改善约束候选",
        "",
        _table(constrained, columns),
        "",
        "## 图",
        "",
        "![Park短管外部检查](park_short_p123_external_check.png)",
        "",
        f"计算耗时：{elapsed:.1f} s。",
    ]
    (output / "park_short_external_check_report_CN.md").write_text("\n".join(lines), encoding="utf-8-sig")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-csv", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--model-py", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=max(1, min(6, (os.cpu_count() or 2) - 1)))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    selected = _prepare(args.data_csv)
    selected.to_csv(args.output_dir / "park_short_input_40.csv", index=False, encoding="utf-8-sig")
    records = selected.to_dict(orient="records")
    task_meta: list[tuple[dict, float, float, str, str]] = []
    for label, p_value, tau_ms, basis in CANDIDATES:
        task_meta.extend((row, p_value, tau_ms, label, basis) for row in records)
    tasks = [(row, p_value, tau_ms) for row, p_value, tau_ms, _, _ in task_meta]
    start = time.perf_counter()
    results = []
    with ProcessPoolExecutor(
        max_workers=args.workers,
        initializer=_worker_init,
        initargs=(str(args.model_py),),
    ) as pool:
        for index, (result, meta) in enumerate(zip(pool.map(_solve_one, tasks, chunksize=4), task_meta), start=1):
            result["candidate"] = meta[3]
            result["candidate_basis"] = meta[4]
            results.append(result)
            if index % 80 == 0 or index == len(tasks):
                print(f"completed {index}/{len(tasks)}", flush=True)
    points = pd.DataFrame(results)
    metrics, profile = _candidate_metrics(points)
    elapsed = time.perf_counter() - start
    points.to_csv(args.output_dir / "park_short_candidate_pointwise.csv", index=False, encoding="utf-8-sig")
    metrics.to_csv(args.output_dir / "park_short_candidate_metrics.csv", index=False, encoding="utf-8-sig")
    profile.to_csv(args.output_dir / "park_short_p123_profile_metrics.csv", index=False, encoding="utf-8-sig")
    _plot(metrics, args.output_dir)
    _write_report(metrics, args.output_dir, elapsed)
    metadata = {
        "input": str(args.data_csv),
        "input_sha256": hashlib.sha256(args.data_csv.read_bytes()).hexdigest(),
        "model": str(args.model_py),
        "model_sha256": hashlib.sha256(args.model_py.read_bytes()).hexdigest(),
        "candidates": [
            {"label": label, "p": p_value, "tau_star_ms": tau, "basis": basis}
            for label, p_value, tau, basis in CANDIDATES
        ],
        "park_used_for_selection": False,
        "elapsed_s": elapsed,
    }
    (args.output_dir / "run_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    print(metrics.to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
