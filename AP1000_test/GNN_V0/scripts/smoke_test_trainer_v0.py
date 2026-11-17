"""Exercise optimizer, AMP, scheduler, and parent-case metrics on seven samples per role."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, Subset

from model_v0 import GNN_ROOT, MinimalGraphV0
from torch_dataset_v0 import V0TorchWindowDataset, collate_v0
from train_v0 import (
    CLASS_ORDER,
    compute_class_weights,
    run_epoch,
    save_evaluation,
    set_reproducible_seed,
)


OUTPUT_ROOT = GNN_ROOT / "data" / "trainer"


def seven_class_loader(dataset: V0TorchWindowDataset) -> DataLoader:
    indices = [
        next(i for i, row in enumerate(dataset.source.rows) if row["class_name"] == class_name)
        for class_name in CLASS_ORDER
    ]
    return DataLoader(
        Subset(dataset, indices), batch_size=7, shuffle=False, num_workers=0, collate_fn=collate_v0
    )


def main() -> None:
    seed = 20260828
    set_reproducible_seed(seed)
    device = torch.device("cuda:0")
    datasets = {
        role: V0TorchWindowDataset("fixed_split", role, preload_cases=True)
        for role in ("train", "val", "test")
    }
    loaders = {role: seven_class_loader(dataset) for role, dataset in datasets.items()}
    weights = compute_class_weights(datasets["train"]).to(device)
    model = MinimalGraphV0().to(device)
    criterion = nn.CrossEntropyLoss(weight=weights)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="max", factor=0.5, patience=1, min_lr=1e-5
    )
    scaler = torch.amp.GradScaler("cuda", enabled=True)
    before = {name: parameter.detach().clone() for name, parameter in model.named_parameters()}
    train_result = run_epoch(model, loaders["train"], device, criterion, optimizer, scaler, True, 1.0)
    changed = sum(
        1 for name, parameter in model.named_parameters()
        if not torch.equal(before[name], parameter.detach())
    )
    if changed == 0:
        raise AssertionError("Trainer smoke test did not update any parameter")
    val_result = run_epoch(model, loaders["val"], device, criterion, None, None, True, 1.0)
    scheduler.step(val_result["case"]["macro_f1"])
    test_result = run_epoch(model, loaders["test"], device, criterion, None, None, True, 1.0)
    with tempfile.TemporaryDirectory(dir=OUTPUT_ROOT) as temp_dir:
        temp_path = Path(temp_dir)
        checkpoint = temp_path / "roundtrip.pt"
        torch.save({"model_state_dict": model.state_dict()}, checkpoint)
        loaded = torch.load(checkpoint, map_location=device, weights_only=False)
        model.load_state_dict(loaded["model_state_dict"])
        save_evaluation(temp_path, "validation_smoke", val_result)
        expected_artifacts = {
            "validation_smoke_metrics.json",
            "validation_smoke_window_predictions.csv",
            "validation_smoke_case_predictions.csv",
            "validation_smoke_case_confusion_matrix.png",
            "validation_smoke_window_confusion_matrix.png",
        }
        if not expected_artifacts <= {path.name for path in temp_path.iterdir()}:
            raise AssertionError("Trainer evaluation artifacts were not all generated")
    report = {
        "status": "PASS",
        "test_kind": "one in-memory seven-sample optimizer step plus val/test evaluation",
        "device": torch.cuda.get_device_name(0),
        "role_sample_counts": {role: result["sample_count"] for role, result in {
            "train": train_result, "val": val_result, "test": test_result
        }.items()},
        "class_weights": weights.detach().cpu().tolist(),
        "updated_parameter_tensor_count": changed,
        "train_loss_finite": bool(torch.isfinite(torch.tensor(train_result["loss"]))),
        "validation_parent_case_count": len(val_result["case_predictions"]),
        "test_parent_case_count": len(test_result["case_predictions"]),
        "validation_parent_case_macro_f1_finite": bool(torch.isfinite(torch.tensor(val_result["case"]["macro_f1"]))),
        "test_parent_case_macro_f1_finite": bool(torch.isfinite(torch.tensor(test_result["case"]["macro_f1"]))),
        "scheduler_step": "PASS",
        "checkpoint_roundtrip": "PASS",
        "prediction_and_confusion_artifacts": "PASS",
        "temporary_checkpoint_deleted": True,
        "temporary_evaluation_artifacts_deleted": True,
        "formal_full_training_started": False,
    }
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    (OUTPUT_ROOT / "trainer_v0_smoke_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
