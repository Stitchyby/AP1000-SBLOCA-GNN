"""Create the controlled A0-vs-A1 comparison after four-fold evaluation."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


V1_ROOT = Path(__file__).resolve().parents[1]
A0_ROOT = V1_ROOT.parent / "GNN_V0" / "runs" / "model_v0" / "group_cv_4fold_20260828"
A1_ROOT = V1_ROOT / "runs" / "A1_SAGE" / "group_cv_4fold_20260907"
CLASS_ORDER = ["HEALTHY", "F1", "F2", "F3", "F4", "F5", "F6"]


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    a0 = read_json(A0_ROOT / "cv_summary.json")
    a1 = read_json(A1_ROOT / "cv_summary.json")
    a0_cases = {row["parent_case_id"]: row for row in read_csv(A0_ROOT / "cv_pooled_test_case_predictions.csv")}
    a1_cases = {row["parent_case_id"]: row for row in read_csv(A1_ROOT / "cv_pooled_test_case_predictions.csv")}
    if set(a0_cases) != set(a1_cases) or len(a0_cases) != 34:
        raise AssertionError("A0 and A1 must contain the same 34 held-out parent cases")

    per_class_rows = []
    for class_name in CLASS_ORDER:
        old = a0["pooled_parent_case_metrics"]["per_class"][class_name]
        new = a1["pooled_parent_case_metrics"]["per_class"][class_name]
        per_class_rows.append({
            "class_name": class_name,
            "support": old["support"],
            "a0_precision": old["precision"],
            "a1_precision": new["precision"],
            "a0_recall": old["recall"],
            "a1_recall": new["recall"],
            "a0_f1": old["f1"],
            "a1_f1": new["f1"],
            "delta_f1": new["f1"] - old["f1"],
        })
    write_csv(A1_ROOT / "A0_vs_A1_per_class.csv", per_class_rows)

    transition_rows = []
    transition_counts = {"correct_both": 0, "wrong_to_correct": 0, "correct_to_wrong": 0, "wrong_both": 0}
    for case_id in sorted(a0_cases):
        old = a0_cases[case_id]
        new = a1_cases[case_id]
        old_correct = old["true_class"] == old["predicted_class"]
        new_correct = new["true_class"] == new["predicted_class"]
        if old_correct and new_correct:
            transition = "correct_both"
        elif not old_correct and new_correct:
            transition = "wrong_to_correct"
        elif old_correct and not new_correct:
            transition = "correct_to_wrong"
        else:
            transition = "wrong_both"
        transition_counts[transition] += 1
        transition_rows.append({
            "parent_case_id": case_id,
            "true_class": old["true_class"],
            "a0_predicted_class": old["predicted_class"],
            "a1_predicted_class": new["predicted_class"],
            "transition": transition,
        })
    write_csv(A1_ROOT / "A0_vs_A1_case_transitions.csv", transition_rows)

    a0_fold = [float(row["test_case_macro_f1"]) for row in a0["folds"]]
    a1_fold = [float(row["test_case_macro_f1"]) for row in a1["folds"]]
    overall = {
        "parent_case_accuracy": [a0["pooled_parent_case_metrics"]["accuracy"], a1["pooled_parent_case_metrics"]["accuracy"]],
        "parent_case_balanced_accuracy": [a0["pooled_parent_case_metrics"]["balanced_accuracy"], a1["pooled_parent_case_metrics"]["balanced_accuracy"]],
        "parent_case_macro_f1": [a0["pooled_parent_case_metrics"]["macro_f1"], a1["pooled_parent_case_metrics"]["macro_f1"]],
        "window_macro_f1": [a0["pooled_window_metrics"]["macro_f1"], a1["pooled_window_metrics"]["macro_f1"]],
    }
    report = {
        "status": "COMPLETE",
        "comparison": "A0 six fault-specific GraphSAGE graphs vs A1 one unified GraphSAGE Master Graph",
        "controlled_factors": "same data, folds, scalers, seed, input, temporal encoder, GraphSAGE blocks, parameter count, loss, and mean-window-logit aggregation",
        "overall_metrics": {
            key: {"a0": value[0], "a1": value[1], "delta": value[1] - value[0]}
            for key, value in overall.items()
        },
        "fold_macro_f1": {
            "a0": a0_fold,
            "a1": a1_fold,
            "delta": [new - old for old, new in zip(a0_fold, a1_fold)],
            "a0_mean": a0["fold_statistics"]["test_parent_case_macro_f1_mean"],
            "a1_mean": a1["fold_statistics"]["test_parent_case_macro_f1_mean"],
            "a0_population_std": a0["fold_statistics"]["test_parent_case_macro_f1_population_std"],
            "a1_population_std": a1["fold_statistics"]["test_parent_case_macro_f1_population_std"],
        },
        "per_class": per_class_rows,
        "case_transition_counts": transition_counts,
        "primary_observations": [
            "Pooled parent-case macro-F1 changed only from 0.4722 to 0.4744, so unified topology alone did not materially improve balanced seven-class diagnosis.",
            "Parent-case accuracy and balanced accuracy improved, mainly because all seven Healthy cases and all four F1 cases became correct.",
            "F3 recall fell to 0/4 and F6 recall fell to 0/4; F4 remained 1/6. The overall macro-F1 therefore stayed flat despite more correct cases.",
            "Three of four fold macro-F1 values improved, but Fold 1 declined and the class-collapse tradeoff is unacceptable.",
            "Window macro-F1 decreased, providing no evidence that the unified graph improved local-window discrimination."
        ],
        "stage_decision": "A1_ALONE_NOT_SUFFICIENT_PROCEED_TO_A2_TIME_AGGREGATION_TEST",
        "interpretation_boundary": "One seed and 34 cases cannot establish statistical significance. A1 shows topology affects class bias, but it does not show that fault-specific graphs were the main cause of poor V0 performance."
    }
    (A1_ROOT / "A0_vs_A1_comparison.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    fig, axes = plt.subplots(3, 1, figsize=(10, 13))
    labels = ["Case accuracy", "Case balanced acc.", "Case macro-F1", "Window macro-F1"]
    a0_values = [value[0] for value in overall.values()]
    a1_values = [value[1] for value in overall.values()]
    x = np.arange(len(labels))
    width = 0.36
    axes[0].bar(x - width / 2, a0_values, width, label="A0")
    axes[0].bar(x + width / 2, a1_values, width, label="A1-SAGE")
    axes[0].set_xticks(x, labels)
    axes[0].set_ylim(0, 1)
    axes[0].set_title("Overall held-out metrics")
    axes[0].legend()
    axes[0].grid(axis="y", alpha=0.25)

    class_x = np.arange(len(CLASS_ORDER))
    axes[1].bar(class_x - width / 2, [row["a0_f1"] for row in per_class_rows], width, label="A0")
    axes[1].bar(class_x + width / 2, [row["a1_f1"] for row in per_class_rows], width, label="A1-SAGE")
    axes[1].set_xticks(class_x, CLASS_ORDER)
    axes[1].set_ylim(0, 1)
    axes[1].set_title("Pooled parent-case F1 by class")
    axes[1].legend()
    axes[1].grid(axis="y", alpha=0.25)

    fold_x = np.arange(4)
    axes[2].bar(fold_x - width / 2, a0_fold, width, label="A0")
    axes[2].bar(fold_x + width / 2, a1_fold, width, label="A1-SAGE")
    axes[2].set_xticks(fold_x, ["Fold 0", "Fold 1", "Fold 2", "Fold 3"])
    axes[2].set_ylim(0, 1)
    axes[2].set_title("Parent-case macro-F1 by fold")
    axes[2].legend()
    axes[2].grid(axis="y", alpha=0.25)
    fig.suptitle("Controlled A0 vs A1-SAGE comparison")
    fig.tight_layout()
    fig.savefig(A1_ROOT / "A0_vs_A1_comparison.png", dpi=180)
    plt.close(fig)

    summary = f"""# A1-SAGE 四折正式实验总结

