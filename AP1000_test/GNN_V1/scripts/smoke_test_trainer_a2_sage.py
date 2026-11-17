"""Smoke-test A2 optimizer, case metrics, checkpoint, and attention artifacts."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, Subset


V1_ROOT = Path(__file__).resolve().parents[1]
for path in (
    V1_ROOT.parent / "GNN_V0" / "scripts",
    V1_ROOT / "models",
    V1_ROOT / "preprocessing",
    V1_ROOT / "train",
):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from a2_sage_gru_attention import A2UnifiedSAGEGRUAttention  # noqa: E402
from case_dataset_a2 import A2CaseSequenceDataset, collate_a2_cases  # noqa: E402
from train_a2_sage import (  # noqa: E402
    CLASS_ORDER,
    CONFIG_PATH,
    compute_case_class_weights,
    run_case_epoch,
    save_case_evaluation,
    set_reproducible_seed,
    validate_config,
)


OUTPUT_PATH = V1_ROOT / "reports" / "a2_sage_trainer_smoke_report.json"


def seven_class_subset(dataset: A2CaseSequenceDataset) -> Subset:
    indices = [
        next(i for i, case_id in enumerate(dataset.case_ids)
             if dataset.rows_by_case[case_id][0]["class_name"] == class_name)
        for class_name in CLASS_ORDER
    ]
    return Subset(dataset, indices)


def loader(dataset: A2CaseSequenceDataset) -> DataLoader:
    return DataLoader(
        seven_class_subset(dataset), batch_size=1, shuffle=False,
        num_workers=0, collate_fn=collate_a2_cases,
    )


def main() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    validate_config(config)
    set_reproducible_seed(int(config["seed"]))
    if not torch.cuda.is_available():
        raise RuntimeError("A2 trainer smoke test requires CUDA")
    torch.cuda.reset_peak_memory_stats()
    device = torch.device("cuda:0")
    datasets = {
        role: A2CaseSequenceDataset("fixed_split", role, preload_cases=True)
        for role in ("train", "val", "test")
    }
    loaders = {role: loader(dataset) for role, dataset in datasets.items()}
    weights = compute_case_class_weights(datasets["train"]).to(device)
    model = A2UnifiedSAGEGRUAttention(
        hidden_dim=64,
        dropout=0.1,
        window_chunk_size=int(config["window_chunk_size"]),
        checkpoint_local_encoder=bool(config["checkpoint_local_encoder"]),
    ).to(device)
    criterion = nn.CrossEntropyLoss(weight=weights)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="max", factor=0.5, patience=1, min_lr=1e-5
    )
    scaler = torch.amp.GradScaler(
        "cuda", enabled=True, init_scale=float(config["amp_initial_scale"])
    )
    before = {name: parameter.detach().clone() for name, parameter in model.named_parameters()}
    train_result = run_case_epoch(
        model, loaders["train"], device, criterion, optimizer, scaler,
        True, 1.0, max_batches=1,
    )
    changed = sum(
        1 for name, parameter in model.named_parameters()
        if not torch.equal(before[name], parameter.detach())
    )
    if changed == 0:
        raise AssertionError("A2 trainer did not update any parameters")
    val_result = run_case_epoch(model, loaders["val"], device, criterion, None, None, True, 1.0)
    scheduler.step(val_result["case"]["macro_f1"])
    test_result = run_case_epoch(model, loaders["test"], device, criterion, None, None, True, 1.0)
    for result in (val_result, test_result):
        grouped = {}
        for row in result["attention_rows"]:
            grouped.setdefault(row["parent_case_id"], 0.0)
            grouped[row["parent_case_id"]] += float(row["attention"])
        if len(grouped) != 7 or not all(abs(value - 1.0) < 1e-5 for value in grouped.values()):
            raise AssertionError("Saved attention rows do not sum to one for every case")

    reports_root = V1_ROOT / "reports"
    reports_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=reports_root) as temp_dir:
        temp_path = Path(temp_dir)
        checkpoint = temp_path / "roundtrip.pt"
        torch.save({
            "experiment": "A2_SAGE",
            "model_state_dict": model.state_dict(),
            "class_order": CLASS_ORDER,
            "scaler_id": "fixed_split",
        }, checkpoint)
        loaded = torch.load(checkpoint, map_location=device, weights_only=False)
        reloaded = A2UnifiedSAGEGRUAttention(window_chunk_size=64).to(device)
        reloaded.load_state_dict(loaded["model_state_dict"])
        save_case_evaluation(temp_path, "validation_smoke", val_result)
        expected = {
            "validation_smoke_metrics.json",
            "validation_smoke_case_predictions.csv",
            "validation_smoke_time_attention.csv",
            "validation_smoke_case_confusion_matrix.png",
            "validation_smoke_attention_vs_time.png",
        }
        if not expected <= {path.name for path in temp_path.iterdir()}:
            raise AssertionError("A2 temporary evaluation artifacts are incomplete")
        if len(list(temp_path.glob("validation_smoke_time_attention.csv"))) != 1:
            raise AssertionError("A2 must save exactly one attention table per evaluation prefix")
    temporary_deleted = not any(path.name.startswith("tmp") for path in reports_root.iterdir())

    report = {
        "status": "PASS",
        "experiment": "A2_SAGE formal trainer interface smoke test",
        "optimizer_training_parent_cases": train_result["sample_count"],
        "validation_parent_cases": val_result["sample_count"],
        "test_parent_cases": test_result["sample_count"],
        "validation_attention_rows": len(val_result["attention_rows"]),
        "test_attention_rows": len(test_result["attention_rows"]),
        "case_class_weights": weights.detach().cpu().tolist(),
        "updated_parameter_tensor_count": changed,
        "amp_optimizer_step": "PASS",
        "scheduler_step": "PASS",
        "checkpoint_roundtrip": "PASS",
        "case_prediction_metrics_and_confusion": "PASS",
        "time_attention_csv_and_event_plot": "PASS",
        "temporary_artifacts_deleted": temporary_deleted,
        "peak_cuda_memory_MiB": round(torch.cuda.max_memory_allocated() / 1048576, 3),
        "formal_four_fold_training_started": False,
    }
    OUTPUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
