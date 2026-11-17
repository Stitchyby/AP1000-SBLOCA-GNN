"""Smoke-test raw window -> train-only scaling -> six directed candidate graphs."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from candidate_graph_loader import GNN_ROOT, V0CandidateGraphDataset


OUTPUT_ROOT = GNN_ROOT / "data" / "graph_tensors"


def one_untrained_message_aggregation(candidate: dict) -> np.ndarray:
    """Exercise tensor topology only; this is not a trainable model or a prediction."""
    x = candidate["x_dynamic"]
    dynamic_h = np.stack(
        [x.mean(axis=1), x.std(axis=1), x.min(axis=1), x.max(axis=1)], axis=1
    ).astype(np.float32)
    candidate_index = candidate["candidate_index"]
    root_h = np.asarray([[1.0, candidate_index / 5.0, 0.0, 0.0]], dtype=np.float32)
    node_h = np.concatenate([dynamic_h, root_h], axis=0)
    edge_index = candidate["edge_index"]
    source, target = edge_index
    aggregated = np.zeros_like(node_h)
    degree = np.zeros((len(node_h), 1), dtype=np.float32)
    np.add.at(aggregated, target, node_h[source])
    np.add.at(degree[:, 0], target, 1.0)
    output = node_h + aggregated / np.maximum(degree, 1.0)
    if not np.isfinite(output).all():
        raise AssertionError(f"{candidate['candidate_fault']}: aggregation produced NaN/Inf")
    return output


def main() -> None:
    dataset = V0CandidateGraphDataset(scaler_id="fixed_split", role="all")
    wanted_classes = ["HEALTHY", "F1", "F2", "F3", "F4", "F5", "F6"]
    selected: list[int] = []
    for class_name in wanted_classes:
        selected.append(next(i for i, row in enumerate(dataset.rows) if row["class_name"] == class_name))

    candidate_order = dataset.registry["candidate_order"]
    candidate_checks = {
        graph["candidate_fault"]: {
            "dynamic_node_count": graph["dynamic_node_count"],
            "message_passing_node_count": graph["message_passing_node_count"],
            "combined_edge_count": graph["combined_edge_count"],
        }
        for graph in dataset.registry["graphs"]
    }
    sample_rows: list[dict] = []
    for index in selected:
        sample = dataset[index]
        if [item["candidate_fault"] for item in sample["candidates"]] != candidate_order:
            raise AssertionError("A sample did not traverse all six candidates in registry order")
        output_shapes = {}
        for candidate in sample["candidates"]:
            x = candidate["x_dynamic"]
            edge_index = candidate["edge_index"]
            root = candidate["root_local_index"]
            if x.shape[1] != 121 or not np.isfinite(x).all():
                raise AssertionError("Candidate input has invalid time length or nonfinite values")
            if root != x.shape[0]:
                raise AssertionError("Candidate root must follow all dynamic nodes")
            if edge_index.shape[0] != 2 or edge_index.max(initial=-1) >= root + 1:
                raise AssertionError("Candidate edge index is out of bounds")
            output = one_untrained_message_aggregation(candidate)
            output_shapes[candidate["candidate_fault"]] = list(output.shape)
        sample_rows.append(
            {
                "window_id": sample["window_id"],
                "parent_case_id": sample["parent_case_id"],
                "true_class_metadata_only": sample["class_name"],
                "label_id_metadata_only": sample["label_id"],
                "candidate_count": len(sample["candidates"]),
                "aggregation_output_shapes": output_shapes,
            }
        )

    batch = dataset.load_batch(selected)
    for candidate, array in batch["candidate_batches"].items():
        expected_nodes = candidate_checks[candidate]["dynamic_node_count"]
        if array.shape != (7, expected_nodes, 121):
            raise AssertionError(f"{candidate}: unexpected seven-class batch shape {array.shape}")
    if batch["labels"].tolist() != list(range(7)):
        raise AssertionError("Seven-class smoke batch labels are not ordered 0..6")

    loader_role_window_counts = {
        "fixed_split": {
            role: len(V0CandidateGraphDataset("fixed_split", role))
            for role in ("train", "val", "test")
        }
    }
    for fold in range(4):
        scaler_id = f"cv_fold_{fold}"
        loader_role_window_counts[scaler_id] = {
            role: len(V0CandidateGraphDataset(scaler_id, role))
            for role in ("train", "val", "test")
        }
    if any(sum(counts.values()) != 6596 for counts in loader_role_window_counts.values()):
        raise AssertionError("A loader split does not cover all 6596 windows exactly once")

    report = {
        "status": "PASS",
        "test_kind": "data-and-directed-message-aggregation smoke test; no model weights and no prediction",
        "framework": "NumPy",
        "dataset_window_count": len(dataset),
        "sample_count": len(selected),
        "covered_classes": wanted_classes,
        "candidate_order": candidate_order,
        "every_sample_traversed_candidate_count": 6,
        "candidate_checks": candidate_checks,
        "samples": sample_rows,
        "batch_shapes": {name: list(value.shape) for name, value in batch["candidate_batches"].items()},
        "loader_role_window_counts": loader_role_window_counts,
        "true_label_used_as_node_or_root_feature": False,
        "candidate_root_placeholder": "static sample-independent vector used only to exercise topology; trainable embedding deferred to model stage",
        "normalization_scaler": "fixed_split",
        "message_aggregation": "PASS",
        "model_training_started": False,
    }
    (OUTPUT_ROOT / "graph_pipeline_smoke_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({key: report[key] for key in ["status", "sample_count", "covered_classes", "candidate_order", "batch_shapes", "message_aggregation", "model_training_started"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
