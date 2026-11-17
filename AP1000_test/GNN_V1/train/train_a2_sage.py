"""Formal parent-case trainer for A2 unified SAGE + GRU + temporal attention."""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
from collections import Counter, defaultdict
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
V0_SCRIPT_ROOT = V1_ROOT.parent / "GNN_V0" / "scripts"
MODEL_ROOT = V1_ROOT / "models"
PREPROCESS_ROOT = V1_ROOT / "preprocessing"
for path in (V0_SCRIPT_ROOT, MODEL_ROOT, PREPROCESS_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from a2_sage_gru_attention import A2UnifiedSAGEGRUAttention  # noqa: E402
from case_dataset_a2 import A2CaseSequenceDataset, collate_a2_cases  # noqa: E402
from train_v0 import metric_block, save_confusion, set_reproducible_seed, write_rows  # noqa: E402


CONFIG_PATH = V1_ROOT / "config" / "trainer_a2_sage.json"
DATASET_ROOT = V1_ROOT.parent / "CMT_FaultDataset_6inch_Final"
CLASS_ORDER = A2UnifiedSAGEGRUAttention.CLASS_ORDER
EVENT_NAMES = ["t_S", "t_CMT_command", "t_ADS1", "t_ADS4", "t_IRWST_pressure"]
EVENT_LABELS = {
    "t_S": "S",
    "t_CMT_command": "CMT command",
    "t_ADS1": "ADS1",
    "t_ADS4": "ADS4",
    "t_IRWST_pressure": "IRWST pressure",
}


def validate_config(config: dict) -> None:
    if config.get("experiment") != "A2_SAGE":
        raise ValueError("Trainer config must identify A2_SAGE")
    if config.get("training_unit") != "parent simulation case":
        raise ValueError("A2 loss unit must be the parent simulation case")
    required = {
        "seed", "batch_size", "num_workers", "max_epochs", "learning_rate", "weight_decay",
        "gradient_clip_norm", "amp_enabled", "amp_initial_scale", "window_chunk_size",
        "checkpoint_local_encoder",
        "scheduler", "early_stopping",
    }
    missing = sorted(required - set(config))
    if missing:
        raise ValueError(f"A2 trainer config missing keys: {missing}")
    if int(config["batch_size"]) < 1 or int(config["window_chunk_size"]) < 1:
        raise ValueError("A2 batch and chunk sizes must be positive")
    if float(config["amp_initial_scale"]) <= 0:
        raise ValueError("A2 AMP initial scale must be positive")


def make_case_loader(
    dataset: A2CaseSequenceDataset,
    batch_size: int,
    shuffle: bool,
    seed: int,
    num_workers: int,
) -> DataLoader:
    generator = torch.Generator()
    generator.manual_seed(seed)
    return DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=shuffle,
        num_workers=num_workers,
        pin_memory=True,
        persistent_workers=num_workers > 0,
        collate_fn=collate_a2_cases,
        generator=generator,
    )


def compute_case_class_weights(dataset: A2CaseSequenceDataset) -> torch.Tensor:
    counts = Counter(
        int(dataset.rows_by_case[case_id][0]["label_id"])
        for case_id in dataset.case_ids
    )
    if set(counts) != set(range(len(CLASS_ORDER))):
        raise ValueError(f"Training parent cases do not cover all seven classes: {dict(counts)}")
    total = sum(counts.values())
    raw = np.asarray(
        [total / (len(CLASS_ORDER) * counts[i]) for i in range(len(CLASS_ORDER))],
        dtype=np.float32,
    )
    return torch.from_numpy(raw / raw.mean())


