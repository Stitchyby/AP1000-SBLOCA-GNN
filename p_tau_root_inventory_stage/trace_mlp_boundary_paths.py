"""Trace selected internal roots toward inlet/outlet boundary competitions.

The script first finds one-axis paths from existing internal-root samples to
inlet/outlet competition samples, holding the other five engineering inputs
fixed. It can then solve those paths with the versioned MLP reference solver.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
import importlib.util
import json
import math
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd


FEATURES = ("P0_Pa", "h0_J_kg", "D_m", "L_m", "K_entry", "epsilon_m")
LABELS = ("P0", "h0", "D", "L", "K_entry", "roughness")


def _features(frame: pd.DataFrame) -> np.ndarray:
    values = frame.loc[:, FEATURES].to_numpy(float)
    values[:, 2:4] = np.log(values[:, 2:4])
    lower = np.asarray([5.0e6, frame["h0_J_kg"].min(), math.log(0.0127), math.log(0.05), 0.0, 0.0])
    upper = np.asarray([16.0e6, frame["h0_J_kg"].max(), math.log(0.254), math.log(1.0), 2.0, 50e-6])
    return (values - lower) / (upper - lower)


def _candidate_set(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, str) or not value:
        return []
    return json.loads(value)


def _plan_paths(frame: pd.DataFrame, max_fixed_distance: float) -> pd.DataFrame:
    matrix = _features(frame)
    internal_rows = np.flatnonzero(
        pd.to_numeric(frame["candidate_internal_count"], errors="coerce").to_numpy() > 0
    )
    conflict_rows = np.flatnonzero(
        (pd.to_numeric(frame["candidate_inlet_count"], errors="coerce").to_numpy() > 0)
        & (pd.to_numeric(frame["candidate_outlet_count"], errors="coerce").to_numpy() > 0)
        & (pd.to_numeric(frame["candidate_internal_count"], errors="coerce").fillna(0).to_numpy() == 0)
    )
    records: list[dict[str, Any]] = []
    for target in conflict_rows:
        differences = np.abs(matrix[internal_rows] - matrix[target])
        options: list[tuple[float, int, int, float]] = []
        for axis in range(len(FEATURES)):
            other_distance = np.sqrt(
                np.sum(np.delete(differences, axis, axis=1) ** 2, axis=1)
            )
            anchor_position = int(np.argmin(other_distance))
            options.append(
                (
                    float(other_distance[anchor_position]),
                    axis,
                    int(internal_rows[anchor_position]),
                    float(differences[anchor_position, axis]),
                )
            )
        fixed_distance, axis, anchor, axis_distance = min(options)
        if fixed_distance <= max_fixed_distance:
            records.append(
                {
                    "target_row": int(target),
                    "target_proposal_index": int(frame.iloc[target]["proposal_index"]),
                    "anchor_row": anchor,
                    "anchor_proposal_index": int(frame.iloc[anchor]["proposal_index"]),
                    "vary_axis": axis,
                    "vary_name": LABELS[axis],
                    "fixed_other_normalized_distance": fixed_distance,
                    "vary_axis_normalized_distance": axis_distance,
                    "anchor_value": float(matrix[anchor, axis]),
                    "target_value": float(matrix[target, axis]),
                    "anchor_input": frame.iloc[anchor].loc[list(FEATURES)].to_dict(),
                    "target_input": frame.iloc[target].loc[list(FEATURES)].to_dict(),
                    "target_candidates": _candidate_set(frame.iloc[target]["branch_candidates_json"]),
                    "anchor_candidates": _candidate_set(frame.iloc[anchor]["branch_candidates_json"]),
                }
            )
    return pd.DataFrame.from_records(records)


def _load_reference(root: Path):
    reference_path = root / "reference" / "reference_time_response.py"
    spec = importlib.util.spec_from_file_location("mlp_reference_time_response", reference_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load reference solver at {reference_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.solve_reference_point


def _trial(solve, values: dict[str, float]) -> dict[str, Any]:
    result = solve(
        P0_Pa=values["P0_Pa"],
        h0_J_kg=values["h0_J_kg"],
        D_m=values["D_m"],
        L_m=values["L_m"],
        K_entry=values["K_entry"],
        epsilon_m=values["epsilon_m"],
    )
    return {
        **result,
        "candidates": json.loads(result.get("branch_candidates_json", "[]")),
    }


def _continuity_score(item: dict[str, Any], previous: dict[str, Any]) -> float:
    return (
        abs(math.log(float(item["G"]) / float(previous["G"])))
        + abs(math.log(float(item["Pc"]) / float(previous["Pc"])))
        + 2.0 * abs(float(item["u"]) - float(previous["u"]))
    )


def _select_path_candidate(
    candidates: list[dict[str, Any]], previous: dict[str, Any] | None
) -> tuple[dict[str, Any] | None, float | None]:
    internal = [item for item in candidates if item["regime"] == "INTERNAL_FLASH"]
    if internal:
        if previous is None:
            selected = max(internal, key=lambda item: float(item["G"]))
            return selected, None
        selected = min(internal, key=lambda item: _continuity_score(item, previous))
        return selected, _continuity_score(selected, previous)

    boundaries = [
        item for item in candidates
        if item["regime"] in {"INLET_FLASH_BOUNDARY", "OUTLET_FLASH"}
    ]
    if previous is None:
        return None, None
    if previous["regime"] == "INTERNAL_FLASH":
        preferred = "INLET_FLASH_BOUNDARY" if float(previous["u"]) <= 0.5 else "OUTLET_FLASH"
        eligible = [item for item in boundaries if item["regime"] == preferred]
    else:
        eligible = [item for item in boundaries if item["regime"] == previous["regime"]]
    if not eligible:
        return None, None
    selected = min(eligible, key=lambda item: _continuity_score(item, previous))
    return selected, _continuity_score(selected, previous)


def _trace_one(path: dict[str, Any], solve, steps: int) -> list[dict[str, Any]]:
    anchor = {key: float(value) for key, value in path["anchor_input"].items()}
    target = {key: float(value) for key, value in path["target_input"].items()}
    axis = FEATURES[int(path["vary_axis"])]
    # The path is one-dimensional: all target values are held fixed except the
    # selected axis, which is swept from the internal-root anchor to the target.
    start = dict(target)
    start[axis] = anchor[axis]
    samples: list[dict[str, Any]] = []
    previous = None
    anchor_roots = [
        item for item in path["anchor_candidates"] if item["regime"] == "INTERNAL_FLASH"
    ]
    anchor_root = max(anchor_roots, key=lambda item: float(item["G"])) if anchor_roots else None
    start_result = _trial(solve, start)
    start_root, start_score = _select_path_candidate(start_result["candidates"], anchor_root)
    start_has_internal = start_root is not None and start_root["regime"] == "INTERNAL_FLASH"
    previous = start_root if start_has_internal else None
    branch_active = start_has_internal
    for index, fraction in enumerate(np.linspace(0.0, 1.0, steps + 1)):
        values = dict(start)
        values[axis] = start[axis] + float(fraction) * (target[axis] - start[axis])
        try:
            result = start_result if index == 0 else _trial(solve, values)
            selected, continuity_score = (
                _select_path_candidate(result["candidates"], previous)
                if branch_active else (None, None)
            )
            internal = [c for c in result["candidates"] if c["regime"] == "INTERNAL_FLASH"]
            if selected is not None:
                previous = selected
            else:
                branch_active = False
            inlet = [item for item in result["candidates"] if item["regime"] == "INLET_FLASH_BOUNDARY"]
            outlet = [item for item in result["candidates"] if item["regime"] == "OUTLET_FLASH"]
            samples.append(
                {
                    "record_type": "COARSE_PATH_POINT",
                    "path_id": path["path_id"],
                    "path_index": index,
                    "fraction": float(fraction),
                    "varied_input": axis,
                    "varied_value": values[axis],
                    "solver_status": result.get("solver_status"),
                    "internal_count": len(internal),
                    "inlet_count": len(inlet),
                    "outlet_count": len(outlet),
                    "selected_regime": None if selected is None else selected["regime"],
                    "continuity_score_from_previous": continuity_score,
                    "tracked_G": None if selected is None else float(selected["G"]),
                    "tracked_Pc": None if selected is None else float(selected["Pc"]),
                    "tracked_u": None if selected is None else float(selected["u"]),
                    "inlet_G": None if not inlet else float(inlet[0]["G"]),
                    "inlet_Pc": None if not inlet else float(inlet[0]["Pc"]),
                    "outlet_G": None if not outlet else float(outlet[0]["G"]),
                    "outlet_Pc": None if not outlet else float(outlet[0]["Pc"]),
                    "pressure_residual_relative": result.get("pressure_residual_relative"),
                    "critical_residual_log": result.get("critical_residual_log"),
                    "start_has_internal_root": start_has_internal,
                    "start_connection_score": start_score,
                    "input_error": "",
                }
            )
        except Exception as exc:
            samples.append(
                {
                    "record_type": "COARSE_PATH_POINT",
                    "path_id": path["path_id"],
                    "path_index": index,
                    "fraction": float(fraction),
                    "varied_input": axis,
                    "varied_value": values[axis],
                    "solver_status": "PATH_POINT_FAILED",
                    "internal_count": 0,
                    "inlet_count": 0,
                    "outlet_count": 0,
                    "selected_regime": None,
                    "continuity_score_from_previous": None,
                    "tracked_G": None,
                    "tracked_Pc": None,
                    "tracked_u": None,
                    "inlet_G": None,
                    "inlet_Pc": None,
                    "outlet_G": None,
                    "outlet_Pc": None,
                    "pressure_residual_relative": None,
                    "critical_residual_log": None,
                    "start_has_internal_root": start_has_internal,
                    "start_connection_score": start_score,
                    "input_error": f"{type(exc).__name__}: {exc}",
                }
            )
    coarse = [row for row in samples if row["record_type"] == "COARSE_PATH_POINT"]
    if start_has_internal:
        for left, right in zip(coarse[:-1], coarse[1:]):
            if int(left["internal_count"]) == 0 or int(right["internal_count"]) > 0:
                continue
            low_fraction, high_fraction = float(left["fraction"]), float(right["fraction"])
            low_root = {
                "regime": "INTERNAL_FLASH",
                "G": float(left["tracked_G"]),
                "Pc": float(left["tracked_Pc"]),
                "u": float(left["tracked_u"]),
            }
            high_result = None
            for _ in range(12):
                fraction = 0.5 * (low_fraction + high_fraction)
                values = dict(start)
                values[axis] = start[axis] + fraction * (target[axis] - start[axis])
                try:
                    midpoint_result = _trial(solve, values)
                except Exception:
                    high_fraction = fraction
                    continue
                roots = [c for c in midpoint_result["candidates"] if c["regime"] == "INTERNAL_FLASH"]
                if roots:
                    low_root = min(roots, key=lambda item: _continuity_score(item, low_root))
                    low_fraction = fraction
                else:
                    high_fraction = fraction
                    high_result = midpoint_result
            if high_result is None:
                continue
            inlet = [c for c in high_result["candidates"] if c["regime"] == "INLET_FLASH_BOUNDARY"]
            outlet = [c for c in high_result["candidates"] if c["regime"] == "OUTLET_FLASH"]
            inlet_score = _continuity_score(inlet[0], low_root) if inlet else math.nan
            outlet_score = _continuity_score(outlet[0], low_root) if outlet else math.nan
            axial_side = "INLET_SIDE" if float(low_root["u"]) <= 0.5 else "OUTLET_SIDE"
            metric_side = (
                "INLET_SIDE" if inlet_score < outlet_score else "OUTLET_SIDE"
            ) if inlet and outlet else ("INLET_SIDE" if inlet else "OUTLET_SIDE" if outlet else "NONE")
            if not inlet or not outlet:
                connection = "ONLY_ONE_BOUNDARY_CANDIDATE"
            elif axial_side == metric_side:
                connection = f"{axial_side}_SUPPORTED"
            else:
                connection = "AXIAL_VS_VALUE_CONTINUITY_CONFLICT"
            samples.append(
                {
                    "record_type": "REFINED_ROOT_TERMINATION",
                    "path_id": path["path_id"],
                    "path_index": -1,
                    "fraction": high_fraction,
                    "varied_input": axis,
                    "varied_value": start[axis] + high_fraction * (target[axis] - start[axis]),
                    "solver_status": high_result.get("solver_status"),
                    "internal_count": 0,
                    "inlet_count": len(inlet),
                    "outlet_count": len(outlet),
                    "selected_regime": connection,
                    "continuity_score_from_previous": min(inlet_score, outlet_score),
                    "tracked_G": float(low_root["G"]),
                    "tracked_Pc": float(low_root["Pc"]),
                    "tracked_u": float(low_root["u"]),
                    "inlet_G": None if not inlet else float(inlet[0]["G"]),
                    "inlet_Pc": None if not inlet else float(inlet[0]["Pc"]),
                    "outlet_G": None if not outlet else float(outlet[0]["G"]),
                    "outlet_Pc": None if not outlet else float(outlet[0]["Pc"]),
                    "inlet_continuity_score": inlet_score,
                    "outlet_continuity_score": outlet_score,
                    "axial_side": axial_side,
                    "metric_side": metric_side,
                    "low_internal_fraction": low_fraction,
                    "high_no_internal_fraction": high_fraction,
                    "start_has_internal_root": start_has_internal,
                    "start_connection_score": start_score,
                    "input_error": "",
                }
            )
            break
    return samples


_WORKER_SOLVE = None


def _init_worker(mlp_root: str) -> None:
    global _WORKER_SOLVE
    _WORKER_SOLVE = _load_reference(Path(mlp_root))


def _trace_worker(task: tuple[dict[str, Any], int]) -> list[dict[str, Any]]:
    path, steps = task
    if _WORKER_SOLVE is None:
        raise RuntimeError("path worker was not initialized")
    return _trace_one(path, _WORKER_SOLVE, steps)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--attempts", type=Path, required=True)
    parser.add_argument("--mlp-root", type=Path, required=True)
    parser.add_argument("--max-fixed-distance", type=float, default=0.03)
    parser.add_argument("--max-paths", type=int, default=0, help="0 traces all eligible paths")
    parser.add_argument("--steps", type=int, default=16)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--plan-only", action="store_true")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    frame = pd.read_csv(args.attempts, low_memory=False)
    paths = _plan_paths(frame, args.max_fixed_distance)
    path_summary = {
        "database_rows": len(frame),
        "internal_root_rows": int(pd.to_numeric(frame["candidate_internal_count"], errors="coerce").gt(0).sum()),
        "inlet_outlet_competition_rows": int(
            (
                pd.to_numeric(frame["candidate_inlet_count"], errors="coerce").gt(0)
                & pd.to_numeric(frame["candidate_outlet_count"], errors="coerce").gt(0)
                & pd.to_numeric(frame["candidate_internal_count"], errors="coerce").fillna(0).eq(0)
            ).sum()
        ),
        "max_fixed_distance": args.max_fixed_distance,
        "eligible_one_axis_paths": len(paths),
        "eligible_by_axis": paths["vary_name"].value_counts().to_dict() if not paths.empty else {},
    }
    print(json.dumps(path_summary, indent=2, ensure_ascii=False))
    if args.plan_only:
        return

    if paths.empty:
        raise RuntimeError("No one-axis paths satisfy the fixed-other-input distance limit")
    if args.max_paths > 0 and len(paths) > args.max_paths:
        paths = paths.sort_values("fixed_other_normalized_distance").head(args.max_paths).copy()
    paths["path_id"] = np.arange(1, len(paths) + 1)
    traced: list[dict[str, Any]] = []
    tasks = [(path, args.steps) for path in paths.to_dict(orient="records")]
    with ProcessPoolExecutor(
        max_workers=max(1, args.workers),
        initializer=_init_worker,
        initargs=(str(args.mlp_root),),
    ) as pool:
        for path_samples in pool.map(_trace_worker, tasks, chunksize=1):
            traced.extend(path_samples)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    plan_out = paths.drop(columns=["anchor_input", "target_input", "target_candidates", "anchor_candidates"])
    plan_out.to_csv(args.output_dir / "one_axis_path_plan.csv", index=False)
    trace_out = pd.DataFrame.from_records(traced)
    trace_out.to_csv(args.output_dir / "one_axis_path_trace.csv", index=False)
    coarse_out = trace_out.loc[trace_out["record_type"].eq("COARSE_PATH_POINT")]
    endpoint_rows = coarse_out.sort_values("path_index").groupby("path_id", as_index=False).tail(1)
    endpoint_rows.to_csv(args.output_dir / "one_axis_path_endpoints.csv", index=False)
    trace_out.loc[trace_out["record_type"].eq("REFINED_ROOT_TERMINATION")].to_csv(
        args.output_dir / "refined_root_terminations.csv", index=False
    )
    (args.output_dir / "path_summary.json").write_text(
        json.dumps(
            {
                **path_summary,
                "traced_paths": len(paths),
                "steps_per_path": args.steps,
                "start_has_internal_root_paths": int(paths["path_id"].isin(
                    trace_out.loc[trace_out["path_index"].eq(0) & trace_out["start_has_internal_root"], "path_id"]
                ).sum()),
                "endpoint_regime_counts": endpoint_rows.loc[
                    endpoint_rows["start_has_internal_root"].eq(True), "selected_regime"
                ].value_counts(dropna=False).to_dict(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
