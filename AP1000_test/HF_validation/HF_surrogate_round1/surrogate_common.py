"""Shared, fixed data transforms and metrics for the first-round surrogates."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from sklearn.preprocessing import StandardScaler


FEATURES = ("P0_Pa", "h0_J_kg", "D_m", "L_over_D", "K_entry")
OUTPUTS = ("Gc", "Pc")
PB_PA = 101325.0


def read_split(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    if not frame["solver_success"].astype(bool).all():
        raise ValueError(f"non-successful reference row in {path}")
    if frame["sample_id"].duplicated().any():
        raise ValueError(f"duplicate sample IDs in {path}")
    return frame


def inputs(frame: pd.DataFrame) -> np.ndarray:
    return frame.loc[:, FEATURES].to_numpy(dtype=np.float64)


def transformed_targets(frame: pd.DataFrame) -> np.ndarray:
    gc = frame["Gc_ref"].to_numpy(float)
    pc = frame["Pc_ref"].to_numpy(float)
    p0 = frame["P0_Pa"].to_numpy(float)
    if np.any(gc <= 0) or np.any((pc <= PB_PA) | (pc >= p0)):
        raise ValueError("reference targets violate physical bounds")
    ratio = np.clip((pc - PB_PA) / (p0 - PB_PA), 1e-12, 1 - 1e-12)
    return np.column_stack((np.log(gc), logit(ratio)))


def inverse_targets(transformed: np.ndarray, p0: np.ndarray) -> np.ndarray:
    z = np.asarray(transformed, dtype=float)
    pressure = np.asarray(p0, dtype=float).reshape(-1)
    if z.ndim == 1:
        z = z.reshape(1, -1)
    if z.shape[1] != 2:
        raise ValueError("expected two transformed outputs")
    return np.column_stack((np.exp(np.clip(z[:, 0], -20, 20)),
                            PB_PA + (pressure - PB_PA) * expit(z[:, 1])))


def inverse_one(transformed: np.ndarray, output: str, p0: np.ndarray) -> np.ndarray:
    z = np.asarray(transformed, dtype=float).reshape(-1)
    if output == "Gc":
        return np.exp(np.clip(z, -20, 20))
    if output == "Pc":
        pressure = np.asarray(p0, dtype=float).reshape(-1)
        return PB_PA + (pressure - PB_PA) * expit(z)
    raise ValueError(output)


def target_values(frame: pd.DataFrame, output: str) -> np.ndarray:
    return frame[f"{output}_ref"].to_numpy(float)


def fit_scalers(train: pd.DataFrame) -> tuple[StandardScaler, StandardScaler]:
    return StandardScaler().fit(inputs(train)), StandardScaler().fit(transformed_targets(train))


def metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    actual = np.asarray(actual, dtype=float).reshape(-1)
    predicted = np.asarray(predicted, dtype=float).reshape(-1)
    error = predicted / actual - 1.0
    absolute = np.abs(error)
    return {
        "MAPE_pct": float(100 * absolute.mean()),
        "bias_pct": float(100 * error.mean()),
        "RMSErel": float(np.sqrt(np.mean(error * error))),
        "P90_abs_rel_pct": float(100 * np.percentile(absolute, 90)),
        "P99_abs_rel_pct": float(100 * np.percentile(absolute, 99)),
        "max_abs_rel_pct": float(100 * absolute.max()),
    }


def scaler_arrays(scaler: StandardScaler) -> tuple[np.ndarray, np.ndarray]:
    return scaler.mean_.astype(float), scaler.scale_.astype(float)