def run_case_epoch(
    model: nn.Module,
    loader: DataLoader,
    device: torch.device,
    criterion: nn.Module,
    optimizer: torch.optim.Optimizer | None = None,
    grad_scaler: torch.amp.GradScaler | None = None,
    amp_enabled: bool = True,
    gradient_clip_norm: float = 1.0,
    max_batches: int | None = None,
    frozen_local_encoder: bool = False,
) -> dict:
    training = optimizer is not None
    model.train(training)
    if training and frozen_local_encoder:
        model.temporal_encoder.eval()
        model.graph_encoder.eval()
    total_loss = 0.0
    total_cases = 0
    logits_rows: list[np.ndarray] = []
    label_rows: list[np.ndarray] = []
    case_ids: list[str] = []
    attention_by_case: dict[str, list[dict]] = {}
    context = torch.enable_grad if training else torch.no_grad
    with context():
        for batch_index, batch in enumerate(loader):
            if max_batches is not None and batch_index >= max_batches:
                break
            x = batch["x"].to(device, non_blocking=True)
            tau = batch["tau_normalized"].to(device, non_blocking=True)
            mask = batch["mask"].to(device, non_blocking=True)
            y = batch["y"].to(device, non_blocking=True)
            if training:
                optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=amp_enabled):
                details = model(x, tau, mask, return_details=True)
                logits = details["logits"]
                loss_values = criterion(logits, y)
                loss = loss_values.mean() if loss_values.ndim else loss_values
            if training:
                if grad_scaler is None:
                    raise ValueError("A2 training requires a GradScaler")
                grad_scaler.scale(loss).backward()
                grad_scaler.unscale_(optimizer)
                nn.utils.clip_grad_norm_(model.parameters(), gradient_clip_norm)
                grad_scaler.step(optimizer)
                grad_scaler.update()
            batch_size = y.shape[0]
            total_loss += float(loss.detach()) * batch_size
            total_cases += batch_size
            logits_rows.append(logits.detach().float().cpu().numpy())
            label_rows.append(y.detach().cpu().numpy())
            attention = details["attention"].detach().float().cpu()
            for i, case_id in enumerate(batch["parent_case_ids"]):
                length = int(batch["sequence_lengths"][i])
                attention_by_case[case_id] = [
                    {
                        "parent_case_id": case_id,
                        "window_id": batch["window_ids"][i][t],
                        "case_window_index": t,
                        "tau_start_s": float(batch["tau_start_s"][i, t]),
                        "tau_end_s": float(batch["tau_end_s"][i, t]),
                        "attention": float(attention[i, t]),
                    }
                    for t in range(length)
                ]
            case_ids.extend(batch["parent_case_ids"])
    if total_cases == 0:
        raise RuntimeError("A2 epoch produced zero parent cases")

    logits_array = np.concatenate(logits_rows)
    labels_array = np.concatenate(label_rows).astype(np.int64)
    predictions = logits_array.argmax(axis=1)
    probabilities = torch.from_numpy(logits_array).softmax(dim=1).numpy()
    metrics = metric_block(labels_array, predictions)
    case_predictions = [
        {
            "parent_case_id": case_id,
            "true_label": int(labels_array[i]),
            "true_class": CLASS_ORDER[int(labels_array[i])],
            "predicted_label": int(predictions[i]),
            "predicted_class": CLASS_ORDER[int(predictions[i])],
            **{f"p_{name}": float(probabilities[i, j]) for j, name in enumerate(CLASS_ORDER)},
        }
        for i, case_id in enumerate(case_ids)
    ]
    prediction_by_case = {row["parent_case_id"]: row for row in case_predictions}
    attention_rows = []
    for case_id in case_ids:
        prediction = prediction_by_case[case_id]
        for row in attention_by_case[case_id]:
            attention_rows.append({
                **row,
                "true_class": prediction["true_class"],
                "predicted_class": prediction["predicted_class"],
            })
    return {
        "loss": total_loss / total_cases,
        "sample_count": total_cases,
        "case": metrics,
        "case_predictions": case_predictions,
        "attention_rows": attention_rows,
    }


def relative_events(case_id: str) -> dict[str, float]:
    path = DATASET_ROOT / "events" / f"{case_id}_events.csv"
    values: dict[str, float] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = {row["event"]: row["time_s"] for row in csv.DictReader(stream)}
    t_s = float(rows["t_S"])
    for name in EVENT_NAMES:
        value = float(rows[name])
        values[name] = value - t_s if math.isfinite(value) else float("nan")
    return values


