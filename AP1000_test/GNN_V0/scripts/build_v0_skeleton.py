from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT.parent / "CMT_FaultDataset_6inch_Final"
SOURCE_CASES = DATASET / "config" / "cases_final.csv"

NODES = [
    ("N01", "PZR_PRESSURE", "PZR_pressure", "pressure", "Pa"),
    ("N02", "S_SIGNAL", "S_signal", "control_signal", "1"),
    ("N03", "CMT_COMMAND", "CMT_faulted_command", "control_signal", "1"),
    ("N04", "AOV_A_POSITION", "AOV_A_actual_opening", "actuator_position", "1"),
    ("N05", "AOV_B_POSITION", "AOV_B_actual_opening", "actuator_position", "1"),
    ("N06", "CMT_FLOW", "CMT_flow", "mass_flow", "kg/s"),
    ("N07", "CMT_LEVEL", "CMT_mass_fraction_measured", "measured_inventory", "1"),
    ("N08", "ADS1_SIGNAL", "ADS1_signal", "control_signal", "1"),
    ("N09", "ADS123_POSITION", "ADS123_actual_opening", "actuator_position", "1"),
    ("N10", "ADS4_SIGNAL", "ADS4_signal", "control_signal", "1"),
    ("N11", "ADS4_POSITION", "ADS4_actual_opening", "actuator_position", "1"),
    ("N12", "IRWST_STATUS", "IRWST_actual_opening", "actuator_position", "1"),
]

MASTER_EDGES = [
    ("E01", "N01", "N02", "trigger_condition", "RCS pressure drives S signal"),
    ("E02", "N02", "N03", "control_action", "S signal drives CMT command"),
    ("E03", "N03", "N04", "control_action", "CMT command drives AOV A"),
    ("E04", "N03", "N05", "control_action", "CMT command drives AOV B"),
    ("E05", "N04", "N06", "causal_propagation", "AOV A affects common CMT flow"),
    ("E06", "N05", "N06", "causal_propagation", "AOV B affects common CMT flow"),
    ("E07", "N06", "N07", "causal_propagation", "CMT discharge changes measured inventory"),
    ("E08", "N07", "N08", "trigger_condition", "CMT inventory drives ADS-1 logic"),
    ("E09", "N08", "N09", "control_action", "ADS-1 signal drives ADS-1/2/3 opening"),
    ("E10", "N09", "N01", "causal_feedback", "ADS-1/2/3 discharge affects RCS pressure"),
    ("E11", "N07", "N10", "trigger_condition", "CMT inventory drives ADS-4 logic"),
    ("E12", "N10", "N11", "control_action", "ADS-4 signal drives ADS-4 opening"),
    ("E13", "N11", "N01", "causal_feedback", "ADS-4 discharge affects RCS pressure"),
    ("E14", "N01", "N12", "trigger_condition", "Late RCS pressure state enables IRWST path"),
]

