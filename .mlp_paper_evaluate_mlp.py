"""Evaluate a saved ordinary MLP checkpoint on a prepared CSV split."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from surrogate_common import OUTPUTS, inputs, inverse_targets
from train_baseline import network


def _stats(relative: np.ndarray):
    return {
        "mape_percent": float(100 * relative.mean()),
        "median_percent": float(100 * np.median(relative)),
        "p95_percent": float(100 * np.quantile(relative, 0.95)),
        "p99_percent": float(100 * np.quantile(relative, 0.99)),
        "max_percent": float(100 * relative.max()),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True, help="CSV containing one validation or test split")
    parser.add_argument("--name", choices=("validation", "test"), required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoint = torch.load(args.checkpoint, map_location=device, weights_only=False)
    model = network().to(device)
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    frame = pd.read_csv(args.data, low_memory=False)
    scaled_x = (inputs(frame) - np.asarray(checkpoint["input_scaler_mean"])) / np.asarray(
        checkpoint["input_scaler_scale"]
    )
    with torch.no_grad():
        scaled_y = model(torch.as_tensor(scaled_x, dtype=torch.float32, device=device)).cpu().numpy()
    transformed_y = scaled_y * np.asarray(checkpoint["target_scaler_scale"]) + np.asarray(
        checkpoint["target_scaler_mean"]
    )
    predicted = inverse_targets(transformed_y, frame.P0_Pa.to_numpy(float))
    actual = frame.loc[:, OUTPUTS].to_numpy(float)
    relative = np.abs(predicted - actual) / actual
    metrics = {
        "count": int(len(frame)),
        "Gc": _stats(relative[:, 0]),
        "Pc": _stats(relative[:, 1]),
        "physical": {
            "all_Gc_positive": bool((predicted[:, 0] > 0).all()),
            "all_Pc_inside_0_P0": bool(
                ((predicted[:, 1] > 0) & (predicted[:, 1] < frame.P0_Pa.to_numpy(float))).all()
            ),
        },
    }
    predictions = pd.DataFrame({
        "dataset": args.name,
        "proposal_index": frame.proposal_index.to_numpy(int),
        "regime": frame.regime.astype(str).to_numpy(),
        "Gc_actual": actual[:, 0],
        "Gc_predicted": predicted[:, 0],
        "Gc_absolute_relative_error": relative[:, 0],
        "Pc_actual": actual[:, 1],
        "Pc_predicted": predicted[:, 1],
        "Pc_absolute_relative_error": relative[:, 1],
    })

    args.output_dir.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(args.output_dir / f"{args.name}_predictions.csv", index=False, encoding="utf-8-sig")
    summary = {
        "model_version": checkpoint["model_version"],
        "checkpoint": str(args.checkpoint.resolve()),
        "dataset": str(args.data.resolve()),
        "split": args.name,
        "metrics": metrics,
    }
    (args.output_dir / f"{args.name}_metrics.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
