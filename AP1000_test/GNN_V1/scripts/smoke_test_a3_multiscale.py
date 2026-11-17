"""Smoke-test A3 causal indexing, multi-scale fusion, and full-case gradients."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import torch


V1_ROOT = Path(__file__).resolve().parents[1]
for path in (V1_ROOT / "models", V1_ROOT / "preprocessing"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from a3_multiscale_sage_gru_attention import A3MultiscaleSAGEGRUAttention  # noqa: E402
from case_dataset_a3 import (  # noqa: E402
    A3CausalMultiscaleCaseDataset,
    SAMPLES_BY_SCALE,
    SCALES_SECONDS,
    collate_a3_cases,
)


OUTPUT_PATH = V1_ROOT / "reports" / "a3_multiscale_smoke_report.json"
MODEL_CONFIG_PATH = V1_ROOT / "config" / "a3_model.json"
V0_WINDOW_ROOT = V1_ROOT.parent / "GNN_V0" / "data" / "windows"
CLASS_ORDER = ["HEALTHY", "F1", "F2", "F3", "F4", "F5", "F6"]


def to_device(batch: dict, device: torch.device) -> dict:
    return {
        key: batch[key].to(device)
        for key in ("x_30s", "x_120s", "x_300s", "tau_normalized", "mask", "y")
    }


def main() -> None:
    config = json.loads(MODEL_CONFIG_PATH.read_text(encoding="utf-8"))
    if config["local_scales_seconds"] != list(SCALES_SECONDS):
        raise AssertionError("A3 model config and dataset scales differ")
    if not torch.cuda.is_available():
        raise RuntimeError("A3 implementation smoke test requires CUDA")
    torch.manual_seed(20260828)
    torch.cuda.manual_seed_all(20260828)
    device = torch.device("cuda:0")
    torch.cuda.reset_peak_memory_stats()
    dataset = A3CausalMultiscaleCaseDataset("fixed_split", "train", preload_cases=False)
    selected_indices = [
        next(i for i, case_id in enumerate(dataset.case_ids)
             if dataset.rows_by_case[case_id][0]["class_name"] == class_name)
        for class_name in CLASS_ORDER
    ]

    reference_case = dataset.case_ids[selected_indices[0]]
    _, raw_signals = dataset.load_case_raw(reference_case)
    reference_row = dataset.rows_by_case[reference_case][0]
    with np.load(V0_WINDOW_ROOT / "cases" / f"{reference_case}.npz", allow_pickle=False) as archive:
        frozen_60s = archive["x_raw"][int(reference_row["array_row"])]
    raw_60s = raw_signals[:, int(reference_row["source_start_index"]):int(reference_row["source_end_index"]) + 1]
    if not np.allclose(raw_60s, frozen_60s, rtol=1e-6, atol=1e-6):
        raise AssertionError("A3 raw CSV indexing does not reproduce the frozen 60 s source window")

    model = A3MultiscaleSAGEGRUAttention(window_chunk_size=8, checkpoint_local_encoder=True).to(device)
    parameter_count = sum(parameter.numel() for parameter in model.parameters() if parameter.requires_grad)
    class_records = []
    first_training_batch = None
    model.eval()
    with torch.no_grad():
        for index in selected_indices:
            sample = dataset[index]
            batch = collate_a3_cases([sample])
            valid = int(batch["mask"].sum())
            if valid != 197:
                raise AssertionError("A3 full case must contain 197 anchors")
            if not 29.5 <= float(batch["tau_end_s"][0, 0]) <= 30.0:
                raise AssertionError("A3 first diagnosis anchor must be available by t_S + 30 s")
            end_indices = batch["anchor_end_indices"][0, :valid]
            for seconds in SCALES_SECONDS:
                starts = batch["start_indices_by_scale"][seconds][0, :valid]
                if not torch.equal(end_indices - starts + 1, torch.full_like(starts, SAMPLES_BY_SCALE[seconds])):
                    raise AssertionError(f"A3 {seconds}s history length is incorrect")
                if not torch.all(starts <= end_indices):
                    raise AssertionError("A3 used a future sample")
            gpu = to_device(batch, device)
            details = model(
                gpu["x_30s"], gpu["x_120s"], gpu["x_300s"],
                gpu["tau_normalized"], gpu["mask"], return_details=True,
            )
            if details["logits"].shape != (1, 7) or details["graph_states"].shape != (1, 197, 64):
                raise AssertionError("A3 model output shapes are incorrect")
            if not torch.allclose(details["attention"].sum(dim=1), torch.ones(1, device=device), atol=1e-5):
                raise AssertionError("A3 temporal attention does not sum to one")
            if not torch.allclose(details["scale_weights"].sum(dim=2), torch.ones(1, 197, device=device), atol=1e-5):
                raise AssertionError("A3 scale gates do not sum to one")
            class_records.append({
                "parent_case_id": sample["parent_case_id"], "class_name": sample["class_name"],
                "first_tau_end_s": float(batch["tau_end_s"][0, 0]),
                "last_tau_end_s": float(batch["tau_end_s"][0, valid - 1]),
                "mean_scale_weights": details["scale_weights"].mean(dim=(0, 1)).cpu().tolist(),
            })
            if first_training_batch is None:
                first_training_batch = batch

    model.train()
    gpu = to_device(first_training_batch, device)
    details = model(
        gpu["x_30s"], gpu["x_120s"], gpu["x_300s"],
        gpu["tau_normalized"], gpu["mask"], return_details=True,
    )
    loss = torch.nn.functional.cross_entropy(details["logits"], gpu["y"])
    loss.backward()
    trainable_tensors = sum(1 for _ in model.parameters())
    finite_gradient_tensors = sum(
        parameter.grad is not None and torch.isfinite(parameter.grad).all().item()
        for parameter in model.parameters()
    )
    if finite_gradient_tensors != trainable_tensors:
        raise AssertionError("A3 did not produce finite gradients for every trainable parameter tensor")

    report = {
        "status": "PASS", "experiment": "A3_SAGE implementation smoke test",
        "formal_trainer_started": False,
        "input_variables": dataset.variables,
        "scales_seconds": list(SCALES_SECONDS),
        "samples_per_scale": {str(key): value for key, value in SAMPLES_BY_SCALE.items()},
        "parent_case_sequence_length": 197,
        "classes_covered": CLASS_ORDER,
        "raw_csv_matches_frozen_60s_reference": True,
        "first_anchor_available_by_tS_plus_30s": True,
        "all_scale_endpoints_equal_current_anchor": True,
        "future_samples_used": False,
        "temporal_attention_sum": "PASS", "scale_gate_sum": "PASS",
        "trainable_parameter_count": parameter_count,
        "finite_gradient_parameter_tensors": f"{finite_gradient_tensors}/{trainable_tensors}",
        "peak_cuda_memory_MiB": round(torch.cuda.max_memory_allocated() / 1048576, 3),
        "class_records": class_records,
    }
    OUTPUT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
