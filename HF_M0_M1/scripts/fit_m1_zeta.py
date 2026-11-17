"""Fit one nonnegative M1 zeta_h for each experimental geometry."""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import math
from pathlib import Path

from scipy.optimize import minimize_scalar

try:
    from ._common import (
        HF1971M1Solver,
        PROJECT_ROOT,
        number,
        read_csv,
        solve_m1_row,
        truthy,
        write_csv,
    )
except ImportError:
    from _common import (
        HF1971M1Solver,
        PROJECT_ROOT,
        number,
        read_csv,
        solve_m1_row,
        truthy,
        write_csv,
    )


OUTPUT_FIELDS = [
    "geometry_id",
    "source",
    "n_fit",
    "zeta_h",
    "objective_mean_squared_relative_error",
    "search_upper_bound",
    "optimizer_success",
    "fit_status",
    "fit_flag",
]


def _objective(solver: HF1971M1Solver, rows: list[dict[str, str]], zeta: float) -> float:
    losses: list[float] = []
    try:
        for row in rows:
            experimental = number(row, "G_exp_kgm2s")
            if experimental is None or experimental <= 0:
                return 1e12
            result = solve_m1_row(solver, row, zeta)
            relative_error = (result.Gc - experimental) / experimental
            if not math.isfinite(relative_error):
                return 1e12
            losses.append(relative_error * relative_error)
    except (ValueError, RuntimeError, ArithmeticError, OverflowError):
        return 1e12
    return sum(losses) / len(losses) if losses else 1e12


def fit_geometry(
    solver: HF1971M1Solver, rows: list[dict[str, str]]
) -> tuple[float | None, float | None, float, bool, str]:
    if len(rows) < 2:
        return None, None, 10.0, False, "INSUFFICIENT_POINTS"
    upper = 10.0
    result = None
    while True:
        result = minimize_scalar(
            lambda value: _objective(solver, rows, float(value)),
            bounds=(0.0, upper),
            method="bounded",
            options={"xatol": 1e-6, "maxiter": 250},
        )
        if result.x < 0.99 * upper or upper >= 200.0:
            break
        upper = 50.0 if upper == 10.0 else 200.0
    if not result.success or not math.isfinite(result.fun) or result.fun >= 1e11:
        return None, None, upper, False, "OPTIMIZATION_FAILED"
    flag = "VERY_LARGE_ZETA" if result.x >= 50.0 else ""
    if result.x >= 0.99 * upper:
        flag = "OPTIMUM_AT_UPPER_BOUND" if not flag else flag + "; OPTIMUM_AT_UPPER_BOUND"
    return float(result.x), float(result.fun), upper, True, flag


def _fit_job(item: tuple[str, list[dict[str, str]]]) -> dict[str, object]:
    geometry_id, group = item
    solver = HF1971M1Solver()
    zeta, objective, upper, success, flag = fit_geometry(solver, group)
    return {
        "geometry_id": geometry_id,
        "source": group[0]["source"],
        "n_fit": len(group),
        "zeta_h": "" if zeta is None else zeta,
        "objective_mean_squared_relative_error": "" if objective is None else objective,
        "search_upper_bound": upper,
        "optimizer_success": str(success).upper(),
        "fit_status": "OK" if success else flag,
        "fit_flag": flag if success else "",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=PROJECT_ROOT / "results/M0_all_points.csv",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "results/M1_geometry_zeta.csv",
    )
    parser.add_argument(
        "--include-review",
        action="store_true",
        help="Include all liquid-applicable records, not only default-fit rows.",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=3,
        help="Number of geometry fits evaluated in parallel.",
    )
    args = parser.parse_args()

    rows = read_csv(args.input)
    selected: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        eligible = truthy(row.get("m1_applicable"))
        if not args.include_review:
            eligible = eligible and truthy(row.get("m1_fit_default"))
        eligible = eligible and row.get("M0_status", "").upper() == "OK"
        if eligible:
            selected.setdefault(row["geometry_id"], []).append(row)

    jobs = [(geometry_id, selected[geometry_id]) for geometry_id in sorted(selected)]
    workers = max(1, min(args.workers, len(jobs)))
    if workers == 1:
        output = [_fit_job(job) for job in jobs]
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            output = list(pool.map(_fit_job, jobs))
    write_csv(args.output, OUTPUT_FIELDS, output)
    print(f"wrote {len(output)} geometry fits to {args.output}")


if __name__ == "__main__":
    main()
