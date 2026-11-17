"""Train B1/B2/B3 with the standardized Jacobian loss specified by the user."""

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
LAMBDAS = (0.01, 0.1, 1.0)
LR, BATCH, MAX_EPOCHS, PATIENCE = 2e-5, 256, 500, 60


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def tag(value):
    return str(value).replace(".", "p")


def arrays(frame, checkpoint):
    x = (inputs(frame) - np.asarray(checkpoint["input_scaler_mean"])) / np.asarray(checkpoint["input_scaler_scale"])
    y = (transformed_targets(frame) - np.asarray(checkpoint["target_scaler_mean"])) / np.asarray(checkpoint["target_scaler_scale"])
    return x.astype(np.float32), y.astype(np.float32)


def label_array(frame, labels, sigma_g, sigma_r):
    names = ["Jn11_ref", "Jn12_ref", "Jn21_ref", "Jn22_ref"]
    lookup = labels.set_index("sample_id")[names]
    result = np.zeros((len(frame), 4), np.float32)
    mask = np.zeros(len(frame), bool)
    divisor = np.asarray([sigma_g, sigma_g, sigma_r, sigma_r], np.float32)
    for index, sample_id in enumerate(frame["sample_id"].astype(str)):
        if sample_id in lookup.index:
            result[index] = lookup.loc[sample_id].to_numpy(np.float32) / divisor
            mask[index] = True
    return result, mask


def jacobian(model, x, y_mean, y_scale, r_mean, r_scale, create_graph):
    prediction = model(x)
    # Existing value target 1 is already standardized log(Gc).
    q_g = prediction[:, 0]
    logit_r = prediction[:, 1] * y_scale[1] + y_mean[1]
    q_p = (torch.sigmoid(logit_r) - r_mean) / r_scale
    grad_g = torch.autograd.grad(q_g.sum(), x, create_graph=create_graph, retain_graph=True)[0][:, :2]
    grad_p = torch.autograd.grad(q_p.sum(), x, create_graph=create_graph, retain_graph=create_graph)[0][:, :2]
    return prediction, torch.cat((grad_g, grad_p), dim=1)


def validate(model, xv, yv, xj, jj, y_mean, y_scale, r_mean, r_scale, lam):
    model.eval()
    with torch.no_grad():
        value = float(nn.functional.mse_loss(model(torch.as_tensor(xv)), torch.as_tensor(yv)))
    x = torch.as_tensor(xj).clone().requires_grad_(True)
    _, predicted = jacobian(model, x, y_mean, y_scale, r_mean, r_scale, False)
    derivative = float(nn.functional.mse_loss(predicted, torch.as_tensor(jj)).detach())
    return value, derivative, value + lam * derivative


