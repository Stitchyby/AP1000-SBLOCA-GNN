"""Formal leakage-safe trainer for Minimal Graph V0."""

from __future__ import annotations

import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
import torch
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)
from torch import nn
from torch.utils.data import DataLoader

from model_v0 import GNN_ROOT, MinimalGraphV0
from torch_dataset_v0 import V0TorchWindowDataset, collate_v0


CONFIG_PATH = GNN_ROOT / "data" / "trainer" / "trainer_config_v0.json"
CLASS_ORDER = MinimalGraphV0.CLASS_ORDER


def set_reproducible_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True


def make_dataloader(
    dataset: V0TorchWindowDataset,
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
        collate_fn=collate_v0,
        generator=generator,
    )


def compute_class_weights(dataset: V0TorchWindowDataset) -> torch.Tensor:
    counts = Counter(int(row["label_id"]) for row in dataset.source.rows)
    if set(counts) != set(range(len(CLASS_ORDER))):
        raise ValueError(f"Training split does not cover all seven classes: {dict(counts)}")
    total = sum(counts.values())
    raw = np.asarray([total / (len(CLASS_ORDER) * counts[i]) for i in range(7)], dtype=np.float32)
    return torch.from_numpy(raw / raw.mean())


def metric_block(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    labels = np.arange(len(CLASS_ORDER))
    precision, recall, f1, support = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, zero_division=0
    )
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
        "per_class": {
            class_name: {
                "precision": float(precision[i]),
                "recall": float(recall[i]),
                "f1": float(f1[i]),
                "support": int(support[i]),
            }
            for i, class_name in enumerate(CLASS_ORDER)
        },
    }


def summarize_predictions(
    logits: np.ndarray,
    labels: np.ndarray,
    parent_case_ids: list[str],
    window_ids: list[str],
) -> dict:
    window_pred = logits.argmax(axis=1)
    window_metrics = metric_block(labels, window_pred)
    grouped_logits: dict[str, list[np.ndarray]] = defaultdict(list)
    grouped_labels: dict[str, set[int]] = defaultdict(set)
    for logit, label, case_id in zip(logits, labels, parent_case_ids):
        grouped_logits[case_id].append(logit)
        grouped_labels[case_id].add(int(label))
    case_ids = sorted(grouped_logits)
    case_logits = []
    case_labels = []
    for case_id in case_ids:
        if len(grouped_labels[case_id]) != 1:
            raise ValueError(f"{case_id}: inconsistent labels within parent case")
        case_logits.append(np.mean(grouped_logits[case_id], axis=0))
        case_labels.append(next(iter(grouped_labels[case_id])))
    case_logits_array = np.asarray(case_logits)
    case_labels_array = np.asarray(case_labels, dtype=np.int64)
    case_pred = case_logits_array.argmax(axis=1)
    case_metrics = metric_block(case_labels_array, case_pred)
    probabilities = torch.from_numpy(logits).softmax(dim=1).numpy()
    case_probabilities = torch.from_numpy(case_logits_array).softmax(dim=1).numpy()
    return {
        "window": window_metrics,
        "case": case_metrics,
        "window_predictions": [
            {
                "window_id": window_id,
                "parent_case_id": case_id,
                "true_label": int(label),
                "true_class": CLASS_ORDER[int(label)],
                "predicted_label": int(pred),
                "predicted_class": CLASS_ORDER[int(pred)],
                **{f"p_{name}": float(probabilities[i, j]) for j, name in enumerate(CLASS_ORDER)},
            }
            for i, (window_id, case_id, label, pred) in enumerate(
                zip(window_ids, parent_case_ids, labels, window_pred)
            )
        ],
        "case_predictions": [
            {
                "parent_case_id": case_id,
                "window_count": len(grouped_logits[case_id]),
                "true_label": int(case_labels_array[i]),
                "true_class": CLASS_ORDER[int(case_labels_array[i])],
                "predicted_label": int(case_pred[i]),
                "predicted_class": CLASS_ORDER[int(case_pred[i])],
                **{f"p_{name}": float(case_probabilities[i, j]) for j, name in enumerate(CLASS_ORDER)},
            }
            for i, case_id in enumerate(case_ids)
        ],
    }


