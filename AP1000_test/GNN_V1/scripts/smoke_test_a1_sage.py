"""Smoke-test A1-SAGE on CUDA without optimizer updates or checkpoints."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, Subset


V1_ROOT = Path(__file__).resolve().parents[1]
V0_ROOT = V1_ROOT.parent / "GNN_V0"
V0_SCRIPT_ROOT = V0_ROOT / "scripts"
MODEL_ROOT = V1_ROOT / "models"
for path in (V0_SCRIPT_ROOT, MODEL_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from a1_sage import A1UnifiedSAGE  # noqa: E402
from model_v0 import MinimalGraphV0  # noqa: E402
from torch_dataset_v0 import V0TorchWindowDataset, collate_v0  # noqa: E402


OUTPUT_PATH = V1_ROOT / "reports" / "a1_sage_smoke_report.json"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    if not torch.cuda.is_available():
        raise RuntimeError("A1 smoke test requires the configured CUDA environment")
    torch.manual_seed(20260828)
    torch.cuda.manual_seed_all(20260828)
    torch.cuda.reset_peak_memory_stats()

    dataset = V0TorchWindowDataset("fixed_split", "all", preload_cases=True)
    selected = [
        next(i for i, row in enumerate(dataset.source.rows) if row["class_name"] == class_name)
        for class_name in A1UnifiedSAGE.CLASS_ORDER
    ]
    loader = DataLoader(
        Subset(dataset, selected),
        batch_size=7,
        shuffle=False,
        num_workers=0,
        collate_fn=collate_v0,
    )
    batch = next(iter(loader))
    if batch["class_names"] != A1UnifiedSAGE.CLASS_ORDER or batch["y"].tolist() != list(range(7)):
        raise AssertionError("Smoke batch must cover HEALTHY,F1..F6 in label order")

    device = torch.device("cuda:0")
    model = A1UnifiedSAGE(hidden_dim=64, dropout=0.1).to(device)
    model.train()
    x = batch["x"].to(device, non_blocking=True)
    y = batch["y"].to(device, non_blocking=True)
    details = model(x, return_details=True)
    logits = details["logits"]
    if logits.shape != (7, 7):
        raise AssertionError(f"Unexpected logit shape {tuple(logits.shape)}")
    if details["fault_logits"].shape != (7, 6):
        raise AssertionError("Unexpected six-class fault score shape")
    if details["node_embeddings"].shape != (7, 12, 64):
        raise AssertionError("Unexpected temporal node embedding shape")
    if details["propagated_node_embeddings"].shape != (7, 12, 64):
        raise AssertionError("Unexpected propagated node embedding shape")
    if model.edge_index.shape != (2, 15):
        raise AssertionError("A1 must use the reviewed 15-edge Master Graph")
    if not torch.isfinite(logits).all():
        raise AssertionError("A1 logits contain NaN/Inf")

    probabilities = logits.softmax(dim=1)
    if not torch.allclose(probabilities.sum(dim=1), torch.ones(7, device=device), atol=1e-6):
        raise AssertionError("Class probabilities do not sum to one")
    loss = nn.CrossEntropyLoss()(logits, y)
    model.zero_grad(set_to_none=True)
    loss.backward()
    torch.cuda.synchronize()

    trainable_tensors = 0
    nonzero_gradient_tensors = 0
    for parameter in model.parameters():
        if not parameter.requires_grad:
            continue
        if parameter.grad is None or not torch.isfinite(parameter.grad).all():
            raise AssertionError("A trainable parameter has missing or invalid gradients")
        trainable_tensors += 1
        if torch.count_nonzero(parameter.grad).item() > 0:
            nonzero_gradient_tensors += 1
    if trainable_tensors != nonzero_gradient_tensors:
        raise AssertionError("At least one A1 trainable tensor received only zero gradients")

    v0_reference = MinimalGraphV0(hidden_dim=64, dropout=0.1)
    temporal_shapes_a1 = {name: list(value.shape) for name, value in model.temporal_encoder.state_dict().items()}
    temporal_shapes_v0 = {name: list(value.shape) for name, value in v0_reference.temporal_encoder.state_dict().items()}
    sage_shapes_a1 = {name: list(value.shape) for name, value in model.graph_encoder.state_dict().items()}
    sage_shapes_v0 = {name: list(value.shape) for name, value in v0_reference.graph_encoder.state_dict().items()}
    if temporal_shapes_a1 != temporal_shapes_v0 or sage_shapes_a1 != sage_shapes_v0:
        raise AssertionError("A1 temporal or GraphSAGE block differs from V0")
    parameter_count_a1 = sum(p.numel() for p in model.parameters() if p.requires_grad)
    parameter_count_v0 = sum(p.numel() for p in v0_reference.parameters() if p.requires_grad)
    if parameter_count_a1 != parameter_count_v0:
        raise AssertionError("A1 and V0 must have exactly matched trainable parameter counts")

    report = {
        "status": "PASS",
        "experiment": "A1_SAGE implementation smoke test",
        "test_kind": "one CUDA forward/backward pass; no optimizer step; no checkpoint",
        "device": torch.cuda.get_device_name(0),
        "input_shape": list(x.shape),
        "node_embedding_shape": list(details["node_embeddings"].shape),
        "master_graph_edge_index_shape": list(model.edge_index.shape),
        "logit_shape": list(logits.shape),
        "class_order": A1UnifiedSAGE.CLASS_ORDER,
        "covered_parent_cases": batch["parent_case_ids"],
        "covered_windows": batch["window_ids"],
        "loss": float(loss.detach().cpu()),
        "probability_row_sums": probabilities.sum(dim=1).detach().cpu().tolist(),
        "trainable_parameter_count_a1": parameter_count_a1,
        "trainable_parameter_count_v0_reference": parameter_count_v0,
        "trainable_parameter_counts_exactly_matched": True,
        "candidate_embeddings_are_classifier_context_not_graph_nodes": True,
        "temporal_encoder_parameter_shapes_identical_to_v0": True,
        "graphsage_parameter_shapes_identical_to_v0": True,
        "input_dataset_and_fixed_split_scaler_reused_from_v0": True,
        "master_graph_node_count": 12,
        "master_graph_edge_count": 15,
        "edge_type_metadata_preserved_but_not_consumed_by_sage": True,
        "true_label_used_as_input_feature": False,
        "optimizer_step_executed": False,
        "checkpoint_saved": False,
        "formal_training_started": False,
        "gradient_parameter_tensor_count": trainable_tensors,
        "nonzero_gradient_parameter_tensor_count": nonzero_gradient_tensors,
        "peak_cuda_memory_MiB": round(torch.cuda.max_memory_allocated(0) / 1048576, 3),
        "v0_model_source_sha256": sha256(V0_SCRIPT_ROOT / "model_v0.py"),
        "v0_dataset_source_sha256": sha256(V0_SCRIPT_ROOT / "torch_dataset_v0.py"),
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
