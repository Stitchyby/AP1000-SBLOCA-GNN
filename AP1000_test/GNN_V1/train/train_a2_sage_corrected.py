"""Corrected A2 training protocol for very small parent-case folds."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from time import perf_counter

import torch
from torch import nn


V1_ROOT = Path(__file__).resolve().parents[1]
TRAIN_ROOT = V1_ROOT / "train"
MODEL_ROOT = V1_ROOT / "models"
PREPROCESS_ROOT = V1_ROOT / "preprocessing"
for path in (TRAIN_ROOT, MODEL_ROOT, PREPROCESS_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from a2_sage_gru_attention import A2UnifiedSAGEGRUAttention  # noqa: E402
from case_dataset_a2 import A2CaseSequenceDataset  # noqa: E402
from train_a2_sage import (  # noqa: E402
    CLASS_ORDER,
    compute_case_class_weights,
    make_case_loader,
    run_case_epoch,
    save_case_evaluation,
    save_training_curves,
    set_reproducible_seed,
    write_rows,
)


CONFIG_PATH = V1_ROOT / "config" / "trainer_a2_sage_corrected.json"
LOCAL_PREFIXES = ("temporal_encoder.", "graph_encoder.")


def validate_config(config: dict) -> None:
    if config.get("experiment") != "A2_SAGE_CORRECTED":
        raise ValueError("Corrected trainer config must identify A2_SAGE_CORRECTED")
    required = {
        "seed", "batch_size", "num_workers", "max_epochs", "minimum_epochs",
        "phase1_frozen_local_epochs", "phase1_learning_rate",
        "phase2_new_module_learning_rate", "phase2_local_encoder_learning_rate",
        "weight_decay", "gradient_clip_norm", "amp_enabled", "amp_initial_scale",
        "window_chunk_size", "checkpoint_local_encoder", "a1_checkpoint_root",
        "scheduler", "early_stopping",
    }
    missing = sorted(required - set(config))
    if missing:
        raise ValueError(f"Corrected A2 config missing keys: {missing}")
    phase1 = int(config["phase1_frozen_local_epochs"])
    minimum = int(config["minimum_epochs"])
    maximum = int(config["max_epochs"])
    if not 0 < phase1 < minimum <= maximum:
        raise ValueError("Expected 0 < frozen epochs < minimum epochs <= maximum epochs")
    if int(config["batch_size"]) != 1:
        raise ValueError("This controlled corrected protocol is defined for one parent case per batch")


def a1_checkpoint_path(config: dict, scaler_id: str) -> Path:
    root = Path(config["a1_checkpoint_root"])
    if not root.is_absolute():
        root = V1_ROOT / root
    return root / scaler_id.replace("cv_fold_", "fold_") / "best_model.pt"


def load_a1_local_encoder(model: nn.Module, checkpoint_path: Path, scaler_id: str) -> dict:
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    if checkpoint.get("experiment") != "A1_SAGE" or checkpoint.get("scaler_id") != scaler_id:
        raise ValueError("A1 checkpoint experiment/fold identity mismatch")
    source = checkpoint["model_state_dict"]
    local = {key: value for key, value in source.items() if key.startswith(LOCAL_PREFIXES)}
    expected = {key for key in model.state_dict() if key.startswith(LOCAL_PREFIXES)}
    if set(local) != expected:
        raise ValueError("A1 and A2 local encoder state dictionaries do not match exactly")
    result = model.load_state_dict(local, strict=False)
    if set(result.missing_keys) != set(model.state_dict()) - expected or result.unexpected_keys:
        raise ValueError("Unexpected state-dictionary result while loading A1 local encoder")
    return {
        "path": str(checkpoint_path),
        "source_epoch": int(checkpoint["epoch"]),
        "source_validation_parent_case_macro_f1": float(checkpoint["validation_parent_case_macro_f1"]),
        "loaded_tensor_count": len(local),
    }


def set_local_trainable(model: nn.Module, trainable: bool) -> None:
    for name, parameter in model.named_parameters():
        if name.startswith(LOCAL_PREFIXES):
            parameter.requires_grad_(trainable)


def split_parameters(model: nn.Module) -> tuple[list[nn.Parameter], list[nn.Parameter]]:
    local, new = [], []
    for name, parameter in model.named_parameters():
        (local if name.startswith(LOCAL_PREFIXES) else new).append(parameter)
    return local, new


def checkpoint_improved(
    macro_f1: float,
    validation_loss: float,
    best_macro_f1: float,
    best_validation_loss: float,
    f1_delta: float,
    loss_delta: float,
) -> tuple[bool, str]:
    if macro_f1 > best_macro_f1 + f1_delta:
        return True, "higher_macro_f1"
    if abs(macro_f1 - best_macro_f1) <= f1_delta and validation_loss < best_validation_loss - loss_delta:
        return True, "lower_validation_loss_tie_break"
    return False, "not_improved"


def make_optimizer(model: nn.Module, config: dict, phase: int) -> torch.optim.Optimizer:
    local, new = split_parameters(model)
    if phase == 1:
        return torch.optim.AdamW(
            [parameter for parameter in new if parameter.requires_grad],
            lr=float(config["phase1_learning_rate"]),
            weight_decay=float(config["weight_decay"]),
        )
    return torch.optim.AdamW(
        [
            {"params": new, "lr": float(config["phase2_new_module_learning_rate"]), "group_name": "case_modules"},
            {"params": local, "lr": float(config["phase2_local_encoder_learning_rate"]), "group_name": "local_encoder"},
        ],
        weight_decay=float(config["weight_decay"]),
    )


def train(scaler_id: str, output_dir: Path, config: dict) -> dict:
    validate_config(config)
    if not torch.cuda.is_available():
        raise RuntimeError("Corrected A2 formal training requires CUDA")
    start = perf_counter()
    seed = int(config["seed"])
    set_reproducible_seed(seed)
    device = torch.device("cuda:0")
    datasets = {role: A2CaseSequenceDataset(scaler_id, role, preload_cases=True) for role in ("train", "val", "test")}
    loaders = {
        role: make_case_loader(dataset, 1, role == "train", seed, int(config["num_workers"]))
        for role, dataset in datasets.items()
    }
    weights = compute_case_class_weights(datasets["train"]).to(device)
    criterion = nn.CrossEntropyLoss(weight=weights, reduction="none")
    model = A2UnifiedSAGEGRUAttention(
        hidden_dim=64,
        dropout=0.1,
        window_chunk_size=int(config["window_chunk_size"]),
        checkpoint_local_encoder=bool(config["checkpoint_local_encoder"]),
    ).to(device)
    pretraining = load_a1_local_encoder(model, a1_checkpoint_path(config, scaler_id), scaler_id)
    set_local_trainable(model, False)
    optimizer = make_optimizer(model, config, phase=1)
    scaler = torch.amp.GradScaler("cuda", enabled=bool(config["amp_enabled"]), init_scale=float(config["amp_initial_scale"]))
    scheduler = None
    output_dir.mkdir(parents=True, exist_ok=False)
    (output_dir / "trainer_config_snapshot.json").write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (output_dir / "pretrained_local_encoder.json").write_text(json.dumps(pretraining, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    history = []
    best_score = -float("inf")
    best_loss = float("inf")
    best_epoch = 0
    best_reason = ""
    stale_epochs = 0
    phase1_epochs = int(config["phase1_frozen_local_epochs"])
    checkpoint_path = output_dir / "best_model.pt"
    for epoch in range(1, int(config["max_epochs"]) + 1):
        if epoch == phase1_epochs + 1:
            set_local_trainable(model, True)
            optimizer = make_optimizer(model, config, phase=2)
            scaler = torch.amp.GradScaler("cuda", enabled=bool(config["amp_enabled"]), init_scale=float(config["amp_initial_scale"]))
            scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
                optimizer,
                mode="max",
                factor=float(config["scheduler"]["factor"]),
                patience=int(config["scheduler"]["patience"]),
                min_lr=float(config["scheduler"]["minimum_learning_rate"]),
            )
            stale_epochs = 0
        phase = 1 if epoch <= phase1_epochs else 2
        train_result = run_case_epoch(
            model, loaders["train"], device, criterion, optimizer, scaler,
            bool(config["amp_enabled"]), float(config["gradient_clip_norm"]),
            frozen_local_encoder=phase == 1,
        )
        val_result = run_case_epoch(
            model, loaders["val"], device, criterion, None, None,
            bool(config["amp_enabled"]), float(config["gradient_clip_norm"]),
        )
        score = float(val_result["case"]["macro_f1"])
        val_loss = float(val_result["loss"])
        if scheduler is not None:
            scheduler.step(score)
        improved, reason = checkpoint_improved(
            score, val_loss, best_score, best_loss,
            float(config["early_stopping"]["macro_f1_minimum_delta"]),
            float(config["early_stopping"]["loss_minimum_delta"]),
        )
        if improved:
            best_score, best_loss, best_epoch, best_reason = score, val_loss, epoch, reason
            if epoch >= int(config["minimum_epochs"]):
                stale_epochs = 0
            torch.save({
                "experiment": "A2_SAGE_CORRECTED", "model_state_dict": model.state_dict(),
                "epoch": epoch, "validation_parent_case_macro_f1": score,
                "validation_parent_case_loss": val_loss, "selection_reason": reason,
                "class_order": CLASS_ORDER, "scaler_id": scaler_id, "seed": seed,
                "a1_pretraining": pretraining,
            }, checkpoint_path)
            save_case_evaluation(output_dir, "best_validation", val_result)
        elif epoch >= int(config["minimum_epochs"]):
            stale_epochs += 1
        history.append({
            "epoch": epoch, "phase": phase,
            "learning_rate": optimizer.param_groups[0]["lr"],
            "case_module_learning_rate": optimizer.param_groups[0]["lr"],
            "local_encoder_learning_rate": 0.0 if phase == 1 else optimizer.param_groups[1]["lr"],
            "train_loss": train_result["loss"], "train_case_macro_f1": train_result["case"]["macro_f1"],
            "val_loss": val_loss, "val_case_macro_f1": score,
            "checkpoint_updated": improved, "checkpoint_reason": reason,
        })
        write_rows(output_dir / "training_history.csv", history)
        print(json.dumps({
            "experiment": "A2_SAGE_CORRECTED", "epoch": epoch, "phase": phase,
            "train_loss": round(train_result["loss"], 6), "train_case_macro_f1": round(train_result["case"]["macro_f1"], 6),
            "val_loss": round(val_loss, 6), "val_case_macro_f1": round(score, 6),
            "best_val_case_macro_f1": round(best_score, 6), "best_val_loss": round(best_loss, 6),
            "checkpoint_reason": reason, "stale_epochs": stale_epochs,
        }, ensure_ascii=False), flush=True)
        if epoch >= int(config["minimum_epochs"]) and stale_epochs >= int(config["early_stopping"]["patience"]):
            break

    save_training_curves(output_dir, history)
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
    model.load_state_dict(checkpoint["model_state_dict"])
    test_result = run_case_epoch(model, loaders["test"], device, criterion, None, None, bool(config["amp_enabled"]), float(config["gradient_clip_norm"]))
    save_case_evaluation(output_dir, "test", test_result)
    summary = {
        "status": "COMPLETE", "experiment": "A2_SAGE_CORRECTED", "scaler_id": scaler_id,
        "best_epoch": best_epoch, "epochs_executed": len(history),
        "best_validation_parent_case_macro_f1": best_score,
        "best_validation_parent_case_loss": best_loss, "best_checkpoint_reason": best_reason,
        "test_parent_case_macro_f1": test_result["case"]["macro_f1"],
        "test_parent_case_balanced_accuracy": test_result["case"]["balanced_accuracy"],
        "training_time_seconds": perf_counter() - start,
        "class_weights_effective_with_batch_one": True,
        "a1_local_encoder_pretraining": pretraining,
        "test_evaluated_after_best_validation_checkpoint": True,
    }
    (output_dir / "run_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cv-fold", type=int, choices=range(4), required=True)
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    scaler_id = f"cv_fold_{args.cv_fold}"
    config = json.loads(args.config.read_text(encoding="utf-8"))
    output_dir = args.output_dir.resolve() if args.output_dir else V1_ROOT / "runs" / "A2_SAGE_CORRECTED" / scaler_id / datetime.now().strftime("%Y%m%d_%H%M%S")
    print(json.dumps(train(scaler_id, output_dir, config), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