def run_epoch(
    model: nn.Module,
    loader: DataLoader,
    device: torch.device,
    criterion: nn.Module,
    optimizer: torch.optim.Optimizer | None = None,
    grad_scaler: torch.amp.GradScaler | None = None,
    amp_enabled: bool = True,
    gradient_clip_norm: float = 1.0,
    max_batches: int | None = None,
) -> dict:
    training = optimizer is not None
    model.train(training)
    total_loss = 0.0
    total_samples = 0
    all_logits: list[np.ndarray] = []
    all_labels: list[np.ndarray] = []
    all_cases: list[str] = []
    all_windows: list[str] = []
    context = torch.enable_grad if training else torch.no_grad
    with context():
        for batch_index, batch in enumerate(loader):
            if max_batches is not None and batch_index >= max_batches:
                break
            x = batch["x"].to(device, non_blocking=True)
            y = batch["y"].to(device, non_blocking=True)
            if training:
                optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=amp_enabled):
                logits = model(x)
                loss = criterion(logits, y)
            if training:
                if grad_scaler is None:
                    raise ValueError("Training requires a GradScaler")
                grad_scaler.scale(loss).backward()
                grad_scaler.unscale_(optimizer)
                nn.utils.clip_grad_norm_(model.parameters(), gradient_clip_norm)
                grad_scaler.step(optimizer)
                grad_scaler.update()
            batch_size = y.shape[0]
            total_loss += float(loss.detach()) * batch_size
            total_samples += batch_size
            all_logits.append(logits.detach().float().cpu().numpy())
            all_labels.append(y.detach().cpu().numpy())
            all_cases.extend(batch["parent_case_ids"])
            all_windows.extend(batch["window_ids"])
    if total_samples == 0:
        raise RuntimeError("Epoch produced zero samples")
    summary = summarize_predictions(
        np.concatenate(all_logits), np.concatenate(all_labels), all_cases, all_windows
    )
    summary["loss"] = total_loss / total_samples
    summary["sample_count"] = total_samples
    return summary


