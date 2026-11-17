"""Reusable train-only, per-node standardization helpers for GNN V0."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np


EPSILON = 1e-8


def fit_node_zscore(window_root: Path, case_ids: list[str]) -> dict:
    """Fit population mean/std per node over all training windows and time points."""
    count = 0
    mean: np.ndarray | None = None
    m2: np.ndarray | None = None
    for case_id in case_ids:
        with np.load(window_root / "cases" / f"{case_id}.npz", allow_pickle=False) as archive:
            x = archive["x_raw"].astype(np.float64, copy=False)
        batch_count = x.shape[0] * x.shape[2]
        batch_mean = x.mean(axis=(0, 2))
        batch_m2 = np.square(x - batch_mean[None, :, None]).sum(axis=(0, 2))
        if mean is None:
            count = batch_count
            mean = batch_mean
            m2 = batch_m2
            continue
        delta = batch_mean - mean
        combined = count + batch_count
        m2 = m2 + batch_m2 + np.square(delta) * count * batch_count / combined
        mean = mean + delta * batch_count / combined
        count = combined
    if mean is None or m2 is None or count == 0:
        raise ValueError("Cannot fit a scaler without training cases")
    std = np.sqrt(m2 / count)
    scale = np.where(std < EPSILON, 1.0, std)
    return {
        "observation_count_per_node": int(count),
        "mean": mean.tolist(),
        "population_std": std.tolist(),
        "scale": scale.tolist(),
        "constant_node_mask": (std < EPSILON).tolist(),
    }


def apply_node_zscore(x_raw: np.ndarray, scaler: dict) -> np.ndarray:
    """Apply one fitted scaler to an array laid out as [window,node,time]."""
    mean = np.asarray(scaler["mean"], dtype=np.float32)[None, :, None]
    scale = np.asarray(scaler["scale"], dtype=np.float32)[None, :, None]
    return (np.asarray(x_raw, dtype=np.float32) - mean) / scale


def load_scaler(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
