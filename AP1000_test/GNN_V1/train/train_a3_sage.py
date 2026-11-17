"""Formal A3 causal multi-scale parent-case trainer."""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from time import perf_counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader


V1_ROOT = Path(__file__).resolve().parents[1]
for path in (V1_ROOT / "models", V1_ROOT / "preprocessing", V1_ROOT / "train", V1_ROOT.parent / "GNN_V0" / "scripts"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from a3_multiscale_sage_gru_attention import A3MultiscaleSAGEGRUAttention  # noqa: E402
from case_dataset_a3 import A3CausalMultiscaleCaseDataset, collate_a3_cases  # noqa: E402
from train_a2_sage import (  # noqa: E402
    CLASS_ORDER, compute_case_class_weights, relative_events, save_attention_figure,
    set_reproducible_seed,
)
from train_a2_sage_corrected import checkpoint_improved  # noqa: E402
from train_v0 import metric_block, save_confusion, write_rows  # noqa: E402


CONFIG_PATH = V1_ROOT / "config" / "trainer_a3_sage.json"
SCALE_PREFIXES = ("scale_embeddings.", "scale_score.", "scale_fusion.")


def validate_config(config: dict) -> None:
    if config.get("experiment") != "A3_SAGE":
        raise ValueError("A3 trainer config must identify A3_SAGE")
    required = {
        "seed", "batch_size", "num_workers", "max_epochs", "minimum_epochs",
        "phase1_frozen_common_epochs", "phase1_scale_module_learning_rate",
        "phase2_scale_module_learning_rate", "phase2_common_module_learning_rate",
        "weight_decay", "gradient_clip_norm", "amp_enabled", "amp_initial_scale",
        "window_chunk_size", "checkpoint_local_encoder", "a2_corrected_checkpoint_root",
        "scheduler", "early_stopping",
    }
    missing = sorted(required - set(config))
    if missing:
        raise ValueError(f"A3 trainer config missing keys: {missing}")
    phase1, minimum, maximum = (
        int(config["phase1_frozen_common_epochs"]), int(config["minimum_epochs"]), int(config["max_epochs"])
    )
    if not 0 < phase1 < minimum <= maximum or int(config["batch_size"]) != 1:
        raise ValueError("A3 requires batch 1 and 0 < phase1 < minimum <= maximum epochs")


def make_loader(dataset: A3CausalMultiscaleCaseDataset, shuffle: bool, seed: int, workers: int) -> DataLoader:
    generator = torch.Generator().manual_seed(seed)
    return DataLoader(
        dataset, batch_size=1, shuffle=shuffle, num_workers=workers,
        pin_memory=True, persistent_workers=workers > 0,
        collate_fn=collate_a3_cases, generator=generator,
    )


def source_checkpoint_path(config: dict, scaler_id: str) -> Path:
    root = Path(config["a2_corrected_checkpoint_root"])
    if not root.is_absolute():
        root = V1_ROOT / root
    return root / scaler_id.replace("cv_fold_", "fold_") / "best_model.pt"


def load_a2_corrected_common(model: nn.Module, path: Path, scaler_id: str) -> dict:
    checkpoint = torch.load(path, map_location="cpu", weights_only=False)
    if checkpoint.get("experiment") != "A2_SAGE_CORRECTED" or checkpoint.get("scaler_id") != scaler_id:
        raise ValueError("A2 corrected checkpoint experiment/fold identity mismatch")
    target = model.state_dict()
    source = checkpoint["model_state_dict"]
    compatible = {
        key: value for key, value in source.items()
        if key in target and target[key].shape == value.shape and not key.startswith(SCALE_PREFIXES)
    }
    expected = {key for key in target if not key.startswith(SCALE_PREFIXES)}
    if set(compatible) != expected:
        raise ValueError(f"A3 common-state mismatch: {sorted(expected - set(compatible))}")
    result = model.load_state_dict(compatible, strict=False)
    if set(result.missing_keys) != set(target) - expected or result.unexpected_keys:
        raise ValueError("Unexpected state result while loading A2 corrected common modules")
    return {
        "path": str(path), "source_epoch": int(checkpoint["epoch"]),
        "source_validation_parent_case_macro_f1": float(checkpoint["validation_parent_case_macro_f1"]),
        "loaded_tensor_count": len(compatible),
    }


def set_common_trainable(model: nn.Module, trainable: bool) -> None:
    for name, parameter in model.named_parameters():
        parameter.requires_grad_(trainable if not name.startswith(SCALE_PREFIXES) else True)


def split_parameters(model: nn.Module) -> tuple[list[nn.Parameter], list[nn.Parameter]]:
    scale, common = [], []
    for name, parameter in model.named_parameters():
        (scale if name.startswith(SCALE_PREFIXES) else common).append(parameter)
    return scale, common


def make_optimizer(model: nn.Module, config: dict, phase: int) -> torch.optim.Optimizer:
    scale, common = split_parameters(model)
    if phase == 1:
        return torch.optim.AdamW(
            scale, lr=float(config["phase1_scale_module_learning_rate"]),
            weight_decay=float(config["weight_decay"]),
        )
    return torch.optim.AdamW([
        {"params": scale, "lr": float(config["phase2_scale_module_learning_rate"]), "group_name": "scale_modules"},
        {"params": common, "lr": float(config["phase2_common_module_learning_rate"]), "group_name": "common_modules"},
    ], weight_decay=float(config["weight_decay"]))


def run_a3_epoch(
    model: nn.Module, loader: DataLoader, device: torch.device, criterion: nn.Module,
    optimizer: torch.optim.Optimizer | None = None,
    scaler: torch.amp.GradScaler | None = None,
    amp_enabled: bool = True, gradient_clip_norm: float = 1.0,
    max_batches: int | None = None, frozen_common: bool = False,
) -> dict:
    training = optimizer is not None
    model.train(training)
    if training and frozen_common:
        for child_name in (
            "temporal_encoder", "graph_encoder", "temporal_attention",
            "candidate_class_embeddings", "candidate_score_head", "healthy_head",
        ):
            getattr(model, child_name).eval()
    total_loss, total_cases = 0.0, 0
    logits_rows, label_rows, case_ids = [], [], []
    attention_rows, scale_rows = [], []
    context = torch.enable_grad if training else torch.no_grad
    with context():
        for batch_index, batch in enumerate(loader):
            if max_batches is not None and batch_index >= max_batches:
                break
            inputs = [batch[key].to(device, non_blocking=True) for key in ("x_30s", "x_120s", "x_300s")]
            tau = batch["tau_normalized"].to(device, non_blocking=True)
            mask = batch["mask"].to(device, non_blocking=True)
            y = batch["y"].to(device, non_blocking=True)
            if training:
                optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=amp_enabled):
                details = model(*inputs, tau, mask, return_details=True)
                loss_values = criterion(details["logits"], y)
                loss = loss_values.mean() if loss_values.ndim else loss_values
            if training:
                if scaler is None:
                    raise ValueError("A3 training requires a GradScaler")
                scaler.scale(loss).backward()
                scaler.unscale_(optimizer)
                nn.utils.clip_grad_norm_(model.parameters(), gradient_clip_norm)
                scaler.step(optimizer)
                scaler.update()
            batch_size = y.shape[0]
            total_loss += float(loss.detach()) * batch_size
            total_cases += batch_size
            logits_rows.append(details["logits"].detach().float().cpu().numpy())
            label_rows.append(y.detach().cpu().numpy())
            attention = details["attention"].detach().float().cpu()
            scale_weights = details["scale_weights"].detach().float().cpu()
            for i, case_id in enumerate(batch["parent_case_ids"]):
                length = int(batch["sequence_lengths"][i])
                for t in range(length):
                    base = {
                        "parent_case_id": case_id, "window_id": batch["window_ids"][i][t],
                        "case_window_index": t, "tau_end_s": float(batch["tau_end_s"][i, t]),
                    }
                    attention_rows.append({**base, "attention": float(attention[i, t])})
                    scale_rows.append({
                        **base, "weight_30s": float(scale_weights[i, t, 0]),
                        "weight_120s": float(scale_weights[i, t, 1]),
                        "weight_300s": float(scale_weights[i, t, 2]),
                    })
            case_ids.extend(batch["parent_case_ids"])
    if total_cases == 0:
        raise RuntimeError("A3 epoch produced zero parent cases")
    logits = np.concatenate(logits_rows)
    labels = np.concatenate(label_rows).astype(np.int64)
    predictions = logits.argmax(axis=1)
    probabilities = torch.from_numpy(logits).softmax(dim=1).numpy()
    metrics = metric_block(labels, predictions)
    case_predictions = [{
        "parent_case_id": case_id, "true_label": int(labels[i]),
        "true_class": CLASS_ORDER[int(labels[i])], "predicted_label": int(predictions[i]),
        "predicted_class": CLASS_ORDER[int(predictions[i])],
        **{f"p_{name}": float(probabilities[i, j]) for j, name in enumerate(CLASS_ORDER)},
    } for i, case_id in enumerate(case_ids)]
    prediction_map = {row["parent_case_id"]: row for row in case_predictions}
    for rows in (attention_rows, scale_rows):
        for row in rows:
            prediction = prediction_map[row["parent_case_id"]]
            row["true_class"] = prediction["true_class"]
            row["predicted_class"] = prediction["predicted_class"]
    return {
        "loss": total_loss / total_cases, "sample_count": total_cases,
        "case": metrics, "case_predictions": case_predictions,
        "attention_rows": attention_rows, "scale_rows": scale_rows,
    }


