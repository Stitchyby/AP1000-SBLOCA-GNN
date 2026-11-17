"""Smoke-test the corrected A2 pretraining, weighting, and two-phase updates."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, Subset


V1_ROOT = Path(__file__).resolve().parents[1]
for path in (V1_ROOT / "models", V1_ROOT / "preprocessing", V1_ROOT / "train"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from a2_sage_gru_attention import A2UnifiedSAGEGRUAttention  # noqa: E402
from case_dataset_a2 import A2CaseSequenceDataset, collate_a2_cases  # noqa: E402
from train_a2_sage import compute_case_class_weights, run_case_epoch, set_reproducible_seed  # noqa: E402
from train_a2_sage_corrected import (  # noqa: E402
    CONFIG_PATH,
    LOCAL_PREFIXES,
    a1_checkpoint_path,
    checkpoint_improved,
    load_a1_local_encoder,
    make_optimizer,
    set_local_trainable,
    validate_config,
)


OUTPUT_PATH = V1_ROOT / "reports" / "a2_corrected_protocol_smoke_report.json"


def one_case_loader(dataset: A2CaseSequenceDataset, index: int) -> DataLoader:
    return DataLoader(
        Subset(dataset, [index]), batch_size=1, shuffle=False,
        num_workers=0, collate_fn=collate_a2_cases,
    )


def snapshots(model: nn.Module, local: bool) -> dict[str, torch.Tensor]:
    return {
        name: parameter.detach().clone()
        for name, parameter in model.named_parameters()
        if name.startswith(LOCAL_PREFIXES) == local
    }


def changed_count(model: nn.Module, before: dict[str, torch.Tensor]) -> int:
    current = dict(model.named_parameters())
    return sum(not torch.equal(value, current[name].detach()) for name, value in before.items())


def main() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    validate_config(config)
    if not torch.cuda.is_available():
        raise RuntimeError("Corrected A2 protocol smoke test requires CUDA")
    set_reproducible_seed(int(config["seed"]))
    device = torch.device("cuda:0")
    dataset = A2CaseSequenceDataset("cv_fold_0", "train", preload_cases=True)
    weights = compute_case_class_weights(dataset).to(device)
    criterion = nn.CrossEntropyLoss(weight=weights, reduction="none")

    zero_logits = torch.zeros(1, 7, device=device)
    low_loss = float(criterion(zero_logits, torch.tensor([int(weights.argmin())], device=device)))
    high_loss = float(criterion(zero_logits, torch.tensor([int(weights.argmax())], device=device)))
    expected_ratio = float(weights.max() / weights.min())
    observed_ratio = high_loss / low_loss
    if abs(observed_ratio - expected_ratio) > 1e-5:
        raise AssertionError("Explicit batch-one class weighting is not effective")

    model = A2UnifiedSAGEGRUAttention(
        window_chunk_size=int(config["window_chunk_size"]),
        checkpoint_local_encoder=bool(config["checkpoint_local_encoder"]),
    ).to(device)
    pretraining = load_a1_local_encoder(
        model, a1_checkpoint_path(config, "cv_fold_0"), "cv_fold_0"
    )
    loader = one_case_loader(dataset, 0)

    set_local_trainable(model, False)
    local_before_phase1 = snapshots(model, local=True)
    new_before_phase1 = snapshots(model, local=False)
    optimizer1 = make_optimizer(model, config, phase=1)
    scaler1 = torch.amp.GradScaler(
        "cuda", enabled=True, init_scale=float(config["amp_initial_scale"])
    )
    run_case_epoch(
        model, loader, device, criterion, optimizer1, scaler1, True,
        float(config["gradient_clip_norm"]), max_batches=1,
        frozen_local_encoder=True,
    )
    phase1_local_changed = changed_count(model, local_before_phase1)
    phase1_new_changed = changed_count(model, new_before_phase1)
    if phase1_local_changed != 0 or phase1_new_changed == 0:
        raise AssertionError("Frozen phase did not isolate updates to case-level modules")

    set_local_trainable(model, True)
    local_before_phase2 = snapshots(model, local=True)
    new_before_phase2 = snapshots(model, local=False)
    optimizer2 = make_optimizer(model, config, phase=2)
    scaler2 = torch.amp.GradScaler(
        "cuda", enabled=True, init_scale=float(config["amp_initial_scale"])
    )
    run_case_epoch(
        model, loader, device, criterion, optimizer2, scaler2, True,
        float(config["gradient_clip_norm"]), max_batches=1,
    )
    phase2_local_changed = changed_count(model, local_before_phase2)
    phase2_new_changed = changed_count(model, new_before_phase2)
    if phase2_local_changed == 0 or phase2_new_changed == 0:
        raise AssertionError("Fine-tuning phase did not update both parameter groups")

    higher_f1 = checkpoint_improved(0.4, 2.0, 0.3, 1.0, 1e-4, 1e-6)
    loss_tie = checkpoint_improved(0.3, 0.9, 0.3, 1.0, 1e-4, 1e-6)
    worse = checkpoint_improved(0.3, 1.1, 0.3, 1.0, 1e-4, 1e-6)
    if higher_f1 != (True, "higher_macro_f1") or loss_tie != (True, "lower_validation_loss_tie_break") or worse[0]:
        raise AssertionError("Corrected checkpoint selection rule failed")

    report = {
        "status": "PASS",
        "experiment": "A2_SAGE_CORRECTED protocol smoke test",
        "formal_training_started": False,
        "a1_local_encoder_load": {"status": "PASS", **pretraining},
        "batch_one_class_weighting": {
            "status": "PASS", "expected_weight_ratio": expected_ratio,
            "observed_loss_ratio": observed_ratio,
        },
        "phase1_frozen_local_encoder": {
            "status": "PASS", "local_parameter_tensors_changed": phase1_local_changed,
            "case_module_parameter_tensors_changed": phase1_new_changed,
        },
        "phase2_differential_learning_rates": {
            "status": "PASS",
            "case_module_learning_rate": float(config["phase2_new_module_learning_rate"]),
            "local_encoder_learning_rate": float(config["phase2_local_encoder_learning_rate"]),
            "local_parameter_tensors_changed": phase2_local_changed,
            "case_module_parameter_tensors_changed": phase2_new_changed,
        },
        "macro_f1_primary_loss_tie_break_checkpoint_rule": "PASS",
        "minimum_epoch_gate": int(config["minimum_epochs"]),
    }
    OUTPUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
