from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
import importlib.util
import math
import os
from pathlib import Path
import re
import sys
from typing import Any

import numpy as np
import pandas as pd


HF_ROOT = Path(r"D:\TRANSFORM_Codex\HF")
DATA_CSV = HF_ROOT / "paper_need" / "data" / "critical_flow_experimental_database.csv"
MODEL07_PATH = (
    HF_ROOT
    / "paper_need"
    / "code"
    / "07_henry1970_hydraulic_flash_onset_ponset095_rootfix"
    / "H_HYD_ZU_SEG_20261019"
    / "source"
    / "model.py"
)
MODEL08_PATH = (
    HF_ROOT
    / "paper_need"
    / "code"
    / "08_henry1970_hydraulic_flash_onset_time_response_ponset095_rootfix"
    / "N_change_time_stage2BER_global_quality_20261022"
    / "source"
    / "model_both_r.py"
)
OUTPUT_DIR = (
    Path(r"D:\TRANSFORM_Codex\TRANSFORM\outputs")
    / "marviken_onset_factor_sensitivity_20261027"
)

MOD07: Any = None
MOD08: Any = None


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def worker_init() -> None:
    global MOD07, MOD08
    sys.path.insert(0, str(HF_ROOT))
    pid = os.getpid()
    MOD07 = load_module(f"marviken_onset07_{pid}", MODEL07_PATH)
    MOD08 = load_module(f"marviken_onset08_{pid}", MODEL08_PATH)


def set_onset_factor(module: Any, factor: float) -> None:
    # nucleation_onset_pressure is imported through the nested frozen modules,
    # but the function retains the defining module's globals.
    module.nucleation_onset_pressure.__globals__["K_ONSET"] = float(factor)


def solve_one(payload: tuple[dict[str, Any], str, float, str]) -> dict[str, Any]:
    row, model_key, factor, k_mode = payload
    module = MOD07 if model_key == "07" else MOD08
    set_onset_factor(module, factor)
    k_entry = 0.04 if k_mode == "geometry_0.04" else float(row["K_entry"])
    common = dict(
        P0=float(row["P0_Pa"]),
        T0=float(row["T0_K"]),
        Pb=float(row["Pb_Pa"]),
        D=float(row["D_m"]),
        L_channel=float(row["L_m"]),
        L_hydraulic=float(row["L_m"]),
        epsilon=float(row["epsilon_m"]),
        K_entry=k_entry,
    )
    if model_key == "07":
        case = module.CaseInput(**common)
        solver = module.ZUSegSolver()
    else:
        case = module.ForwardCase(**common, friction_mode="COLEBROOK_FROM_EPSILON", f_D_fixed=None)
        solver = module.RationalDerivativeSolver(tau_star_s=0.0025, p=2.0)

    ponset = module.nucleation_onset_pressure(case.T0)
    lower = max(case.Pb * 1.000001, 701.0)
    upper = min(case.P0 * 0.999999, ponset * 0.999999)
    result = None
    attempts = 0
    for g0, pc_fraction in ((50000.0, 0.70), (30000.0, 0.82), (80000.0, 0.58), (120000.0, 0.90)):
        attempts += 1
        pc0 = lower + pc_fraction * (upper - lower) if lower < upper else max(lower, min(case.P0 * 0.8, ponset * 0.8))
        candidate = solver.solve(case, G_initial=g0, Pc_initial=pc0, variant="SEG")
        result = candidate
        if candidate.status.startswith("OK") and candidate.trial is not None:
            break

    assert result is not None
    if model_key == "07" and not (result.status.startswith("OK") and result.trial is not None):
        attempts += 1
        fallback = solver.solve_no_internal_flash(case, variant="SEG")
        if fallback.status.startswith("OK") and fallback.trial is not None:
            result = fallback

    trial = result.trial
    success = bool(result.status.startswith("OK") and trial is not None)
    out = {
        "geometry_id": row["geometry_id"],
        "run_id": row["run_id"],
        "test": re.match(r"(Test\d+)", str(row["run_id"])).group(1),
        "model": "07_no_time" if model_key == "07" else "08_2BR_p2_tau2.50ms",
        "onset_factor": factor,
        "K_mode": k_mode,
        "K_entry": k_entry,
        "G_exp_kgm2s": float(row["G_exp_kgm2s"]),
        "Ponset_Pa": ponset,
        "success": success,
        "status": result.status,
        "warning": result.warning,
        "attempts": attempts,
        "G_pred_kgm2s": math.nan,
        "error_pct": math.nan,
        "abs_error_pct": math.nan,
        "Pc_pred_Pa": math.nan,
        "l_n_raw_m": math.nan,
        "l_n_used_m": math.nan,
        "L_dev_m": math.nan,
    }
    if success:
        error = 100.0 * (trial.G / out["G_exp_kgm2s"] - 1.0)
        out.update(
            G_pred_kgm2s=float(trial.G),
            error_pct=error,
            abs_error_pct=abs(error),
            Pc_pred_Pa=float(trial.Pc),
            l_n_raw_m=float(trial.l_n_raw),
            l_n_used_m=float(trial.l_n_used),
            L_dev_m=float(trial.L_dev),
        )
    return out