def write_rows(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def save_confusion(path: Path, matrix: list[list[int]], title: str) -> None:
    fig, ax = plt.subplots(figsize=(7.2, 6.2))
    sns.heatmap(
        np.asarray(matrix), annot=True, fmt="d", cmap="Blues", cbar=False,
        xticklabels=CLASS_ORDER, yticklabels=CLASS_ORDER, ax=ax,
    )
    ax.set_xlabel("Predicted class")
    ax.set_ylabel("True class")
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(path, dpi=180)
    plt.close(fig)


def save_training_curves(output_dir: Path, history: list[dict]) -> None:
    epochs = [int(row["epoch"]) for row in history]
    fig, axes = plt.subplots(3, 1, figsize=(9.2, 10.5), sharex=True)
    axes[0].plot(epochs, [float(row["train_loss"]) for row in history], label="Train")
    axes[0].plot(epochs, [float(row["val_loss"]) for row in history], label="Validation")
    axes[0].set_ylabel("Cross-entropy loss")
    axes[0].legend()
    axes[0].grid(alpha=0.25)
    axes[1].plot(
        epochs, [float(row["train_case_macro_f1"]) for row in history], label="Train case macro-F1"
    )
    axes[1].plot(
        epochs, [float(row["val_case_macro_f1"]) for row in history], label="Validation case macro-F1"
    )
    axes[1].plot(
        epochs, [float(row["val_window_macro_f1"]) for row in history],
        label="Validation window macro-F1", alpha=0.7,
    )
    axes[1].set_ylabel("Macro-F1")
    axes[1].set_ylim(-0.02, 1.02)
    axes[1].legend()
    axes[1].grid(alpha=0.25)
    axes[2].step(
        epochs, [float(row["learning_rate"]) for row in history], where="post"
    )
    axes[2].set_yscale("log")
    axes[2].set_ylabel("Learning rate")
    axes[2].set_xlabel("Epoch")
    axes[2].grid(alpha=0.25)
    fig.suptitle("Minimal Graph V0 training history")
    fig.tight_layout()
    fig.savefig(output_dir / "training_curves.png", dpi=180)
    plt.close(fig)


def save_evaluation(output_dir: Path, prefix: str, result: dict) -> None:
    metrics = {key: value for key, value in result.items() if key not in {"window_predictions", "case_predictions"}}
    (output_dir / f"{prefix}_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    write_rows(output_dir / f"{prefix}_window_predictions.csv", result["window_predictions"])
    write_rows(output_dir / f"{prefix}_case_predictions.csv", result["case_predictions"])
    save_confusion(
        output_dir / f"{prefix}_case_confusion_matrix.png",
        result["case"]["confusion_matrix"],
        f"{prefix.capitalize()} parent-case confusion matrix",
    )
    save_confusion(
        output_dir / f"{prefix}_window_confusion_matrix.png",
        result["window"]["confusion_matrix"],
        f"{prefix.capitalize()} window confusion matrix",
    )


def train(scaler_id: str, output_dir: Path, config: dict) -> dict:
    seed = int(config["seed"])
    set_reproducible_seed(seed)
    device = torch.device("cuda:0")
    datasets = {
        role: V0TorchWindowDataset(scaler_id, role, preload_cases=True)
        for role in ("train", "val", "test")
    }
    loaders = {
        role: make_dataloader(
            dataset,
            int(config["batch_size"]),
            role == "train",
            seed,
            int(config["num_workers"]),
        )
        for role, dataset in datasets.items()
    }
    class_weights = compute_class_weights(datasets["train"]).to(device)
    model = MinimalGraphV0(hidden_dim=64, dropout=0.1).to(device)
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=float(config["learning_rate"]), weight_decay=float(config["weight_decay"])
    )
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer,
        mode="max",
        factor=float(config["scheduler"]["factor"]),
        patience=int(config["scheduler"]["patience"]),
        min_lr=float(config["scheduler"]["minimum_learning_rate"]),
    )
    grad_scaler = torch.amp.GradScaler("cuda", enabled=bool(config["amp_enabled"]))
    output_dir.mkdir(parents=True, exist_ok=False)
    (output_dir / "trainer_config_snapshot.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    history: list[dict] = []
    best_score = -float("inf")
    best_epoch = 0
    stale_epochs = 0
    checkpoint_path = output_dir / "best_model.pt"
    for epoch in range(1, int(config["max_epochs"]) + 1):
        train_result = run_epoch(
            model, loaders["train"], device, criterion, optimizer, grad_scaler,
            bool(config["amp_enabled"]), float(config["gradient_clip_norm"]),
        )
        val_result = run_epoch(
            model, loaders["val"], device, criterion, None, None,
            bool(config["amp_enabled"]), float(config["gradient_clip_norm"]),
        )
        score = val_result["case"]["macro_f1"]
        scheduler.step(score)
        history.append(
            {
                "epoch": epoch,
                "learning_rate": optimizer.param_groups[0]["lr"],
                "train_loss": train_result["loss"],
                "train_window_macro_f1": train_result["window"]["macro_f1"],
                "train_case_macro_f1": train_result["case"]["macro_f1"],
                "val_loss": val_result["loss"],
                "val_window_macro_f1": val_result["window"]["macro_f1"],
                "val_case_macro_f1": score,
                "val_case_balanced_accuracy": val_result["case"]["balanced_accuracy"],
            }
        )
        improved = score > best_score + float(config["early_stopping"]["minimum_delta"])
        if improved:
            best_score = score
            best_epoch = epoch
            stale_epochs = 0
            torch.save(
                {
                    "model_state_dict": model.state_dict(),
                    "epoch": epoch,
                    "validation_parent_case_macro_f1": score,
                    "class_order": CLASS_ORDER,
                    "scaler_id": scaler_id,
                    "seed": seed,
                },
                checkpoint_path,
            )
            save_evaluation(output_dir, "best_validation", val_result)
        else:
            stale_epochs += 1
        write_rows(output_dir / "training_history.csv", history)
        print(
            json.dumps(
                {
                    "epoch": epoch,
                    "learning_rate": optimizer.param_groups[0]["lr"],
                    "train_loss": round(train_result["loss"], 6),
                    "train_case_macro_f1": round(train_result["case"]["macro_f1"], 6),
                    "val_loss": round(val_result["loss"], 6),
                    "val_case_macro_f1": round(score, 6),
                    "best_val_case_macro_f1": round(best_score, 6),
                    "stale_epochs": stale_epochs,
                },
                ensure_ascii=False,
            ),
            flush=True,
        )
        if stale_epochs >= int(config["early_stopping"]["patience"]):
            break

    save_training_curves(output_dir, history)

    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
    model.load_state_dict(checkpoint["model_state_dict"])
    test_result = run_epoch(
        model, loaders["test"], device, criterion, None, None,
        bool(config["amp_enabled"]), float(config["gradient_clip_norm"]),
    )
    save_evaluation(output_dir, "test", test_result)
    run_summary = {
        "status": "COMPLETE",
        "scaler_id": scaler_id,
        "best_epoch": best_epoch,
        "epochs_executed": len(history),
        "best_validation_parent_case_macro_f1": best_score,
        "test_parent_case_macro_f1": test_result["case"]["macro_f1"],
        "test_parent_case_balanced_accuracy": test_result["case"]["balanced_accuracy"],
        "class_weights": class_weights.detach().cpu().tolist(),
        "test_evaluated_after_best_validation_checkpoint": True,
    }
    (output_dir / "run_summary.json").write_text(
        json.dumps(run_summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return run_summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--fixed-split", action="store_true", help="Use fixed_split scaler (default)")
    group.add_argument("--cv-fold", type=int, choices=range(4), help="Use cv_fold_0..3 scaler")
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument("--output-dir", type=Path)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    scaler_id = f"cv_fold_{args.cv_fold}" if args.cv_fold is not None else "fixed_split"
    config = json.loads(args.config.read_text(encoding="utf-8"))
    if args.output_dir is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir = GNN_ROOT / "runs" / "model_v0" / scaler_id / timestamp
    else:
        output_dir = args.output_dir.resolve()
    print(json.dumps(train(scaler_id, output_dir, config), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
