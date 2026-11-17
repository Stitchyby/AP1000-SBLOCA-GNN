"""Calibrate rational flash-development response on two Park tubes + Sozzi L/D=8.5."""

from __future__ import annotations

from dataclasses import asdict
import importlib.util
import json
import math
import os
from pathlib import Path
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar


WORK = Path(__file__).resolve().parent
CODE_ROOT = Path(r"D:\TRANSFORM_Codex\HF\paper_need\code\08_henry1970_hydraulic_flash_onset_time_response_ponset095_rootfix")
DATA_CSV = Path(r"D:\TRANSFORM_Codex\HF\paper_need\data\paper_critical_flow_experimental_database.csv")
MODEL_PATH = CODE_ROOT / "N_change_time_stage2BER_global_quality_20261022" / "source" / "model_both_r.py"
OUT = WORK / "outputs"
TRAIN_GROUPS = {
    "PARK_D3.4_L100": ("PARK", "PARK_D3.4_L100"),
    "PARK_D7.1_L100": ("PARK", "PARK_D7.1_L100"),
    "SOZZI_LD8.5": ("SOZZI_SUTHERLAND", "SOZZI_NOZZLE2_D12.7_LD8.5"),
}
L31_GROUP = ("LOFT_L3_1_FORMAL21", "L3_1_FORMAL21_D16p191_L54")
SUCCESS = {"OK_INTERNAL_FLASH", "OK_OUTLET_FLASH_FALLBACK", "OK_SINGLE_PHASE_NO_FLASH_FALLBACK"}
P_VALUES = tuple(range(1, 6))
COARSE_TAUS_MS = np.linspace(0.0, 10.0, 11)
WORKER_MODEL = None


