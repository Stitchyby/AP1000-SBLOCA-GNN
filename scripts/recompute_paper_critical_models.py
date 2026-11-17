"""Recompute the current paper critical-flow database with models 01, 07, and 08.

Model 08 is intentionally restricted to 2B-R with p=2 and tau*=2.25 ms.
Statistics use error_pct = 100 * (G_pred / G_exp - 1).
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
import hashlib
import importlib.util
import math
import os
from pathlib import Path
import sys
import time
from typing import Any

import numpy as np
import pandas as pd


DEFAULT_DATA = Path(r"D:\TRANSFORM_Codex\HF\paper_need\data\paper_critical_flow_experimental_database.csv")
DEFAULT_CODE = Path(r"D:\TRANSFORM_Codex\HF\paper_need\code")
DEFAULT_OUTPUT = Path(r"D:\TRANSFORM_Codex\TRANSFORM\analysis_outputs\paper_need_reprediction_20261028_tau2p25")
PARK_PB_FALLBACK_PA = 101325.0
TAU_STAR_S = 0.00225
TAU_STAR_MS = 2.25
EXPONENT_P = 2.0

SOLVER01: Any = None
RUN07: Any = None
RUN08: Any = None


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _finite(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return math.nan
    return number if math.isfinite(number) else math.nan


def _pb(row: dict[str, Any]) -> tuple[float, float, str]:
    raw = _finite(row.get("Pb_Pa"))
    if math.isfinite(raw):
        return raw, raw, "DATABASE"
    return raw, PARK_PB_FALLBACK_PA, "ASSUMED_101325_PA_MISSING_DATABASE_PB"


def _init_01(root_text: str) -> None:
    global SOLVER01
    root = Path(root_text)
    sys.path.insert(0, str(root))
    from HF_M0_M1.m2_ehf_henry1970 import Henry1970EHFSolver

    # Default scan_points=240 exactly reproduces the frozen 01 implementation.
    SOLVER01 = Henry1970EHFSolver()


def _entrance_01(row: dict[str, Any]) -> tuple[str, str]:
    source = str(row["source"])
    geometry = str(row["geometry_id"])
    if source == "PARK":
        return "sharp", "PARK_REQUESTED_SHARP"
    if source == "SOZZI_SUTHERLAND" and "NOZZLE3" in geometry:
        return "sharp", "SOZZI_NOZZLE3_REQUESTED_SHARP"
    if source == "LOFT_L3_1_FORMAL21":
        return "smooth", "L3_FORCED_ROUNDED"
    return "smooth", "ROUNDED_GEOMETRY"


def _solve_01(row: dict[str, Any]) -> dict[str, Any]:
    pb_input, pb_used, pb_basis = _pb(row)
    entrance_requested, entrance_basis = _entrance_01(row)
    entrance_used = entrance_requested
    rounded_fallback = False
    fallback_reason = ""
    try:
        result = SOLVER01.solve(
            float(row["P0_Pa"]),
            Pb=pb_used,
            D=float(row["D_m"]),
            L=float(row["L_m"]),
            entrance=entrance_used,
            T0=float(row["T0_K"]),
        )
    except Exception as sharp_exc:
        if entrance_requested != "sharp":
            output = dict(row)
            output.update(
                {
                    "model": "01_Henry1970_original",
                    "Pb_input_Pa": pb_input,
                    "Pb_used_Pa": pb_used,
                    "Pb_basis": pb_basis,
                    "entrance_requested": entrance_requested,
                    "entrance_used": entrance_used,
                    "entrance_basis": entrance_basis,
                    "rounded_fallback": False,
                    "fallback_reason": "",
                    "C_used": 1.0,
                    "success": False,
                    "status": "FAILED",
                    "warning": f"{type(sharp_exc).__name__}: {sharp_exc}",
                    "G_pred_kgm2s": math.nan,
                    "Pc_pred_Pa": math.nan,
                    "error_pct": math.nan,
                    "abs_error_pct": math.nan,
                }
            )
            return output
        entrance_used = "smooth"
        rounded_fallback = True
        fallback_reason = "SHARP_SOLVE_FAILED_RETRIED_ROUNDED"
        try:
            result = SOLVER01.solve(
                float(row["P0_Pa"]),
                Pb=pb_used,
                D=float(row["D_m"]),
                L=float(row["L_m"]),
                entrance=entrance_used,
                T0=float(row["T0_K"]),
            )
        except Exception as smooth_exc:
            output = dict(row)
            output.update(
                {
                    "model": "01_Henry1970_original",
                    "Pb_input_Pa": pb_input,
                    "Pb_used_Pa": pb_used,
                    "Pb_basis": pb_basis,
                    "entrance_requested": entrance_requested,
                    "entrance_used": entrance_used,
                    "entrance_basis": entrance_basis,
                    "rounded_fallback": True,
                    "fallback_reason": fallback_reason,
                    "C_used": 1.0,
                    "success": False,
                    "status": "FAILED",
                    "warning": (
                        f"sharp={type(sharp_exc).__name__}: {sharp_exc}; "
                        f"smooth={type(smooth_exc).__name__}: {smooth_exc}"
                    ),
                    "G_pred_kgm2s": math.nan,
                    "Pc_pred_Pa": math.nan,
                    "error_pct": math.nan,
                    "abs_error_pct": math.nan,
                }
            )
            return output

    error = 100.0 * (float(result.Gc) / float(row["G_exp_kgm2s"]) - 1.0)
    output = dict(row)
    output.update(
        {
            "model": "01_Henry1970_original",
            "Pb_input_Pa": pb_input,
            "Pb_used_Pa": pb_used,
            "Pb_basis": pb_basis,
            "entrance_requested": entrance_requested,
            "entrance_used": entrance_used,
            "entrance_basis": entrance_basis,
            "rounded_fallback": rounded_fallback,
            "fallback_reason": fallback_reason,
            "C_used": 0.61 if entrance_used == "sharp" else 1.0,
        }
    )
    output.update({f"henry_{key}": value for key, value in asdict(result).items()})
    output.update(
        {
            "success": True,
            "status": "OK",
            "warning": "; ".join(result.warnings),
            "G_pred_kgm2s": float(result.Gc),
            "Pc_pred_Pa": float(result.Pt),
            "error_pct": error,
            "abs_error_pct": abs(error),
        }
    )
    return output


def _init_07(root_text: str) -> None:
    global RUN07
    root = Path(root_text)
    RUN07 = _load_module(f"run07_{os.getpid()}", root / "run_database_ponset095.py")
    RUN07._worker_init(str(root))


def _solve_07(row: dict[str, Any]) -> dict[str, Any]:
    output = RUN07._solve_one(row)
    output["model"] = "07_Hydraulic_flash_onset_Ponset0.95Psat_rootfix"
    return output


def _init_08(root_text: str) -> None:
    global RUN08
    root = Path(root_text)
    RUN08 = _load_module(f"run08_{os.getpid()}", root / "run_paper_database_ponset095.py")
    RUN08._worker_init(str(root))


def _solve_08(row: dict[str, Any]) -> dict[str, Any]:
    module = RUN08.MOD_R
    solver = module.RationalDerivativeSolver(tau_star_s=TAU_STAR_S, p=EXPONENT_P)
    pb_raw, pb_used, pb_basis = _pb(row)
    case = module.ForwardCase(
        P0=float(row["P0_Pa"]),
        T0=float(row["T0_K"]),
        Pb=pb_used,
        D=float(row["D_m"]),
        L_channel=float(row["L_m"]),
        L_hydraulic=float(row["L_m"]),
        epsilon=float(row["epsilon_m"]),
        K_entry=float(row["K_entry"]),
        friction_mode="COLEBROOK_FROM_EPSILON",
        f_D_fixed=None,
    )
    psat = module.saturation_pressure(case.T0)
    ponset = module.nucleation_onset_pressure(case.T0)
    lower = max(case.Pb * 1.000001, 701.0)
    upper = min(case.P0 * 0.999999, ponset * 0.999999)
    result = None
    warnings: list[str] = []
    attempted = 0
    for g0, pc_fraction in ((50000.0, 0.70), (30000.0, 0.82), (80000.0, 0.58), (120000.0, 0.90)):
        attempted += 1
        if lower < upper:
            pc0 = lower + pc_fraction * (upper - lower)
        else:
            pc0 = max(lower, min(case.P0 * 0.8, ponset * 0.8))
        candidate = solver.solve(case, G_initial=g0, Pc_initial=pc0, variant="SEG")
        result = candidate
        if candidate.status.startswith("OK") and candidate.trial is not None:
            break
        if candidate.warning:
            warnings.append(candidate.warning)
    assert result is not None
    trial = result.trial
    success = bool(result.status.startswith("OK") and trial is not None)
    output = dict(row)
    output.update(
        {
            "model": "08_2B-R_p2_tau2.25ms_Ponset0.95Psat_rootfix",
            "model_family": "2B-R",
            "tau_star_ms": TAU_STAR_MS,
            "p": EXPONENT_P,
            "onset_factor": 0.95,
            "Psat_T0_Pa": psat,
            "Ponset_Pa": ponset,
            "Pb_input_Pa": pb_raw,
            "Pb_used_Pa": pb_used,
            "Pb_basis": pb_basis,
            "success": success,
            "status": result.status,
            "warning": result.warning or (" | ".join(warnings[-2:]) if warnings else ""),
            "solve_attempts": attempted,
            "residual_norm": result.residual_norm,
            "nfev": result.nfev,
        }
    )
    if trial is None:
        output.update(
            {
                "G_pred_kgm2s": math.nan,
                "Pc_pred_Pa": math.nan,
                "error_pct": math.nan,
                "abs_error_pct": math.nan,
            }
        )
        return output
    error = 100.0 * (float(trial.G) / float(row["G_exp_kgm2s"]) - 1.0)
    output.update({f"trial_{key}": value for key, value in asdict(trial).items()})
    output.update(
        {
            "G_pred_kgm2s": float(trial.G),
            "Pc_pred_Pa": float(trial.Pc),
            "error_pct": error,
            "abs_error_pct": abs(error),
        }
    )
    try:
        output.update({f"diag_{key}": value for key, value in solver.diagnostics(case, trial).items()})
    except Exception as exc:
        output["diagnostics_error"] = f"{type(exc).__name__}: {exc}"
    return output


def _run_pool(
    label: str,
    records: list[dict[str, Any]],
    worker: Any,
    initializer: Any,
    root: Path,
    workers: int,
) -> pd.DataFrame:
    print(f"{label}: running {len(records)} rows with {workers} workers", flush=True)
    results: list[dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=workers, initializer=initializer, initargs=(str(root),)) as pool:
        for index, result in enumerate(pool.map(worker, records, chunksize=4), start=1):
            results.append(result)
            if index % 100 == 0 or index == len(records):
                print(f"{label}: completed {index}/{len(records)}", flush=True)
    return pd.DataFrame(results)


def _metrics(group: pd.DataFrame) -> pd.Series:
    success = group["success"].fillna(False).astype(bool)
    valid = group.loc[success & group["error_pct"].notna()]
    errors = valid["error_pct"].astype(float)
    return pd.Series(
        {
            "n_total": len(group),
            "n_success": len(valid),
            "n_failed": len(group) - len(valid),
            "success_rate_pct": 100.0 * len(valid) / len(group) if len(group) else math.nan,
            "MAPE_pct": errors.abs().mean() if len(valid) else math.nan,
            "Bias_pct": errors.mean() if len(valid) else math.nan,
            "RMSE_pct": math.sqrt(float(np.mean(np.square(errors)))) if len(valid) else math.nan,
            "Within_20pct_rate_pct": 100.0 * errors.abs().le(20.0).mean() if len(valid) else math.nan,
            "Median_abs_error_pct": errors.abs().median() if len(valid) else math.nan,
            "P90_abs_error_pct": errors.abs().quantile(0.9) if len(valid) else math.nan,
        }
    )


def _md_table(frame: pd.DataFrame, columns: list[str]) -> str:
    shown = frame.loc[:, columns].copy()
    lines = [
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join("---" for _ in columns) + " |",
    ]
    for values in shown.itertuples(index=False, name=None):
        cells: list[str] = []
        for value in values:
            if pd.isna(value):
                cells.append("")
            elif isinstance(value, (float, np.floating)):
                cells.append(f"{float(value):.4f}")
            else:
                cells.append(str(value).replace("|", "\\|"))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _write_report(
    output_dir: Path,
    input_path: Path,
    input_hash: str,
    points: pd.DataFrame,
    facility: pd.DataFrame,
    by_ld: pd.DataFrame,
    marviken_test: pd.DataFrame,
    duplicate_count: int,
    elapsed: float,
) -> None:
    facility_cols = ["model", "source", "n_total", "n_success", "MAPE_pct", "Bias_pct", "RMSE_pct", "Within_20pct_rate_pct"]
    ld_cols = ["model", "source", "geometry_id", "L_over_D", "n_total", "n_success", "MAPE_pct", "Bias_pct", "RMSE_pct", "Within_20pct_rate_pct"]
    test_cols = ["model", "experiment_id", "geometry_id", "L_over_D", "n_total", "n_success", "MAPE_pct", "Bias_pct", "RMSE_pct", "Within_20pct_rate_pct"]
    status = points.groupby(["model", "source", "status"], dropna=False).size().rename("n").reset_index()
    status_cols = ["model", "source", "status", "n"]
    lines = [
        "# 更新数据库三模型重新预测与误差统计",
        "",
        "## 口径",
        "",
        f"- 输入：`{input_path}`",
        f"- 输入 SHA256：`{input_hash}`",
        f"- 输入行数：{points['input_row_id'].nunique()}；当前 CSV 中精确重复行：{duplicate_count}。主统计严格按 CSV 原始行计算，未静默去重。",
        "- 01：原始 Henry1970；Park 与 Sozzi Nozzle3 使用 sharp/C=0.61，其余使用 smooth/C=1；sharp 失败时沿用既有批处理口径重试 smooth 并保留标记。",
        "- 07：水力损失 + 闪蒸起始，Ponset=0.95 Psat(T0)，rootfix；K_entry 与 epsilon 直接读取当前数据库。",
        "- 08：仅 2B-R，p=2，tau*=2.25 ms，Ponset=0.95 Psat(T0)，rootfix；未运行 2B-E。",
        "- Park 缺失 Pb 时使用 101325 Pa，并逐点保留 Pb_basis。",
        "- 误差 = 100*(G_pred/G_exp-1)；MAPE = mean(abs(error))；Bias = mean(error)，正值表示高估；RMSE = sqrt(mean(error^2))；Within_20pct_rate_pct 为 |error|<=20% 的成功预测点占比。",
        f"- 总耗时：{elapsed:.1f} s。",
        "",
        "## 四个实验设施总体统计",
        "",
        _md_table(facility, facility_cols),
        "",
        "## 各实验不同 L/D 统计",
        "",
        _md_table(by_ld, ld_cols),
        "",
        "## Marviken 各 Test 统计",
        "",
        _md_table(marviken_test, test_cols),
        "",
        "## 求解状态",
        "",
        _md_table(status, status_cols),
        "",
    ]
    (output_dir / "reprediction_statistics_report_CN.md").write_text("\n".join(lines), encoding="utf-8-sig")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-csv", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--code-root", type=Path, default=DEFAULT_CODE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--workers", type=int, default=max(1, min(6, (os.cpu_count() or 2) - 1)))
    args = parser.parse_args()

    required_dirs = [
        args.code_root / "01_henry1970_original",
        args.code_root / "07_henry1970_hydraulic_flash_onset_ponset095_rootfix",
        args.code_root / "08_henry1970_hydraulic_flash_onset_time_response_ponset095_rootfix",
    ]
    for path in [args.data_csv, *required_dirs]:
        if not path.exists():
            raise FileNotFoundError(path)

    data = pd.read_csv(args.data_csv)
    required = {
        "source", "geometry_id", "run_id", "D_m", "L_m", "L_over_D", "P0_Pa", "T0_K",
        "Pb_Pa", "G_exp_kgm2s", "K_entry", "epsilon_m",
    }
    missing = sorted(required.difference(data.columns))
    if missing:
        raise ValueError(f"database is missing columns: {missing}")
    if data["G_exp_kgm2s"].isna().any() or (data["G_exp_kgm2s"] <= 0).any():
        raise ValueError("G_exp_kgm2s must be finite and positive on every row")
    data.insert(0, "input_row_id", np.arange(1, len(data) + 1, dtype=int))
    records = data.to_dict(orient="records")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()

    pred01 = _run_pool("01", records, _solve_01, _init_01, required_dirs[0], args.workers)
    pred01.to_csv(args.output_dir / "01_henry1970_original_predictions.csv", index=False, encoding="utf-8-sig")
    pred07 = _run_pool("07", records, _solve_07, _init_07, required_dirs[1], args.workers)
    pred07.to_csv(args.output_dir / "07_hydraulic_flash_onset_ponset095_rootfix_predictions.csv", index=False, encoding="utf-8-sig")
    pred08 = _run_pool("08", records, _solve_08, _init_08, required_dirs[2], args.workers)
    pred08.to_csv(args.output_dir / "08_2BR_p2_tau2p25ms_ponset095_rootfix_predictions.csv", index=False, encoding="utf-8-sig")

    selected = [
        "input_row_id", "source", "geometry_id", "run_id", "D_m", "L_m", "L_over_D",
        "P0_Pa", "T0_K", "Pb_Pa", "G_exp_kgm2s", "K_entry", "epsilon_m", "model",
        "success", "status", "warning", "G_pred_kgm2s", "Pc_pred_Pa", "error_pct", "abs_error_pct",
    ]
    points = pd.concat([frame.reindex(columns=selected) for frame in (pred01, pred07, pred08)], ignore_index=True)
    points.to_csv(args.output_dir / "all_models_point_predictions.csv", index=False, encoding="utf-8-sig")

    facility = (
        points.groupby(["model", "source"], dropna=False, sort=True)
        .apply(_metrics, include_groups=False)
        .reset_index()
    )
    database_total = (
        points.groupby(["model"], dropna=False, sort=True)
        .apply(_metrics, include_groups=False)
        .reset_index()
    )
    database_total.insert(1, "source", "DATABASE_TOTAL")
    facility = pd.concat([facility, database_total], ignore_index=True).sort_values(
        ["model", "source"], kind="stable"
    ).reset_index(drop=True)
    by_ld = (
        points.groupby(["model", "source", "geometry_id", "L_over_D"], dropna=False, sort=True)
        .apply(_metrics, include_groups=False)
        .reset_index()
    )
    marviken = points.loc[points["source"].eq("MARVIKEN")].copy()
    marviken["experiment_id"] = marviken["run_id"].astype(str).str.extract(r"^(Test\d+)", expand=False)
    marviken_test = (
        marviken.groupby(["model", "experiment_id", "geometry_id", "L_over_D"], dropna=False, sort=True)
        .apply(_metrics, include_groups=False)
        .reset_index()
    )
    facility.to_csv(args.output_dir / "facility_metrics.csv", index=False, encoding="utf-8-sig")
    by_ld.to_csv(args.output_dir / "ld_geometry_metrics.csv", index=False, encoding="utf-8-sig")
    marviken_test.to_csv(args.output_dir / "marviken_test_metrics.csv", index=False, encoding="utf-8-sig")

    original_columns = [column for column in data.columns if column != "input_row_id"]
    duplicates = data.loc[data.duplicated(original_columns, keep=False)].copy()
    duplicates.to_csv(args.output_dir / "exact_duplicate_input_rows_audit.csv", index=False, encoding="utf-8-sig")
    input_hash = hashlib.sha256(args.data_csv.read_bytes()).hexdigest()
    elapsed = time.perf_counter() - start
    _write_report(
        args.output_dir,
        args.data_csv,
        input_hash,
        points,
        facility,
        by_ld,
        marviken_test,
        int(data.duplicated(original_columns).sum()),
        elapsed,
    )
    print(f"WROTE {args.output_dir}", flush=True)


if __name__ == "__main__":
    main()
