"""Smoke-test the A3 fold transfer, two-phase optimizer, and artifacts."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, Subset


V1_ROOT = Path(__file__).resolve().parents[1]
for path in (V1_ROOT / "models", V1_ROOT / "preprocessing", V1_ROOT / "train"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from a3_multiscale_sage_gru_attention import A3MultiscaleSAGEGRUAttention  # noqa: E402
from case_dataset_a3 import A3CausalMultiscaleCaseDataset, collate_a3_cases  # noqa: E402
from train_a2_sage import CLASS_ORDER, compute_case_class_weights, set_reproducible_seed  # noqa: E402
from train_a3_sage import (  # noqa: E402
    CONFIG_PATH, SCALE_PREFIXES, load_a2_corrected_common, make_optimizer,
    run_a3_epoch, save_evaluation, set_common_trainable, source_checkpoint_path,
    validate_config,
)


OUTPUT_PATH = V1_ROOT / "reports" / "a3_sage_trainer_smoke_report.json"


def loader(dataset: A3CausalMultiscaleCaseDataset, indices: list[int]) -> DataLoader:
    return DataLoader(
        Subset(dataset, indices), batch_size=1, shuffle=False,
        num_workers=0, collate_fn=collate_a3_cases,
    )


def snapshot(model: nn.Module, scale_modules: bool) -> dict[str, torch.Tensor]:
    return {
        name: parameter.detach().clone()
        for name, parameter in model.named_parameters()
        if name.startswith(SCALE_PREFIXES) == scale_modules
    }


def changed(model: nn.Module, before: dict[str, torch.Tensor]) -> int:
    current = dict(model.named_parameters())
    return sum(not torch.equal(value, current[name].detach()) for name, value in before.items())


def main() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    validate_config(config)
    if not torch.cuda.is_available():
        raise RuntimeError("A3 trainer smoke test requires CUDA")
    set_reproducible_seed(int(config["seed"]))
    torch.cuda.reset_peak_memory_stats()
    device = torch.device("cuda:0")

    source_checkpoints = []
    for fold in range(4):
        path = source_checkpoint_path(config, f"cv_fold_{fold}")
        checkpoint = torch.load(path, map_location="cpu", weights_only=False)
        if checkpoint.get("experiment") != "A2_SAGE_CORRECTED" or checkpoint.get("scaler_id") != f"cv_fold_{fold}":
            raise AssertionError("A3 source checkpoint fold mismatch")
        source_checkpoints.append({"fold": fold, "path": str(path), "epoch": int(checkpoint["epoch"])})

    train_dataset = A3CausalMultiscaleCaseDataset("cv_fold_0", "train", preload_cases=False)
    val_dataset = A3CausalMultiscaleCaseDataset("cv_fold_0", "val", preload_cases=False)
    weights = compute_case_class_weights(train_dataset).to(device)
    criterion = nn.CrossEntropyLoss(weight=weights, reduction="none")
    zero_logits = torch.zeros(1, 7, device=device)
    low = float(criterion(zero_logits, torch.tensor([int(weights.argmin())], device=device)))
    high = float(criterion(zero_logits, torch.tensor([int(weights.argmax())], device=device)))
    if abs(high / low - float(weights.max() / weights.min())) > 1e-5:
        raise AssertionError("A3 explicit batch-one class weighting failed")

    model = A3MultiscaleSAGEGRUAttention(
        window_chunk_size=int(config["window_chunk_size"]),
        checkpoint_local_encoder=bool(config["checkpoint_local_encoder"]),
    ).to(device)
    pretraining = load_a2_corrected_common(model, source_checkpoint_path(config, "cv_fold_0"), "cv_fold_0")
    one_train_loader = loader(train_dataset, [0])
    set_common_trainable(model, False)
    common_before = snapshot(model, False); scale_before = snapshot(model, True)
    optimizer1 = make_optimizer(model, config, 1)
    scaler1 = torch.amp.GradScaler("cuda", enabled=True, init_scale=float(config["amp_initial_scale"]))
    run_a3_epoch(model, one_train_loader, device, criterion, optimizer1, scaler1, True, float(config["gradient_clip_norm"]), max_batches=1, frozen_common=True)
    phase1_common_changed, phase1_scale_changed = changed(model, common_before), changed(model, scale_before)
    if phase1_common_changed != 0 or phase1_scale_changed == 0:
        raise AssertionError("A3 phase 1 did not isolate scale-module training")

    set_common_trainable(model, True)
    common_before = snapshot(model, False); scale_before = snapshot(model, True)
    optimizer2 = make_optimizer(model, config, 2)
    scaler2 = torch.amp.GradScaler("cuda", enabled=True, init_scale=float(config["amp_initial_scale"]))
    run_a3_epoch(model, one_train_loader, device, criterion, optimizer2, scaler2, True, float(config["gradient_clip_norm"]), max_batches=1)
    phase2_common_changed, phase2_scale_changed = changed(model, common_before), changed(model, scale_before)
    if phase2_common_changed == 0 or phase2_scale_changed == 0:
        raise AssertionError("A3 phase 2 did not update both parameter groups")

    val_indices = [
        next(i for i, case_id in enumerate(val_dataset.case_ids)
             if val_dataset.rows_by_case[case_id][0]["class_name"] == class_name)
        for class_name in CLASS_ORDER
    ]
    validation = run_a3_epoch(model, loader(val_dataset, val_indices), device, criterion, None, None, True, float(config["gradient_clip_norm"]))
    grouped_attention, grouped_scales = {}, {}
    for row in validation["attention_rows"]:
        grouped_attention[row["parent_case_id"]] = grouped_attention.get(row["parent_case_id"], 0.0) + float(row["attention"])
    for row in validation["scale_rows"]:
        grouped_scales.setdefault(row["parent_case_id"], []).append(
            float(row["weight_30s"]) + float(row["weight_120s"]) + float(row["weight_300s"])
        )
    if len(grouped_attention) != 7 or not all(abs(value - 1.0) < 1e-5 for value in grouped_attention.values()):
        raise AssertionError("A3 saved temporal attention rows do not sum to one")
    if not all(all(abs(value - 1.0) < 1e-5 for value in values) for values in grouped_scales.values()):
        raise AssertionError("A3 saved scale rows do not sum to one")

    reports_root = V1_ROOT / "reports"; reports_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=reports_root) as temp_dir:
        temp = Path(temp_dir); checkpoint_path = temp / "roundtrip.pt"
        torch.save({"experiment": "A3_SAGE", "model_state_dict": model.state_dict(), "scaler_id": "cv_fold_0"}, checkpoint_path)
        loaded = torch.load(checkpoint_path, map_location=device, weights_only=False)
        reloaded = A3MultiscaleSAGEGRUAttention(window_chunk_size=8).to(device)
        reloaded.load_state_dict(loaded["model_state_dict"])
        save_evaluation(temp, "validation_smoke", validation)
        expected = {
            "validation_smoke_metrics.json", "validation_smoke_case_predictions.csv",
            "validation_smoke_time_attention.csv", "validation_smoke_time_scale_weights.csv",
            "validation_smoke_case_confusion_matrix.png", "validation_smoke_attention_vs_time.png",
            "validation_smoke_scale_weights_vs_time.png", "roundtrip.pt",
        }
        if not expected <= {path.name for path in temp.iterdir()}:
            raise AssertionError("A3 temporary evaluation artifacts are incomplete")

    report = {
        "status": "PASS", "experiment": "A3_SAGE formal trainer interface smoke test",
        "formal_four_fold_training_started": False,
        "all_four_fold_source_checkpoints_verified": source_checkpoints,
        "fold0_common_module_transfer": {"status": "PASS", **pretraining},
        "batch_one_class_weighting": "PASS",
        "phase1": {"common_parameter_tensors_changed": phase1_common_changed, "scale_parameter_tensors_changed": phase1_scale_changed},
        "phase2": {"common_parameter_tensors_changed": phase2_common_changed, "scale_parameter_tensors_changed": phase2_scale_changed},
        "validation_parent_cases": validation["sample_count"],
        "validation_attention_rows": len(validation["attention_rows"]),
        "validation_scale_rows": len(validation["scale_rows"]),
        "checkpoint_roundtrip": "PASS", "evaluation_artifacts": "PASS",
        "temporary_artifacts_deleted": True,
        "peak_cuda_memory_MiB": round(torch.cuda.max_memory_allocated() / 1048576, 3),
    }
    OUTPUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