def load_model():
    spec = importlib.util.spec_from_file_location("park_sozzi_rootfix_model", MODEL_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load model: {MODEL_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def worker_init() -> None:
    global WORKER_MODEL
    WORKER_MODEL = load_model()


def solve_task(task: tuple[dict, int, float, str]) -> dict:
    row, p, tau_ms, model_label = task
    return solve_record(row, WORKER_MODEL, p, tau_ms, model_label)


def select_rows(data: pd.DataFrame, groups: dict[str, tuple[str, str]]) -> pd.DataFrame:
    pieces = []
    for label, (source, geometry) in groups.items():
        part = data[data.source.eq(source) & data.geometry_id.eq(geometry)].copy()
        if part.empty:
            raise ValueError(f"No rows found for {label}: {source}/{geometry}")
        part["calibration_group"] = label
        pieces.append(part)
    frame = pd.concat(pieces, ignore_index=True)
    return frame


def solve_record(row: dict, model, p: int, tau_ms: float, model_label: str) -> dict:
    pb_value = row.get("Pb_Pa")
    pb = float(pb_value) if pd.notna(pb_value) else 101325.0
    case = model.ForwardCase(
        P0=float(row["P0_Pa"]), T0=float(row["T0_K"]), Pb=pb,
        D=float(row["D_m"]), L_channel=float(row["L_m"]), L_hydraulic=float(row["L_m"]),
        epsilon=float(row["epsilon_m"]), K_entry=float(row["K_entry"]),
        friction_mode="COLEBROOK_FROM_EPSILON", f_D_fixed=None,
    )
    solver = model.RationalDerivativeSolver(tau_star_s=tau_ms / 1000.0, p=float(p))
    ponset = model.nucleation_onset_pressure(case.T0)
    lower = max(case.Pb * 1.000001, 701.0)
    upper = min(case.P0 * 0.999999, ponset * 0.999999)
    attempts = []
    result = None
    # Same deterministic multi-start convention as the supplied database runner.
    for g0, fraction in ((50000.0, 0.70), (30000.0, 0.82), (80000.0, 0.58), (120000.0, 0.90)):
        pc0 = lower + fraction * (upper - lower) if lower < upper else max(lower, min(case.P0 * 0.8, ponset * 0.8))
        result = solver.solve(case, G_initial=g0, Pc_initial=pc0, variant="SEG")
        attempts.append(result.status)
        if result.status.startswith("OK") and result.trial is not None:
            break
    assert result is not None
    record = {
        "calibration_group": row.get("calibration_group", "L3-1 extrapolation"),
        "source": row["source"], "geometry_id": row["geometry_id"], "run_id": row["run_id"],
        "p": p, "tau_star_ms": tau_ms, "model": model_label,
        "Pb_used_Pa": pb,
        "Pb_basis": "DATABASE" if pd.notna(pb_value) else "ASSUMED_101325_PA_MISSING_DATABASE_PB",
        "status": result.status, "solve_attempts": len(attempts),
        "attempt_statuses": "|".join(attempts),
        "G_exp_kgm2s": float(row["G_exp_kgm2s"]),
        "G_pred_kgm2s": math.nan, "error_pct": math.nan,
    }
    if result.trial is not None:
        record["G_pred_kgm2s"] = float(result.trial.G)
        record["error_pct"] = 100.0 * (result.trial.G / record["G_exp_kgm2s"] - 1.0)
        record.update({f"trial_{k}": v for k, v in asdict(result.trial).items()})
    return record


def score(records: pd.DataFrame, expected: dict[str, int]) -> tuple[float, pd.DataFrame]:
    rows = []
    for group, n_expected in expected.items():
        subset = records[records.calibration_group.eq(group)]
        ok = subset.status.isin(SUCCESS) & subset.error_pct.notna()
        mape = float(subset.loc[ok, "error_pct"].abs().mean()) if int(ok.sum()) == n_expected else math.inf
        rows.append({"calibration_group": group, "n_total": len(subset), "n_success": int(ok.sum()), "MAPE_pct": mape})
    metrics = pd.DataFrame(rows)
    objective = float(metrics.MAPE_pct.mean()) if metrics.MAPE_pct.notna().all() and np.isfinite(metrics.MAPE_pct).all() else math.inf
    return objective, metrics


def evaluate(frame: pd.DataFrame, model, p: int, tau_ms: float, label: str) -> pd.DataFrame:
    tasks = [(row, p, float(tau_ms), label) for row in frame.to_dict("records")]
    if POOL is not None:
        return pd.DataFrame(POOL.map(solve_task, tasks, chunksize=1))
    return pd.DataFrame(solve_record(row, model, p, float(tau_ms), label) for row in frame.to_dict("records"))


POOL: ProcessPoolExecutor | None = None


def main() -> None:
    global POOL
    OUT.mkdir(parents=True, exist_ok=True)
    for path in (DATA_CSV, MODEL_PATH):
        if not path.is_file():
            raise FileNotFoundError(path)
    data = pd.read_csv(DATA_CSV)
    training = select_rows(data, TRAIN_GROUPS)
    extrapolation = select_rows(data, {"L3-1 extrapolation": L31_GROUP})
    expected = training.groupby("calibration_group").size().astype(int).to_dict()
    if expected != {"PARK_D3.4_L100": 21, "PARK_D7.1_L100": 19, "SOZZI_LD8.5": 7}:
        raise RuntimeError(f"Unexpected calibration group counts: {expected}")
    if len(extrapolation) != 21:
        raise RuntimeError(f"Expected 21 L3-1 extrapolation rows, got {len(extrapolation)}")

    model = load_model()
    POOL = ProcessPoolExecutor(max_workers=max(1, min(6, (os.cpu_count() or 2) - 1)), initializer=worker_init)
    scan_rows, cache = [], {}

    def run_candidate(p: int, tau_ms: float) -> tuple[float, pd.DataFrame]:
        key = (int(p), round(float(tau_ms), 9))
        if key not in cache:
            pts = evaluate(training, model, p, tau_ms, "Rational 2B-R; both terms")
            objective, group_metrics = score(pts, expected)
            cache[key] = (objective, pts, group_metrics)
            scan_rows.append({"p": p, "tau_star_ms": tau_ms, "objective_equal_group_MAPE_pct": objective,
                              "all_training_points_success": bool(np.isfinite(objective)),
                              **{f"MAPE_{r.calibration_group}_pct": r.MAPE_pct for r in group_metrics.itertuples()}})
            print(f"p={p} tau*={tau_ms:.4f} ms objective={objective:.5f}%", flush=True)
        objective, pts, metrics = cache[key]
        return objective, pts

    start = time.perf_counter()
    # Coarse scan over the manuscript range, followed by a bounded local refinement.
    for p in P_VALUES:
        for tau in COARSE_TAUS_MS:
            run_candidate(p, float(tau))
    coarse = pd.DataFrame(scan_rows)
    for p in P_VALUES:
        good = coarse[(coarse.p.eq(p)) & np.isfinite(coarse.objective_equal_group_MAPE_pct)]
        if good.empty:
            continue
        best_tau = float(good.loc[good.objective_equal_group_MAPE_pct.idxmin(), "tau_star_ms"])
        lo, hi = max(0.0, best_tau - 1.0), min(10.0, best_tau + 1.0)
        if hi - lo > 1e-10:
            opt = minimize_scalar(lambda tau: run_candidate(p, float(tau))[0], bounds=(lo, hi), method="bounded",
                                  options={"xatol": 0.01, "maxiter": 30})
            run_candidate(p, float(opt.x))

    scan = pd.DataFrame(scan_rows).sort_values(["p", "tau_star_ms"]).reset_index(drop=True)
    scan.to_csv(OUT / "calibration_parameter_scan.csv", index=False, encoding="utf-8-sig")
    valid = scan[np.isfinite(scan.objective_equal_group_MAPE_pct)]
    if valid.empty:
        raise RuntimeError("No parameter candidate solved every calibration point")
    best = valid.sort_values(["objective_equal_group_MAPE_pct", "p", "tau_star_ms"]).iloc[0]
    best_p, best_tau = int(best.p), float(best.tau_star_ms)
    train_points = cache[(best_p, round(best_tau, 9))][1]
    _, train_metrics = score(train_points, expected)

    # L3-1 is not used by the objective; evaluate it only after locking p and tau*.
    l31_points = evaluate(extrapolation, model, best_p, best_tau, "Rational 2B-R; both terms")
    l31_points["extrapolation_group"] = "L3-1"
    l31_ok = l31_points.status.isin(SUCCESS) & l31_points.error_pct.notna()
    l31_metrics = pd.DataFrame([{
        "dataset": "L3-1 extrapolation", "n_total": len(l31_points), "n_success": int(l31_ok.sum()),
        "success_rate_pct": 100.0 * float(l31_ok.mean()),
        "MAPE_pct": float(l31_points.loc[l31_ok, "error_pct"].abs().mean()) if l31_ok.any() else math.nan,
        "Bias_pct": float(l31_points.loc[l31_ok, "error_pct"].mean()) if l31_ok.any() else math.nan,
        "P90_abs_error_pct": float(l31_points.loc[l31_ok, "error_pct"].abs().quantile(.9)) if l31_ok.any() else math.nan,
    }])
    train_points.to_csv(OUT / "calibration_training_predictions.csv", index=False, encoding="utf-8-sig")
    l31_points.to_csv(OUT / "l3_1_extrapolation_predictions.csv", index=False, encoding="utf-8-sig")
    train_metrics.to_csv(OUT / "calibration_training_group_metrics.csv", index=False, encoding="utf-8-sig")
    l31_metrics.to_csv(OUT / "l3_1_extrapolation_metrics.csv", index=False, encoding="utf-8-sig")
    manifest = {
        "calibration_groups": {k: {"source": v[0], "geometry_id": v[1], "n": expected[k]} for k, v in TRAIN_GROUPS.items()},
        "extrapolation_group": {"source": L31_GROUP[0], "geometry_id": L31_GROUP[1], "n": len(extrapolation)},
        "parameter_bounds": {"p_integer": [1, 5], "tau_star_ms": [0.0, 10.0]},
        "objective": "arithmetic mean of the three group MAPE values; all points in all training groups must solve",
        "selected_p": best_p, "selected_tau_star_ms": best_tau,
        "selected_objective_equal_group_MAPE_pct": float(best.objective_equal_group_MAPE_pct),
        "selected_training_group_metrics": train_metrics.to_dict(orient="records"),
        "l3_1_extrapolation_metrics": l31_metrics.to_dict(orient="records"),
        "elapsed_s": time.perf_counter() - start,
        "data_csv": str(DATA_CSV), "model_source": str(MODEL_PATH),
        "park_missing_backpressure": "Use 101325 Pa where Pb_Pa is missing; output Pb_basis per row",
    }
    POOL.shutdown(wait=True)
    POOL = None
    (OUT / "calibration_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