def summarize(frame: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    rows = []
    for key, group in frame.groupby(by, dropna=False, sort=True):
        if not isinstance(key, tuple):
            key = (key,)
        valid = group[group["success"] & group["error_pct"].notna()]
        err = valid["error_pct"].to_numpy(float)
        statuses = valid["status"].astype(str)
        row = dict(zip(by, key))
        row.update(
            n_total=len(group),
            n_success=len(valid),
            MAPE_pct=float(np.mean(np.abs(err))) if len(err) else math.nan,
            Bias_pct=float(np.mean(err)) if len(err) else math.nan,
            RMSE_pct=float(np.sqrt(np.mean(err**2))) if len(err) else math.nan,
            Median_abs_error_pct=float(np.median(np.abs(err))) if len(err) else math.nan,
            n_internal=int(((statuses == "OK") | statuses.str.contains("OK_INTERNAL_FLASH")).sum()),
            n_outlet_or_no_internal=int(statuses.str.contains("OUTLET|NO_INTERNAL").sum()),
            n_lraw_negative=int((valid["l_n_raw_m"] < 0).sum()),
        )
        rows.append(row)
    return pd.DataFrame(rows)


def main() -> None:
    data = pd.read_csv(DATA_CSV)
    data = data[data["source"].eq("MARVIKEN")].copy()
    factors = (1.00, 0.98, 0.95)
    models = ("07", "08")
    k_modes = ("database_original", "geometry_0.04")
    payloads = [
        (row, model, factor, k_mode)
        for row in data.to_dict(orient="records")
        for k_mode in k_modes
        for model in models
        for factor in factors
    ]
    results = []
    workers = max(1, min(8, (os.cpu_count() or 2) - 1))
    with ProcessPoolExecutor(max_workers=workers, initializer=worker_init) as pool:
        for i, result in enumerate(pool.map(solve_one, payloads, chunksize=6), 1):
            results.append(result)
            if i % 500 == 0 or i == len(payloads):
                print(f"completed {i}/{len(payloads)}", flush=True)
    frame = pd.DataFrame(results)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    frame.to_csv(OUTPUT_DIR / "marviken_onset_factor_point_results.csv", index=False, encoding="utf-8-sig")
    summarize(frame, ["K_mode", "model", "onset_factor"]).to_csv(
        OUTPUT_DIR / "marviken_onset_factor_overall_summary.csv", index=False, encoding="utf-8-sig"
    )
    summarize(frame, ["K_mode", "model", "onset_factor", "geometry_id", "test"]).to_csv(
        OUTPUT_DIR / "marviken_onset_factor_by_test_summary.csv", index=False, encoding="utf-8-sig"
    )
    print(OUTPUT_DIR)


if __name__ == "__main__":
    main()
