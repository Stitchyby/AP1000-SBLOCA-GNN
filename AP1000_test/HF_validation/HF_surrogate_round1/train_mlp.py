"""Train small smooth MLPs, comparing independent and multioutput targets."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn

from surrogate_common import (
    FEATURES, fit_scalers, inputs, inverse_one, metrics, read_split, target_values,
    transformed_targets,
)


HERE = Path(__file__).resolve().parent
DEFAULT_CONFIGS = ((32, 32, "tanh"), (64, 64, "tanh"), (64, 64, "softplus"))


def network(input_count: int, output_count: int, hidden: tuple[int, ...], activation: str) -> nn.Sequential:
    layers: list[nn.Module] = []
    previous = input_count
    for width in hidden:
        layers.append(nn.Linear(previous, width))
        layers.append(nn.Tanh() if activation == "tanh" else nn.Softplus())
        previous = width
    layers.append(nn.Linear(previous, output_count))
    return nn.Sequential(*layers)


def train_one(
    train: pd.DataFrame,
    validation: pd.DataFrame,
    task: str,
    hidden: tuple[int, ...],
    activation: str,
    seed: int,
    max_epochs: int,
    batch_size: int,
) -> tuple[dict, dict]:
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    x_scaler, y_scaler = fit_scalers(train)
    indices = [0, 1] if task == "joint" else [0 if task == "Gc" else 1]
    x = torch.from_numpy(x_scaler.transform(inputs(train)).astype("float32"))
    y = torch.from_numpy(y_scaler.transform(transformed_targets(train))[:, indices].astype("float32"))
    vx = torch.from_numpy(x_scaler.transform(inputs(validation)).astype("float32"))
    model = network(len(FEATURES), len(indices), hidden, activation)
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.004, weight_decay=1e-5)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode="min", factor=0.6, patience=12)
    best_score = float("inf")
    best_state = None
    best_metrics = None
    best_epoch = 0
    stale = 0
    for epoch in range(1, max_epochs + 1):
        model.train()
        permutation = rng.permutation(len(train))
        for start in range(0, len(train), batch_size):
            batch = permutation[start:start + batch_size]
            optimizer.zero_grad(set_to_none=True)
            loss = torch.mean((model(x[batch]) - y[batch]) ** 2)
            loss.backward()
            optimizer.step()
        model.eval()
        with torch.no_grad():
            scaled = model(vx).numpy().astype(float)
        measures = {}
        for column, index in enumerate(indices):
            output = ("Gc", "Pc")[index]
            transformed = scaled[:, column] * y_scaler.scale_[index] + y_scaler.mean_[index]
            prediction = inverse_one(transformed, output, validation["P0_Pa"].to_numpy(float))
            measures[output] = metrics(target_values(validation, output), prediction)
        score = (0.75 * measures["Gc"]["MAPE_pct"] + 0.25 * measures["Pc"]["MAPE_pct"]
                 if task == "joint" else measures[task]["MAPE_pct"])
        scheduler.step(score)
        if score < best_score - 1e-5:
            best_score = score
            best_state = copy.deepcopy(model.state_dict())
            best_metrics = measures
            best_epoch = epoch
            stale = 0
        else:
            stale += 1
        if epoch >= 60 and stale >= 35:
            break
    assert best_state is not None and best_metrics is not None
    artifact = {
        "task": task,
        "hidden": list(hidden),
        "activation": activation,
        "state_dict": best_state,
        "x_mean": x_scaler.mean_.tolist(),
        "x_scale": x_scaler.scale_.tolist(),
        "y_mean": y_scaler.mean_.tolist(),
        "y_scale": y_scaler.scale_.tolist(),
        "output_indices": indices,
    }
    result = {"task": task, "hidden": "x".join(map(str, hidden)),
              "activation": activation, "selected_epoch": best_epoch,
              "trained_epochs": epoch, "selection_score": best_score,
              "validation_metrics": best_metrics,
              "parameter_count": sum(parameter.numel() for parameter in model.parameters())}
    return artifact, result


class MLPPredictor:
    def __init__(self, path: Path):
        artifact = torch.load(path, map_location="cpu", weights_only=True)
        self.task = artifact["task"]
        self.indices = artifact["output_indices"]
        self.x_mean = np.array(artifact["x_mean"], dtype=float)
        self.x_scale = np.array(artifact["x_scale"], dtype=float)
        self.y_mean = np.array(artifact["y_mean"], dtype=float)
        self.y_scale = np.array(artifact["y_scale"], dtype=float)
        self.model = network(len(FEATURES), len(self.indices), tuple(artifact["hidden"]),
                             artifact["activation"])
        self.model.load_state_dict(artifact["state_dict"])
        self.model.eval()
        self.parameter_count = sum(parameter.numel() for parameter in self.model.parameters())

    def predict(self, frame: pd.DataFrame) -> dict[str, np.ndarray]:
        x = torch.from_numpy(((inputs(frame) - self.x_mean) / self.x_scale).astype("float32"))
        with torch.no_grad():
            scaled = self.model(x).numpy().astype(float)
        result = {}
        for column, index in enumerate(self.indices):
            output = ("Gc", "Pc")[index]
            transformed = scaled[:, column] * self.y_scale[index] + self.y_mean[index]
            result[output] = inverse_one(transformed, output, frame["P0_Pa"].to_numpy(float))
        return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=HERE / "data" / "round1")
    parser.add_argument("--output-dir", type=Path, default=HERE / "models" / "mlp")
    parser.add_argument("--seed", type=int, default=20261009)
    parser.add_argument("--max-epochs", type=int, default=300)
    parser.add_argument("--batch-size", type=int, default=512)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    train = read_split(args.data_dir / "train.csv")
    validation = read_split(args.data_dir / "validation.csv")
    if set(train["sample_id"]) & set(validation["sample_id"]):
        raise RuntimeError("train and validation overlap")
    all_results = []
    best: dict[str, tuple[dict, dict]] = {}
    for task in ("Gc", "Pc", "joint"):
        for config_index, (first, second, activation) in enumerate(DEFAULT_CONFIGS):
            artifact, result = train_one(
                train, validation, task, (first, second), activation,
                args.seed + config_index + (0 if task == "Gc" else 100 if task == "Pc" else 200),
                args.max_epochs, args.batch_size,
            )
            all_results.append(result)
            if task not in best or result["selection_score"] < best[task][1]["selection_score"]:
                best[task] = (artifact, result)
            print(f"MLP {task} {first}x{second} {activation}: "
                  f"score={result['selection_score']:.4f} epoch={result['selected_epoch']}", flush=True)
    for task, (artifact, _) in best.items():
        torch.save(artifact, args.output_dir / f"mlp_{task}.pt")

    # Validation-only learning curve for independent Gc; the test set remains sealed.
    chosen = best["Gc"][1]
    hidden = tuple(map(int, chosen["hidden"].split("x")))
    activation = str(chosen["activation"])
    sizes = sorted(set(min(size, len(train)) for size in (1000, 2500, 5000, len(train))))
    permutation = np.random.default_rng(args.seed).permutation(len(train))
    learning = []
    for size in sizes:
        if size == len(train):
            result = chosen
        else:
            _, result = train_one(train.iloc[permutation[:size]], validation, "Gc", hidden,
                                  activation, args.seed + size, args.max_epochs, args.batch_size)
        learning.append({"method": "MLP", "train_size": size,
                         "validation_MAPE_pct": result["validation_metrics"]["Gc"]["MAPE_pct"]})
        print(f"MLP learning size={size}: val MAPE={learning[-1]['validation_MAPE_pct']:.3f}%", flush=True)

    flat = []
    for result in all_results:
        row = {key: value for key, value in result.items() if key != "validation_metrics"}
        for output, values in result["validation_metrics"].items():
            row.update({f"{output}_{key}": value for key, value in values.items()})
        flat.append(row)
    pd.DataFrame(flat).to_csv(args.output_dir / "validation_grid.csv", index=False)
    pd.DataFrame(learning).to_csv(args.output_dir / "learning_curve.csv", index=False)
    summary = {task: result for task, (_, result) in best.items()}
    summary["train_rows"] = len(train)
    summary["validation_rows"] = len(validation)
    summary["test_touched"] = False
    (args.output_dir / "training_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
