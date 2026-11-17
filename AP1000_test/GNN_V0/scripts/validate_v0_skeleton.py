from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
GRAPH = ROOT / "graph"
DATA = ROOT / "data"

BANNED_INPUTS = {
    "CMT_level_true",
    "CMT_mass_fraction_true",
    "CMT_ideal_command",
    "CMT_actual_equivalent_opening",
    "CMT_outlet_pressure",
    "CMT_injection_node_pressure",
    "CMT_pressure_difference",
    "fault_mode",
    "fault_class",
    "fault_component",
    "fault_severity",
    "expected_propagation_path",
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    nodes = read_csv(GRAPH / "nodes_v0.csv")
    edges = read_csv(GRAPH / "edge_catalog_v0.csv")
    labels = read_csv(DATA / "case_labels.csv")
    fixed = read_csv(DATA / "fixed_split_manifest.csv")
    folds = read_csv(DATA / "group_cv_folds.csv")

    require(len(nodes) == 12, "V0 must have exactly 12 dynamic nodes")
    require(len({row["node_id"] for row in nodes}) == 12, "node_id values must be unique")
    variables = {row["csv_variable"] for row in nodes}
    require(not variables.intersection(BANNED_INPUTS), f"banned V0 inputs found: {variables.intersection(BANNED_INPUTS)}")
    require("CMT_flow" in variables, "V0-full must retain CMT_flow")
    require(all(row["directed"] == "1" for row in edges), "all catalog edges must be directed")
    node_ids = {row["node_id"] for row in nodes}
    require(all(row["source_node"] in node_ids and row["target_node"] in node_ids for row in edges), "edge endpoint missing")

    topology_signatures = set()
    candidate_dynamic_union = set()
    for fault in ("F1", "F2", "F3", "F4", "F5", "F6"):
        graph = json.loads((GRAPH / f"{fault}_graph.json").read_text(encoding="utf-8"))
        require(graph["candidate_fault"] == fault, f"wrong candidate graph identity: {fault}")
        require(graph["inference_topology"] == "fault_specific_causal_subgraph", f"shared topology leaked into {fault}")
        require(graph["candidate_root"]["true_label_feature_forbidden"] is True, f"label guard missing: {fault}")
        require(graph["candidate_root"]["feature_policy"] == "learnable_candidate_embedding_shared_across_all_samples", f"candidate embedding policy mismatch: {fault}")
        require(graph["candidate_root_edges"], f"candidate root has no edge: {fault}")
        require(all(edge["target_node"] in node_ids for edge in graph["candidate_root_edges"]), f"bad root target: {fault}")
        active_nodes = set(graph["active_dynamic_node_ids"])
        active_edge_ids = set(graph["active_edge_ids"])
        catalog_edge_ids = {row["edge_id"] for row in edges}
        require(active_nodes != node_ids or active_edge_ids != catalog_edge_ids, f"{fault} incorrectly uses the full public topology")
        require(active_edge_ids <= catalog_edge_ids, f"{fault} uses an edge outside the catalog")
        require(len(active_edge_ids) == len(graph["active_edges"]), f"active edge count mismatch: {fault}")
        require(all(edge["edge_id"] in active_edge_ids for edge in graph["active_edges"]), f"active edge record mismatch: {fault}")
        require(all(edge["source_node"] in active_nodes and edge["target_node"] in active_nodes for edge in graph["active_edges"]), f"active edge endpoint missing: {fault}")
        require(not active_nodes.intersection(set(graph["diagnostic_context_node_ids"])), f"context node entered message passing: {fault}")
        topology_signatures.add((tuple(sorted(active_nodes)), tuple(sorted(active_edge_ids))))
        candidate_dynamic_union.update(active_nodes)
    require(len(topology_signatures) == 6, "all six candidate graphs must have distinct topology signatures")
    require(candidate_dynamic_union == node_ids, "candidate graph union must cover all 12 V0 dynamic nodes")

    require(len(labels) == 34, "expected 34 parent cases")
    require(len({row["case_id"] for row in labels}) == 34, "case IDs must be unique")
    require(set(row["class_name"] for row in labels) == {"HEALTHY", "F1", "F2", "F3", "F4", "F5", "F6"}, "class set mismatch")
    require(all(Path(row["source_csv"]).exists() for row in labels), "source CSV missing")
    for row in labels:
        with Path(row["source_csv"]).open(encoding="utf-8-sig", newline="") as stream:
            header = next(csv.reader(stream))
        require(variables.issubset(set(header)), f"V0 variable missing from {row['case_id']}")

    by_split = defaultdict(set)
    split_classes = defaultdict(set)
    for row in fixed:
        by_split[row["split"]].add(row["parent_case_id"])
        split_classes[row["split"]].add(row["class_name"])
    require(set(by_split) == {"train", "val", "test"}, "fixed split names mismatch")
    require(not (by_split["train"] & by_split["val"] or by_split["train"] & by_split["test"] or by_split["val"] & by_split["test"]), "parent case leakage")
    require(set.union(*by_split.values()) == {row["case_id"] for row in labels}, "fixed split does not cover all cases")
    require(all(len(classes) == 7 for classes in split_classes.values()), "every fixed split must contain all seven classes")
    require(set(row["case_id"] for row in fixed if row["class_name"] == "HEALTHY") == {f"B{i:03d}" for i in range(7)}, "B000-B006 not fully split")

    fold_ids = {int(row["fold_id"]) for row in folds}
    require(fold_ids == {0, 1, 2, 3}, "CV fold IDs must be 0..3")
    require(len({row["case_id"] for row in folds}) == 34, "CV case duplication")
    fold_classes = defaultdict(set)
    for row in folds:
        fold_classes[int(row["fold_id"])].add(row["class_name"])
    require(all(len(classes) == 7 for classes in fold_classes.values()), "every CV fold must contain all seven classes")

    for fold in range(4):
        parts = {split: read_csv(DATA / "cv_splits" / f"fold_{fold}_{split}_cases.csv") for split in ("train", "val", "test")}
        parent_sets = {split: {row["parent_case_id"] for row in rows} for split, rows in parts.items()}
        require(not (parent_sets["train"] & parent_sets["val"] or parent_sets["train"] & parent_sets["test"] or parent_sets["val"] & parent_sets["test"]), f"CV leakage in fold {fold}")
        require(set.union(*parent_sets.values()) == {row["case_id"] for row in labels}, f"CV coverage error in fold {fold}")
        require(all(len({row["class_name"] for row in rows}) == 7 for rows in parts.values()), f"CV class coverage error in fold {fold}")

    print("V0 skeleton validation PASSED")
    print("fixed split:", dict(Counter(row["split"] for row in fixed)))
    print("classes:", dict(Counter(row["class_name"] for row in labels)))
    print("B-family:", {row["case_id"]: row["split"] for row in fixed if row["class_name"] == "HEALTHY"})


if __name__ == "__main__":
    main()