FAULT_SUBGRAPHS = {
    "F1": {
        "root_targets": ["N04"],
        "active_edge_ids": ["E05", "E07", "E08", "E09", "E10", "E11", "E12", "E13", "E14"],
        "diagnostic_context_node_ids": ["N03", "N05"],
        "path_summary": "F1 -> AOV_A -> CMT_FLOW -> CMT_LEVEL -> ADS -> PZR_PRESSURE -> IRWST_STATUS",
    },
    "F2": {
        "root_targets": ["N04", "N05"],
        "active_edge_ids": ["E05", "E06", "E07", "E08", "E09", "E10", "E11", "E12", "E13", "E14"],
        "diagnostic_context_node_ids": ["N03"],
        "path_summary": "F2 -> AOV_A/AOV_B -> CMT_FLOW -> CMT_LEVEL -> ADS -> PZR_PRESSURE -> IRWST_STATUS",
    },
    "F3": {
        "root_targets": ["N06"],
        "active_edge_ids": ["E07", "E08", "E09", "E10", "E11", "E12", "E13", "E14"],
        "diagnostic_context_node_ids": ["N04", "N05"],
        "path_summary": "F3 -> CMT_FLOW -> CMT_LEVEL -> ADS -> PZR_PRESSURE -> IRWST_STATUS",
    },
    "F4": {
        "root_targets": ["N07"],
        "active_edge_ids": ["E08", "E09", "E10", "E11", "E12", "E13", "E14"],
        "diagnostic_context_node_ids": ["N03", "N04", "N05", "N06"],
        "path_summary": "F4 -> CMT_LEVEL(measured) -> ADS -> PZR_PRESSURE -> IRWST_STATUS",
    },
    "F5": {
        "root_targets": ["N03"],
        "active_edge_ids": ["E01", "E02", "E03", "E04", "E05", "E06", "E07", "E08", "E09", "E10", "E11", "E12", "E13"],
        "diagnostic_context_node_ids": [],
        "path_summary": "PZR_PRESSURE -> S_SIGNAL -> F5 -> CMT_COMMAND -> AOV_A/AOV_B -> CMT_FLOW -> CMT_LEVEL -> ADS -> PZR_PRESSURE",
    },
    "F6": {
        "root_targets": ["N04", "N05"],
        "active_edge_ids": ["E02", "E03", "E04", "E05", "E06", "E07", "E08", "E09", "E10", "E11", "E12", "E13"],
        "diagnostic_context_node_ids": [],
        "path_summary": "S_SIGNAL -> CMT_COMMAND -> F6 -> AOV_A/AOV_B opening dynamics -> CMT_FLOW -> CMT_LEVEL -> ADS -> PZR_PRESSURE",
    },
}

CLASS_NAMES = {
    "B": (0, "HEALTHY"),
    "F1": (1, "F1"),
    "F2": (2, "F2"),
    "F3": (3, "F3"),
    "F4": (4, "F4"),
    "F5": (5, "F5"),
    "F6": (6, "F6"),
}

FIXED_VAL = {"B003", "F1_050", "F2_050", "F3_200", "F4_P05", "F5_015", "F6_010"}
FIXED_TEST = {"B004", "F1_030", "F2_030", "F3_300", "F4_N05", "F5_060", "F6_020"}

FOLD_MAP = {
    0: {"B000", "B004", "F1_070", "F2_050", "F3_300", "F4_P02", "F4_N10", "F5_015", "F6_040"},
    1: {"B001", "B005", "F1_050", "F2_030", "F3_500", "F4_P05", "F4_N02", "F5_030", "F6_005"},
    2: {"B002", "B006", "F1_030", "F2_000", "F3_150", "F4_P10", "F5_060", "F6_010"},
    3: {"B003", "F1_000", "F2_070", "F3_200", "F4_N05", "F5_005", "F5_120", "F6_020"},
}


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path: Path, rows: list[dict[str, object]], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    names = fieldnames or list(rows[0])
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=names)
        writer.writeheader()
        writer.writerows(rows)


def case_group(case_id: str) -> str:
    return "B" if case_id.startswith("B") else case_id.split("_")[0]


