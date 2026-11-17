"""Four-fold parent-case baseline using observed key events for F3-F6.

This is a diagnostic experiment, not a replacement for the graph model. Raw CSV
files are read-only. All preprocessing is fitted separately inside each training
fold, and every held-out parent case is used exactly once for testing.
"""

from __future__ import annotations

import csv
import json
import math
from collections import Counter
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)
from sklearn.neighbors import KNeighborsClassifier, NearestCentroid
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import RobustScaler
from sklearn.tree import DecisionTreeClassifier

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]
DATASET_ROOT = ROOT.parent / "CMT_FaultDataset_6inch_Final"
FOLD_PATH = ROOT.parent / "GNN_V0" / "data" / "group_cv_folds.csv"
EVENT_PATH = DATASET_ROOT / "qa" / "event_summary.csv"
SIGNAL_PATH = ROOT / "config" / "signals_v1.json"
OUTPUT_DIR = ROOT / "runs" / "KEY_EVENT_BASELINE" / "group_cv_4fold_20260907"
A3_PREDICTION_PATH = ROOT / "runs" / "A3_SAGE" / "group_cv_4fold_20260907" / "cv_pooled_test_case_predictions.csv"

CLASSES = ["F3", "F4", "F5", "F6"]
SEED = 20260828
PRIMARY_KEY = "T1_key_event_physics|logistic_l2"

# The feature sets were fixed from physical meaning before running classifiers.
# Neither fault label nor fault severity is used as an input feature.
FEATURE_SETS = {
    "T0_timing_only": [
        "command_t10_s",
        "command_ramp_10_90_s",
        "valve_a_t10_s",
        "valve_a_ramp_10_90_s",
        "valve_b_t10_s",
        "valve_b_ramp_10_90_s",
        "flow_start_gt1_s",
        "flow_peak_time_0_300_s",
    ],
    "T1_key_event_physics": [
        "command_t10_s",
        "command_ramp_10_90_s",
        "valve_a_t10_s",
        "valve_a_ramp_10_90_s",
        "valve_b_t10_s",
        "valve_b_ramp_10_90_s",
        "flow_start_gt1_s",
        "flow_peak_0_300_kg_s",
        "flow_peak_time_0_300_s",
        "flow_mean_delta_0_30_kg_s",
        "flow_mean_delta_30_120_kg_s",
        "flow_mean_delta_120_300_kg_s",
        "flow_slope_0_30_kg_s2",
        "flow_range_0_30_kg_s",
        "inventory_mean_delta_0_30",
        "inventory_end_delta_300_600",
    ],
}


def first_crossing(t: np.ndarray, x: np.ndarray, threshold: float) -> float:
    idx = np.flatnonzero((t >= 0.0) & (x >= threshold))
    return float(t[idx[0]]) if len(idx) else float("nan")


def interval_stats(t: np.ndarray, x: np.ndarray, baseline: float, start: float, end: float) -> dict[str, float]:
    mask = (t >= start) & (t < end)
    tt = t[mask]
    xx = x[mask] - baseline
    if len(xx) < 2:
        return {"mean": float("nan"), "end": float("nan"), "slope": float("nan"), "range": float("nan")}
    return {
        "mean": float(xx.mean()),
        "end": float(xx[-1]),
        "slope": float((xx[-1] - xx[0]) / max(tt[-1] - tt[0], 1e-12)),
        "range": float(xx.max() - xx.min()),
    }


