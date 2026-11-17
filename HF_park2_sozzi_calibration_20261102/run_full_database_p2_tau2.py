"""Evaluate the current database at fixed p=2 and a specified tau*."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
import math
import os
from pathlib import Path
import time

import numpy as np
import pandas as pd

import run_calibration as calibration


OUT = Path(__file__).resolve().parent / "outputs" / "full_database_p2_tau2ms_20261102"
PARK_SHORT = {"PARK_D3.4_L100", "PARK_D7.1_L100"}
SOZZI_SHORT = "SOZZI_NOZZLE2_D12.7_LD8.5"


def metrics(frame, level, label, **metadata):
    ok = frame.status.isin(calibration.SUCCESS) & np.isfinite(frame.error_pct)
    errors = frame.loc[ok, "error_pct"]
    return {
        "level": level, "label": label, **metadata,
        "n_total": len(frame), "n_success": int(ok.sum()),
        "n_failure": int((~ok).sum()),
        "MAPE_pct": float(errors.abs().mean()) if len(errors) else math.nan,
        "Bias_pct": float(errors.mean()) if len(errors) else math.nan,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tau-ms", type=float, default=2.0)
    parser.add_argument("--output-name", default=OUT.name)
    args = parser.parse_args()
    if not math.isfinite(args.tau_ms) or args.tau_ms < 0:
        parser.error("--tau-ms must be finite and nonnegative")
    if Path(args.output_name).name != args.output_name:
        parser.error("--output-name must be a single directory name")
    out = OUT.parent / args.output_name
    tau_ms = args.tau_ms
    started = time.perf_counter()
    digest = hashlib.sha256(calibration.DATA_CSV.read_bytes()).hexdigest()
    data = pd.read_csv(calibration.DATA_CSV)
    assert not data.duplicated(["source", "geometry_id", "run_id"]).any()
    assert len(data) == 574
    out.mkdir(parents=True, exist_ok=True)
    rows = data.to_dict("records")
    for row in rows:
        row["calibration_group"] = row["geometry_id"]
    records = []
    workers = max(1, min(6, (os.cpu_count() or 2) - 1))
    print(f"Starting {len(rows)} cases, p=2, tau*={tau_ms:.6g} ms, workers={workers}", flush=True)
    with ProcessPoolExecutor(max_workers=workers, initializer=calibration.worker_init) as pool:
        futures = {
            pool.submit(calibration.solve_task, (row, 2, tau_ms, "Rational 2B-R; both terms")): i
            for i, row in enumerate(rows)
        }
        for future in as_completed(futures):
            i = futures[future]
            try:
                record = future.result()
            except Exception as exc:
                record = {"status": "EXCEPTION", "exception": repr(exc),
                          "G_pred_kgm2s": math.nan, "error_pct": math.nan,
                          "p": 2, "tau_star_ms": tau_ms}
            records.append({"database_row_index": i, **record})
            if len(records) % 25 == 0 or len(records) == len(rows):
                failed = sum(r["status"] not in calibration.SUCCESS for r in records)
                print(f"Completed {len(records)}/{len(rows)}, failed={failed}, elapsed={time.perf_counter()-started:.1f}s", flush=True)
    predicted = pd.DataFrame(records).set_index("database_row_index").sort_index()
    assert list(predicted.index) == list(range(len(data)))
    for column in ("source", "geometry_id", "run_id", "G_exp_kgm2s"):
        if column in predicted:
            present = predicted[column].notna()
            assert (predicted.loc[present, column] == data.loc[present, column]).all()
    points = pd.concat([data, predicted.drop(columns=data.columns, errors="ignore")], axis=1)
    points.index.name = "database_row_index"
    points["absolute_error_pct"] = points.error_pct.abs()
    points["used_for_calibration"] = (
        (points.source.eq("PARK") & points.geometry_id.isin(PARK_SHORT))
        | (points.source.eq("SOZZI_SUTHERLAND") & points.geometry_id.eq(SOZZI_SHORT))
    )
    assert int(points.used_for_calibration.sum()) == 47
    summary = [metrics(points, "overall", "All database")]
    facilities = ["MARVIKEN", "LOFT_L3_1_FORMAL21", "PARK", "SOZZI_SUTHERLAND"]
    for facility in facilities:
        subset = points[points.source.eq(facility)]
        summary.append(metrics(subset, "facility", facility, source=facility))
    for facility in facilities:
        subset = points[points.source.eq(facility)]
        for ld, group in subset.groupby("L_over_D", sort=True):
            summary.append(metrics(group, "L_over_D", f"{facility}: L/D={ld:.9g}",
                                   source=facility, L_over_D=float(ld),
                                   geometry_id="|".join(sorted(group.geometry_id.unique()))))
    park_heldout = points[points.source.eq("PARK") & ~points.geometry_id.isin(PARK_SHORT)]
    sozzi_heldout = points[points.source.eq("SOZZI_SUTHERLAND") & ~points.geometry_id.eq(SOZZI_SHORT)]
    assert len(park_heldout) == 31 and len(sozzi_heldout) == 49
    summary.extend([
        metrics(park_heldout, "exclude_calibration_short", "PARK excluding L=100 mm", source="PARK"),
        metrics(sozzi_heldout, "exclude_calibration_short", "SOZZI excluding L/D=8.5", source="SOZZI_SUTHERLAND"),
    ])
    summary = pd.DataFrame(summary)
    ok = points.status.isin(calibration.SUCCESS) & np.isfinite(points.error_pct)
    np.testing.assert_allclose(points.loc[ok, "error_pct"],
                               100 * (points.loc[ok, "G_pred_kgm2s"] / points.loc[ok, "G_exp_kgm2s"] - 1),
                               rtol=1e-12, atol=1e-12)
    assert hashlib.sha256(calibration.DATA_CSV.read_bytes()).hexdigest() == digest
    points.to_csv(out / "predictions.csv", encoding="utf-8-sig")
    summary.to_csv(out / "metrics_summary.csv", index=False, encoding="utf-8-sig")
    points.loc[~ok].to_csv(out / "failed_cases.csv", encoding="utf-8-sig")
    manifest = {
        "p": 2, "tau_star_ms": tau_ms, "database": str(calibration.DATA_CSV),
        "database_sha256": digest, "model": str(calibration.MODEL_PATH),
        "model_sha256": hashlib.sha256(calibration.MODEL_PATH.read_bytes()).hexdigest(),
        "n_total": len(points), "n_success": int(ok.sum()), "n_failure": int((~ok).sum()),
        "MAPE": "mean(abs(100*(G_pred/G_exp-1))) over successful cases in displayed group",
        "Bias": "mean(100*(G_pred/G_exp-1)) over successful cases in displayed group",
        "aggregation": "Each case equal weight within displayed group; not equal facility weights",
        "backpressure": "Use database Pb; 101325 Pa where Pb missing, same as calibration",
        "solver": "SEG; COLEBROOK_FROM_EPSILON; same four deterministic starts as calibration",
        "elapsed_s": time.perf_counter() - started,
        "status_counts": points.status.value_counts().to_dict(),
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(summary.to_string(index=False), flush=True)
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    main()