def main() -> None:
    graph_dir = ROOT / "graph"
    data_dir = ROOT / "data"
    graph_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "cv_splits").mkdir(parents=True, exist_ok=True)

    node_rows = [
        {
            "node_id": node_id,
            "node_name": name,
            "csv_variable": variable,
            "node_role": role,
            "unit": unit,
            "dynamic_observable": 1,
            "feature_source": "windowed_time_series",
            "include_v0_full": 1,
            "include_v0_no_cmt_flow": 0 if node_id == "N06" else 1,
        }
        for node_id, name, variable, role, unit in NODES
    ]
    write_csv(graph_dir / "nodes_v0.csv", node_rows)

    edge_rows = [
        {
            "edge_id": edge_id,
            "source_node": source,
            "target_node": target,
            "edge_type": edge_type,
            "directed": 1,
            "physical_basis": basis,
        }
        for edge_id, source, target, edge_type, basis in MASTER_EDGES
    ]
    write_csv(graph_dir / "edge_catalog_v0.csv", edge_rows)

    registry = []
    subgraph_summary = []
    edge_by_id = {row["edge_id"]: row for row in edge_rows}
    for fault, specification in FAULT_SUBGRAPHS.items():
        targets = specification["root_targets"]
        active_edge_ids = specification["active_edge_ids"]
        active_edges = [edge_by_id[edge_id] for edge_id in active_edge_ids]
        active_node_ids = sorted(
            {node_id for edge in active_edges for node_id in (edge["source_node"], edge["target_node"])}
            | set(targets)
        )
        root_edges = [
            {
                "edge_id": f"{fault}_ROOT_{index + 1}",
                "source_node": f"ROOT_{fault}",
                "target_node": target,
                "edge_type": "candidate_fault_injection",
                "directed": True,
            }
            for index, target in enumerate(targets)
        ]
        graph = {
            "graph_id": f"Graph_{fault}",
            "candidate_fault": fault,
            "dynamic_node_file": "nodes_v0.csv",
            "edge_catalog_file": "edge_catalog_v0.csv",
            "inference_topology": "fault_specific_causal_subgraph",
            "active_dynamic_node_ids": active_node_ids,
            "active_edge_ids": active_edge_ids,
            "active_edges": active_edges,
            "diagnostic_context_node_ids": specification["diagnostic_context_node_ids"],
            "diagnostic_context_policy": "metadata_for_later_ablation_not_used_in_paper_faithful_message_passing",
            "path_summary": specification["path_summary"],
            "candidate_root": {
                "node_id": f"ROOT_{fault}",
                "dynamic_observable": False,
                "feature_policy": "learnable_candidate_embedding_shared_across_all_samples",
                "sample_dependent_feature_forbidden": True,
                "true_label_feature_forbidden": True,
            },
            "candidate_root_edges": root_edges,
            "inference_contract": "Every sample traverses all six fault-specific subgraphs. Each subgraph produces one candidate score; candidate identity is static and never derived from the true label.",
        }
        path = graph_dir / f"{fault}_graph.json"
        path.write_text(json.dumps(graph, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        registry.append(
            {
                "candidate_fault": fault,
                "graph_file": path.name,
                "active_dynamic_nodes": len(active_node_ids),
                "active_catalog_edges": len(active_edge_ids),
                "root_edges": len(root_edges),
                "root_targets": targets,
                "path_summary": specification["path_summary"],
            }
        )
        subgraph_summary.append(
            {
                "candidate_fault": fault,
                "active_dynamic_node_count": len(active_node_ids),
                "active_catalog_edge_count": len(active_edge_ids),
                "root_edge_count": len(root_edges),
                "root_targets": "|".join(targets),
                "active_dynamic_node_ids": "|".join(active_node_ids),
                "active_edge_ids": "|".join(active_edge_ids),
                "diagnostic_context_node_ids": "|".join(specification["diagnostic_context_node_ids"]),
                "path_summary": specification["path_summary"],
            }
        )

    write_csv(graph_dir / "candidate_subgraph_summary.csv", subgraph_summary)

    graph_policy = {
        "version": "V0",
        "task_classes": ["HEALTHY", "F1", "F2", "F3", "F4", "F5", "F6"],
        "inference_mode": "paper_style_candidate_fault_subgraph_scoring",
        "shared_master_graph_used_for_inference": False,
        "edge_catalog_role": "ID and physical-basis catalog only; candidate JSON active_edges define the actual inference topology.",
        "healthy_class_policy": "HEALTHY is handled by a separate normality output head; it is not represented by a fabricated fault root.",
        "candidate_graphs": registry,
        "shared_parameter_policy": "Temporal encoder and GNN parameters may be shared, while node/edge masks differ by candidate fault graph.",
        "root_feature_policy": "learned candidate embedding shared across all samples; never a one-hot encoding of the sample's true class",
        "label_leakage_rule": "fault_mode, fault_class, fault_component, fault_severity and propagation labels are targets/metadata only and never node inputs",
    }
    (graph_dir / "graph_registry_v0.json").write_text(
        json.dumps(graph_policy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    source_rows = read_csv(SOURCE_CASES)
    labels = []
    for row in source_rows:
        group = case_group(row["case_id"])
        label_id, class_name = CLASS_NAMES[group]
        labels.append(
            {
                "case_id": row["case_id"],
                "parent_case_id": row["case_id"],
                "class_name": class_name,
                "label_id": label_id,
                "fault_mode": row["fault_mode"],
                "fault_severity": row["fault_severity"],
                "nuisance_parameter": row["nuisance_parameter"],
                "nuisance_factor": row["nuisance_factor"],
                "source_csv": str((DATASET / "data_csv" / f"{row['case_id']}.csv").resolve()),
                "source_event_csv": str((DATASET / "events" / f"{row['case_id']}_events.csv").resolve()),
                "simulation_status": row["simulation_status"],
            }
        )
    write_csv(data_dir / "case_labels.csv", labels)

    split_rows = []
    for row in labels:
        case_id = str(row["case_id"])
        split = "val" if case_id in FIXED_VAL else "test" if case_id in FIXED_TEST else "train"
        split_rows.append({**row, "split": split})
    write_csv(data_dir / "fixed_split_manifest.csv", split_rows)
    for split in ("train", "val", "test"):
        write_csv(data_dir / f"{split}_cases.csv", [row for row in split_rows if row["split"] == split])

    fold_by_case = {case_id: fold for fold, cases in FOLD_MAP.items() for case_id in cases}
    fold_rows = [{**row, "fold_id": fold_by_case[str(row["case_id"])]} for row in labels]
    write_csv(data_dir / "group_cv_folds.csv", fold_rows)
    for test_fold in range(4):
        val_fold = (test_fold + 1) % 4
        for split in ("train", "val", "test"):
            selected = []
            for row in fold_rows:
                fold = int(row["fold_id"])
                role = "test" if fold == test_fold else "val" if fold == val_fold else "train"
                if role == split:
                    selected.append({**row, "split": split, "test_fold": test_fold, "val_fold": val_fold})
            write_csv(data_dir / "cv_splits" / f"fold_{test_fold}_{split}_cases.csv", selected)

    fixed_counts = Counter(row["split"] for row in split_rows)
    policy = {
        "version": "V0-skeleton-1",
        "unit_of_split": "parent simulation case",
        "window_leakage_rule": "All windows derived from one parent_case_id must stay in exactly one split/fold.",
        "primary_evaluation": {
            "method": "4-fold stratified group cross-validation",
            "fold_assignment_file": "group_cv_folds.csv",
            "rotation": "test=fold_k, validation=fold_(k+1 mod 4), train=remaining two folds",
        },
        "fixed_review_split": {
            "purpose": "pipeline smoke test and human review; not the sole V0 performance claim",
            "counts": dict(fixed_counts),
            "class_coverage": "one validation and one test case per class",
        },
        "window_skeleton": {
            "alignment_event": "t_S",
            "window_seconds": 60.0,
            "samples_per_window": 121,
            "sample_interval_seconds": 0.5,
            "provisional_stride_seconds": 10.0,
            "window_generation_status": "NOT_EXECUTED_IN_THIS_STAGE",
        },
        "normalization_rule": "Fit scaling parameters on training cases only; apply unchanged to validation/test.",
        "classes": CLASS_NAMES,
    }
    (data_dir / "split_policy_v0.json").write_text(
        json.dumps(policy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"nodes={len(node_rows)} edge_catalog={len(edge_rows)} candidate_subgraphs={len(subgraph_summary)} cases={len(labels)} fixed={dict(fixed_counts)} folds=4")


if __name__ == "__main__":
    main()
