"""Fine-tune the frozen H1 baseline with a dimensionless Jacobian loss."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset


ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(r"D:\TRANSFORM_Codex\HF\H1970_HYD_MLP")
sys.path.insert(0, str(SOURCE))
from surrogate_common import inputs, transformed_targets  # noqa: E402
from train_mlp import network  # noqa: E402

SEED = 20261018
VERSION = "MLP_H1_DERIVATIVE_AWARE_V1_20261019"
DERIVATIVE_WEIGHT = 2.0
LEARNING_RATE = 2e-5
BATCH_SIZE = 256
MAX_EPOCHS = 500
PATIENCE = 60


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def scaled_arrays(frame, checkpoint):
    x = (inputs(frame) - np.asarray(checkpoint["input_scaler_mean"])) / np.asarray(checkpoint["input_scaler_scale"])
    y = (transformed_targets(frame) - np.asarray(checkpoint["target_scaler_mean"])) / np.asarray(checkpoint["target_scaler_scale"])
    return x.astype(np.float32), y.astype(np.float32)


def attach_derivatives(frame, labels):
    columns = ["Jn11_ref", "Jn12_ref", "Jn21_ref", "Jn22_ref"]
    lookup = labels.set_index("sample_id")[columns]
    targets = np.zeros((len(frame), 4), dtype=np.float32)
    mask = np.zeros(len(frame), dtype=bool)
    for index, sample_id in enumerate(frame["sample_id"].astype(str)):
        if sample_id in lookup.index:
            targets[index] = lookup.loc[sample_id].to_numpy(np.float32)
            mask[index] = True
    return targets, mask


def physical_jacobian(model, x, y_mean, y_scale, create_graph):
    """d[log(Gc), Pc/P0]/d[standardized P0, standardized h0]."""
    prediction = model(x)
    transformed = prediction * y_scale + y_mean
    qg = transformed[:, 0]
    pressure_ratio = torch.sigmoid(transformed[:, 1])
    grad_qg = torch.autograd.grad(
        qg.sum(), x, create_graph=create_graph, retain_graph=True
    )[0][:, :2]
    grad_ratio = torch.autograd.grad(
        pressure_ratio.sum(), x, create_graph=create_graph, retain_graph=create_graph
    )[0][:, :2]
    return prediction, torch.cat((grad_qg, grad_ratio), dim=1)


def derivative_mse(model, x_np, target_np, y_mean, y_scale):
    x = torch.as_tensor(x_np, dtype=torch.float32).clone().requires_grad_(True)
    target = torch.as_tensor(target_np, dtype=torch.float32)
    _, jacobian = physical_jacobian(model, x, y_mean, y_scale, create_graph=False)
    return float(nn.functional.mse_loss(jacobian, target).detach())


def validation_metrics(model, x_value, y_value, x_deriv, j_deriv, y_mean, y_scale):
    model.eval()
    with torch.no_grad():
        value = float(nn.functional.mse_loss(model(torch.as_tensor(x_value)), torch.as_tensor(y_value)))
    derivative = derivative_mse(model, x_deriv, j_deriv, y_mean, y_scale)
    return value, derivative, value + DERIVATIVE_WEIGHT * derivative


def main():
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    torch.use_deterministic_algorithms(True)

    baseline_path = SOURCE / "models" / "mlp_h1_v1.pt"
    baseline = torch.load(baseline_path, map_location="cpu", weights_only=True)
    train_frame = pd.read_csv(SOURCE / "data" / "core_v1" / "train.csv", low_memory=False)
    validation_frame = pd.read_csv(SOURCE / "data" / "core_v1" / "validation.csv", low_memory=False)
    labels = pd.read_csv(ROOT / "data" / "derivative_labels.csv", low_memory=False)
    train_labels = labels[labels["split"].eq("train")]
    validation_labels = labels[labels["split"].eq("validation")]

    x_train, y_train = scaled_arrays(train_frame, baseline)
    x_validation, y_validation = scaled_arrays(validation_frame, baseline)
    j_train, mask_train = attach_derivatives(train_frame, train_labels)
    _, mask_validation = attach_derivatives(validation_frame, validation_labels)
    x_deriv_validation = x_validation[mask_validation]
    j_deriv_validation, _ = attach_derivatives(validation_frame[mask_validation].reset_index(drop=True), validation_labels)

    loader = DataLoader(
        TensorDataset(
            torch.as_tensor(x_train), torch.as_tensor(y_train),
            torch.as_tensor(j_train), torch.as_tensor(mask_train),
        ),
        batch_size=BATCH_SIZE, shuffle=True,
        generator=torch.Generator().manual_seed(SEED),
    )
    model = network()
    model.load_state_dict(baseline["model_state_dict"])
    y_mean = torch.as_tensor(baseline["target_scaler_mean"], dtype=torch.float32)
    y_scale = torch.as_tensor(baseline["target_scaler_scale"], dtype=torch.float32)
    optimizer = torch.optim.Adam(model.parameters(), lr=LEARNING_RATE)

    baseline_value, baseline_derivative, baseline_score = validation_metrics(
        model, x_validation, y_validation, x_deriv_validation,
        j_deriv_validation, y_mean, y_scale,
    )
    best_score = baseline_score
    best_epoch = 0
    best_state = {key: value.detach().clone() for key, value in model.state_dict().items()}
    stale = 0
    history = [{
        "epoch": 0, "train_value_mse": np.nan, "train_derivative_mse": np.nan,
        "validation_value_mse": baseline_value,
        "validation_derivative_mse": baseline_derivative,
        "validation_composite": baseline_score, "is_best": True,
    }]
    started = time.perf_counter()
    for epoch in range(1, MAX_EPOCHS + 1):
        model.train()
        value_sum = 0.0
        value_count = 0
        derivative_sum = 0.0
        derivative_count = 0
        for xb, yb, jb, mask in loader:
            xb = xb.clone().requires_grad_(True)
            optimizer.zero_grad(set_to_none=True)
            prediction, jacobian = physical_jacobian(
                model, xb, y_mean, y_scale, create_graph=True
            )
            value_loss = nn.functional.mse_loss(prediction, yb)
            if bool(mask.any()):
                derivative_loss = nn.functional.mse_loss(jacobian[mask], jb[mask])
            else:
                derivative_loss = torch.zeros((), dtype=value_loss.dtype)
            loss = value_loss + DERIVATIVE_WEIGHT * derivative_loss
            loss.backward()
            optimizer.step()
            value_sum += float(value_loss.detach()) * yb.numel()
            value_count += yb.numel()
            derivative_sum += float(derivative_loss.detach()) * int(mask.sum()) * 4
            derivative_count += int(mask.sum()) * 4

        val_value, val_derivative, val_score = validation_metrics(
            model, x_validation, y_validation, x_deriv_validation,
            j_deriv_validation, y_mean, y_scale,
        )
        improved = val_score < best_score
        if improved:
            best_score = val_score
            best_epoch = epoch
            best_state = {key: value.detach().clone() for key, value in model.state_dict().items()}
            stale = 0
        else:
            stale += 1
        history.append({
            "epoch": epoch,
            "train_value_mse": value_sum / value_count,
            "train_derivative_mse": derivative_sum / max(derivative_count, 1),
            "validation_value_mse": val_value,
            "validation_derivative_mse": val_derivative,
            "validation_composite": val_score,
            "is_best": improved,
        })
        if epoch == 1 or epoch % 25 == 0 or (improved and epoch % 10 == 0):
            print(
                f"epoch={epoch:4d} val_value={val_value:.7g} "
                f"val_derivative={val_derivative:.7g} score={val_score:.7g} "
                f"best={best_epoch} stale={stale}", flush=True,
            )
        if stale >= PATIENCE:
            print(f"early_stop epoch={epoch} best_epoch={best_epoch}", flush=True)
            break

    elapsed = time.perf_counter() - started
    model.load_state_dict(best_state)
    history_frame = pd.DataFrame(history)
    model_dir = ROOT / "models"
    figure_dir = ROOT / "figures"
    model_dir.mkdir(exist_ok=True)
    figure_dir.mkdir(exist_ok=True)
    history_frame.to_csv(model_dir / "training_history.csv", index=False)
    checkpoint_path = model_dir / "mlp_h1_derivative_aware_v1.pt"
    checkpoint = {
        **{key: baseline[key] for key in (
            "architecture", "activation", "parameter_count", "features", "outputs",
            "input_scaler_mean", "input_scaler_scale", "target_scaler_mean",
            "target_scaler_scale", "target_transforms",
        )},
        "model_version": VERSION,
        "model_state_dict": model.state_dict(),
        "seed": SEED,
        "baseline_checkpoint_sha256": sha256(baseline_path),
        "training": {
            "initialization": "frozen baseline checkpoint",
            "derivative_definition": "d[log(Gc),Pc/P0]/d[zP,zh]",
            "derivative_weight": DERIVATIVE_WEIGHT,
            "derivative_training_points": int(mask_train.sum()),
            "derivative_validation_points": int(mask_validation.sum()),
            "best_epoch": best_epoch,
            "epochs_ran": int(history_frame["epoch"].max()),
            "learning_rate": LEARNING_RATE,
            "batch_size": BATCH_SIZE,
            "patience": PATIENCE,
            "baseline_validation_value_mse": baseline_value,
            "baseline_validation_derivative_mse": baseline_derivative,
            "best_validation_composite": best_score,
            "elapsed_seconds": elapsed,
        },
    }
    torch.save(checkpoint, checkpoint_path)
    summary = {**checkpoint["training"], "checkpoint_sha256": sha256(checkpoint_path)}
    (model_dir / "training_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    axes[0].semilogy(history_frame["epoch"], history_frame["validation_value_mse"], label="validation value")
    axes[0].axvline(best_epoch, color="black", ls="--", lw=1, label=f"best {best_epoch}")
    axes[1].semilogy(history_frame["epoch"], history_frame["validation_derivative_mse"], label="validation derivative", color="#d62728")
    axes[1].axvline(best_epoch, color="black", ls="--", lw=1, label=f"best {best_epoch}")
    for ax in axes:
        ax.set_xlabel("epoch"); ax.set_ylabel("MSE"); ax.grid(alpha=0.25); ax.legend()
    fig.tight_layout()
    fig.savefig(figure_dir / "01_derivative_aware_training_history.png", dpi=180)
    plt.close(fig)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