## 结论

A1-SAGE 已完成四折父工况交叉验证。统一 Master Graph **没有实质提高七类 macro-F1**：A0 为 {overall['parent_case_macro_f1'][0]:.4f}，A1 为 {overall['parent_case_macro_f1'][1]:.4f}，绝对变化仅 {overall['parent_case_macro_f1'][1] - overall['parent_case_macro_f1'][0]:+.4f}。

因此目前不能把 V0 表现差主要归因于六张 fault-specific graph。统一图明显改变了类别偏置，但没有解决 F3、F4、F6 的总体诊断问题，下一步应进入 A2，单独检验父工况级长时间聚合。

## 总体指标

| 指标 | A0 | A1-SAGE | 变化 |
|---|---:|---:|---:|
| 工况级准确率 | {overall['parent_case_accuracy'][0]:.4f} | {overall['parent_case_accuracy'][1]:.4f} | {overall['parent_case_accuracy'][1] - overall['parent_case_accuracy'][0]:+.4f} |
| 工况级平衡准确率 | {overall['parent_case_balanced_accuracy'][0]:.4f} | {overall['parent_case_balanced_accuracy'][1]:.4f} | {overall['parent_case_balanced_accuracy'][1] - overall['parent_case_balanced_accuracy'][0]:+.4f} |
| 工况级 macro-F1 | {overall['parent_case_macro_f1'][0]:.4f} | {overall['parent_case_macro_f1'][1]:.4f} | {overall['parent_case_macro_f1'][1] - overall['parent_case_macro_f1'][0]:+.4f} |
| 窗口级 macro-F1 | {overall['window_macro_f1'][0]:.4f} | {overall['window_macro_f1'][1]:.4f} | {overall['window_macro_f1'][1] - overall['window_macro_f1'][0]:+.4f} |