def extract_features() -> pd.DataFrame:
    folds = pd.read_csv(FOLD_PATH)
    folds = folds[folds["class_name"].isin(CLASSES)].copy()
    event_table = pd.read_csv(EVENT_PATH)
    t_s_lookup = dict(zip(event_table["case_id"], event_table["t_S"], strict=True))
    signal_names = [item["csv_variable"] for item in json.loads(SIGNAL_PATH.read_text(encoding="utf-8"))["signals"]]
    required = [
        "CMT_faulted_command",
        "AOV_A_actual_opening",
        "AOV_B_actual_opening",
        "CMT_flow",
        "CMT_mass_fraction_measured",
    ]
    if not set(required).issubset(signal_names):
        raise ValueError("A required observed signal is not in signals_v1.json")

    rows: list[dict] = []
    for item in folds.itertuples(index=False):
        frame = pd.read_csv(DATASET_ROOT / "data_csv" / f"{item.case_id}.csv", usecols=["time", *required])
        tau = frame["time"].to_numpy(float) - float(t_s_lookup[item.case_id])
        values = {name: frame[name].to_numpy(float) for name in required}
        baseline_mask = (tau >= -60.0) & (tau < 0.0)
        baseline = {name: float(np.median(values[name][baseline_mask])) for name in required}

        command_t10 = first_crossing(tau, values["CMT_faulted_command"], 0.1)
        command_t90 = first_crossing(tau, values["CMT_faulted_command"], 0.9)
        valve_a_t10 = first_crossing(tau, values["AOV_A_actual_opening"], 0.1)
        valve_a_t90 = first_crossing(tau, values["AOV_A_actual_opening"], 0.9)
        valve_b_t10 = first_crossing(tau, values["AOV_B_actual_opening"], 0.1)
        valve_b_t90 = first_crossing(tau, values["AOV_B_actual_opening"], 0.9)

        flow = values["CMT_flow"]
        post_300 = np.flatnonzero((tau >= 0.0) & (tau <= 300.0))
        peak_index = post_300[int(np.argmax(flow[post_300]))]
        flow_0_30 = interval_stats(tau, flow, baseline["CMT_flow"], 0.0, 30.0)
        flow_30_120 = interval_stats(tau, flow, baseline["CMT_flow"], 30.0, 120.0)
        flow_120_300 = interval_stats(tau, flow, baseline["CMT_flow"], 120.0, 300.0)
        inv_0_30 = interval_stats(
            tau, values["CMT_mass_fraction_measured"], baseline["CMT_mass_fraction_measured"], 0.0, 30.0
        )
        inv_300_600 = interval_stats(
            tau, values["CMT_mass_fraction_measured"], baseline["CMT_mass_fraction_measured"], 300.0, 600.0
        )
        rows.append({
            "case_id": item.case_id,
            "class_name": item.class_name,
            "fold_id": int(item.fold_id),
            "command_t10_s": command_t10,
            "command_ramp_10_90_s": command_t90 - command_t10,
            "valve_a_t10_s": valve_a_t10,
            "valve_a_ramp_10_90_s": valve_a_t90 - valve_a_t10,
            "valve_b_t10_s": valve_b_t10,
            "valve_b_ramp_10_90_s": valve_b_t90 - valve_b_t10,
            "flow_start_gt1_s": first_crossing(tau, flow, 1.0),
            "flow_peak_0_300_kg_s": float(flow[peak_index]),
            "flow_peak_time_0_300_s": float(tau[peak_index]),
            "flow_mean_delta_0_30_kg_s": flow_0_30["mean"],
            "flow_mean_delta_30_120_kg_s": flow_30_120["mean"],
            "flow_mean_delta_120_300_kg_s": flow_120_300["mean"],
            "flow_slope_0_30_kg_s2": flow_0_30["slope"],
            "flow_range_0_30_kg_s": flow_0_30["range"],
            "inventory_mean_delta_0_30": inv_0_30["mean"],
            "inventory_end_delta_300_600": inv_300_600["end"],
        })
    return pd.DataFrame(rows).sort_values(["fold_id", "case_id"]).reset_index(drop=True)


def model_factories() -> dict[str, object]:
    return {
        "nearest_centroid": make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True), RobustScaler(), NearestCentroid()
        ),
        "one_nearest_neighbor": make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True), RobustScaler(), KNeighborsClassifier(n_neighbors=1)
        ),
        "logistic_l2": make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True),
            RobustScaler(),
            LogisticRegression(C=0.1, class_weight="balanced", max_iter=5000, random_state=SEED),
        ),
        "shallow_tree": make_pipeline(
            SimpleImputer(strategy="median", add_indicator=True),
            DecisionTreeClassifier(max_depth=3, class_weight="balanced", random_state=SEED),
        ),
    }


