"""Train regularized Gaussian RBF surrogates for Gc and Pc independently."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.linalg import solve
from scipy.spatial.distance import cdist
from sklearn.cluster import MiniBatchKMeans
from threadpoolctl import threadpool_limits

from surrogate_common import (
    FEATURES, fit_scalers, inputs, inverse_one, metrics, read_split,
    scaler_arrays, target_values, transformed_targets,
)


HERE = Path(__file__).resolve().parent


def basis(x: np.ndarray, centers: np.ndarray, width: float) -> np.ndarray:
    squared = cdist(x, centers, metric="sqeuclidean")
    return np.exp(-squared / (2.0 * width * width))


def center_layout(x: np.ndarray, count: int, seed: int) -> tuple[np.ndarray, float]:
    fit = MiniBatchKMeans(n_clusters=count, random_state=seed, batch_size=1024,
                          n_init=3, max_iter=120, reassignment_ratio=0.005).fit(x)
    centers = fit.cluster_centers_.astype(float)
    distances = cdist(centers, centers)
    np.fill_diagonal(distances, np.inf)
    nearest = np.min(distances, axis=1)
    median_nearest = float(np.median(nearest))
    if not np.isfinite(median_nearest) or median_nearest <= 0:
        raise RuntimeError("degenerate RBF centers")
    return centers, median_nearest


def fit_linear(phi: np.ndarray, y: np.ndarray, alpha: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    phi_mean = phi.mean(axis=0)
    phi_centered = phi - phi_mean
    y_intercept = y.mean(axis=0)
    centered_y = y - y_intercept
    gram = phi_centered.T @ phi_centered / len(phi)
    gram.flat[:: len(gram) + 1] += alpha
    rhs = phi_centered.T @ centered_y / len(phi)
    coefficients = solve(gram, rhs, assume_a="pos", check_finite=False)
    return coefficients, phi_mean, y_intercept


def predict_scaled(phi: np.ndarray, coefficients: np.ndarray,
                   phi_mean: np.ndarray, intercept: np.ndarray) -> np.ndarray:
    return (phi - phi_mean) @ coefficients + intercept


def predict_file(path: Path, frame: pd.DataFrame) -> np.ndarray:
    model = np.load(path)
    x = (inputs(frame) - model["x_mean"]) / model["x_scale"]
    phi = basis(x, model["centers"], float(model["width"]))
    y_scaled = predict_scaled(phi, model["coefficients"], model["phi_mean"], model["intercept"])
    y_transformed = y_scaled.reshape(-1) * float(model["y_scale"]) + float(model["y_mean"])
    return inverse_one(y_transformed, str(model["output"]), frame["P0_Pa"].to_numpy(float))


def parameter_count(path: Path) -> int:
    model = np.load(path)
    keys = ("centers", "coefficients", "phi_mean", "intercept", "x_mean", "x_scale", "y_mean", "y_scale", "width")
    return int(sum(model[key].size for key in keys))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=HERE / "data" / "round1")
    parser.add_argument("--output-dir", type=Path, default=HERE / "models" / "rbf")
    parser.add_argument("--seed", type=int, default=20261009)
    parser.add_argument("--centers", type=int, nargs="+", default=[128, 256, 512])
    parser.add_argument("--width-scales", type=float, nargs="+", default=[0.7, 1.4, 2.8])
    parser.add_argument("--alphas", type=float, nargs="+", default=[1e-6, 1e-4, 1e-2])
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    train = read_split(args.data_dir / "train.csv")
    validation = read_split(args.data_dir / "validation.csv")
    if set(train["sample_id"]) & set(validation["sample_id"]):
        raise RuntimeError("train and validation overlap")
    x_scaler, y_scaler = fit_scalers(train)
    x_train = x_scaler.transform(inputs(train))
    x_val = x_scaler.transform(inputs(validation))
    y_train = y_scaler.transform(transformed_targets(train))
    x_mean, x_scale = scaler_arrays(x_scaler)
    y_mean, y_scale = scaler_arrays(y_scaler)
    trials = []
    best: dict[str, dict] = {}

    with threadpool_limits(limits=1):
        for count in args.centers:
            if count >= len(train):
                continue
            centers, base_width = center_layout(x_train, count, args.seed + count)
            for scale in args.width_scales:
                width = base_width * scale
                phi_train = basis(x_train, centers, width)
                phi_val = basis(x_val, centers, width)
                for alpha in args.alphas:
                    coefficient, phi_mean, intercept = fit_linear(phi_train, y_train, alpha)
                    transformed = predict_scaled(phi_val, coefficient, phi_mean, intercept)
                    for output_index, output in enumerate(("Gc", "Pc")):
                        reconstructed = transformed[:, output_index] * y_scale[output_index] + y_mean[output_index]
                        prediction = inverse_one(reconstructed, output, validation["P0_Pa"].to_numpy(float))
                        score = metrics(target_values(validation, output), prediction)
                        record = {"output": output, "centers": count, "width_scale": scale,
                                  "width": width, "alpha": alpha, **score}
                        trials.append(record)
                        if output not in best or score["MAPE_pct"] < best[output]["MAPE_pct"]:
                            best[output] = {**record, "centers_array": centers.copy(),
                                            "coefficients": coefficient[:, output_index].copy(),
                                            "phi_mean": phi_mean.copy(),
                                            "intercept": np.array([intercept[output_index]])}
            print(f"RBF centers={count}: grid evaluated", flush=True)

        for output_index, output in enumerate(("Gc", "Pc")):
            chosen = best[output]
            np.savez_compressed(
                args.output_dir / f"rbf_{output}.npz",
                output=output,
                centers=chosen["centers_array"],
                coefficients=chosen["coefficients"],
                phi_mean=chosen["phi_mean"],
                intercept=chosen["intercept"],
                width=chosen["width"],
                x_mean=x_mean,
                x_scale=x_scale,
                y_mean=y_mean[output_index],
                y_scale=y_scale[output_index],
            )

        # The learning curve uses validation only. The final test set is not read.
        permutation = np.random.default_rng(args.seed).permutation(len(train))
        sizes = sorted(set(min(int(size), len(train)) for size in (1000, 2500, 5000, len(train))))
        learning = []
        for size in sizes:
            sample = train.iloc[permutation[:size]]
            small_x_scaler, small_y_scaler = fit_scalers(sample)
            sx = small_x_scaler.transform(inputs(sample))
            vx = small_x_scaler.transform(inputs(validation))
            sy = small_y_scaler.transform(transformed_targets(sample))
            selected = best["Gc"]
            count = min(int(selected["centers"]), max(32, size // 2))
            centers, base = center_layout(sx, count, args.seed + size)
            width = base * float(selected["width_scale"])
            coeff, mean_phi, intercept = fit_linear(basis(sx, centers, width), sy[:, :1],
                                                    float(selected["alpha"]))
            scaled = predict_scaled(basis(vx, centers, width), coeff, mean_phi, intercept).reshape(-1)
            reconstructed = scaled * small_y_scaler.scale_[0] + small_y_scaler.mean_[0]
            pred = inverse_one(reconstructed, "Gc", validation["P0_Pa"].to_numpy(float))
            learning.append({"method": "RBF", "train_size": size,
                             "validation_MAPE_pct": metrics(validation["Gc_ref"], pred)["MAPE_pct"]})
            print(f"RBF learning size={size}: val MAPE={learning[-1]['validation_MAPE_pct']:.3f}%", flush=True)

    pd.DataFrame(trials).to_csv(args.output_dir / "validation_grid.csv", index=False)
    pd.DataFrame(learning).to_csv(args.output_dir / "learning_curve.csv", index=False)
    summary = {output: {key: value for key, value in chosen.items()
                        if key not in ("centers_array", "coefficients", "phi_mean", "intercept")}
               for output, chosen in best.items()}
    summary["feature_columns"] = list(FEATURES)
    summary["train_rows"] = len(train)
    summary["validation_rows"] = len(validation)
    summary["test_touched"] = False
    (args.output_dir / "training_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
