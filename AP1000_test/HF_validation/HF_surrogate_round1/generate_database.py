"""Build a reproducible Sobol database for the frozen liquid Hybrid Gc/Pc.

The first-round geometric bounds are an explicitly parametric offline envelope.
They are not asserted to be measured AP1000 break-channel dimensions.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
import csv
import hashlib
import json
import math
from pathlib import Path
import sys
import time

import numpy as np
from scipy.stats import qmc
from sklearn.model_selection import train_test_split
from iapws import IAPWS97
from iapws.iapws97 import _Region1, _TSat_P


HERE = Path(__file__).resolve().parent
HF_ROOT_DEFAULT = Path(r"D:\TRANSFORM_Codex\HF")
TRAJECTORY_DEFAULT = HERE / "data" / "ap1000_subcooled_trajectory.csv"
VERSION = "M2-HYB-1-2K4K-GCPC-20261009"
PB_PA = 101325.0
EPSILON_M = 25e-6
P_MIN_PA, P_MAX_PA = 5.0e6, 16.05e6
D_MIN_M, D_MAX_M = 0.0508, 0.1524
L_MIN_M, L_MAX_M = 0.1, 0.3
K_MIN, K_MAX = 0.04, 2.0
FIELDNAMES = [
    "sample_id", "split", "sampling_class", "reference_version", "P0_Pa", "h0_J_kg",
    "D_m", "L_over_D", "L_m", "K_entry", "epsilon_m", "Pb_Pa", "T0_K",
    "subcooling_K", "G_N20", "Pc_N20", "G_EHF_H1", "Pc_EHF_H1", "w_EHF",
    "Gc_ref", "Pc_ref", "solver_success", "failure", "N20_residual",
    "EHF_pressure_balance_residual_Pa", "EHF_root_count", "EHF_iterations",
    "EHF_zeta_h", "EHF_Re", "EHF_hydraulic_extrapolation", "N20_call_s",
    "EHF_call_s", "reference_call_s",
]

_N20 = None
_EHF = None
_HYDRAULIC = None
_OUTPUTS = None


def initialize_worker(hf_root: str) -> None:
    global _N20, _EHF, _HYDRAULIC, _OUTPUTS
    sys.path.insert(0, hf_root)
    from HF_M0_M1.scripts.patch_n20_marviken_unstable_k import N20Solver
    from HF_M0_M1.m2_ehf_h1.solver_ehf_h1 import (
        DarcyHydraulicModel, FastIAPWS97WaterProperties, M2EHFH1Solver,
    )
    from HF_M0_M1.baseline.solver_hf1971 import HF1971Config
    from reference_outputs import hybrid_critical_outputs

    config = HF1971Config(scan_points=60)
    _N20 = N20Solver(properties=FastIAPWS97WaterProperties(), config=config)
    _EHF = M2EHFH1Solver(config=config)
    _HYDRAULIC = DarcyHydraulicModel
    _OUTPUTS = hybrid_critical_outputs


def solve_candidate(row: dict[str, object]) -> dict[str, object]:
    output = {**row, "split": "", "reference_version": VERSION, "epsilon_m": EPSILON_M,
              "Pb_Pa": PB_PA, "solver_success": False, "failure": ""}
    p0 = float(row["P0_Pa"])
    h0 = float(row["h0_J_kg"])
    d = float(row["D_m"])
    length = float(row["L_m"])
    k = float(row["K_entry"])
    started = time.perf_counter()
    try:
        n_started = time.perf_counter()
        n20 = _N20.solve(p0, D=d, L=length, epsilon=EPSILON_M, K_entry=k, h0=h0)
        output["N20_call_s"] = time.perf_counter() - n_started
        e_started = time.perf_counter()
        ehf = _EHF.solve(
            p0, Pb=PB_PA, D=d,
            hydraulic_model=_HYDRAULIC(D=d, L=length, epsilon=EPSILON_M, K_entry=k),
            h0=h0,
        )
        output["EHF_call_s"] = time.perf_counter() - e_started
        targets = _OUTPUTS(ehf.Gc, ehf.Pt, n20.Gc, n20.Pt,
                           ehf.subcooling_K, p0, PB_PA)
        output.update({
            "T0_K": ehf.T0,
            "subcooling_K": ehf.subcooling_K,
            "G_N20": n20.Gc,
            "Pc_N20": n20.Pt,
            "G_EHF_H1": ehf.Gc,
            "Pc_EHF_H1": ehf.Pt,
            "w_EHF": float(targets["w_EHF"]),
            "Gc_ref": float(targets["Gc"]),
            "Pc_ref": float(targets["Pc"]),
            "solver_success": True,
            "N20_residual": n20.residual,
            "EHF_pressure_balance_residual_Pa": ehf.residual_pa,
            "EHF_root_count": ehf.root_count,
            "EHF_iterations": ehf.iterations,
            "EHF_zeta_h": ehf.zeta_h,
            "EHF_Re": ehf.Re,
            "EHF_hydraulic_extrapolation": ehf.hydraulic_extrapolation,
        })
    except Exception as exc:
        output["failure"] = f"{type(exc).__name__}: {exc}"
    output["reference_call_s"] = time.perf_counter() - started
    return output


def load_trajectory(path: Path) -> list[dict[str, float]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return [
            {"P0_Pa": float(row["P0_Pa"]), "h0_J_kg": float(row["h0_J_kg"])}
            for row in csv.DictReader(handle)
        ]


def geometry(unit: np.ndarray, edge: bool) -> tuple[float, float, float]:
    u_d, u_l, u_k = (float(v) for v in unit)
    if edge:
        # Keep the points inside the declared envelope while stressing both faces.
        u_d = 0.002 + 0.02 * u_d if u_d < 0.5 else 0.978 + 0.02 * (u_d - 0.5) * 2
        u_l = 0.002 + 0.02 * u_l if u_l < 0.5 else 0.978 + 0.02 * (u_l - 0.5) * 2
        u_k = 0.002 + 0.02 * u_k if u_k < 0.5 else 0.978 + 0.02 * (u_k - 0.5) * 2
    diameter = D_MIN_M + (D_MAX_M - D_MIN_M) * u_d
    length = L_MIN_M + (L_MAX_M - L_MIN_M) * u_l
    ld = length / diameter
    k = K_MIN + (K_MAX - K_MIN) * u_k
    return diameter, ld, k


def propose(unit: np.ndarray, sample_id: int, trajectory: list[dict[str, float]]) -> dict[str, object] | None:
    u = unit.astype(float)
    if u[0] < 0.45:
        category = "AP1000_CORRIDOR"
        anchor = trajectory[min(int(u[1] * len(trajectory)), len(trajectory) - 1)]
        p0 = anchor["P0_Pa"] + (u[2] - 0.5) * 0.4e6
        h0 = anchor["h0_J_kg"] + (u[3] - 0.5) * 40e3
        if not P_MIN_PA <= p0 <= P_MAX_PA:
            return None
        try:
            state = IAPWS97(P=p0 * 1e-6, h=h0 * 1e-3)
            subcooling = _TSat_P(p0 * 1e-6) - state.T
        except Exception:
            return None
        if not 0.1 < subcooling <= 90:
            return None
    else:
        p0 = P_MIN_PA + (P_MAX_PA - P_MIN_PA) * u[1]
        if u[0] < 0.65:
            category = "NEAR_SATURATION"
            subcooling = 0.1 + 1.9 * u[2]
        elif u[0] < 0.85:
            category = "HYBRID_TRANSITION"
            subcooling = 2.0 + 2.0 * u[2]
        elif u[0] < 0.95:
            category = "DEEP_SUBCOOLED"
            subcooling = 4.0 + 66.0 * u[2]
        else:
            category = "GEOMETRY_EDGE"
            subcooling = 0.1 + 69.9 * u[2]
        temperature = _TSat_P(p0 * 1e-6) - subcooling
        if temperature <= 273.16:
            return None
        h0 = float(_Region1(temperature, p0 * 1e-6)["h"]) * 1e3
    d, ld, k = geometry(u[4:7], category == "GEOMETRY_EDGE")
    return {
        "sample_id": f"S{sample_id:06d}",
        "sampling_class": category,
        "P0_Pa": p0,
        "h0_J_kg": h0,
        "D_m": d,
        "L_over_D": ld,
        "L_m": d * ld,
        "K_entry": k,
    }


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", type=int, default=12000)
    parser.add_argument("--batch-size", type=int, default=1024)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--seed", type=int, default=20261009)
    parser.add_argument("--hf-root", type=Path, default=HF_ROOT_DEFAULT)
    parser.add_argument("--trajectory", type=Path, default=TRAJECTORY_DEFAULT)
    parser.add_argument("--output-dir", type=Path, default=HERE / "data" / "round1")
    args = parser.parse_args()
    if args.target < 10:
        raise ValueError("target must be at least 10")
    if args.batch_size < 16 or args.batch_size & (args.batch_size - 1):
        raise ValueError("batch-size must be a power of two and at least 16")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    trajectory = load_trajectory(args.trajectory)
    engine = qmc.Sobol(d=7, scramble=True, seed=args.seed)
    attempts = []
    success_count = 0
    next_id = 0
    batch_index = 0
    started = time.perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers, initializer=initialize_worker,
                             initargs=(str(args.hf_root),)) as pool:
        while success_count < args.target:
            if next_id > args.target * 3:
                raise RuntimeError("too many failed or screened proposals")
            units = engine.random(args.batch_size)
            candidates = []
            for unit in units:
                next_id += 1
                candidate = propose(unit, next_id, trajectory)
                if candidate is not None:
                    candidates.append(candidate)
            batch = list(pool.map(solve_candidate, candidates, chunksize=16))
            attempts.extend(batch)
            success_count += sum(bool(row["solver_success"]) for row in batch)
            batch_index += 1
            print(f"batch={batch_index} proposed={next_id} solved={len(attempts)} "
                  f"valid={success_count} elapsed_s={time.perf_counter()-started:.1f}", flush=True)
            write_csv(args.output_dir / "attempts_checkpoint.csv", attempts)

    # Keep the earliest valid Sobol points. The split is fixed before any model fitting.
    valid = [row for row in attempts if row["solver_success"]][:args.target]
    indices = np.arange(len(valid))
    categories = [row["sampling_class"] for row in valid]
    first_stratify = categories if min(Counter(categories).values()) >= 2 else None
    train, holdout = train_test_split(indices, test_size=0.30, stratify=first_stratify,
                                     random_state=args.seed)
    holdout_categories = [categories[i] for i in holdout]
    second_stratify = (holdout_categories if min(Counter(holdout_categories).values()) >= 2
                       else None)
    validation, test = train_test_split(holdout, test_size=0.50,
                                        stratify=second_stratify, random_state=args.seed + 1)
    split_by_id = {int(i): "train" for i in train}
    split_by_id.update({int(i): "validation" for i in validation})
    split_by_id.update({int(i): "test" for i in test})
    for i, row in enumerate(valid):
        row["split"] = split_by_id[i]
    for name in ("train", "validation", "test"):
        write_csv(args.output_dir / f"{name}.csv", [row for row in valid if row["split"] == name])
    write_csv(args.output_dir / "database.csv", valid)
    write_csv(args.output_dir / "all_attempts.csv", attempts)
    (args.output_dir / "attempts_checkpoint.csv").unlink(missing_ok=True)

    package = args.hf_root / "HF_M0_M1"
    tracked = [
        package / "m2_hyb_1/model_hybrid.py",
        package / "m2_ehf_h1/model_ehf_h1.py",
        package / "m2_ehf_h1/solver_ehf_h1.py",
        package / "scripts/patch_n20_marviken_unstable_k.py",
        package / "m2_h1/friction.py",
        HERE / "reference_outputs.py",
        args.trajectory,
    ]
    metadata = {
        "version": VERSION,
        "created_utc": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        "sampling": "scrambled Sobol d=7; 45% AP1000 corridor, 20% near saturation, "
                    "20% hybrid transition, 10% deep subcooled, 5% geometry edge",
        "seed": args.seed,
        "target_valid": args.target,
        "valid": len(valid),
        "attempts": len(attempts),
        "failed": len(attempts) - sum(bool(row["solver_success"]) for row in attempts),
        "split_counts": {name: sum(row["split"] == name for row in valid)
                         for name in ("train", "validation", "test")},
        "domain": {"P0_Pa": [P_MIN_PA, P_MAX_PA], "D_m": [D_MIN_M, D_MAX_M],
                   "L_m": [L_MIN_M, L_MAX_M], "K_entry": [K_MIN, K_MAX],
                   "epsilon_m_fixed": EPSILON_M, "Pb_Pa_fixed": PB_PA},
        "geometry_status": "D=2_to_6_inch; L=0.1_to_0.3_m_user_estimate; "
                           "epsilon=25_um_user_value; K=0.04_to_2_parametric_not_selected_hardware_value",
        "feature_policy": ["P0_Pa", "h0_J_kg", "D_m", "L_over_D", "K_entry"],
        "hashes": {str(path): sha256(path) for path in tracked},
        "elapsed_s": time.perf_counter() - started,
    }
    (args.output_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(json.dumps({k: metadata[k] for k in ("valid", "attempts", "failed", "split_counts", "elapsed_s")}, indent=2))


if __name__ == "__main__":
    main()
