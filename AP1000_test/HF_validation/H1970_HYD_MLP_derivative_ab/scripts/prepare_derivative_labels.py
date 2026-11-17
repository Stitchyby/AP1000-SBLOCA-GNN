"""Create reliable derivative labels on existing H1 train/validation rows only."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import torch


ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(r"D:\TRANSFORM_Codex\HF\H1970_HYD_MLP")
DIAGNOSTIC_SCRIPTS = ROOT.parent / "H1970_HYD_MLP_solver_aware_diagnostic" / "scripts"
sys.path.insert(0, str(DIAGNOSTIC_SCRIPTS))
from phase1_diagnostics import run_reference  # noqa: E402

SEED = 20261018
TARGETS = {"train": 320, "validation": 80}
CANDIDATES = {"train": 416, "validation": 128}


def stratified_candidates(frame: pd.DataFrame, split: str, count: int) -> pd.DataFrame:
    """Cover pressure/subcooling bins without inventing new states."""
    eligible = frame[frame["DeltaT_sub_K"].between(3.0, 67.0)].copy()
    eligible["_pbin"] = pd.cut(
        eligible["P0_Pa"], [5e6, 8e6, 11e6, 14e6, 16.050001e6],
        include_lowest=True, labels=False,
    )
    eligible["_tbin"] = pd.cut(
        eligible["DeltaT_sub_K"], [3.0, 15.0, 35.0, 55.0, 67.0001],
        include_lowest=True, labels=False,
    )
    rng = np.random.default_rng(SEED + (0 if split == "train" else 1))
    pieces = []
    per_group = int(np.ceil(count / 16))
    for _, group in eligible.groupby(["_pbin", "_tbin"], observed=True):
        take = min(per_group, len(group))
        pieces.append(group.loc[rng.choice(group.index, take, replace=False)])
    selected = pd.concat(pieces).drop_duplicates("sample_id")
    if len(selected) < count:
        remaining = eligible[~eligible["sample_id"].isin(selected["sample_id"])]
        fill = remaining.loc[rng.choice(remaining.index, count - len(selected), replace=False)]
        selected = pd.concat([selected, fill])
    elif len(selected) > count:
        selected = selected.loc[rng.choice(selected.index, count, replace=False)]
    selected = selected.drop(columns=["_pbin", "_tbin"])
    selected["split"] = split
    selected["data_source"] = f"DERIVATIVE_{split.upper()}"
    return selected.sort_values("sample_id").reset_index(drop=True)


def main():
    checkpoint = torch.load(SOURCE / "models" / "mlp_h1_v1.pt", map_location="cpu", weights_only=True)
    sigma_p, sigma_h = checkpoint["input_scaler_scale"][:2]
    all_labels = []
    all_audits = []
    summary = {}
    for split in ("train", "validation"):
        frame = pd.read_csv(SOURCE / "data" / "core_v1" / f"{split}.csv", low_memory=False)
        candidates = stratified_candidates(frame, split, CANDIDATES[split])
        reference, audit = run_reference(candidates, sigma_p, sigma_h)
        merged = candidates.merge(reference, on=["sample_id", "data_source"], validate="one_to_one")
        valid = merged[merged["gradient_valid"]].copy()
        if len(valid) < TARGETS[split]:
            raise RuntimeError(f"{split}: only {len(valid)} reliable labels, need {TARGETS[split]}")
        chosen = valid.sort_values("sample_id").head(TARGETS[split]).copy()
        all_labels.append(chosen)
        audit["split"] = split
        all_audits.append(audit)
        summary[split] = {
            "candidates": int(len(candidates)),
            "reliable": int(len(valid)),
            "selected": int(len(chosen)),
            "reference_convergence_p95": float(chosen["gradient_convergence_relative"].quantile(0.95)),
        }
    data_dir = ROOT / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    labels = pd.concat(all_labels, ignore_index=True)
    labels.to_csv(data_dir / "derivative_labels.csv", index=False)
    pd.concat(all_audits, ignore_index=True).to_csv(data_dir / "derivative_step_audit.csv", index=False)
    (data_dir / "derivative_label_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