def train_one(lam, baseline, train, validation, labels, xt, yt, xv, yv, r_mean_value, r_scale_value):
    random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED)
    sigma_g = float(baseline["target_scaler_scale"][0])
    jt, mt = label_array(train, labels[labels["split"].eq("train")], sigma_g, r_scale_value)
    _, mv = label_array(validation, labels[labels["split"].eq("validation")], sigma_g, r_scale_value)
    xj = xv[mv]
    jj, _ = label_array(validation[mv].reset_index(drop=True), labels[labels["split"].eq("validation")], sigma_g, r_scale_value)
    loader = DataLoader(
        TensorDataset(torch.as_tensor(xt), torch.as_tensor(yt), torch.as_tensor(jt), torch.as_tensor(mt)),
        batch_size=BATCH, shuffle=True, generator=torch.Generator().manual_seed(SEED),
    )
    model = network(); model.load_state_dict(baseline["model_state_dict"])
    y_mean = torch.as_tensor(baseline["target_scaler_mean"], dtype=torch.float32)
    y_scale = torch.as_tensor(baseline["target_scaler_scale"], dtype=torch.float32)
    r_mean = torch.tensor(r_mean_value, dtype=torch.float32)
    r_scale = torch.tensor(r_scale_value, dtype=torch.float32)
    optimizer = torch.optim.Adam(model.parameters(), lr=LR)
    base_v, base_j, base_score = validate(model, xv, yv, xj, jj, y_mean, y_scale, r_mean, r_scale, lam)
    best_score, best_epoch = base_score, 0
    best_state = {key: value.detach().clone() for key, value in model.state_dict().items()}
    stale, history = 0, [{"epoch": 0, "validation_value_mse": base_v, "validation_derivative_mse": base_j, "validation_composite": base_score, "is_best": True}]
    started = time.perf_counter()
    for epoch in range(1, MAX_EPOCHS + 1):
        model.train(); value_sum = derivative_sum = 0.0; value_n = derivative_n = 0
        for xb, yb, jb, mask in loader:
            xb = xb.clone().requires_grad_(True); optimizer.zero_grad(set_to_none=True)
            prediction, predicted_j = jacobian(model, xb, y_mean, y_scale, r_mean, r_scale, True)
            value_loss = nn.functional.mse_loss(prediction, yb)
            derivative_loss = nn.functional.mse_loss(predicted_j[mask], jb[mask]) if bool(mask.any()) else torch.zeros(())
            (value_loss + lam * derivative_loss).backward(); optimizer.step()
            value_sum += float(value_loss.detach()) * yb.numel(); value_n += yb.numel()
            derivative_sum += float(derivative_loss.detach()) * int(mask.sum()) * 4; derivative_n += int(mask.sum()) * 4
        val_v, val_j, score = validate(model, xv, yv, xj, jj, y_mean, y_scale, r_mean, r_scale, lam)
        improved = score < best_score
        if improved:
            best_score, best_epoch, stale = score, epoch, 0
            best_state = {key: value.detach().clone() for key, value in model.state_dict().items()}
        else:
            stale += 1
        history.append({"epoch": epoch, "train_value_mse": value_sum/value_n, "train_derivative_mse": derivative_sum/max(derivative_n,1), "validation_value_mse": val_v, "validation_derivative_mse": val_j, "validation_composite": score, "is_best": improved})
        if epoch == 1 or epoch % 25 == 0:
            print(f"lambda={lam:g} epoch={epoch} value={val_v:.7g} J={val_j:.7g} best={best_epoch} stale={stale}", flush=True)
        if stale >= PATIENCE:
            print(f"lambda={lam:g} early_stop={epoch} best={best_epoch}", flush=True); break
    model.load_state_dict(best_state)
    elapsed = time.perf_counter() - started
    history = pd.DataFrame(history)
    selected = history.loc[history["epoch"].eq(best_epoch)].iloc[0]
    model_dir = ROOT / "models"; model_dir.mkdir(exist_ok=True)
    history.to_csv(model_dir / f"training_history_lambda_{tag(lam)}.csv", index=False)
    path = model_dir / f"mlp_h1_derivative_lambda_{tag(lam)}.pt"
    checkpoint = {**{key: baseline[key] for key in ("architecture","activation","parameter_count","features","outputs","input_scaler_mean","input_scaler_scale","target_scaler_mean","target_scaler_scale","target_transforms")},
        "model_version": f"MLP_H1_DERIVATIVE_LAMBDA_{lam:g}_V2_20261020", "model_state_dict": model.state_dict(), "seed": SEED,
        "jacobian_definition": "d[standardized_log_Gc,standardized_Pc_over_P0]/d[zP,zh]", "ratio_mean": r_mean_value, "ratio_scale": r_scale_value,
        "training": {"initialization":"frozen baseline checkpoint","lambda_J":lam,"best_epoch":best_epoch,"epochs_ran":int(history.epoch.max()),"learning_rate":LR,"batch_size":BATCH,"patience":PATIENCE,"derivative_training_points":int(mt.sum()),"derivative_validation_points":int(mv.sum()),"baseline_validation_value_mse":base_v,"baseline_validation_derivative_mse":base_j,"selected_validation_value_mse":float(selected.validation_value_mse),"selected_validation_derivative_mse":float(selected.validation_derivative_mse),"best_validation_composite":best_score,"elapsed_seconds":elapsed}}
    torch.save(checkpoint, path)
    return {**checkpoint["training"], "checkpoint":path.name, "checkpoint_sha256":digest(path)}, history


def main():
    torch.use_deterministic_algorithms(True)
    baseline = torch.load(SOURCE / "models" / "mlp_h1_v1.pt", map_location="cpu", weights_only=True)
    train = pd.read_csv(SOURCE / "data/core_v1/train.csv", low_memory=False)
    validation = pd.read_csv(SOURCE / "data/core_v1/validation.csv", low_memory=False)
    labels = pd.read_csv(ROOT / "data/derivative_labels.csv", low_memory=False)
    xt, yt = arrays(train, baseline); xv, yv = arrays(validation, baseline)
    ratio = train["Pc_H1970_HYD"].to_numpy(float) / train["P0_Pa"].to_numpy(float)
    r_mean, r_scale = float(ratio.mean()), float(ratio.std(ddof=0))
    summaries, histories = {}, {}
    for lam in LAMBDAS:
        summaries[str(lam)], histories[str(lam)] = train_one(lam, baseline, train, validation, labels, xt, yt, xv, yv, r_mean, r_scale)
    output = {"jacobian_output_scaling":{"sigma_log_Gc":float(baseline["target_scaler_scale"][0]),"mean_Pc_over_P0":r_mean,"sigma_Pc_over_P0":r_scale,"fit_scope":"original training split only"},"models":summaries}
    (ROOT/"models/training_summary_v2.json").write_text(json.dumps(output,indent=2,ensure_ascii=False),encoding="utf-8")
    fig, axes = plt.subplots(1,2,figsize=(11,4.5))
    for lam, history in histories.items():
        axes[0].semilogy(history.epoch,history.validation_value_mse,label=f"lambda={lam}"); axes[1].semilogy(history.epoch,history.validation_derivative_mse,label=f"lambda={lam}")
    axes[0].set(title="Validation value MSE",xlabel="epoch",ylabel="MSE"); axes[1].set(title="Validation standardized-Jacobian MSE",xlabel="epoch",ylabel="MSE")
    for axis in axes: axis.grid(alpha=.25); axis.legend()
    fig.tight_layout(); fig.savefig(ROOT/"figures/01_derivative_aware_training_history_v2.png",dpi=180); plt.close(fig)
    print(json.dumps(output,indent=2,ensure_ascii=False))


if __name__ == "__main__": main()
