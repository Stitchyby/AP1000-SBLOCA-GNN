"""Remove the agreed 18 Test 19 points from two canonical CSV files safely."""

from __future__ import annotations

from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil

import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal


DATABASE = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\data"
    r"\paper_critical_flow_experimental_database.csv"
)
PREDICTIONS = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\result\reprediction_20261028_tau2p25"
    r"\01_henry1970_original_predictions.csv"
)
EXCLUSION_LIST = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\result"
    r"\full_database_validation_p3_tau1p79_20261030\four_model_figures"
    r"\test19_excluded_points_18.csv"
)
METRICS_OUTPUT = PREDICTIONS.parent / "original_henry_marviken_metrics_after_test19_exclusion.csv"
AUDIT_OUTPUT = PREDICTIONS.parent / "test19_18_point_exclusion_audit.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def metrics(frame: pd.DataFrame) -> dict[str, float | int]:
    marviken = frame.loc[frame["source"].eq("MARVIKEN")].copy()
    if "success" in marviken and not marviken["success"].astype(bool).all():
        failed = marviken.loc[~marviken["success"].astype(bool), "run_id"].tolist()
        raise RuntimeError(f"Original Henry has unsuccessful Marviken rows: {failed[:5]}")
    recomputed = 100.0 * (
        marviken["G_pred_kgm2s"].astype(float)
        / marviken["G_exp_kgm2s"].astype(float)
        - 1.0
    )
    if "error_pct" in marviken:
        maximum_difference = float(
            np.max(np.abs(recomputed.to_numpy() - marviken["error_pct"].to_numpy(float)))
        )
        if maximum_difference > 1e-8:
            raise RuntimeError(
                f"Stored original-Henry error differs from recomputation: {maximum_difference}"
            )
    return {
        "n": int(len(marviken)),
        "MAPE_pct": float(np.mean(np.abs(recomputed))),
        "Bias_pct": float(np.mean(recomputed)),
    }


def validated_filter(
    frame: pd.DataFrame,
    ids: set[str],
    *,
    label: str,
) -> pd.DataFrame:
    if "run_id" not in frame or "source" not in frame:
        raise RuntimeError(f"{label} is missing run_id or source")
    if frame["run_id"].duplicated().any():
        raise RuntimeError(f"{label} contains duplicate run_id values")
    matches = frame.loc[frame["run_id"].isin(ids)].copy()
    if len(matches) != 18 or set(matches["run_id"].astype(str)) != ids:
        missing = sorted(ids - set(matches["run_id"].astype(str)))
        raise RuntimeError(f"{label} exclusion mismatch: n={len(matches)}, missing={missing}")
    if not matches["source"].eq("MARVIKEN").all():
        raise RuntimeError(f"{label} exclusion contains a non-Marviken row")
    if not matches["run_id"].str.startswith("Test19_").all():
        raise RuntimeError(f"{label} exclusion contains a non-Test19 row")
    filtered = frame.loc[~frame["run_id"].isin(ids)].copy().reset_index(drop=True)
    if len(filtered) != len(frame) - 18:
        raise RuntimeError(f"{label} row count did not decrease by 18")
    if filtered["run_id"].isin(ids).any():
        raise RuntimeError(f"{label} still contains excluded IDs")
    return filtered


def atomic_write_with_backup(
    path: Path,
    original: pd.DataFrame,
    filtered: pd.DataFrame,
    timestamp: str,
) -> Path:
    backup = path.with_name(f"{path.stem}.backup_before_test19_exclusion_{timestamp}{path.suffix}")
    if backup.exists():
        raise RuntimeError(f"Backup already exists: {backup}")
    shutil.copy2(path, backup)
    if sha256(path) != sha256(backup):
        raise RuntimeError(f"Backup hash mismatch for {path}")

    temporary = path.with_name(f".{path.name}.test19_filter_tmp")
    filtered.to_csv(temporary, index=False, encoding="utf-8")
    reloaded = pd.read_csv(temporary)
    assert_frame_equal(
        filtered,
        reloaded,
        check_dtype=False,
        check_exact=False,
        rtol=1e-12,
        atol=1e-12,
    )
    # On this Windows volume, replacing an existing file by rename can be
    # denied even when the file is writable.  Copy the already validated
    # temporary file over the destination, then remove the temporary file.
    shutil.copyfile(temporary, path)
    temporary.unlink()

    saved = pd.read_csv(path)
    assert_frame_equal(
        filtered,
        saved,
        check_dtype=False,
        check_exact=False,
        rtol=1e-12,
        atol=1e-12,
    )
    if len(original) - len(saved) != 18:
        raise RuntimeError(f"Saved row count is incorrect for {path}")
    return backup


def main() -> None:
    exclusions = pd.read_csv(EXCLUSION_LIST)
    ids = set(exclusions["run_id"].astype(str))
    if len(exclusions) != 18 or len(ids) != 18:
        raise RuntimeError("Exclusion list must contain exactly 18 unique run_id values")

    database_before = pd.read_csv(DATABASE)
    predictions_before = pd.read_csv(PREDICTIONS)
    metrics_before = metrics(predictions_before)

    database_after = validated_filter(database_before, ids, label="experimental database")
    predictions_after = validated_filter(predictions_before, ids, label="original Henry predictions")
    if set(database_after["run_id"].astype(str)) != set(predictions_after["run_id"].astype(str)):
        raise RuntimeError("Database and original-Henry run_id sets differ after filtering")
    metrics_after = metrics(predictions_after)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    database_hash_before = sha256(DATABASE)
    predictions_hash_before = sha256(PREDICTIONS)
    database_backup = atomic_write_with_backup(
        DATABASE, database_before, database_after, timestamp
    )
    predictions_backup = atomic_write_with_backup(
        PREDICTIONS, predictions_before, predictions_after, timestamp
    )

    metrics_table = pd.DataFrame(
        [
            {"scope": "BEFORE_EXCLUSION", **metrics_before},
            {"scope": "AFTER_EXCLUSION", **metrics_after},
        ]
    )
    metrics_table.to_csv(METRICS_OUTPUT, index=False, encoding="utf-8-sig")

    audit = {
        "operation": "remove 18 agreed Test19 rows",
        "timestamp_local": timestamp,
        "exclusion_list": str(EXCLUSION_LIST),
        "excluded_run_ids": sorted(ids),
        "database": {
            "path": str(DATABASE),
            "backup": str(database_backup),
            "rows_before": int(len(database_before)),
            "rows_after": int(len(database_after)),
            "marviken_rows_before": int(database_before["source"].eq("MARVIKEN").sum()),
            "marviken_rows_after": int(database_after["source"].eq("MARVIKEN").sum()),
            "sha256_before": database_hash_before,
            "sha256_after": sha256(DATABASE),
        },
        "original_henry_predictions": {
            "path": str(PREDICTIONS),
            "backup": str(predictions_backup),
            "rows_before": int(len(predictions_before)),
            "rows_after": int(len(predictions_after)),
            "marviken_rows_before": int(predictions_before["source"].eq("MARVIKEN").sum()),
            "marviken_rows_after": int(predictions_after["source"].eq("MARVIKEN").sum()),
            "sha256_before": predictions_hash_before,
            "sha256_after": sha256(PREDICTIONS),
        },
        "metrics_before": metrics_before,
        "metrics_after": metrics_after,
        "error_definition": "100*(G_pred/G_exp-1)",
        "input_row_id_policy": "preserved; not renumbered",
    }
    AUDIT_OUTPUT.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")

    print(metrics_table.to_string(index=False))
    print(json.dumps(audit, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