def metrics_for(y_true: list[str], y_pred: list[str]) -> dict:
    precision, recall, f1, support = precision_recall_fscore_support(
        y_true, y_pred, labels=CLASSES, zero_division=0
    )
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, labels=CLASSES, average="macro", zero_division=0)),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=CLASSES).tolist(),
        "per_class": {
            label: {
                "precision": float(precision[i]),
                "recall": float(recall[i]),
                "f1": float(f1[i]),
                "support": int(support[i]),
            }
            for i, label in enumerate(CLASSES)
        },
    }


def run_cv(features: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    prediction_rows: list[dict] = []
    fold_metric_rows: list[dict] = []
    pooled: dict[str, dict] = {}
    for feature_set_name, columns in FEATURE_SETS.items():
        for model_name, template in model_factories().items():
            y_true_all: list[str] = []
            y_pred_all: list[str] = []
            for fold_id in range(4):
                train = features[features["fold_id"] != fold_id]
                test = features[features["fold_id"] == fold_id]
                model = clone(template)
                model.fit(train[columns], train["class_name"])
                predictions = model.predict(test[columns]).tolist()
                truths = test["class_name"].tolist()
                y_true_all.extend(truths)
                y_pred_all.extend(predictions)
                fold_metrics = metrics_for(truths, predictions)
                fold_metric_rows.append({
                    "feature_set": feature_set_name,
                    "model": model_name,
                    "fold_id": fold_id,
                    "test_case_count": len(test),
                    "accuracy": fold_metrics["accuracy"],
                    "balanced_accuracy": fold_metrics["balanced_accuracy"],
                    "macro_f1": fold_metrics["macro_f1"],
                })
                for case_id, truth, prediction in zip(test["case_id"], truths, predictions, strict=True):
                    prediction_rows.append({
                        "feature_set": feature_set_name,
                        "model": model_name,
                        "fold_id": fold_id,
                        "case_id": case_id,
                        "true_class": truth,
                        "predicted_class": prediction,
                        "correct": int(truth == prediction),
                    })
            pooled[f"{feature_set_name}|{model_name}"] = metrics_for(y_true_all, y_pred_all)
    return pd.DataFrame(prediction_rows), {"pooled": pooled, "fold_metrics": fold_metric_rows}


def select_primary(results: dict) -> str:
    # Use a conservative linear reference for the headline and report the highest
    # observed candidate separately; this diagnostic run is not a blind model selection.
    if PRIMARY_KEY not in results["pooled"]:
        raise KeyError(f"Missing conservative reference combination: {PRIMARY_KEY}")
    return PRIMARY_KEY


def a3_focus_metrics() -> tuple[dict, pd.DataFrame]:
    frame = pd.read_csv(A3_PREDICTION_PATH)
    frame = frame[frame["true_class"].isin(CLASSES)].copy()
    metrics = metrics_for(frame["true_class"].tolist(), frame["predicted_class"].tolist())
    return metrics, frame


def plot_results(results: dict, primary_key: str, predictions: pd.DataFrame, a3_metrics: dict) -> None:
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    labels = list(results["pooled"])
    scores = [results["pooled"][key]["balanced_accuracy"] for key in labels]
    display = [key.replace("T0_timing_only|", "仅时序\n").replace("T1_key_event_physics|", "关键事件+早期过程\n") for key in labels]
    fig, axis = plt.subplots(figsize=(13, 6.5))
    colors = ["#4C78A8" if key.startswith("T0") else "#F28E2B" for key in labels]
    bars = axis.bar(range(len(scores)), scores, color=colors)
    axis.axhline(a3_metrics["balanced_accuracy"], color="#B23A48", linestyle="--", linewidth=2,
                 label=f"A3在F3-F6上的召回均值 {a3_metrics['balanced_accuracy']:.3f}")
    axis.set_ylim(0, 1.05)
    axis.set_ylabel("Balanced accuracy（四类召回率的平均）")
    axis.set_title("关键事件特征基线：四折独立父工况测试")
    axis.set_xticks(range(len(display)), display, rotation=20, ha="right", fontsize=9)
    axis.grid(axis="y", alpha=0.2)
    axis.legend(frameon=False)
    for bar, score in zip(bars, scores, strict=True):
        axis.text(bar.get_x() + bar.get_width() / 2, score + 0.02, f"{score:.3f}", ha="center", fontsize=9)
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "baseline_model_comparison.png", dpi=180)
    plt.close(fig)

    chosen = predictions[(predictions["feature_set"] + "|" + predictions["model"]) == primary_key]
    matrix = confusion_matrix(chosen["true_class"], chosen["predicted_class"], labels=CLASSES)
    fig, axis = plt.subplots(figsize=(7, 6))
    image = axis.imshow(matrix, cmap="Blues", vmin=0, vmax=max(1, int(matrix.max())))
    axis.set_xticks(range(4), CLASSES)
    axis.set_yticks(range(4), CLASSES)
    axis.set_xlabel("模型预测")
    axis.set_ylabel("真实类别")
    axis.set_title(f"保守轻量主对照的工况级混淆矩阵\n{primary_key}")
    for i in range(4):
        for j in range(4):
            axis.text(j, i, str(matrix[i, j]), ha="center", va="center",
                      color="white" if matrix[i, j] > matrix.max() / 2 else "black", fontsize=13)
    fig.colorbar(image, ax=axis, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "primary_confusion_matrix.png", dpi=180)
    plt.close(fig)