def save_scale_figure(path: Path, scale_rows: list[dict]) -> None:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in scale_rows:
        grouped[row["parent_case_id"]].append(row)
    case_ids, columns = sorted(grouped), 3
    rows_count = math.ceil(len(case_ids) / columns)
    fig, axes = plt.subplots(rows_count, columns, figsize=(15, 3.6 * rows_count), squeeze=False)
    for index, case_id in enumerate(case_ids):
        ax = axes[index // columns][index % columns]
        rows = sorted(grouped[case_id], key=lambda row: int(row["case_window_index"]))
        tau = [float(row["tau_end_s"]) for row in rows]
        for seconds in (30, 120, 300):
            ax.plot(tau, [float(row[f"weight_{seconds}s"]) for row in rows], label=f"{seconds}s")
        for event_name, event_tau in relative_events(case_id).items():
            if math.isfinite(event_tau):
                ax.axvline(event_tau, color="black", alpha=0.15, linewidth=0.8)
        ax.set_title(f"{case_id}: {rows[0]['true_class']}→{rows[0]['predicted_class']}")
        ax.set_xlabel("Seconds after S")
        ax.set_ylabel("Scale gate")
        ax.set_ylim(-0.02, 1.02)
        ax.grid(alpha=0.2)
        if index == 0:
            ax.legend(fontsize=8)
    for index in range(len(case_ids), rows_count * columns):
        axes[index // columns][index % columns].axis("off")
    fig.suptitle("A3 learned causal scale gates")
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)


def save_evaluation(output_dir: Path, prefix: str, result: dict) -> None:
    (output_dir / f"{prefix}_metrics.json").write_text(json.dumps({
        "loss": result["loss"], "sample_count": result["sample_count"], "case": result["case"],
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_rows(output_dir / f"{prefix}_case_predictions.csv", result["case_predictions"])
    write_rows(output_dir / f"{prefix}_time_attention.csv", result["attention_rows"])
    write_rows(output_dir / f"{prefix}_time_scale_weights.csv", result["scale_rows"])
    save_confusion(output_dir / f"{prefix}_case_confusion_matrix.png", result["case"]["confusion_matrix"], f"A3 {prefix} parent-case confusion matrix")
    save_attention_figure(output_dir / f"{prefix}_attention_vs_time.png", result["attention_rows"])
    save_scale_figure(output_dir / f"{prefix}_scale_weights_vs_time.png", result["scale_rows"])


def save_curves(output_dir: Path, history: list[dict]) -> None:
    epochs = [row["epoch"] for row in history]
    fig, axes = plt.subplots(2, 1, figsize=(9, 7.5), sharex=True)
    axes[0].plot(epochs, [row["train_loss"] for row in history], label="Train")
    axes[0].plot(epochs, [row["val_loss"] for row in history], label="Validation")
    axes[0].set_ylabel("Weighted case cross-entropy"); axes[0].legend(); axes[0].grid(alpha=0.25)
    axes[1].plot(epochs, [row["train_case_macro_f1"] for row in history], label="Train")
    axes[1].plot(epochs, [row["val_case_macro_f1"] for row in history], label="Validation")
    axes[1].set_ylabel("Parent-case macro-F1"); axes[1].set_xlabel("Epoch")
    axes[1].set_ylim(-0.02, 1.02); axes[1].legend(); axes[1].grid(alpha=0.25)
    fig.suptitle("A3-SAGE causal multi-scale training history"); fig.tight_layout()
    fig.savefig(output_dir / "training_curves.png", dpi=180); plt.close(fig)


def train(scaler_id: str, output_dir: Path, config: dict) -> dict:
    validate_config(config)
    if not torch.cuda.is_available():
        raise RuntimeError("A3 formal training requires CUDA")
    start = perf_counter(); seed = int(config["seed"]); set_reproducible_seed(seed)
    device = torch.device("cuda:0")
    datasets = {role: A3CausalMultiscaleCaseDataset(scaler_id, role, preload_cases=True) for role in ("train", "val", "test")}
    loaders = {role: make_loader(dataset, role == "train", seed, int(config["num_workers"])) for role, dataset in datasets.items()}
    weights = compute_case_class_weights(datasets["train"]).to(device)
    criterion = nn.CrossEntropyLoss(weight=weights, reduction="none")
    model = A3MultiscaleSAGEGRUAttention(window_chunk_size=int(config["window_chunk_size"]), checkpoint_local_encoder=bool(config["checkpoint_local_encoder"])).to(device)
    pretraining = load_a2_corrected_common(model, source_checkpoint_path(config, scaler_id), scaler_id)
    set_common_trainable(model, False)
    optimizer = make_optimizer(model, config, 1)
    scaler = torch.amp.GradScaler("cuda", enabled=bool(config["amp_enabled"]), init_scale=float(config["amp_initial_scale"]))
    scheduler = None
    output_dir.mkdir(parents=True, exist_ok=False)
    (output_dir / "trainer_config_snapshot.json").write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output_dir / "pretrained_common_modules.json").write_text(json.dumps(pretraining, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    history = []; best_score = -float("inf"); best_loss = float("inf"); best_epoch = 0; best_reason = ""; stale = 0
    phase1_epochs = int(config["phase1_frozen_common_epochs"]); checkpoint_path = output_dir / "best_model.pt"
    for epoch in range(1, int(config["max_epochs"]) + 1):
        if epoch == phase1_epochs + 1:
            set_common_trainable(model, True); optimizer = make_optimizer(model, config, 2)
            scaler = torch.amp.GradScaler("cuda", enabled=bool(config["amp_enabled"]), init_scale=float(config["amp_initial_scale"]))
            scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
                optimizer, mode="max", factor=float(config["scheduler"]["factor"]),
                patience=int(config["scheduler"]["patience"]), min_lr=float(config["scheduler"]["minimum_learning_rate"]),
            ); stale = 0
        phase = 1 if epoch <= phase1_epochs else 2
        train_result = run_a3_epoch(model, loaders["train"], device, criterion, optimizer, scaler, bool(config["amp_enabled"]), float(config["gradient_clip_norm"]), frozen_common=phase == 1)
        val_result = run_a3_epoch(model, loaders["val"], device, criterion, None, None, bool(config["amp_enabled"]), float(config["gradient_clip_norm"]))
        score, val_loss = float(val_result["case"]["macro_f1"]), float(val_result["loss"])
        if scheduler is not None: scheduler.step(score)
        improved, reason = checkpoint_improved(score, val_loss, best_score, best_loss, float(config["early_stopping"]["macro_f1_minimum_delta"]), float(config["early_stopping"]["loss_minimum_delta"]))
        if improved:
            best_score, best_loss, best_epoch, best_reason = score, val_loss, epoch, reason
            if epoch >= int(config["minimum_epochs"]): stale = 0
            torch.save({"experiment": "A3_SAGE", "model_state_dict": model.state_dict(), "epoch": epoch, "validation_parent_case_macro_f1": score, "validation_parent_case_loss": val_loss, "selection_reason": reason, "class_order": CLASS_ORDER, "scaler_id": scaler_id, "seed": seed, "a2_corrected_pretraining": pretraining}, checkpoint_path)
            save_evaluation(output_dir, "best_validation", val_result)
        elif epoch >= int(config["minimum_epochs"]):
            stale += 1
        history.append({"epoch": epoch, "phase": phase, "learning_rate": optimizer.param_groups[0]["lr"], "scale_module_learning_rate": optimizer.param_groups[0]["lr"], "common_module_learning_rate": 0.0 if phase == 1 else optimizer.param_groups[1]["lr"], "train_loss": train_result["loss"], "train_case_macro_f1": train_result["case"]["macro_f1"], "val_loss": val_loss, "val_case_macro_f1": score, "checkpoint_updated": improved, "checkpoint_reason": reason})
        write_rows(output_dir / "training_history.csv", history)
        print(json.dumps({"experiment": "A3_SAGE", "epoch": epoch, "phase": phase, "train_loss": round(train_result["loss"], 6), "train_case_macro_f1": round(train_result["case"]["macro_f1"], 6), "val_loss": round(val_loss, 6), "val_case_macro_f1": round(score, 6), "best_val_case_macro_f1": round(best_score, 6), "checkpoint_reason": reason, "stale_epochs": stale}, ensure_ascii=False), flush=True)
        if epoch >= int(config["minimum_epochs"]) and stale >= int(config["early_stopping"]["patience"]): break
    save_curves(output_dir, history)
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False); model.load_state_dict(checkpoint["model_state_dict"])
    test_result = run_a3_epoch(model, loaders["test"], device, criterion, None, None, bool(config["amp_enabled"]), float(config["gradient_clip_norm"]))
    save_evaluation(output_dir, "test", test_result)
    summary = {"status": "COMPLETE", "experiment": "A3_SAGE", "scaler_id": scaler_id, "best_epoch": best_epoch, "epochs_executed": len(history), "best_validation_parent_case_macro_f1": best_score, "best_validation_parent_case_loss": best_loss, "best_checkpoint_reason": best_reason, "test_parent_case_macro_f1": test_result["case"]["macro_f1"], "test_parent_case_balanced_accuracy": test_result["case"]["balanced_accuracy"], "training_time_seconds": perf_counter() - start, "class_weights_effective_with_batch_one": True, "a2_corrected_common_pretraining": pretraining, "time_attention_saved": True, "time_scale_weights_saved": True, "test_evaluated_after_best_validation_checkpoint": True}
    (output_dir / "run_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(); parser.add_argument("--cv-fold", type=int, choices=range(4), required=True)
    parser.add_argument("--config", type=Path, default=CONFIG_PATH); parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args(); scaler_id = f"cv_fold_{args.cv_fold}"; config = json.loads(args.config.read_text(encoding="utf-8"))
    output_dir = args.output_dir.resolve() if args.output_dir else V1_ROOT / "runs" / "A3_SAGE" / scaler_id / datetime.now().strftime("%Y%m%d_%H%M%S")
    print(json.dumps(train(scaler_id, output_dir, config), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
