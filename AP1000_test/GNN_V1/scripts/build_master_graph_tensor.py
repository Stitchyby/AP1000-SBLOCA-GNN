"""Compile the reviewed V1 Master Graph JSON into a compact tensor artifact."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np


V1_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = V1_ROOT / "config" / "master_graph_v1.json"
OUTPUT_ROOT = V1_ROOT / "data" / "master_graph"
OUTPUT_PATH = OUTPUT_ROOT / "master_graph_tensor.npz"
REGISTRY_PATH = OUTPUT_ROOT / "master_graph_registry.json"


def main() -> None:
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    nodes = config["nodes"]
    node_to_index = {node_id: index for index, node_id in enumerate(nodes)}
    edge_types = config["edge_types"]
    edge_type_to_id = {name: index for index, name in enumerate(edge_types)}
    edges = config["edges"]

    if len(nodes) != len(node_to_index):
        raise ValueError("Master Graph contains duplicate node IDs")
    if len(edges) != len({edge["edge_id"] for edge in edges}):
        raise ValueError("Master Graph contains duplicate edge IDs")
    if len(edges) != len({(edge["source"], edge["target"]) for edge in edges}):
        raise ValueError("Master Graph contains duplicate directed edge pairs")

    edge_index = np.asarray(
        [[node_to_index[edge["source"]], node_to_index[edge["target"]]] for edge in edges],
        dtype=np.int64,
    ).T
    edge_type_ids = np.asarray([edge_type_to_id[edge["edge_type"]] for edge in edges], dtype=np.int64)

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        OUTPUT_PATH,
        node_ids=np.asarray(nodes, dtype="U16"),
        edge_ids=np.asarray([edge["edge_id"] for edge in edges], dtype="U8"),
        edge_index=edge_index,
        edge_type_ids=edge_type_ids,
        edge_type_names=np.asarray(edge_types, dtype="U16"),
    )
    registry = {
        "version": config["version"],
        "source_config": str(CONFIG_PATH.relative_to(V1_ROOT)).replace("\\", "/"),
        "tensor_file": str(OUTPUT_PATH.relative_to(V1_ROOT)).replace("\\", "/"),
        "node_count": len(nodes),
        "edge_count": len(edges),
        "node_order": nodes,
        "edge_type_to_id": edge_type_to_id,
        "directed": True,
    }
    REGISTRY_PATH.write_text(
        json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({"status": "PASS", **registry}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