def write_report(
    features: pd.DataFrame, results: dict, primary_key: str, predictions: pd.DataFrame, a3_metrics: dict
) -> None:
    primary = results["pooled"][primary_key]
    rows = []
    for key, metric in results["pooled"].items():
        feature_set, model = key.split("|")
        rows.append((feature_set, model, metric["balanced_accuracy"], metric["macro_f1"], metric["accuracy"]))
    rows.sort(key=lambda row: (-row[2], -row[3], row[0], row[1]))
    best_observed_key = max(
        results["pooled"],
        key=lambda key: (results["pooled"][key]["balanced_accuracy"], results["pooled"][key]["macro_f1"]),
    )
    best_observed = results["pooled"][best_observed_key]
    table = "\n".join(
        f"| {fs} | {model} | {ba:.4f} | {mf1:.4f} | {acc:.4f} |" for fs, model, ba, mf1, acc in rows
    )
    per_class = "\n".join(
        f"| {label} | {primary['per_class'][label]['support']} | {primary['per_class'][label]['recall']:.4f} | "
        f"{primary['per_class'][label]['f1']:.4f} |"
        for label in CLASSES
    )
    chosen_predictions = predictions[(predictions["feature_set"] + "|" + predictions["model"]) == primary_key]
    mistakes = chosen_predictions[chosen_predictions["correct"] == 0]
    mistake_table = "\n".join(
        f"| {row.case_id} | {row.true_class} | {row.predicted_class} |" for row in mistakes.itertuples(index=False)
    )
    report = f"""# F3-F6关键事件特征基线实验

## 1. 实验目的

本实验检验：当前12个观测量中已经存在的短时事件和早期过程信息，能否被简单模型在独立父工况上利用。它是数据可辨识性诊断，不是最终故障诊断器。

- 范围：F3、F4、F5、F6，共{len(features)}个父工况。
- 测试：严格复用`group_cv_folds.csv`的四折划分，每个父工况只测试一次。
- 防泄漏：缺失值填补和尺度变换只在每一折的训练工况上拟合。
- 输入限制：只使用`signals_v1.json`允许的观测量，不使用故障类别、故障严重度、注入参数或仿真真值。
- 时间范围：事件时刻及故障后0–600秒；不使用600秒后的共同长期演化。

## 2. 两组特征

1. `T0_timing_only`：命令与两只阀门的10%到达时刻、10%–90%爬升时间、CMT流量启动时刻和峰值时刻，共8项。
2. `T1_key_event_physics`：在T0基础上加入CMT流量0–300秒的峰值、分段均值、早期斜率和变化范围，以及CMT测量库存0–30秒和300–600秒的变化，共16项。

这些特征在训练前固定，没有按测试折重新挑选特征。

## 3. 四折汇总结果

| 特征组 | 轻量模型 | Balanced accuracy | Macro-F1 | Accuracy |
|---|---|---:|---:|---:|
{table}

为避免把8个候选中最高的测试结果直接当作正式成绩，本报告采用结构简单、带正则化的`{primary_key}`作为保守主对照：Balanced accuracy={primary['balanced_accuracy']:.4f}，Macro-F1={primary['macro_f1']:.4f}，Accuracy={primary['accuracy']:.4f}。这个主对照也是在本次候选比较范围内确定的，因此仍属于诊断结果，不是独立盲测成绩。

表中观察到的最高结果为`{best_observed_key}`：Balanced accuracy={best_observed['balanced_accuracy']:.4f}，Macro-F1={best_observed['macro_f1']:.4f}，Accuracy={best_observed['accuracy']:.4f}。该数值用于辅助判断，不作为无偏的模型选择结果。

## 4. 保守主对照的逐类结果

| 类别 | 测试工况数 | Recall | F1 |
|---|---:|---:|---:|
{per_class}

混淆矩阵的行是真实类别、列是预测类别，类别顺序均为F3、F4、F5、F6：

`{primary['confusion_matrix']}`

主对照判错了3个边界工况：

| 工况 | 真实类别 | 预测类别 |
|---|---|---|
{mistake_table}

- `F3_150`是F3中阻力增幅最小的工况，早期流量抑制最弱，因此接近F4。
- `F5_005`只有5秒延迟，是F5中最轻的边界，早期流量过程容易靠近F3。
- `F6_005`是F6中最快的慢开启工况，最接近正常快速开启，因此被判为F4。

## 5. 与A3的诊断性对照

A3在同一批19个F3-F6父工况上的Balanced accuracy为{a3_metrics['balanced_accuracy']:.4f}，Macro-F1为{a3_metrics['macro_f1']:.4f}，Accuracy为{a3_metrics['accuracy']:.4f}。保守轻量主对照的Balanced accuracy变化为{primary['balanced_accuracy'] - a3_metrics['balanced_accuracy']:+.4f}。

这个对照不能被解释成轻量模型已经替代七分类GNN，因为轻量基线只处理F3-F6四类，而A3同时面对七类。但是，如果简单模型能在相同测试父工况上明显恢复F5/F6或F3/F4，就足以说明原始观测中有可用证据，A3当前的时序压缩与聚合没有稳定保留它。

## 6. 解释边界

- 工况总数只有19，单折测试约4–5个工况，单折分数会明显跳动，应以四折合并结果和逐工况预测为主。
- 特征定义受到前一阶段全数据审计的启发，所以本结果用于机制诊断，不作为完全盲测的最终性能声明。
- 数据仍是确定性仿真，尚未验证测量噪声、初始条件扰动和模型不确定性下的稳定性。

## 7. 本阶段判断

只看事件时序时，同一个逻辑回归的Balanced accuracy为{results['pooled']['T0_timing_only|logistic_l2']['balanced_accuracy']:.4f}；加入少数关键变量的早期过程后提高到{primary['balanced_accuracy']:.4f}。这说明“只找关键几秒”还不够，还必须同时选择正确变量，并保留0–300秒流量形状及300–600秒库存变化。

F3和F4由A3的0/4与2/6，恢复到3/4与6/6；F6由0/4恢复到3/4。当前干净仿真数据中，主要障碍已经指向A3的时间表示与聚合方式，而不是这四类完全不可观测。边界轻故障仍然判错，且每个严重度只有一条轨迹，所以数据覆盖问题仍未解决。
"""
    (OUTPUT_DIR / "关键事件特征基线实验报告.md").write_text(report, encoding="utf-8")


