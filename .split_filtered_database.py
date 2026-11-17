from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pandas as pd


MLP = Path(r"D:\TRANSFORM_Codex\HF\p_tau_decide\MLP")
SPLITTER_PATH = MLP / "training" / "split_database.py"
DATABASE = MLP / "data" / "database_p2_tau2p00_d0p5_10inch_policy_v4_knn12_inlet_12000" / "database.csv"
OUTPUT = MLP / "data" / "splits_v4_knn12_inlet_12000"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing split directory: {OUTPUT}")
    spec = importlib.util.spec_from_file_location("existing_splitter", SPLITTER_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("could not load project split helpers")
    splitter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(splitter)

    frame = pd.read_csv(DATABASE, low_memory=False)
    if len(frame) != 12000 or not frame.proposal_index.is_unique:
        raise ValueError("expected 12000 rows with unique proposal_index")
    test = splitter._stratified_take(frame, 1800, "test")
    remaining = frame.drop(index=list(test))
    validation = splitter._stratified_take(remaining, 1800, "validation")
    frame["split"] = "train"
    frame.loc[list(validation), "split"] = "validation"
    frame.loc[list(test), "split"] = "test"
    counts = frame.split.value_counts().to_dict()
    if counts != {"train": 8400, "validation": 1800, "test": 1800}:
        raise RuntimeError(f"unexpected split counts: {counts}")

    OUTPUT.mkdir(parents=True)
    columns = [name for name in frame.columns if name != "split"]
    for name in ("train", "validation", "test"):
        frame.loc[frame.split.eq(name), columns].to_csv(
            OUTPUT / f"{name}.csv", index=False, encoding="utf-8-sig"
        )

    geometry = frame.sampling_category.eq(splitter.GEOMETRY_CATEGORY)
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
    manifest = frame[["proposal_index", "sampling_category", "regime", "split"]].copy()
    holdout_counts = {}
    for name, mask in holdouts.items():
        selected = test_mask & mask
        manifest[name] = selected
        frame.loc[selected, columns].to_csv(OUTPUT / f"{name}.csv", index=False, encoding="utf-8-sig")
        holdout_counts[name] = int(selected.sum())
    manifest.to_csv(OUTPUT / "split_manifest.csv", index=False, encoding="utf-8-sig")
    summary = {
        "seed": splitter.SEED,
        "source_database": str(DATABASE),
        "source_database_sha256": sha256(DATABASE),
        "counts": counts,
        "strategy": "same project 70/15/15 stratification by sampling_category x regime; filtered geometry count is accepted",
        "geometry_boundary_rows_after_filter": int(geometry.sum()),
        "holdout_counts": holdout_counts,
        "roughness_holdout_epsilon_over_D_ge": eps_threshold,
        "split_regime_counts": frame.groupby(["split", "regime"]).size().unstack(fill_value=0).to_dict(orient="index"),
    }
    (OUTPUT / "split_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
