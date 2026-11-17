"""Smoke-test A2 case sequences, GRU attention, and gradients without training."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, Subset


V1_ROOT = Path(__file__).resolve().parents[1]
V0_SCRIPT_ROOT = V1_ROOT.parent / "GNN_V0" / "scripts"
MODEL_ROOT = V1_ROOT / "models"
PREPROCESS_ROOT = V1_ROOT / "preprocessing"
for path in (V0_SCRIPT_ROOT, MODEL_ROOT, PREPROCESS_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from a1_sage import A1UnifiedSAGE  # noqa: E402
from a2_sage_gru_attention import A2UnifiedSAGEGRUAttention  # noqa: E402
from case_dataset_a2 import A2CaseSequenceDataset, collate_a2_cases  # noqa: E402
from train_v0 import set_reproducible_seed  # noqa: E402


OUTPUT_PATH = V1_ROOT / "reports" / "a2_sage_smoke_report.json"


def parameter_shapes(module: nn.Module) -> dict[str, list[int]]:
    return {name: list(value.shape) for name, value in module.state_dict().items()}


def main() -> None:
    seed = 20260828
    set_reproducible_seed(seed)
    if not torch.cuda.is_available():
        raise RuntimeError("A2 smoke test requires CUDA")
    torch.cuda.reset_peak_memory_stats()
    device = torch.device("cuda:0")

    dataset = A2CaseSequenceDataset("fixed_split", "all", preload_cases=True)
    selected = [
        next(i for i, case_id in enumerate(dataset.case_ids)
             if dataset.rows_by_case[case_id][0]["class_name"] == class_name)
        for class_name in A2UnifiedSAGEGRUAttention.CLASS_ORDER
    ]
    loader = DataLoader(
        Subset(dataset, selected),
        batch_size=1,
        shuffle=False,
        num_workers=0,
        collate_fn=collate_a2_cases,
    )
    model = A2UnifiedSAGEGRUAttention(
        hidden_dim=64, dropout=0.1, window_chunk_size=16, checkpoint_local_encoder=True
    ).to(device)
    model.train()
    criterion = nn.CrossEntropyLoss()
    model.zero_grad(set_to_none=True)

    covered_cases = []
    covered_classes = []
    losses = []
    attention_sums = []
    first_tau_end_s = []
    last_tau_end_s = []
    for batch in loader:
        x = batch["x"].to(device, non_blocking=True)
        tau = batch["tau_normalized"].to(device, non_blocking=True)
        mask = batch["mask"].to(device, non_blocking=True)
        y = batch["y"].to(device, non_blocking=True)
        details = model(x, tau, mask, return_details=True)
        if x.shape != (1, 194, 12, 121):
            raise AssertionError(f"Unexpected parent-case tensor shape {tuple(x.shape)}")
        if details["graph_states"].shape != (1, 194, 64):
            raise AssertionError("Unexpected graph-state sequence shape")
        if details["attention"].shape != (1, 194):
            raise AssertionError("Unexpected attention shape")
        if details["logits"].shape != (1, 7):
            raise AssertionError("Unexpected case logit shape")
        if not torch.isfinite(details["logits"]).all() or not torch.isfinite(details["attention"]).all():
            raise AssertionError("A2 produced NaN/Inf")
        if (details["attention"] < 0).any():
            raise AssertionError("Attention contains negative weights")
        attention_sum = details["attention"].sum(dim=1)
        if not torch.allclose(attention_sum, torch.ones_like(attention_sum), atol=1e-6):
            raise AssertionError("Attention does not sum to one within a parent case")
        if not torch.all(batch["tau_end_s"][0, 1:] > batch["tau_end_s"][0, :-1]):
            raise AssertionError("Case time sequence is not strictly increasing")
        if batch["tau_normalized"].max() > 1.0:
            raise AssertionError("Frozen 2000 s relative-time normalization is out of range")
        loss = criterion(details["logits"], y)
        loss.backward()
        losses.append(float(loss.detach().cpu()))
        attention_sums.append(float(attention_sum.detach().cpu()[0]))
        covered_cases.extend(batch["parent_case_ids"])
        covered_classes.extend(batch["class_names"])
        first_tau_end_s.append(float(batch["tau_end_s"][0, 0]))
        last_tau_end_s.append(float(batch["tau_end_s"][0, -1]))

    torch.cuda.synchronize()
    if covered_classes != A2UnifiedSAGEGRUAttention.CLASS_ORDER:
        raise AssertionError("Smoke test must cover HEALTHY,F1..F6 in order")
    trainable_tensors = 0
    nonzero_gradient_tensors = 0
    for parameter in model.parameters():
        if not parameter.requires_grad:
            continue
        if parameter.grad is None or not torch.isfinite(parameter.grad).all():
            raise AssertionError("A trainable A2 parameter has missing or invalid gradients")
        trainable_tensors += 1
        if torch.count_nonzero(parameter.grad).item() > 0:
            nonzero_gradient_tensors += 1
    if trainable_tensors != nonzero_gradient_tensors:
        raise AssertionError("At least one A2 trainable tensor received only zero gradients")

    a1_reference = A1UnifiedSAGE(hidden_dim=64, dropout=0.1)
    shared_checks = {
        "temporal_encoder": parameter_shapes(model.temporal_encoder) == parameter_shapes(a1_reference.temporal_encoder),
        "graph_encoder": parameter_shapes(model.graph_encoder) == parameter_shapes(a1_reference.graph_encoder),
        "candidate_class_embeddings": parameter_shapes(model.candidate_class_embeddings) == parameter_shapes(a1_reference.candidate_class_embeddings),
        "candidate_score_head": parameter_shapes(model.candidate_score_head) == parameter_shapes(a1_reference.candidate_score_head),
        "healthy_head": parameter_shapes(model.healthy_head) == parameter_shapes(a1_reference.healthy_head),
    }
    if not all(shared_checks.values()):
        raise AssertionError("A2 changed an A1 component that should remain controlled")

    report = {
        "status": "PASS",
        "experiment": "A2_SAGE implementation smoke test",
        "test_kind": "seven full parent-case forward/backward passes; no optimizer step; no checkpoint",
        "device": torch.cuda.get_device_name(0),
        "covered_parent_cases": covered_cases,
        "covered_classes": covered_classes,
        "parent_case_tensor_shape_each": [1, 194, 12, 121],
        "graph_state_sequence_shape_each": [1, 194, 64],
        "attention_shape_each": [1, 194],
        "case_logit_shape_each": [1, 7],
        "attention_row_sums": attention_sums,
        "first_tau_end_s_range": [min(first_tau_end_s), max(first_tau_end_s)],
        "last_tau_end_s_range": [min(last_tau_end_s), max(last_tau_end_s)],
        "relative_time_normalization_seconds": 2000.0,
        "shared_a1_component_parameter_shapes_identical": shared_checks,
        "trainable_parameter_count_a1": sum(p.numel() for p in a1_reference.parameters() if p.requires_grad),
        "trainable_parameter_count_a2": sum(p.numel() for p in model.parameters() if p.requires_grad),
        "added_modules": ["unidirectional GRU", "additive temporal attention", "normalized tau_end input"],
        "window_encoding_chunk_size": 16,
        "local_encoder_gradient_checkpointing": True,
        "gradient_parameter_tensor_count": trainable_tensors,
        "nonzero_gradient_parameter_tensor_count": nonzero_gradient_tensors,
        "mean_untrained_loss_over_seven_cases": sum(losses) / len(losses),
        "peak_cuda_memory_MiB": round(torch.cuda.max_memory_allocated() / 1048576, 3),
        "true_label_used_as_input_feature": False,
        "future_event_time_used": False,
        "optimizer_step_executed": False,
        "checkpoint_saved": False,
        "formal_training_started": False,
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
