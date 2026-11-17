"""Geometry-cell holdout evaluation for the first-round HF surrogates.

The ordinary round-one test is a random, within-domain interpolation test.  This
script adds a separate geometry extrapolation test.  D, L and K are binned into
fixed cells; whole cells, including every thermodynamic state in each cell, are
held out before fitting either surrogate.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from surrogate_common import FEATURES, inverse_one, metrics, read_split, target_values
from train_mlp import MLPPredictor, train_one
from train_rbf import basis, center_layout, fit_linear
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler


HERE = Path(__file__).resolve().parent
SEED = 20261010


def add_geometry_cells(frame: pd.DataFrame, bins: int = 4) -> pd.DataFrame:
    result = frame.copy()
    # L is reconstructed from the stored, physically consistent L/D and D.
    result["L_m_holdout"] = result["L_over_D"] * result["D_m"]
    for column in ("D_m", "L_m_holdout", "K_entry"):
        lo = float(result[column].min())
        hi = float(result[column].max())
        edges = np.linspace(lo, hi, bins + 1)
        result[f"{column}_bin"] = pd.cut(result[column], edges, labels=False,
                                          include_lowest=True).astype(int)
    result["geometry_cell"] = (
        result["D_m_bin"].astype(str) + "_" +
        result["L_m_holdout_bin"].astype(str) + "_" +
        result["K_entry_bin"].astype(str)
    )
    return result


def make_split(frame: pd.DataFrame, test_fraction: float) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    cells = np.array(sorted(frame["geometry_cell"].unique()))
    rng = np.random.default_rng(SEED)
    rng.shuffle(cells)
    n_test = max(1, int(round(len(cells) * test_fraction)))
    test_cells = set(cells[:n_test])
    test = frame[frame.geometry_cell.isin(test_cells)].copy()
    remaining = frame[~frame.geometry_cell.isin(test_cells)].copy()
    return remaining, test, {"all_cells": len(cells), "test_cells": sorted(test_cells),
                             "train_cells": sorted(set(cells[n_test:]))}


def fit_mlp(train: pd.DataFrame, validation: pd.DataFrame, output_dir: Path) -> MLPPredictor:
    artifact, result = train_one(train, validation, "joint", (64, 64), "tanh",
                                 SEED, 300, 512)
    model_path = output_dir / "mlp_joint_geometry_holdout.pt"
    torch.save(artifact, model_path)
    (output_dir / "mlp_training_summary.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8")
    return MLPPredictor(model_path)


def fit_rbf(train: pd.DataFrame, test: pd.DataFrame, output_dir: Path):
    # Same selected configuration as the first-round RBF: 512 centers, 2.8 width,
    # and 1e-6 ridge regularization.  Centers are fitted on training geometries only.
    x_scaler = StandardScaler().fit(train.loc[:, FEATURES])
    from surrogate_common import transformed_targets
    y_train = transformed_targets(train)
    y_scaler = StandardScaler().fit(y_train)
    x_train = x_scaler.transform(train.loc[:, FEATURES])
    x_test = x_scaler.transform(test.loc[:, FEATURES])
    centers, base_width = center_layout(x_train, min(512, len(train) - 1), SEED + 512)
    width = base_width * 2.8
    phi_train = basis(x_train, centers, width)
    phi_test = basis(x_test, centers, width)
    coefficients, phi_mean, intercept = fit_linear(phi_train, y_scaler.transform(y_train), 1e-6)
    transformed = (phi_test - phi_mean) @ coefficients + intercept
    predictions = {}
    for index, output in enumerate(("Gc", "Pc")):
        z = transformed[:, index] * y_scaler.scale_[index] + y_scaler.mean_[index]
        predictions[output] = inverse_one(z, output, test.P0_Pa.to_numpy(float))
    return predictions


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=HERE / "data" / "round1")
    parser.add_argument("--output-dir", type=Path, default=HERE / "geometry_holdout")
    parser.add_argument("--test-fraction", type=float, default=0.20)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    frame = pd.read_csv(args.data_dir / "database.csv")
    frame = add_geometry_cells(frame)
    geometry_train, geometry_test, geometry_meta = make_split(frame, args.test_fraction)
    train, validation = train_test_split(
        geometry_train, test_size=0.20, random_state=SEED,
        stratify=geometry_train["sampling_class"])
    for name, part in (("train", train), ("validation", validation), ("test", geometry_test)):
        part.to_csv(args.output_dir / f"{name}.csv", index=False)
    mlp = fit_mlp(train, validation, args.output_dir)
    mlp_prediction = mlp.predict(geometry_test)
    rbf_prediction = fit_rbf(train, geometry_test, args.output_dir)
    rows = []
    for method, prediction in (("MLP joint", mlp_prediction), ("RBF", rbf_prediction)):
        for output in ("Gc", "Pc"):
            actual = geometry_test[f"{output}_ref"].to_numpy(float)
            rows.append({"method": method, "output": output,
                         "n": len(actual), "geometry_cells_tested": geometry_test.geometry_cell.nunique(),
                         **metrics(actual, prediction[output])})
    summary = pd.DataFrame(rows)
    summary.to_csv(args.output_dir / "summary.csv", index=False)
    predictions = geometry_test[["sample_id", "geometry_cell", "P0_Pa", "h0_J_kg",
                                 "D_m", "L_over_D", "K_entry", "Gc_ref", "Pc_ref"]].copy()
    predictions["MLP_joint_Gc"] = mlp_prediction["Gc"]
    predictions["MLP_joint_Pc"] = mlp_prediction["Pc"]
    predictions["RBF_Gc"] = rbf_prediction["Gc"]
    predictions["RBF_Pc"] = rbf_prediction["Pc"]
    predictions.to_csv(args.output_dir / "predictions.csv", index=False)
    metadata = {"seed": SEED, "geometry_definition": "4x4x4 equal-width cells in D, L and K",
                "test_fraction_cells": args.test_fraction, "train_rows": len(train),
                "validation_rows": len(validation), "test_rows": len(geometry_test),
                "geometry": geometry_meta}
    (args.output_dir / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