四折工况级 macro-F1：

| Fold | A0 | A1-SAGE | 变化 |
|---|---:|---:|---:|
| 0 | {a0_fold[0]:.4f} | {a1_fold[0]:.4f} | {a1_fold[0]-a0_fold[0]:+.4f} |
| 1 | {a0_fold[1]:.4f} | {a1_fold[1]:.4f} | {a1_fold[1]-a0_fold[1]:+.4f} |
| 2 | {a0_fold[2]:.4f} | {a1_fold[2]:.4f} | {a1_fold[2]-a0_fold[2]:+.4f} |
| 3 | {a0_fold[3]:.4f} | {a1_fold[3]:.4f} | {a1_fold[3]-a0_fold[3]:+.4f} |

## 类别变化

- Healthy：recall 从 2/7 提高到 7/7，F1 从 0.3333 提高到 0.7368；
- F1：recall 从 3/4 提高到 4/4，F1 从 0.7500 提高到 0.8889；
- F2：保持 3/4，F1 仍为 0.8571；
- F3：从 1/4 降到 0/4，F1 降为 0；
- F4：仍只有 1/6，F1 仅从 0.1818 变为 0.2222；
- F5：从 3/5 提高到 4/5，F1 为 0.6154；
- F6：从 2/4 降到 0/4，F1 降为 0。

A1 比 A0 多识别正确 7 个原错误工况，但同时把 3 个原正确工况改错。新增正确主要来自全部 Healthy、F1_070 和 F5_060；新增错误为 F3_300、F6_010、F6_040。

## 原因判断

统一图解决了 V0 中 Healthy 分支与故障候选图分数不对称造成的一部分 Healthy 偏置，也让 F1 受益。但所有节点统一均值池化后，F3 的“阀位正常但流量/库存异常”和 F6 的短时阀门开启斜率没有得到稳定保留。窗口级 macro-F1 反而下降，说明只更换图拓扑没有提高局部窗口辨识能力。

这次结果支持以下判断：

1. fault-specific graph 设计确实影响类别偏置，但不是当前总体低分的唯一或主要充分解释；
2. 简单 mean-window-logits 仍是未被检验的核心嫌疑；
3. F3/F4/F6 的证据具有阶段性，A2 的父工况级 GRU + temporal attention 实验仍有必要；
4. A1 不能判定 GO，也不能判定统一图无价值，正确结论是“统一图单独使用不足”。

本实验只有一个固定 seed 和34个父工况，不能宣称统计显著性。
"""
    (A1_ROOT / "experiment_summary.md").write_text(summary, encoding="utf-8")
    print(json.dumps({
        "status": "PASS",
        "a0_macro_f1": overall["parent_case_macro_f1"][0],
        "a1_macro_f1": overall["parent_case_macro_f1"][1],
        "decision": report["stage_decision"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
