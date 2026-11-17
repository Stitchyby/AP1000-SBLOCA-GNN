"""Run one seven-class CUDA forward/backward pass without saving or updating weights."""

from __future__ import annotations

import json
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, Subset

from model_v0 import GNN_ROOT, MinimalGraphV0
from torch_dataset_v0 import V0TorchWindowDataset, collate_v0


OUTPUT_ROOT = GNN_ROOT / "data" / "model"


def main() -> None:
    torch.manual_seed(20260828)
    torch.cuda.manual_seed_all(20260828)
    dataset = V0TorchWindowDataset("fixed_split", "all")
    class_order = MinimalGraphV0.CLASS_ORDER
    selected = [
        next(i for i, row in enumerate(dataset.source.rows) if row["class_name"] == class_name)
        for class_name in class_order
    ]
    loader = DataLoader(
        Subset(dataset, selected),
        batch_size=7,
        shuffle=False,
        num_workers=0,
        collate_fn=collate_v0,
    )
    batch = next(iter(loader))
    if batch["class_names"] != class_order or batch["y"].tolist() != list(range(7)):
        raise AssertionError("Smoke batch must cover labels HEALTHY,F1..F6 in order")

    device = torch.device("cuda:0")
    model = MinimalGraphV0(hidden_dim=64, dropout=0.1).to(device)
    model.train()
    x = batch["x"].to(device, non_blocking=True)
    y = batch["y"].to(device, non_blocking=True)
    details = model(x, return_details=True)
    logits = details["logits"]
    if logits.shape != (7, 7) or details["fault_logits"].shape != (7, 6):
        raise AssertionError("Unexpected seven-class or six-candidate logit shape")
    if not torch.isfinite(logits).all():
        raise AssertionError("Model logits contain NaN/Inf")
    probabilities = logits.softmax(dim=1)
    if not torch.allclose(probabilities.sum(dim=1), torch.ones(7, device=device), atol=1e-6):
        raise AssertionError("Class probabilities do not sum to one")

    loss = nn.CrossEntropyLoss()(logits, y)
    model.zero_grad(set_to_none=True)
    loss.backward()
    torch.cuda.synchronize()
    gradient_parameters = 0
    nonzero_gradient_parameters = 0
    for parameter in model.parameters():
        if not parameter.requires_grad:
            continue
        if parameter.grad is None or not torch.isfinite(parameter.grad).all():
            raise AssertionError("A trainable parameter has missing or invalid gradients")
        gradient_parameters += 1
        if torch.count_nonzero(parameter.grad).item() > 0:
            nonzero_gradient_parameters += 1

    report = {
        "status": "PASS",
        "test_kind": "one CUDA forward/backward pass; no optimizer step and no checkpoint",
        "device": torch.cuda.get_device_name(0),
        "input_shape": list(x.shape),
        "logit_shape": list(logits.shape),
        "fault_logit_shape": list(details["fault_logits"].shape),
        "class_order": class_order,
        "covered_windows": batch["window_ids"],
        "covered_parent_cases": batch["parent_case_ids"],
        "loss_finite": bool(torch.isfinite(loss).item()),
        "probability_row_sums": probabilities.sum(dim=1).detach().cpu().tolist(),
        "graph_embedding_norms": details["graph_embedding_norms"].detach().cpu().tolist(),
        "trainable_parameter_count": sum(p.numel() for p in model.parameters() if p.requires_grad),
        "gradient_parameter_tensor_count": gradient_parameters,
        "nonzero_gradient_parameter_tensor_count": nonzero_gradient_parameters,
        "peak_cuda_memory_MiB": round(torch.cuda.max_memory_allocated(0) / 1048576, 3),
        "true_label_used_as_input_feature": False,
        "optimizer_step_executed": False,
        "checkpoint_saved": False,
        "formal_training_started": False,
    }
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    (OUTPUT_ROOT / "model_v0_smoke_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
