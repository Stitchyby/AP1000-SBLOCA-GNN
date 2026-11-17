"""Create deterministic, stratified 70/15/15 splits for a prepared database."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


SEED = 20261101
ID = "proposal_index"
GEOMETRY_CATEGORY = "GEOMETRY_PARAMETER_BOUNDARY"


def _hash(value: object, salt: str) -> str:
    return hashlib.sha256(f"{SEED}|{salt}|{value}".encode()).hexdigest()


def _allocate(sizes: dict[tuple[str, str], int], total: int, salt: str):
    size_sum = sum(sizes.values())
    raw = {key: total * size / size_sum for key, size in sizes.items()}
    result = {key: min(size, int(np.floor(raw[key]))) for key, size in sizes.items()}
    left = total - sum(result.values())
    order = sorted(sizes, key=lambda key: (-(raw[key] - np.floor(raw[key])), _hash(key, salt)))
    while left:
        for key in order:
            if result[key] < sizes[key]:
                result[key] += 1
                left -= 1
                if not left:
                    break
    return result


def _take(frame: pd.DataFrame, total: int, salt: str) -> set[int]:
    grouped = frame.groupby(["sampling_category", "regime"], sort=True)
    sizes = {tuple(key): len(group) for key, group in grouped}
    allocation = _allocate(sizes, total, salt)
    chosen: set[int] = set()
    for key, group in grouped:
        ranked = sorted(group.index, key=lambda index: _hash(frame.at[index, ID], salt))
        chosen.update(ranked[:allocation[tuple(key)]])
    if len(chosen) != total:
        raise RuntimeError(f"split allocation returned {len(chosen)} rows, expected {total}")
    return chosen


def split_database(database: Path, output: Path):
    frame = pd.read_csv(database, low_memory=False)
    if len(frame) != 12000 or not frame[ID].is_unique:
        raise ValueError("expected 12000 rows with unique proposal_index")
    test = _take(frame, 1800, "test")
    validation = _take(frame.drop(index=list(test)), 1800, "validation")
    frame["split"] = "train"
    frame.loc[list(validation), "split"] = "validation"
    frame.loc[list(test), "split"] = "test"
    counts = frame.split.value_counts().to_dict()
    if counts != {"train": 8400, "validation": 1800, "test": 1800}:
        raise RuntimeError(f"unexpected split sizes: {counts}")

    output.mkdir(parents=True, exist_ok=True)
    columns = [column for column in frame.columns if column != "split"]
    for name in ("train", "validation", "test"):
        frame.loc[frame.split.eq(name), columns].to_csv(
            output / f"{name}.csv", index=False, encoding="utf-8-sig"
        )

    geometry = frame.sampling_category.eq(GEOMETRY_CATEGORY)
    eps_threshold = float(frame.epsilon_over_D.quantile(0.99))
    test_mask = frame.split.eq("test")
    holdouts = {
        "geometry_boundary_holdout": geometry,
        "roughness_holdout": frame.epsilon_over_D.ge(eps_threshold),
        "near_saturation_holdout": frame.DeltaT_sub_K.le(0.05),
        "ap1000_corridor_holdout": frame.sampling_category.eq("AP1000_CORRIDOR"),
        "low_confidence_branch_holdout": frame.branch_selection_confidence.eq("LOW"),
        "inlet_branch_holdout": frame.regime.eq("INLET_FLASH_BOUNDARY"),
        "internal_branch_holdout": frame.regime.eq("INTERNAL_FLASH"),
        "outlet_branch_holdout": frame.regime.eq("OUTLET_FLASH"),
    }
    manifest = frame[[ID, "sampling_category", "regime", "split"]].copy()
    holdout_counts = {}
    for name, mask in holdouts.items():
        selected = test_mask & mask
        manifest[name] = selected
        frame.loc[selected, columns].to_csv(
            output / f"{name}.csv", index=False, encoding="utf-8-sig"
        )
        holdout_counts[name] = int(selected.sum())
    manifest.to_csv(output / "split_manifest.csv", index=False, encoding="utf-8-sig")
    summary = {
        "seed": SEED,
        "database": str(database.resolve()),
        "counts": counts,
        "geometry_boundary_rows": int(geometry.sum()),
        "strategy": "stratified by sampling_category x regime; test and validation selected with fixed SHA-256 ranking",
        "holdout_counts": holdout_counts,
    }
    (output / "split_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(split_database(args.database, args.output), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
