"""Exercise the A1 optimizer/evaluation/checkpoint interfaces on seven samples per role."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, Subset


V1_ROOT = Path(__file__).resolve().parents[1]
V0_SCRIPT_ROOT = V1_ROOT.parent / "GNN_V0" / "scripts"
MODEL_ROOT = V1_ROOT / "models"
TRAIN_ROOT = V1_ROOT / "train"
for path in (V0_SCRIPT_ROOT, MODEL_ROOT, TRAIN_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from a1_sage import A1UnifiedSAGE  # noqa: E402
from torch_dataset_v0 import V0TorchWindowDataset, collate_v0  # noqa: E402
from train_a1_sage import (  # noqa: E402
    CLASS_ORDER,
    CONFIG_PATH,
    compute_class_weights,
    run_epoch,
    save_evaluation,
    set_reproducible_seed,
    validate_config,
)


OUTPUT_PATH = V1_ROOT / "reports" / "a1_sage_trainer_smoke_report.json"


def seven_class_loader(dataset: V0TorchWindowDataset) -> DataLoader:
    indices = [
        next(i for i, row in enumerate(dataset.source.rows) if row["class_name"] == class_name)
        for class_name in CLASS_ORDER
    ]
    return DataLoader(
        Subset(dataset, indices), batch_size=7, shuffle=False, num_workers=0, collate_fn=collate_v0
    )


def main() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    validate_config(config)
    seed = int(config["seed"])
    set_reproducible_seed(seed)
    if not torch.cuda.is_available():
        raise RuntimeError("A1 trainer smoke test requires CUDA")
    device = torch.device("cuda:0")
    datasets = {
        role: V0TorchWindowDataset("fixed_split", role, preload_cases=True)
        for role in ("train", "val", "test")
    }
    loaders = {role: seven_class_loader(dataset) for role, dataset in datasets.items()}
    weights = compute_class_weights(datasets["train"]).to(device)
    model = A1UnifiedSAGE().to(device)
    criterion = nn.CrossEntropyLoss(weight=weights)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=float(config["learning_rate"]), weight_decay=float(config["weight_decay"])
    )
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="max", factor=0.5, patience=1, min_lr=1e-5
    )
    scaler = torch.amp.GradScaler("cuda", enabled=True)

    before = {name: parameter.detach().clone() for name, parameter in model.named_parameters()}
    train_result = run_epoch(
        model, loaders["train"], device, criterion, optimizer, scaler, True,
        float(config["gradient_clip_norm"]),
    )
    changed = sum(
        1 for name, parameter in model.named_parameters()
        if not torch.equal(before[name], parameter.detach())
    )
    if changed == 0:
        raise AssertionError("A1 trainer smoke test did not update any parameter")
    val_result = run_epoch(model, loaders["val"], device, criterion, None, None, True, 1.0)
    scheduler.step(val_result["case"]["macro_f1"])
    test_result = run_epoch(model, loaders["test"], device, criterion, None, None, True, 1.0)

    reports_root = V1_ROOT / "reports"
    reports_root.mkdir(parents=True, exist_ok=True)
    temp_deleted = False
    with tempfile.TemporaryDirectory(dir=reports_root) as temp_dir:
        temp_path = Path(temp_dir)
        checkpoint = temp_path / "roundtrip.pt"
        torch.save({
            "experiment": "A1_SAGE",
            "model_state_dict": model.state_dict(),
            "class_order": CLASS_ORDER,
            "scaler_id": "fixed_split",
        }, checkpoint)
        loaded = torch.load(checkpoint, map_location=device, weights_only=False)
        if loaded["experiment"] != "A1_SAGE" or loaded["class_order"] != CLASS_ORDER:
            raise AssertionError("Checkpoint metadata roundtrip failed")
        reloaded = A1UnifiedSAGE().to(device)
        reloaded.load_state_dict(loaded["model_state_dict"])
        reloaded.eval()
        save_evaluation(temp_path, "validation_smoke", val_result)
        expected = {
            "validation_smoke_metrics.json",
            "validation_smoke_window_predictions.csv",
            "validation_smoke_case_predictions.csv",
            "validation_smoke_case_confusion_matrix.png",
            "validation_smoke_window_confusion_matrix.png",
        }
        if not expected <= {path.name for path in temp_path.iterdir()}:
            raise AssertionError("Temporary trainer evaluation artifacts are incomplete")
    temp_deleted = not any(path.name.startswith("tmp") for path in reports_root.iterdir())

    report = {
        "status": "PASS",
        "experiment": "A1_SAGE formal trainer interface smoke test",
        "test_kind": "one seven-sample optimizer step plus validation/test and checkpoint roundtrip",
        "device": torch.cuda.get_device_name(0),
        "role_sample_counts": {
            "train": train_result["sample_count"],
            "val": val_result["sample_count"],
            "test": test_result["sample_count"],
        },
        "all_roles_cover_seven_classes": True,
        "class_weights": weights.detach().cpu().tolist(),
        "updated_parameter_tensor_count": changed,
        "train_loss_finite": bool(torch.isfinite(torch.tensor(train_result["loss"]))),
        "validation_parent_case_count": len(val_result["case_predictions"]),
        "test_parent_case_count": len(test_result["case_predictions"]),
        "validation_parent_case_macro_f1_finite": bool(torch.isfinite(torch.tensor(val_result["case"]["macro_f1"]))),
        "test_parent_case_macro_f1_finite": bool(torch.isfinite(torch.tensor(test_result["case"]["macro_f1"]))),
        "amp_optimizer_step": "PASS",
        "scheduler_step": "PASS",
        "checkpoint_metadata_and_state_roundtrip": "PASS",
        "prediction_and_confusion_artifacts": "PASS",
        "temporary_checkpoint_and_evaluation_artifacts_deleted": temp_deleted,
        "formal_full_training_started": False,
    }
    OUTPUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