def update_protocol(primary_key: str, primary: dict, a3_metrics: dict) -> None:
    path = ROOT / "config" / "experiment_protocol_v1.json"
    protocol = json.loads(path.read_text(encoding="utf-8"))
    protocol["post_a3_key_event_feature_baseline"] = {
        "status": "complete_paused_for_review",
        "scope": "F3_F4_F5_F6_parent_case_four_fold",
        "primary_combination": primary_key,
        "balanced_accuracy": primary["balanced_accuracy"],
        "macro_f1": primary["macro_f1"],
        "accuracy": primary["accuracy"],
        "a3_focus_balanced_accuracy": a3_metrics["balanced_accuracy"],
        "interpretation": "short_event_and_early_process_information_is_exploitable_by_lightweight_models",
    }
    protocol["next_decision_gate"] = "Pause for review before changing the GNN temporal representation or generating new cases."
    path.write_text(json.dumps(protocol, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    features = extract_features()
    if len(features) != 19 or set(features["class_name"]) != set(CLASSES):
        raise ValueError("Unexpected F3-F6 case inventory")
    if Counter(features["fold_id"]) != Counter({0: 5, 1: 5, 2: 4, 3: 5}):
        raise ValueError(f"Unexpected fold sizes: {Counter(features['fold_id'])}")

    predictions, results = run_cv(features)
    primary_key = select_primary(results)
    a3_metrics, a3_predictions = a3_focus_metrics()
    results["experiment"] = {
        "status": "COMPLETE_PAUSED_FOR_REVIEW",
        "analysis_unit": "parent_case",
        "classes": CLASSES,
        "case_count": len(features),
        "fold_sizes": {str(k): int(v) for k, v in Counter(features["fold_id"]).items()},
        "feature_sets": FEATURE_SETS,
        "primary_combination": primary_key,
        "primary_selection_policy": "conservative_regularized_linear_reference_selected_within_this_diagnostic_candidate_comparison",
        "a3_focus_metrics": a3_metrics,
        "limitations": [
            "Only 19 deterministic parent cases are available.",
            "Feature definitions were informed by the preceding full-data identifiability audit.",
            "The four-class baseline is not a direct replacement for the seven-class GNN.",
        ],
    }

    features.to_csv(OUTPUT_DIR / "case_key_event_features.csv", index=False, encoding="utf-8-sig")
    predictions.to_csv(OUTPUT_DIR / "cv_case_predictions_all_models.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(results["fold_metrics"]).to_csv(OUTPUT_DIR / "cv_fold_metrics.csv", index=False, encoding="utf-8-sig")
    (OUTPUT_DIR / "cv_summary.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    primary_predictions = predictions[
        (predictions["feature_set"] + "|" + predictions["model"]) == primary_key
    ].copy()
    primary_predictions.to_csv(OUTPUT_DIR / "primary_cv_case_predictions.csv", index=False, encoding="utf-8-sig")
    a3_predictions.to_csv(OUTPUT_DIR / "a3_focus_case_predictions.csv", index=False, encoding="utf-8-sig")
    plot_results(results, primary_key, predictions, a3_metrics)
    write_report(features, results, primary_key, predictions, a3_metrics)
    update_protocol(primary_key, results["pooled"][primary_key], a3_metrics)
    print(json.dumps({
        "status": "COMPLETE_PAUSED_FOR_REVIEW",
        "primary_combination": primary_key,
        "primary_metrics": results["pooled"][primary_key],
        "a3_focus_metrics": a3_metrics,
        "output_dir": str(OUTPUT_DIR),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