def save_attention_figure(path: Path, attention_rows: list[dict]) -> None:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in attention_rows:
        grouped[row["parent_case_id"]].append(row)
    case_ids = sorted(grouped)
    columns = 3
    rows = math.ceil(len(case_ids) / columns)
    fig, axes = plt.subplots(rows, columns, figsize=(15, 3.6 * rows), squeeze=False)
    colors = {
        "t_S": "black", "t_CMT_command": "tab:green", "t_ADS1": "tab:orange",
        "t_ADS4": "tab:red", "t_IRWST_pressure": "tab:purple",
    }
    for index, case_id in enumerate(case_ids):
        ax = axes[index // columns][index % columns]
        values = sorted(grouped[case_id], key=lambda row: int(row["case_window_index"]))
        ax.plot([float(row["tau_end_s"]) for row in values], [float(row["attention"]) for row in values])
        for event_name, event_tau in relative_events(case_id).items():
            if math.isfinite(event_tau):
                ax.axvline(event_tau, color=colors[event_name], alpha=0.55, linewidth=1,
                           label=EVENT_LABELS[event_name])
        ax.set_xlim(0, max(float(row["tau_end_s"]) for row in values))
        ax.set_title(f"{case_id}: {values[0]['true_class']}→{values[0]['predicted_class']}")
        ax.set_xlabel("Seconds after S (window end)")
        ax.set_ylabel("Attention")
        ax.grid(alpha=0.2)
        if index == 0:
            handles, labels = ax.get_legend_handles_labels()
            unique = dict(zip(labels, handles))
            ax.legend(unique.values(), unique.keys(), fontsize=7, loc="upper right")
    for index in range(len(case_ids), rows * columns):
        axes[index // columns][index % columns].axis("off")
    fig.suptitle("A2 temporal attention with observed event markers")
    fig.tight_layout()
    fig.savefig(path, dpi=170)
    plt.close(fig)


def save_case_evaluation(output_dir: Path, prefix: str, result: dict) -> None:
    metrics = {"loss": result["loss"], "sample_count": result["sample_count"], "case": result["case"]}
    (output_dir / f"{prefix}_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_rows(output_dir / f"{prefix}_case_predictions.csv", result["case_predictions"])
    write_rows(output_dir / f"{prefix}_time_attention.csv", result["attention_rows"])
    save_confusion(
        output_dir / f"{prefix}_case_confusion_matrix.png",
        result["case"]["confusion_matrix"],
        f"A2 {prefix} parent-case confusion matrix",
    )
    save_attention_figure(output_dir / f"{prefix}_attention_vs_time.png", result["attention_rows"])


def save_training_curves(output_dir: Path, history: list[dict]) -> None:
    epochs = [row["epoch"] for row in history]
    fig, axes = plt.subplots(2, 1, figsize=(9, 7.5), sharex=True)
    axes[0].plot(epochs, [row["train_loss"] for row in history], label="Train")
    axes[0].plot(epochs, [row["val_loss"] for row in history], label="Validation")
    axes[0].set_ylabel("Case cross-entropy")
    axes[0].legend()
    axes[0].grid(alpha=0.25)
    axes[1].plot(epochs, [row["train_case_macro_f1"] for row in history], label="Train")
    axes[1].plot(epochs, [row["val_case_macro_f1"] for row in history], label="Validation")
    axes[1].set_ylabel("Parent-case macro-F1")
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylim(-0.02, 1.02)
    axes[1].legend()
    axes[1].grid(alpha=0.25)
    fig.suptitle("A2-SAGE case-level training history")
    fig.tight_layout()
    fig.savefig(output_dir / "training_curves.png", dpi=180)
    plt.close(fig)


def train(scaler_id: str, output_dir: Path, config: dict) -> dict:
    validate_config(config)
    if not torch.cuda.is_available():
        raise RuntimeError("Formal A2 training requires CUDA")
    start_time = perf_counter()
    seed = int(config["seed"])
    set_reproducible_seed(seed)
    device = torch.device("cuda:0")
    datasets = {
        role: A2CaseSequenceDataset(scaler_id, role, preload_cases=True)
        for role in ("train", "val", "test")
    }
    loaders = {
        role: make_case_loader(
            dataset, int(config["batch_size"]), role == "train", seed,
            int(config["num_workers"]),
        )
        for role, dataset in datasets.items()
    }
    class_weights = compute_case_class_weights(datasets["train"]).to(device)
    model = A2UnifiedSAGEGRUAttention(
        hidden_dim=64,
        dropout=0.1,
        window_chunk_size=int(config["window_chunk_size"]),
        checkpoint_local_encoder=bool(config["checkpoint_local_encoder"]),
    ).to(device)
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=float(config["learning_rate"]), weight_decay=float(config["weight_decay"])
    )
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="max", factor=float(config["scheduler"]["factor"]),
        patience=int(config["scheduler"]["patience"]),
        min_lr=float(config["scheduler"]["minimum_learning_rate"]),
    )
    grad_scaler = torch.amp.GradScaler(
        "cuda",
        enabled=bool(config["amp_enabled"]),
        init_scale=float(config["amp_initial_scale"]),
    )
    output_dir.mkdir(parents=True, exist_ok=False)
    (output_dir / "trainer_config_snapshot.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    history = []
    best_score = -float("inf")
    best_epoch = 0
    stale_epochs = 0
    checkpoint_path = output_dir / "best_model.pt"
    for epoch in range(1, int(config["max_epochs"]) + 1):
        train_result = run_case_epoch(
            model, loaders["train"], device, criterion, optimizer, grad_scaler,
            bool(config["amp_enabled"]), float(config["gradient_clip_norm"]),
        )
        val_result = run_case_epoch(
            model, loaders["val"], device, criterion, None, None,
            bool(config["amp_enabled"]), float(config["gradient_clip_norm"]),
        )
        score = val_result["case"]["macro_f1"]
        scheduler.step(score)
        history.append({
            "epoch": epoch,
            "learning_rate": optimizer.param_groups[0]["lr"],
            "train_loss": train_result["loss"],
            "train_case_macro_f1": train_result["case"]["macro_f1"],
            "val_loss": val_result["loss"],
            "val_case_macro_f1": score,
            "val_case_balanced_accuracy": val_result["case"]["balanced_accuracy"],
        })
        improved = score > best_score + float(config["early_stopping"]["minimum_delta"])
        if improved:
            best_score = score
            best_epoch = epoch
            stale_epochs = 0
            torch.save({
                "experiment": "A2_SAGE",
                "model_state_dict": model.state_dict(),
                "epoch": epoch,
                "validation_parent_case_macro_f1": score,
                "class_order": CLASS_ORDER,
                "scaler_id": scaler_id,
                "seed": seed,
            }, checkpoint_path)
            save_case_evaluation(output_dir, "best_validation", val_result)
        else:
            stale_epochs += 1
        write_rows(output_dir / "training_history.csv", history)
        print(json.dumps({
            "experiment": "A2_SAGE", "epoch": epoch,
            "learning_rate": optimizer.param_groups[0]["lr"],
            "train_loss": round(train_result["loss"], 6),
            "train_case_macro_f1": round(train_result["case"]["macro_f1"], 6),
            "val_loss": round(val_result["loss"], 6),
            "val_case_macro_f1": round(score, 6),
            "best_val_case_macro_f1": round(best_score, 6),
            "stale_epochs": stale_epochs,
        }, ensure_ascii=False), flush=True)
        if stale_epochs >= int(config["early_stopping"]["patience"]):
            break

    save_training_curves(output_dir, history)
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
    model.load_state_dict(checkpoint["model_state_dict"])
    test_result = run_case_epoch(
        model, loaders["test"], device, criterion, None, None,
        bool(config["amp_enabled"]), float(config["gradient_clip_norm"]),
    )
    save_case_evaluation(output_dir, "test", test_result)
    summary = {
        "status": "COMPLETE",
        "experiment": "A2_SAGE",
        "scaler_id": scaler_id,
        "best_epoch": best_epoch,
        "epochs_executed": len(history),
        "best_validation_parent_case_macro_f1": best_score,
        "test_parent_case_macro_f1": test_result["case"]["macro_f1"],
        "test_parent_case_balanced_accuracy": test_result["case"]["balanced_accuracy"],
        "trainable_parameter_count": sum(p.numel() for p in model.parameters() if p.requires_grad),
        "training_time_seconds": perf_counter() - start_time,
        "class_weights_from_parent_case_counts": class_weights.detach().cpu().tolist(),
        "test_evaluated_after_best_validation_checkpoint": True,
        "time_attention_saved": True,
    }
    (output_dir / "run_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--fixed-split", action="store_true")
    group.add_argument("--cv-fold", type=int, choices=range(4))
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument("--output-dir", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    scaler_id = f"cv_fold_{args.cv_fold}" if args.cv_fold is not None else "fixed_split"
    config = json.loads(args.config.read_text(encoding="utf-8"))
    output_dir = (
        args.output_dir.resolve() if args.output_dir else
        V1_ROOT / "runs" / "A2_SAGE" / scaler_id / datetime.now().strftime("%Y%m%d_%H%M%S")
    )
    print(json.dumps(train(scaler_id, output_dir, config), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
