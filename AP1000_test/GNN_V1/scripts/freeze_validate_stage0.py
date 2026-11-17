"""Freeze and validate the controlled V1 benchmark without modifying source data."""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path


V1_ROOT = Path(__file__).resolve().parents[1]
AP1000_ROOT = V1_ROOT.parent
WORKSPACE_ROOT = AP1000_ROOT.parent
DATASET_ROOT = AP1000_ROOT / "CMT_FaultDataset_6inch_Final"
V0_ROOT = AP1000_ROOT / "GNN_V0"
MODEL_FILE = AP1000_ROOT / "AP1000_SmallBreak_LOCA_Final.mo"

CONFIG_ROOT = V1_ROOT / "config"
DATA_ROOT = V1_ROOT / "data"
REPORT_ROOT = V1_ROOT / "reports"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def relative_to_workspace(path: Path) -> str:
    return path.relative_to(WORKSPACE_ROOT).as_posix()


def main() -> None:
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    REPORT_ROOT.mkdir(parents=True, exist_ok=True)

    signals_config = read_json(CONFIG_ROOT / "signals_v1.json")
    graph_config = read_json(CONFIG_ROOT / "master_graph_v1.json")
    protocol = read_json(CONFIG_ROOT / "experiment_protocol_v1.json")
    case_rows = read_csv(V0_ROOT / "data" / "case_labels.csv")
    fold_rows = read_csv(V0_ROOT / "data" / "group_cv_folds.csv")

    checks: dict[str, object] = {}
    failures: list[str] = []

    case_ids = [row["parent_case_id"] for row in case_rows]
    class_counts = Counter(row["class_name"] for row in case_rows)
    expected_counts = {"HEALTHY": 7, "F1": 4, "F2": 4, "F3": 4, "F4": 6, "F5": 5, "F6": 4}
    checks["parent_case_count"] = len(case_ids)
    checks["unique_parent_case_count"] = len(set(case_ids))
    checks["class_counts"] = dict(class_counts)
    if len(case_ids) != 34 or len(set(case_ids)) != 34:
        failures.append("Expected 34 unique parent cases")
    if dict(class_counts) != expected_counts:
        failures.append(f"Unexpected class counts: {dict(class_counts)}")

    input_variables = [signal["csv_variable"] for signal in signals_config["signals"]]
    node_ids = [signal["node_id"] for signal in signals_config["signals"]]
    excluded = set(signals_config["explicitly_excluded_csv_variables"])
    forbidden_overlap = sorted(set(input_variables) & excluded)
    checks["input_signal_count"] = len(input_variables)
    checks["forbidden_input_overlap"] = forbidden_overlap
    checks["cmt_flow_retained"] = "CMT_flow" in input_variables
    checks["cmt_dvi_dp_removed"] = "CMT_DVI_DP" not in input_variables
    if forbidden_overlap:
        failures.append(f"Forbidden variables included: {forbidden_overlap}")
    if "CMT_flow" not in input_variables or "CMT_DVI_DP" in input_variables:
        failures.append("CMT_FLOW/CMT_DVI_DP policy violated")

    source_column_failures: dict[str, list[str]] = {}
    hash_rows: list[dict[str, object]] = []
    for case_id in case_ids:
        csv_path = DATASET_ROOT / "data_csv" / f"{case_id}.csv"
        if not csv_path.exists():
            failures.append(f"Missing source CSV: {csv_path}")
            continue
        with csv_path.open("r", encoding="utf-8-sig", newline="") as stream:
            header = next(csv.reader(stream))
        missing = sorted(set(input_variables) - set(header))
        if missing:
            source_column_failures[case_id] = missing
        hash_rows.append({
            "role": "parent_case_csv",
            "case_id": case_id,
            "relative_path": relative_to_workspace(csv_path),
            "size_bytes": csv_path.stat().st_size,
            "sha256": sha256(csv_path),
        })
    checks["source_csv_count"] = len(hash_rows)
    checks["source_column_failures"] = source_column_failures
    if source_column_failures:
        failures.append("One or more source CSVs lack required input columns")

    critical_files = [
        ("physical_model", MODEL_FILE),
        ("case_definition", DATASET_ROOT / "config" / "cases_final.csv"),
        ("dataset_manifest", DATASET_ROOT / "config" / "dataset_manifest.csv"),
        ("case_labels", V0_ROOT / "data" / "case_labels.csv"),
        ("group_cv_folds", V0_ROOT / "data" / "group_cv_folds.csv"),
    ]
    for role, path in critical_files:
        if not path.exists():
            failures.append(f"Missing critical file: {path}")
            continue
        hash_rows.append({
            "role": role,
            "case_id": "",
            "relative_path": relative_to_workspace(path),
            "size_bytes": path.stat().st_size,
            "sha256": sha256(path),
        })

    graph_nodes = graph_config["nodes"]
    edge_types = set(graph_config["edge_types"])
    graph_errors: list[str] = []
    if graph_nodes != node_ids:
        graph_errors.append("Graph node order differs from signal node order")
    seen_edge_ids: set[str] = set()
    seen_pairs: set[tuple[str, str]] = set()
    for edge in graph_config["edges"]:
        edge_id = edge["edge_id"]
        pair = (edge["source"], edge["target"])
        if edge_id in seen_edge_ids:
            graph_errors.append(f"Duplicate edge id {edge_id}")
        if pair in seen_pairs:
            graph_errors.append(f"Duplicate directed edge {pair}")
        if edge["source"] not in graph_nodes or edge["target"] not in graph_nodes:
            graph_errors.append(f"Unknown edge endpoint in {edge_id}")
        if edge["edge_type"] not in edge_types:
            graph_errors.append(f"Unknown edge type in {edge_id}")
        if not edge.get("basis"):
            graph_errors.append(f"Missing physical basis in {edge_id}")
        seen_edge_ids.add(edge_id)
        seen_pairs.add(pair)
    checks["master_graph_node_count"] = len(graph_nodes)
    checks["master_graph_edge_count"] = len(graph_config["edges"])
    checks["master_graph_errors"] = graph_errors
    checks["irwst_has_ads4_enable_edge"] = ("N10", "N12") in seen_pairs
    checks["irwst_has_pressure_state_edge"] = ("N01", "N12") in seen_pairs
    if graph_errors:
        failures.extend(graph_errors)

    case_to_class = {row["parent_case_id"]: row["class_name"] for row in case_rows}
    fold_members: dict[int, list[str]] = defaultdict(list)
    fold_assignment_errors: list[str] = []
    for row in fold_rows:
        case_id = row["parent_case_id"]
        if case_id not in case_to_class:
            fold_assignment_errors.append(f"Unknown folded case {case_id}")
            continue
        fold_members[int(row["fold_id"])].append(case_id)
    folded_cases = [case for members in fold_members.values() for case in members]
    if Counter(folded_cases) != Counter(case_ids):
        fold_assignment_errors.append("Fold assignments do not cover every case exactly once")
    fold_class_counts: dict[str, dict[str, int]] = {}
    for fold_id in sorted(fold_members):
        counts = Counter(case_to_class[case] for case in fold_members[fold_id])
        fold_class_counts[str(fold_id)] = dict(counts)
        if set(counts) != set(protocol["class_order"]):
            fold_assignment_errors.append(f"Fold {fold_id} does not cover all seven classes")
    checks["fold_class_counts"] = fold_class_counts
    checks["fold_assignment_errors"] = fold_assignment_errors
    if fold_assignment_errors:
        failures.extend(fold_assignment_errors)

    window_summary = read_csv(V0_ROOT / "data" / "windows" / "window_summary.csv")
    checks["window_parent_case_count"] = len(window_summary)
    checks["total_existing_windows"] = sum(int(row["window_count"]) for row in window_summary)
    checks["all_cases_have_194_windows"] = all(int(row["window_count"]) == 194 for row in window_summary)
    if len(window_summary) != 34 or checks["total_existing_windows"] != 6596:
        failures.append("Existing V0 window benchmark count changed")

    manifest_path = DATA_ROOT / "benchmark_sha256.csv"
    with manifest_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["role", "case_id", "relative_path", "size_bytes", "sha256"])
        writer.writeheader()
        writer.writerows(hash_rows)

    status = "PASS" if not failures else "FAIL"
    report = {
        "stage": "V1-0 benchmark/input/master-graph freeze",
        "status": status,
        "checks": checks,
        "failures": failures,
        "artifacts": {
            "signals": relative_to_workspace(CONFIG_ROOT / "signals_v1.json"),
            "master_graph": relative_to_workspace(CONFIG_ROOT / "master_graph_v1.json"),
            "protocol": relative_to_workspace(CONFIG_ROOT / "experiment_protocol_v1.json"),
            "benchmark_hash_manifest": relative_to_workspace(manifest_path),
        },
        "next_stage_authorized": False,
    }
    report_path = REPORT_ROOT / "stage0_validation_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    summary_lines = [
        "# V1-0 阶段总结：Benchmark、输入与 Master Graph 冻结",
        "",
        f"- 校验状态：**{status}**",
        f"- 父工况：{len(case_ids)} 个；现有窗口：{checks['total_existing_windows']} 个。",
        f"- 类别分布：{dict(class_counts)}。",
        f"- 首轮输入：{len(input_variables)} 个，与 V0 相同；保留 CMT_FLOW，排除 CMT_DVI_DP、true state、ideal command 和标签信息。",
        f"- Master Graph：{len(graph_nodes)} 个节点、{len(graph_config['edges'])} 条有向边；边类型元数据已保存。",
        "- IRWST 关系按当前 Modelica 方程记录为 ADS4 使能 + 后期压力状态影响；没有添加 DCD 中但当前模型不存在的 ADS4 压力触发逻辑。",
        "- 34 个源 CSV、当前 Modelica 文件、工况定义和四折清单的 SHA-256 已冻结。",
        "- 本阶段没有复制原始数据、没有修改 Modelica、没有训练模型。",
        "",
        "## 下一阶段",
        "",
        "实现 A1-SAGE：只把六张候选子图替换为统一 Master Graph，其余输入、窗口、GraphSAGE、训练损失、折分与聚合方式保持不变。下一阶段尚未授权执行。",
    ]
    (REPORT_ROOT / "experiment_summary.md").write_text("\n".join(summary_lines) + "\n", encoding="utf-8")

    print(json.dumps({"status": status, "failures": failures, "report": str(report_path)}, ensure_ascii=False))
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
