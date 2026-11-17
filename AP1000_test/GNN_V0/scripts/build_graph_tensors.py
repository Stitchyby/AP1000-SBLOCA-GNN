"""Compile the six candidate-fault JSON graphs into framework-neutral tensor specs."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np


GNN_ROOT = Path(__file__).resolve().parents[1]
GRAPH_ROOT = GNN_ROOT / "graph"
OUTPUT_ROOT = GNN_ROOT / "data" / "graph_tensors"
SPEC_ROOT = OUTPUT_ROOT / "specs"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def main() -> None:
    nodes = read_csv(GRAPH_ROOT / "nodes_v0.csv")
    global_node_ids = [row["node_id"] for row in nodes if row["include_v0_full"] == "1"]
    global_index = {node_id: i for i, node_id in enumerate(global_node_ids)}
    if len(global_node_ids) != 12:
        raise ValueError("Expected 12 globally ordered V0-full nodes")

    registry = json.loads((GRAPH_ROOT / "graph_registry_v0.json").read_text(encoding="utf-8"))
    if registry["shared_master_graph_used_for_inference"]:
        raise ValueError("V0 must use six fault-specific candidate subgraphs")
    edge_types = sorted(
        {
            edge["edge_type"]
            for item in registry["candidate_graphs"]
            for edge in json.loads((GRAPH_ROOT / item["graph_file"]).read_text(encoding="utf-8"))["active_edges"]
        }
        | {"candidate_fault_injection"}
    )
    edge_type_to_id = {name: i for i, name in enumerate(edge_types)}

    SPEC_ROOT.mkdir(parents=True, exist_ok=True)
    records: list[dict] = []
    for candidate_index, item in enumerate(registry["candidate_graphs"]):
        graph = json.loads((GRAPH_ROOT / item["graph_file"]).read_text(encoding="utf-8"))
        candidate = graph["candidate_fault"]
        dynamic_ids = graph["active_dynamic_node_ids"]
        if len(dynamic_ids) != len(set(dynamic_ids)):
            raise ValueError(f"{candidate}: duplicate dynamic node")
        if not set(dynamic_ids) <= set(global_node_ids):
            raise ValueError(f"{candidate}: unknown dynamic node")
        local_index = {node_id: i for i, node_id in enumerate(dynamic_ids)}
        root_id = graph["candidate_root"]["node_id"]
        root_local_index = len(dynamic_ids)

        sources: list[int] = []
        targets: list[int] = []
        type_ids: list[int] = []
        is_root_edge: list[bool] = []
        edge_ids: list[str] = []
        for edge in graph["active_edges"]:
            if not bool(edge["directed"]):
                raise ValueError(f"{candidate}/{edge['edge_id']}: V0 physical edge must be directed")
            if edge["source_node"] not in local_index or edge["target_node"] not in local_index:
                raise ValueError(f"{candidate}/{edge['edge_id']}: edge endpoint is outside active nodes")
            sources.append(local_index[edge["source_node"]])
            targets.append(local_index[edge["target_node"]])
            type_ids.append(edge_type_to_id[edge["edge_type"]])
            is_root_edge.append(False)
            edge_ids.append(edge["edge_id"])
        physical_edge_count = len(sources)
        for edge in graph["candidate_root_edges"]:
            if edge["source_node"] != root_id or edge["target_node"] not in local_index:
                raise ValueError(f"{candidate}/{edge['edge_id']}: invalid root edge")
            sources.append(root_local_index)
            targets.append(local_index[edge["target_node"]])
            type_ids.append(edge_type_to_id[edge["edge_type"]])
            is_root_edge.append(True)
            edge_ids.append(edge["edge_id"])

        edge_index = np.asarray([sources, targets], dtype=np.int64)
        if edge_index.shape[0] != 2 or edge_index.max(initial=-1) >= root_local_index + 1:
            raise ValueError(f"{candidate}: invalid edge-index bounds")
        filename = f"{candidate}_graph_spec.npz"
        np.savez_compressed(
            SPEC_ROOT / filename,
            candidate_fault=np.array(candidate),
            candidate_index=np.int64(candidate_index),
            global_dynamic_indices=np.asarray([global_index[node_id] for node_id in dynamic_ids], dtype=np.int64),
            local_dynamic_node_ids=np.asarray(dynamic_ids),
            message_passing_node_ids=np.asarray([*dynamic_ids, root_id]),
            root_local_index=np.int64(root_local_index),
            edge_index=edge_index,
            edge_type_ids=np.asarray(type_ids, dtype=np.int64),
            is_root_edge=np.asarray(is_root_edge, dtype=np.bool_),
            edge_ids=np.asarray(edge_ids),
        )
        records.append(
            {
                "candidate_fault": candidate,
                "candidate_index": candidate_index,
                "spec_file": f"specs/{filename}",
                "dynamic_node_count": len(dynamic_ids),
                "message_passing_node_count": len(dynamic_ids) + 1,
                "physical_edge_count": physical_edge_count,
                "root_edge_count": len(sources) - physical_edge_count,
                "combined_edge_count": len(sources),
                "root_local_index": root_local_index,
                "directed_edges_only": True,
            }
        )

    output_registry = {
        "version": "V0-graph-tensor-stage-3",
        "framework": "NumPy framework-neutral specification",
        "candidate_order": [row["candidate_fault"] for row in records],
        "global_dynamic_node_order": global_node_ids,
        "edge_type_to_id": edge_type_to_id,
        "root_feature_contract": "No measured root input is stored. The model must insert one learned, sample-independent embedding per candidate.",
        "true_label_feature_forbidden": True,
        "all_samples_traverse_all_candidates": True,
        "edge_direction_policy": "Preserve directed causal and root-injection edges exactly; do not add reverse edges in this stage.",
        "window_materialization_policy": "Slice active nodes on demand; do not persist 6596 x 6 duplicated graph samples.",
        "graphs": records,
    }
    (OUTPUT_ROOT / "graph_tensor_registry.json").write_text(
        json.dumps(output_registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    report = {
        "status": "PASS",
        "candidate_count": len(records),
        "candidate_order": output_registry["candidate_order"],
        "dynamic_node_counts": {row["candidate_fault"]: row["dynamic_node_count"] for row in records},
        "combined_edge_counts": {row["candidate_fault"]: row["combined_edge_count"] for row in records},
        "duplicated_window_graph_files_created": 0,
    }
    (OUTPUT_ROOT / "graph_tensor_build_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
