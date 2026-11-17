"""Formal leakage-safe trainer for the controlled A1-SAGE experiment."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from time import perf_counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import torch
from torch import nn


V1_ROOT = Path(__file__).resolve().parents[1]
V0_SCRIPT_ROOT = V1_ROOT.parent / "GNN_V0" / "scripts"
MODEL_ROOT = V1_ROOT / "models"
for path in (V0_SCRIPT_ROOT, MODEL_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from a1_sage import A1UnifiedSAGE  # noqa: E402
from torch_dataset_v0 import V0TorchWindowDataset  # noqa: E402
from train_v0 import (  # noqa: E402
    compute_class_weights,
    make_dataloader,
    run_epoch,
    save_evaluation,
    set_reproducible_seed,
    write_rows,
)


CONFIG_PATH = V1_ROOT / "config" / "trainer_a1_sage.json"
CLASS_ORDER = A1UnifiedSAGE.CLASS_ORDER


def save_training_curves(output_dir: Path, history: list[dict]) -> None:
    epochs = [int(row["epoch"]) for row in history]
    fig, axes = plt.subplots(3, 1, figsize=(9.2, 10.5), sharex=True)
    axes[0].plot(epochs, [float(row["train_loss"]) for row in history], label="Train")
    axes[0].plot(epochs, [float(row["val_loss"]) for row in history], label="Validation")
    axes[0].set_ylabel("Cross-entropy loss")
    axes[0].legend()
    axes[0].grid(alpha=0.25)
    axes[1].plot(epochs, [float(row["train_case_macro_f1"]) for row in history], label="Train case macro-F1")
    axes[1].plot(epochs, [float(row["val_case_macro_f1"]) for row in history], label="Validation case macro-F1")
    axes[1].plot(epochs, [float(row["val_window_macro_f1"]) for row in history], label="Validation window macro-F1", alpha=0.7)
    axes[1].set_ylabel("Macro-F1")
    axes[1].set_ylim(-0.02, 1.02)
    axes[1].legend()
    axes[1].grid(alpha=0.25)
    axes[2].step(epochs, [float(row["learning_rate"]) for row in history], where="post")
    axes[2].set_yscale("log")
    axes[2].set_ylabel("Learning rate")
    axes[2].set_xlabel("Epoch")
    axes[2].grid(alpha=0.25)
    fig.suptitle("A1-SAGE unified Master Graph training history")
    fig.tight_layout()
    fig.savefig(output_dir / "training_curves.png", dpi=180)
    plt.close(fig)


def validate_config(config: dict) -> None:
    if config.get("experiment") != "A1_SAGE":
        raise ValueError("Trainer config must identify experiment A1_SAGE")
    required = {
        "seed", "batch_size", "num_workers", "max_epochs", "learning_rate",
        "weight_decay", "gradient_clip_norm", "amp_enabled", "scheduler", "early_stopping",
    }
    missing = sorted(required - set(config))
    if missing:
        raise ValueError(f"Trainer config missing keys: {missing}")
    control = config.get("controlled_against_a0", {})
    if not all(control.get(key) is True for key in (
        "same_input", "same_windows", "same_scalers", "same_fold_rotation",
        "same_temporal_encoder", "same_graphsage", "same_parameter_count",
    )):
        raise ValueError("A1 controlled-comparison declarations are incomplete")


def train(scaler_id: str, output_dir: Path, config: dict) -> dict:
    validate_config(config)
    if not torch.cuda.is_available():
        raise RuntimeError("Formal A1 training requires CUDA")
    start_time = perf_counter()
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
    model = A1UnifiedSAGE(hidden_dim=64, dropout=0.1).to(device)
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
        history.append({
            "epoch": epoch,
            "learning_rate": optimizer.param_groups[0]["lr"],
            "train_loss": train_result["loss"],
            "train_window_macro_f1": train_result["window"]["macro_f1"],
            "train_case_macro_f1": train_result["case"]["macro_f1"],
            "val_loss": val_result["loss"],
            "val_window_macro_f1": val_result["window"]["macro_f1"],
            "val_case_macro_f1": score,
            "val_case_balanced_accuracy": val_result["case"]["balanced_accuracy"],
        })
        improved = score > best_score + float(config["early_stopping"]["minimum_delta"])
        if improved:
            best_score = score
            best_epoch = epoch
            stale_epochs = 0
            torch.save({
                "experiment": "A1_SAGE",
                "model_state_dict": model.state_dict(),
                "epoch": epoch,
                "validation_parent_case_macro_f1": score,
                "class_order": CLASS_ORDER,
                "scaler_id": scaler_id,
                "seed": seed,
                "master_graph_node_count": 12,
                "master_graph_edge_count": 15,
            }, checkpoint_path)
            save_evaluation(output_dir, "best_validation", val_result)
        else:
            stale_epochs += 1
        write_rows(output_dir / "training_history.csv", history)
        print(json.dumps({
            "experiment": "A1_SAGE",
            "epoch": epoch,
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
    test_result = run_epoch(
        model, loaders["test"], device, criterion, None, None,
        bool(config["amp_enabled"]), float(config["gradient_clip_norm"]),
    )
    save_evaluation(output_dir, "test", test_result)
    run_summary = {
        "status": "COMPLETE",
        "experiment": "A1_SAGE",
        "scaler_id": scaler_id,
        "best_epoch": best_epoch,
        "epochs_executed": len(history),
        "best_validation_parent_case_macro_f1": best_score,
        "test_parent_case_macro_f1": test_result["case"]["macro_f1"],
        "test_parent_case_balanced_accuracy": test_result["case"]["balanced_accuracy"],
        "trainable_parameter_count": sum(p.numel() for p in model.parameters() if p.requires_grad),
        "training_time_seconds": perf_counter() - start_time,
        "class_weights": class_weights.detach().cpu().tolist(),
        "test_evaluated_after_best_validation_checkpoint": True,
        "best_checkpoint_only": True,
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
        output_dir = V1_ROOT / "runs" / "A1_SAGE" / scaler_id / timestamp
    else:
        output_dir = args.output_dir.resolve()
    print(json.dumps(train(scaler_id, output_dir, config), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
