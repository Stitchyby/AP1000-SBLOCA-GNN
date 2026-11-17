"""Recompute model 08 at p=3, tau*=1.79 ms and compare with p=2, tau*=2.25 ms."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import time
from typing import Any

import numpy as np
import pandas as pd

from scripts import recompute_paper_critical_models as base


DEFAULT_BASELINE = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\result\reprediction_20261028_tau2p25"
    r"\08_2BR_p2_tau2p25ms_ponset095_rootfix_predictions.csv"
)
DEFAULT_OUTPUT = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\analysis_outputs"
    r"\reprediction_08_p3_tau1p79_vs_p2_tau2p25_20261028"
)
P_NEW = 3.0
TAU_NEW_MS = 1.79
MODEL_P2 = "08_2B-R_p2_tau2.25ms_Ponset0.95Psat_rootfix"
MODEL_P3 = "08_2B-R_p3_tau1.79ms_Ponset0.95Psat_rootfix"


def _init_08_p3(root_text: str) -> None:
    base.EXPONENT_P = P_NEW
    base.TAU_STAR_MS = TAU_NEW_MS
    base.TAU_STAR_S = TAU_NEW_MS / 1000.0
    base._init_08(root_text)


def _solve_08_p3(row: dict[str, Any]) -> dict[str, Any]:
    result = base._solve_08(row)
    result["model"] = MODEL_P3
    result["p"] = P_NEW
    result["tau_star_ms"] = TAU_NEW_MS
    return result


def _validate_baseline(data: pd.DataFrame, baseline: pd.DataFrame) -> None:
    if len(data) != len(baseline):
        raise RuntimeError(f"baseline row count {len(baseline)} does not match current input {len(data)}")
    required = [
        "input_row_id",
        "source",
        "geometry_id",
        "run_id",
        "D_m",
        "L_m",
        "L_over_D",
        "P0_Pa",
        "T0_K",
        "Pb_Pa",
        "G_exp_kgm2s",
        "K_entry",
        "epsilon_m",
    ]
    missing = sorted(set(required).difference(baseline.columns))
    if missing:
        raise RuntimeError(f"baseline is missing columns: {missing}")
    left = data.loc[:, required].reset_index(drop=True)
    right = baseline.loc[:, required].reset_index(drop=True)
    pd.testing.assert_frame_equal(left, right, check_dtype=False, check_exact=False, rtol=1e-12, atol=1e-12)


def _long_points(p2: pd.DataFrame, p3: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "input_row_id",
        "source",
        "geometry_id",
        "run_id",
        "D_m",
        "L_m",
        "L_over_D",
        "P0_Pa",
        "T0_K",
        "Pb_Pa",
        "G_exp_kgm2s",
        "K_entry",
        "epsilon_m",
        "model",
        "success",
        "status",
        "warning",
        "G_pred_kgm2s",
        "Pc_pred_Pa",
        "error_pct",
        "abs_error_pct",
    ]
    p2_copy = p2.copy()
    p2_copy["model"] = MODEL_P2
    return pd.concat([p2_copy.reindex(columns=columns), p3.reindex(columns=columns)], ignore_index=True)


def _wide_metric_comparison(metrics: pd.DataFrame, group_columns: list[str]) -> pd.DataFrame:
    value_columns = [
        "n_total",
        "n_success",
        "MAPE_pct",
        "Bias_pct",
        "RMSE_pct",
        "Within_20pct_rate_pct",
        "Median_abs_error_pct",
        "P90_abs_error_pct",
    ]
    indexed = metrics.set_index(group_columns + ["model"])[value_columns]
    p2 = indexed.xs(MODEL_P2, level="model").add_suffix("_p2")
    p3 = indexed.xs(MODEL_P3, level="model").add_suffix("_p3")
    wide = p2.join(p3, how="outer").reset_index()
    wide["MAPE_change_p3_minus_p2_pctpt"] = wide["MAPE_pct_p3"] - wide["MAPE_pct_p2"]
    wide["MAPE_relative_change_pct"] = 100.0 * (wide["MAPE_pct_p3"] / wide["MAPE_pct_p2"] - 1.0)
    wide["Bias_change_p3_minus_p2_pctpt"] = wide["Bias_pct_p3"] - wide["Bias_pct_p2"]
    wide["RMSE_change_p3_minus_p2_pctpt"] = wide["RMSE_pct_p3"] - wide["RMSE_pct_p2"]
    wide["Within20_change_p3_minus_p2_pctpt"] = (
        wide["Within_20pct_rate_pct_p3"] - wide["Within_20pct_rate_pct_p2"]
    )
    return wide


def _paired_counts(comparison: pd.DataFrame, group_columns: list[str]) -> pd.DataFrame:
    work = comparison.copy()
    tolerance = 1e-10
    work["p3_better"] = work["abs_error_change_p3_minus_p2_pctpt"].lt(-tolerance)
    work["p3_worse"] = work["abs_error_change_p3_minus_p2_pctpt"].gt(tolerance)
    work["tie"] = work["abs_error_change_p3_minus_p2_pctpt"].abs().le(tolerance)
    result = (
        work.groupby(group_columns, dropna=False, sort=True)
        .agg(
            n_points=("input_row_id", "size"),
            p3_better_points=("p3_better", "sum"),
            p3_worse_points=("p3_worse", "sum"),
            tie_points=("tie", "sum"),
            median_abs_error_change_pctpt=("abs_error_change_p3_minus_p2_pctpt", "median"),
        )
        .reset_index()
    )
    result["p3_better_rate_pct"] = 100.0 * result["p3_better_points"] / result["n_points"]
    return result


def _metrics_for(points: pd.DataFrame, group_columns: list[str]) -> pd.DataFrame:
    return (
        points.groupby(group_columns + ["model"], dropna=False, sort=True)
        .apply(base._metrics, include_groups=False)
        .reset_index()
    )


def _md_table(frame: pd.DataFrame, columns: list[str]) -> str:
    shown = frame.loc[:, columns]
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    for row in shown.itertuples(index=False, name=None):
        cells: list[str] = []
        for value in row:
            if pd.isna(value):
                cells.append("")
            elif isinstance(value, (float, np.floating)):
                cells.append(f"{float(value):.3f}")
            else:
                cells.append(str(value).replace("|", "\\|"))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _write_report(
    output: Path,
    data_path: Path,
    data_hash: str,
    facility: pd.DataFrame,
    by_ld: pd.DataFrame,
    marviken: pd.DataFrame,
    paired_facility: pd.DataFrame,
    elapsed: float,
) -> None:
    facility_columns = [
        "source",
        "n_total_p2",
        "MAPE_pct_p2",
        "MAPE_pct_p3",
        "MAPE_change_p3_minus_p2_pctpt",
        "Bias_pct_p2",
        "Bias_pct_p3",
        "RMSE_pct_p2",
        "RMSE_pct_p3",
        "Within_20pct_rate_pct_p2",
        "Within_20pct_rate_pct_p3",
    ]
    ld_columns = [
        "source",
        "geometry_id",
        "L_over_D",
        "n_total_p2",
        "MAPE_pct_p2",
        "MAPE_pct_p3",
        "MAPE_change_p3_minus_p2_pctpt",
        "Bias_pct_p2",
        "Bias_pct_p3",
        "RMSE_pct_p2",
        "RMSE_pct_p3",
        "Within_20pct_rate_pct_p2",
        "Within_20pct_rate_pct_p3",
    ]
    marviken_columns = [
        "experiment_id",
        "geometry_id",
        "L_over_D",
        "n_total_p2",
        "MAPE_pct_p2",
        "MAPE_pct_p3",
        "MAPE_change_p3_minus_p2_pctpt",
        "Bias_pct_p2",
        "Bias_pct_p3",
        "RMSE_pct_p2",
        "RMSE_pct_p3",
    ]
    paired_columns = [
        "source",
        "n_points",
        "p3_better_points",
        "p3_worse_points",
        "tie_points",
        "p3_better_rate_pct",
        "median_abs_error_change_pctpt",
    ]
    total = facility.loc[facility["source"].eq("DATABASE_TOTAL")].iloc[0]
    l3 = facility.loc[facility["source"].eq("LOFT_L3_1_FORMAL21")].iloc[0]
    marviken_row = facility.loc[facility["source"].eq("MARVIKEN")].iloc[0]
    park = facility.loc[facility["source"].eq("PARK")].iloc[0]
    sozzi = facility.loc[facility["source"].eq("SOZZI_SUTHERLAND")].iloc[0]
    paired_total = paired_facility.loc[paired_facility["source"].eq("DATABASE_TOTAL")].iloc[0]
    lines = [
        "# 08模型p=3全数据库重新预测及与p=2对比",
        "",
        "## 计算口径",
        "",
        f"- 输入：`{data_path}`",
        f"- 输入SHA256：`{data_hash}`",
        "- 新方案：2B-R，p=3，tau_star=1.79 ms，Ponset=0.95 Psat(T0)，rootfix。",
        "- 基准方案：2B-R，p=2，tau_star=2.25 ms，其他设置完全相同。",
        "- p=3与tau_star=1.79 ms只由L3-1和Sozzi Nozzle 2短管标定；Park未参与参数选择。",
        "- 所有统计均按当前数据库逐行计算；MAPE、Bias、RMSE单位均为百分比误差。",
        f"- p=3预测耗时：{elapsed:.1f} s。",
        "",
        "## 数据库总体结论",
        "",
        f"- MAPE：{total.MAPE_pct_p2:.3f}% → {total.MAPE_pct_p3:.3f}%（变化 {total.MAPE_change_p3_minus_p2_pctpt:+.3f} 个百分点）。",
        f"- Bias：{total.Bias_pct_p2:+.3f}% → {total.Bias_pct_p3:+.3f}%（变化 {total.Bias_change_p3_minus_p2_pctpt:+.3f} 个百分点）。",
        f"- RMSE：{total.RMSE_pct_p2:.3f}% → {total.RMSE_pct_p3:.3f}%（变化 {total.RMSE_change_p3_minus_p2_pctpt:+.3f} 个百分点）。",
        f"- ±20%命中率：{total.Within_20pct_rate_pct_p2:.3f}% → {total.Within_20pct_rate_pct_p3:.3f}%（变化 {total.Within20_change_p3_minus_p2_pctpt:+.3f} 个百分点）。",
        "",
        "## 数据库总体及各实验设施",
        "",
        _md_table(facility, facility_columns),
        "",
        "## 逐点绝对误差改善情况",
        "",
        _md_table(paired_facility, paired_columns),
        "",
        "## 各实验不同L/D",
        "",
        _md_table(by_ld, ld_columns),
        "",
        "## Marviken各Test",
        "",
        _md_table(marviken, marviken_columns),
        "",
        "## 结果解释",
        "",
        f"- p=3使数据库总体MAPE变化{total.MAPE_change_p3_minus_p2_pctpt:+.3f}个百分点、RMSE变化{total.RMSE_change_p3_minus_p2_pctpt:+.3f}个百分点，±20%命中率变化{total.Within20_change_p3_minus_p2_pctpt:+.3f}个百分点。",
        f"- 总体改善主要来自参与参数标定的L3-1和Sozzi：二者MAPE分别变化{l3.MAPE_change_p3_minus_p2_pctpt:+.3f}和{sozzi.MAPE_change_p3_minus_p2_pctpt:+.3f}个百分点。",
        f"- Park作为外部验证数据，MAPE变化{park.MAPE_change_p3_minus_p2_pctpt:+.3f}个百分点，RMSE变化{park.RMSE_change_p3_minus_p2_pctpt:+.3f}个百分点，±20%命中率变化{park.Within20_change_p3_minus_p2_pctpt:+.3f}个百分点。",
        f"- Marviken总体MAPE变化{marviken_row.MAPE_change_p3_minus_p2_pctpt:+.3f}个百分点，±20%命中率变化{marviken_row.Within20_change_p3_minus_p2_pctpt:+.3f}个百分点。",
        f"- 逐点比较中，p=3有{int(paired_total.p3_better_points)}点绝对误差减小、{int(paired_total.p3_worse_points)}点增大、{int(paired_total.tie_points)}点不变。总体平均误差下降不代表多数工况均改善。",
        "- 因此，p=3是L3-1与Sozzi短管标定目标下的经验最优值，但从未参与标定的Park和占数据库大多数的Marviken看，尚未表现出明确的外部泛化优势。",
        "",
    ]
    (output / "p3_vs_p2_full_database_report_CN.md").write_text("\n".join(lines), encoding="utf-8-sig")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-csv", type=Path, default=base.DEFAULT_DATA)
    parser.add_argument("--code-root", type=Path, default=base.DEFAULT_CODE)
    parser.add_argument("--baseline-p2-csv", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=max(1, min(6, (os.cpu_count() or 2) - 1)))
    args = parser.parse_args()

    data = pd.read_csv(args.data_csv)
    if data.duplicated().any():
        raise RuntimeError(f"current database contains {int(data.duplicated().sum())} exact duplicate rows")
    data.insert(0, "input_row_id", np.arange(1, len(data) + 1, dtype=int))
    baseline = pd.read_csv(args.baseline_p2_csv)
    _validate_baseline(data, baseline)
    records = data.to_dict(orient="records")
    model08_root = args.code_root / "08_henry1970_hydraulic_flash_onset_time_response_ponset095_rootfix"
    args.output_dir.mkdir(parents=True, exist_ok=True)

    start = time.perf_counter()
    p3 = base._run_pool("08 p=3 tau*=1.79 ms", records, _solve_08_p3, _init_08_p3, model08_root, args.workers)
    elapsed = time.perf_counter() - start
    if not p3["success"].fillna(False).astype(bool).all():
        failures = int((~p3["success"].fillna(False).astype(bool)).sum())
        raise RuntimeError(f"p=3 prediction failures: {failures}/{len(p3)}")
    p3.to_csv(args.output_dir / "08_2BR_p3_tau1p79ms_ponset095_rootfix_predictions.csv", index=False, encoding="utf-8-sig")

    baseline = baseline.copy()
    baseline["model"] = MODEL_P2
    points = _long_points(baseline, p3)
    points.to_csv(args.output_dir / "p2_p3_long_predictions.csv", index=False, encoding="utf-8-sig")

    p2_indexed = baseline.set_index("input_row_id")
    p3_indexed = p3.set_index("input_row_id")
    common = [
        "source",
        "geometry_id",
        "run_id",
        "D_m",
        "L_m",
        "L_over_D",
        "P0_Pa",
        "T0_K",
        "Pb_Pa",
        "G_exp_kgm2s",
        "K_entry",
        "epsilon_m",
    ]
    comparison = p3_indexed[common].copy()
    comparison["G_pred_p2_kgm2s"] = p2_indexed["G_pred_kgm2s"]
    comparison["G_pred_p3_kgm2s"] = p3_indexed["G_pred_kgm2s"]
    comparison["G_pred_change_p3_minus_p2_pct"] = 100.0 * (
        comparison["G_pred_p3_kgm2s"] / comparison["G_pred_p2_kgm2s"] - 1.0
    )
    comparison["error_p2_pct"] = p2_indexed["error_pct"]
    comparison["error_p3_pct"] = p3_indexed["error_pct"]
    comparison["abs_error_p2_pct"] = p2_indexed["abs_error_pct"]
    comparison["abs_error_p3_pct"] = p3_indexed["abs_error_pct"]
    comparison["abs_error_change_p3_minus_p2_pctpt"] = (
        comparison["abs_error_p3_pct"] - comparison["abs_error_p2_pct"]
    )
    comparison = comparison.reset_index()
    comparison.to_csv(args.output_dir / "p3_vs_p2_pointwise_comparison.csv", index=False, encoding="utf-8-sig")

    facility_long = _metrics_for(points, ["source"])
    total_long = (
        points.groupby(["model"], dropna=False, sort=True)
        .apply(base._metrics, include_groups=False)
        .reset_index()
    )
    total_long.insert(0, "source", "DATABASE_TOTAL")
    facility_long = pd.concat([facility_long, total_long], ignore_index=True)
    facility = _wide_metric_comparison(facility_long, ["source"]).sort_values("source").reset_index(drop=True)

    by_ld_long = _metrics_for(points, ["source", "geometry_id", "L_over_D"])
    by_ld = _wide_metric_comparison(by_ld_long, ["source", "geometry_id", "L_over_D"])

    marviken_points = points.loc[points["source"].eq("MARVIKEN")].copy()
    marviken_points["experiment_id"] = marviken_points["run_id"].astype(str).str.extract(r"^(Test\d+)", expand=False)
    marviken_long = _metrics_for(marviken_points, ["experiment_id", "geometry_id", "L_over_D"])
    marviken = _wide_metric_comparison(marviken_long, ["experiment_id", "geometry_id", "L_over_D"])

    paired_facility = _paired_counts(comparison, ["source"])
    paired_total = _paired_counts(comparison.assign(source="DATABASE_TOTAL"), ["source"])
    paired_facility = pd.concat([paired_facility, paired_total], ignore_index=True).sort_values("source")
    paired_ld = _paired_counts(comparison, ["source", "geometry_id", "L_over_D"])

    facility.to_csv(args.output_dir / "facility_metrics_p3_vs_p2.csv", index=False, encoding="utf-8-sig")
    by_ld.to_csv(args.output_dir / "ld_geometry_metrics_p3_vs_p2.csv", index=False, encoding="utf-8-sig")
    marviken.to_csv(args.output_dir / "marviken_test_metrics_p3_vs_p2.csv", index=False, encoding="utf-8-sig")
    paired_facility.to_csv(args.output_dir / "paired_improvement_by_facility.csv", index=False, encoding="utf-8-sig")
    paired_ld.to_csv(args.output_dir / "paired_improvement_by_ld.csv", index=False, encoding="utf-8-sig")

    data_hash = hashlib.sha256(args.data_csv.read_bytes()).hexdigest()
    _write_report(
        args.output_dir,
        args.data_csv,
        data_hash,
        facility,
        by_ld,
        marviken,
        paired_facility,
        elapsed,
    )
    metadata = {
        "input_csv": str(args.data_csv),
        "input_sha256": data_hash,
        "input_rows": len(data),
        "baseline_p2_csv": str(args.baseline_p2_csv),
        "new_p": P_NEW,
        "new_tau_star_ms": TAU_NEW_MS,
        "new_success_count": int(p3["success"].fillna(False).astype(bool).sum()),
        "elapsed_s": elapsed,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
    }
    (args.output_dir / "run_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(facility.to_string(index=False), flush=True)
    print(f"WROTE {args.output_dir}", flush=True)


if __name__ == "__main__":
    main()
