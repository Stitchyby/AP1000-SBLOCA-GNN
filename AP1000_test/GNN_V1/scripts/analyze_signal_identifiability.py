"""Case-level signal identifiability audit for F3/F4/F5/F6.

Raw CSV files are read-only. Every statistic treats a parent case as one independent
sample; time rows are never counted as independent observations.
"""

from __future__ import annotations

import csv
import itertools
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.metrics import balanced_accuracy_score, confusion_matrix

matplotlib.use("Agg")
import matplotlib.pyplot as plt


V1_ROOT = Path(__file__).resolve().parents[1]
DATASET_ROOT = V1_ROOT.parent / "CMT_FaultDataset_6inch_Final"
LABEL_PATH = V1_ROOT.parent / "GNN_V0" / "data" / "case_labels.csv"
SIGNAL_PATH = V1_ROOT / "config" / "signals_v1.json"
OUTPUT_DIR = V1_ROOT / "reports" / "identifiability_20260907"
FOCUS_CLASSES = ["F3", "F4", "F5", "F6"]
TIME_BINS = [
    (0.0, 30.0, "0-30s"),
    (30.0, 120.0, "30-120s"),
    (120.0, 300.0, "120-300s"),
    (300.0, 600.0, "300-600s"),
    (600.0, 1200.0, "600-1200s"),
    (1200.0, 1990.0, "1200-1990s"),
]
DESCRIPTORS = ["mean_delta", "end_delta", "slope", "range"]
COLORS = {"F3": "#2F6B9A", "F4": "#D9792B", "F5": "#3A8D5D", "F6": "#9B59B6"}


def write_rows(path: Path, rows: list[dict]) -> None:
    if not rows:
        raise ValueError(f"No rows for {path}")
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_inputs() -> tuple[pd.DataFrame, list[dict], dict[str, float]]:
    labels = pd.read_csv(LABEL_PATH)
    labels = labels[labels["class_name"].isin(FOCUS_CLASSES)].copy()
    signal_config = json.loads(SIGNAL_PATH.read_text(encoding="utf-8"))["signals"]
    event_table = pd.read_csv(DATASET_ROOT / "qa" / "event_summary.csv")
    t_s = dict(zip(event_table["case_id"], event_table["t_S"], strict=True))
    return labels, signal_config, t_s


def load_cases(labels: pd.DataFrame, signals: list[dict], t_s: dict[str, float]) -> dict[str, dict]:
    signal_names = [item["csv_variable"] for item in signals]
    cases: dict[str, dict] = {}
    for row in labels.itertuples(index=False):
        frame = pd.read_csv(DATASET_ROOT / "data_csv" / f"{row.case_id}.csv", usecols=["time", *signal_names])
        tau = frame["time"].to_numpy(dtype=np.float64) - float(t_s[row.case_id])
        values = frame[signal_names].to_numpy(dtype=np.float64)
        baseline_mask = (tau >= -60.0) & (tau < 0.0)
        baseline = np.median(values[baseline_mask], axis=0)
        cases[row.case_id] = {
            "case_id": row.case_id,
            "class_name": row.class_name,
            "severity": float(row.fault_severity),
            "tau": tau,
            "values": values,
            "baseline": baseline,
        }
    return cases


def case_features(cases: dict[str, dict], signals: list[dict]) -> tuple[pd.DataFrame, list[str]]:
    rows: list[dict] = []
    feature_columns: list[str] = []
    signal_names = [item["csv_variable"] for item in signals]
    for case in cases.values():
        row: dict[str, float | str] = {
            "case_id": case["case_id"],
            "class_name": case["class_name"],
            "severity": case["severity"],
        }
        tau = case["tau"]
        delta = case["values"] - case["baseline"][None, :]
        for start, end, bin_name in TIME_BINS:
            mask = (tau >= start) & (tau < end if end < TIME_BINS[-1][1] else tau <= end)
            t = tau[mask]
            x = delta[mask]
            for j, signal_name in enumerate(signal_names):
                descriptors = {
                    "mean_delta": float(x[:, j].mean()),
                    "end_delta": float(x[-1, j]),
                    "slope": float((x[-1, j] - x[0, j]) / max(t[-1] - t[0], 1e-12)),
                    "range": float(x[:, j].max() - x[:, j].min()),
                }
                for descriptor, value in descriptors.items():
                    column = f"{bin_name}|{signal_name}|{descriptor}"
                    row[column] = value
                    if column not in feature_columns:
                        feature_columns.append(column)
        rows.append(row)
    return pd.DataFrame(rows).sort_values("case_id").reset_index(drop=True), feature_columns


def hedges_g(a: np.ndarray, b: np.ndarray) -> float:
    n_a, n_b = len(a), len(b)
    pooled_var = ((n_a - 1) * a.var(ddof=1) + (n_b - 1) * b.var(ddof=1)) / (n_a + n_b - 2)
    difference = abs(float(a.mean() - b.mean()))
    if pooled_var <= 1e-24:
        return 0.0 if difference <= 1e-12 else 10.0
    correction = 1.0 - 3.0 / (4.0 * (n_a + n_b) - 9.0)
    return float(min(10.0, correction * difference / math.sqrt(pooled_var)))


def effect_size_tables(
    features: pd.DataFrame, signals: list[dict], signal_dynamic_ranges: dict[str, float]
) -> tuple[list[dict], list[dict]]:
    detail: list[dict] = []
    pairs = list(itertools.combinations(FOCUS_CLASSES, 2))
    for class_a, class_b in pairs:
        for start, end, bin_name in TIME_BINS:
            for signal in signals:
                signal_name = signal["csv_variable"]
                for descriptor in DESCRIPTORS:
                    column = f"{bin_name}|{signal_name}|{descriptor}"
                    a = features.loc[features["class_name"] == class_a, column].to_numpy(float)
                    b = features.loc[features["class_name"] == class_b, column].to_numpy(float)
                    g_value = hedges_g(a, b)
                    mean_difference = abs(float(a.mean() - b.mean()))
                    physical_difference = mean_difference * (end - start) if descriptor == "slope" else mean_difference
                    relative_contrast = physical_difference / max(signal_dynamic_ranges[signal_name], 1e-12)
                    evidence_score = min(g_value, 3.0) * min(relative_contrast / 0.05, 1.0)
                    detail.append({
                        "class_pair": f"{class_a}-{class_b}",
                        "time_bin": bin_name,
                        "signal": signal_name,
                        "descriptor": descriptor,
                        "hedges_g_abs": g_value,
                        "relative_physical_contrast": relative_contrast,
                        "evidence_score": evidence_score,
                        "class_a_mean": float(a.mean()),
                        "class_b_mean": float(b.mean()),
                    })
    grouped: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    for row in detail:
        grouped[(row["class_pair"], row["time_bin"], row["signal"])].append(row)
    summary: list[dict] = []
    for key, rows in grouped.items():
        best = max(rows, key=lambda row: row["evidence_score"])
        summary.append({
            "class_pair": key[0],
            "time_bin": key[1],
            "signal": key[2],
            "max_hedges_g_abs": best["hedges_g_abs"],
            "relative_physical_contrast": best["relative_physical_contrast"],
            "evidence_score": best["evidence_score"],
            "best_descriptor": best["descriptor"],
        })
    return detail, summary


def standardized_matrix(frame: pd.DataFrame, columns: list[str]) -> tuple[np.ndarray, list[str]]:
    raw = frame[columns].to_numpy(dtype=np.float64)
    med = raw.mean(axis=0)
    scale = raw.std(axis=0, ddof=1)
    keep = scale > 1e-12
    return (raw[:, keep] - med[keep]) / scale[keep], [col for col, use in zip(columns, keep) if use]


def distance_tables(features: pd.DataFrame, feature_columns: list[str]) -> tuple[list[dict], list[dict], list[dict], dict]:
    summary: list[dict] = []
    nearest_rows: list[dict] = []
    pairwise_loo_rows: list[dict] = []
    diagnostic: dict[str, dict] = {}
    labels = features["class_name"].to_numpy()
    case_ids = features["case_id"].to_numpy()
    pairs = list(itertools.combinations(FOCUS_CLASSES, 2))
    bin_specs = [(name, [col for col in feature_columns if col.startswith(f"{name}|")]) for _, _, name in TIME_BINS]
    bin_specs.append(("all_0-1990s", feature_columns))
    for bin_name, columns in bin_specs:
        raw_matrix = features[columns].to_numpy(dtype=np.float64)
        matrix, kept = standardized_matrix(features, columns)
        distances = np.linalg.norm(matrix[:, None, :] - matrix[None, :, :], axis=2) / math.sqrt(matrix.shape[1])
        within_by_class = {}
        for class_name in FOCUS_CLASSES:
            idx = np.flatnonzero(labels == class_name)
            within_by_class[class_name] = float(np.mean([distances[i, j] for i, j in itertools.combinations(idx, 2)]))
        for class_a, class_b in pairs:
            idx_a = np.flatnonzero(labels == class_a)
            idx_b = np.flatnonzero(labels == class_b)
            cross = [(distances[i, j], i, j) for i in idx_a for j in idx_b]
            between = float(np.mean([item[0] for item in cross]))
            denominator = (within_by_class[class_a] + within_by_class[class_b]) / 2.0
            closest = min(cross, key=lambda item: item[0])
            summary.append({
                "time_bin": bin_name,
                "class_pair": f"{class_a}-{class_b}",
                "feature_count": len(kept),
                "within_distance_a": within_by_class[class_a],
                "within_distance_b": within_by_class[class_b],
                "between_distance": between,
                "between_within_ratio": between / denominator if denominator > 1e-12 else 10.0,
                "closest_cross_case_a": case_ids[closest[1]],
                "closest_cross_case_b": case_ids[closest[2]],
                "closest_cross_distance": float(closest[0]),
            })
            pair_indices = np.flatnonzero((labels == class_a) | (labels == class_b))
            pair_predictions = []
            pair_true = []
            for test_index in pair_indices:
                train_indices = pair_indices[pair_indices != test_index]
                train_raw = raw_matrix[train_indices]
                train_mean = train_raw.mean(axis=0)
                train_scale = train_raw.std(axis=0, ddof=1)
                active = train_scale > 1e-12
                train_matrix = (train_raw[:, active] - train_mean[active]) / train_scale[active]
                test_vector = (raw_matrix[test_index, active] - train_mean[active]) / train_scale[active]
                centroids = {
                    class_name: train_matrix[labels[train_indices] == class_name].mean(axis=0)
                    for class_name in (class_a, class_b)
                }
                pair_predictions.append(min(centroids, key=lambda key: np.linalg.norm(test_vector - centroids[key])))
                pair_true.append(labels[test_index])
            pairwise_loo_rows.append({
                "time_bin": bin_name,
                "class_pair": f"{class_a}-{class_b}",
                "case_count": len(pair_indices),
                "correct_count": sum(a == b for a, b in zip(pair_true, pair_predictions)),
                "leave_one_case_out_balanced_accuracy": float(balanced_accuracy_score(pair_true, pair_predictions)),
            })
        predictions = []
        for test_index in range(len(features)):
            train_indices = np.asarray([i for i in range(len(features)) if i != test_index])
            train_raw = raw_matrix[train_indices]
            train_mean = train_raw.mean(axis=0)
            train_scale = train_raw.std(axis=0, ddof=1)
            active = train_scale > 1e-12
            train_matrix = (train_raw[:, active] - train_mean[active]) / train_scale[active]
            test_vector = (raw_matrix[test_index, active] - train_mean[active]) / train_scale[active]
            centroids = {
                class_name: train_matrix[labels[train_indices] == class_name].mean(axis=0)
                for class_name in FOCUS_CLASSES
            }
            predictions.append(min(centroids, key=lambda key: np.linalg.norm(test_vector - centroids[key])))
        diagnostic[bin_name] = {
            "feature_count": len(kept),
            "leave_one_case_out_nearest_centroid_balanced_accuracy": float(balanced_accuracy_score(labels, predictions)),
            "confusion_matrix": confusion_matrix(labels, predictions, labels=FOCUS_CLASSES).tolist(),
            "predictions": dict(zip(case_ids, predictions, strict=True)),
        }
        if bin_name == "all_0-1990s":
            for i, case_id in enumerate(case_ids):
                other = np.flatnonzero(labels != labels[i])
                j = other[np.argmin(distances[i, other])]
                nearest_rows.append({
                    "case_id": case_id,
                    "class_name": labels[i],
                    "nearest_other_case": case_ids[j],
                    "nearest_other_class": labels[j],
                    "distance": float(distances[i, j]),
                })
    return summary, nearest_rows, pairwise_loo_rows, diagnostic


def plot_response_curves(cases: dict[str, dict], signals: list[dict], max_tau: float, filename: str) -> None:
    plot_grid = np.arange(0.0, max_tau + 0.1, 1.0 if max_tau <= 300 else 2.0)
    fig, axes = plt.subplots(4, 3, figsize=(21, 18), sharex=True)
    for axis, signal_index, signal in zip(axes.flat, range(len(signals)), signals):
        factor = 1e-6 if signal["unit"] == "Pa" else 1.0
        unit = "MPa" if signal["unit"] == "Pa" else signal["unit"]
        for class_name in FOCUS_CLASSES:
            class_curves = []
            for case in cases.values():
                if case["class_name"] != class_name:
                    continue
                curve = np.interp(plot_grid, case["tau"], case["values"][:, signal_index]) * factor
                class_curves.append(curve)
                axis.plot(plot_grid, curve, color=COLORS[class_name], alpha=0.13, linewidth=0.65)
            curves = np.asarray(class_curves)
            axis.fill_between(plot_grid, curves.min(axis=0), curves.max(axis=0), color=COLORS[class_name], alpha=0.06)
            axis.plot(plot_grid, np.median(curves, axis=0), color=COLORS[class_name], linewidth=1.8, label=class_name)
        for boundary in (30, 120, 300, 600, 1200):
            if boundary <= max_tau:
                axis.axvline(boundary, color="#999999", linewidth=0.45, alpha=0.45)
        axis.set_title(signal["node_name"], fontsize=11)
        axis.set_ylabel(unit)
        axis.grid(alpha=0.2)
    for axis in axes[-1, :]:
        axis.set_xlabel("Time after safety signal tS (s)")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.977), ncol=4, frameon=False)
    fig.suptitle(f"F3-F6 observed-signal responses aligned at tS (0-{max_tau:.0f} s)", fontsize=16, y=0.995)
    fig.tight_layout(rect=(0, 0, 1, 0.945))
    fig.savefig(OUTPUT_DIR / filename, dpi=180)
    plt.close(fig)


def plot_effect_heatmap(summary: list[dict], signals: list[dict]) -> None:
    pairs = [f"{a}-{b}" for a, b in itertools.combinations(FOCUS_CLASSES, 2)]
    rows = [f"{pair} | {bin_name}" for pair in pairs for _, _, bin_name in TIME_BINS]
    signal_names = [item["csv_variable"] for item in signals]
    lookup = {(row["class_pair"], row["time_bin"], row["signal"]): row["max_hedges_g_abs"] for row in summary}
    lookup_practical = {(row["class_pair"], row["time_bin"], row["signal"]): row["relative_physical_contrast"] for row in summary}
    values = np.asarray([[lookup[(pair, bin_name, signal)] for signal in signal_names] for pair in pairs for _, _, bin_name in TIME_BINS])
    fig, axis = plt.subplots(figsize=(17, 15))
    image = axis.imshow(np.clip(values, 0, 3), aspect="auto", cmap="viridis", vmin=0, vmax=3)
    axis.set_xticks(range(len(signal_names)), signal_names, rotation=45, ha="right", fontsize=9)
    axis.set_yticks(range(len(rows)), rows, fontsize=8)
    axis.set_title("Maximum absolute Hedges g across four trajectory descriptors (capped at 3)")
    colorbar = fig.colorbar(image, ax=axis, fraction=0.025, pad=0.02)
    colorbar.set_label("Absolute Hedges g")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "effect_size_heatmap_F3_F6.png", dpi=180)
    plt.close(fig)

    practical = np.asarray([[lookup_practical[(pair, bin_name, signal)] for signal in signal_names] for pair in pairs for _, _, bin_name in TIME_BINS])
    fig, axis = plt.subplots(figsize=(17, 15))
    image = axis.imshow(np.clip(practical, 0, 1), aspect="auto", cmap="magma", vmin=0, vmax=1)
    axis.set_xticks(range(len(signal_names)), signal_names, rotation=45, ha="right", fontsize=9)
    axis.set_yticks(range(len(rows)), rows, fontsize=8)
    axis.set_title("Best class-mean contrast relative to each signal's observed dynamic range")
    colorbar = fig.colorbar(image, ax=axis, fraction=0.025, pad=0.02)
    colorbar.set_label("Relative physical contrast (capped at 1)")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "practical_contrast_heatmap_F3_F6.png", dpi=180)
    plt.close(fig)


def plot_distance_heatmap(distance_rows: list[dict]) -> None:
    pairs = [f"{a}-{b}" for a, b in itertools.combinations(FOCUS_CLASSES, 2)]
    bins = [name for _, _, name in TIME_BINS] + ["all_0-1990s"]
    lookup = {(row["class_pair"], row["time_bin"]): row["between_within_ratio"] for row in distance_rows}
    values = np.asarray([[lookup[(pair, bin_name)] for bin_name in bins] for pair in pairs])
    fig, axis = plt.subplots(figsize=(12, 5.5))
    image = axis.imshow(np.clip(values, 0, 3), aspect="auto", cmap="RdYlGn", vmin=0.5, vmax=2.5)
    axis.set_xticks(range(len(bins)), bins, rotation=30, ha="right")
    axis.set_yticks(range(len(pairs)), pairs)
    axis.set_title("Between-class distance / mean within-class distance")
    for i in range(values.shape[0]):
        for j in range(values.shape[1]):
            axis.text(j, i, f"{values[i, j]:.2f}", ha="center", va="center", fontsize=9)
    colorbar = fig.colorbar(image, ax=axis, fraction=0.04, pad=0.03)
    colorbar.set_label("Ratio (>1 indicates separation beyond within-class spread)")
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "between_within_distance_heatmap_F3_F6.png", dpi=180)
    plt.close(fig)


def plot_pca(features: pd.DataFrame, feature_columns: list[str]) -> dict:
    matrix, kept = standardized_matrix(features, feature_columns)
    pca = PCA(n_components=2)
    scores = pca.fit_transform(matrix)
    fig, axis = plt.subplots(figsize=(10, 7))
    for class_name in FOCUS_CLASSES:
        mask = features["class_name"].to_numpy() == class_name
        axis.scatter(scores[mask, 0], scores[mask, 1], s=60, color=COLORS[class_name], label=class_name)
        offsets = [(5, 5), (5, -12), (-34, 5), (-34, -12), (5, 18), (-34, 18)]
        for item_index, (x, y, case_id) in enumerate(zip(scores[mask, 0], scores[mask, 1], features.loc[mask, "case_id"])):
            if not (abs(x) > 4.0 or y > 1.0 or x < -2.5):
                continue
            axis.annotate(
                case_id, (x, y), xytext=offsets[item_index % len(offsets)], textcoords="offset points",
                fontsize=8, bbox={"facecolor": "white", "alpha": 0.65, "edgecolor": "none", "pad": 0.5},
            )
    axis.set_xlabel(f"PC1 ({pca.explained_variance_ratio_[0]:.1%})")
    axis.set_ylabel(f"PC2 ({pca.explained_variance_ratio_[1]:.1%})")
    axis.set_title("Descriptive PCA of case-level trajectory features")
    axis.legend(frameon=False)
    axis.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "case_feature_pca_F3_F6.png", dpi=180)
    plt.close(fig)
    return {
        "feature_count": len(kept),
        "pc1_explained_variance_ratio": float(pca.explained_variance_ratio_[0]),
        "pc2_explained_variance_ratio": float(pca.explained_variance_ratio_[1]),
    }


def first_crossing(tau: np.ndarray, values: np.ndarray, threshold: float) -> float:
    indices = np.flatnonzero((tau >= 0.0) & (values >= threshold))
    return float(tau[indices[0]]) if len(indices) else float("nan")


def observed_timing_features(cases: dict[str, dict], signals: list[dict]) -> list[dict]:
    signal_index = {item["csv_variable"]: i for i, item in enumerate(signals)}
    rows = []
    for case in cases.values():
        tau = case["tau"]
        values = case["values"]
        command = values[:, signal_index["CMT_faulted_command"]]
        valve_a = values[:, signal_index["AOV_A_actual_opening"]]
        flow = values[:, signal_index["CMT_flow"]]
        t_command_10 = first_crossing(tau, command, 0.1)
        t_command_90 = first_crossing(tau, command, 0.9)
        t_valve_10 = first_crossing(tau, valve_a, 0.1)
        t_valve_90 = first_crossing(tau, valve_a, 0.9)
        post = (tau >= 0.0) & (tau <= 1990.0)
        post_indices = np.flatnonzero(post)
        peak_index = post_indices[int(np.argmax(flow[post]))]
        rows.append({
            "case_id": case["case_id"],
            "class_name": case["class_name"],
            "severity": case["severity"],
            "command_10pct_tau_s": t_command_10,
            "command_90pct_tau_s": t_command_90,
            "command_ramp_10_90_s": t_command_90 - t_command_10,
            "valve_a_10pct_tau_s": t_valve_10,
            "valve_a_90pct_tau_s": t_valve_90,
            "valve_a_ramp_10_90_s": t_valve_90 - t_valve_10,
            "cmt_flow_gt_1_tau_s": first_crossing(tau, flow, 1.0),
            "cmt_peak_flow_kg_s": float(flow[peak_index]),
            "cmt_peak_tau_s": float(tau[peak_index]),
        })
    return sorted(rows, key=lambda row: row["case_id"])


def plot_f5_f6_timing(timing_rows: list[dict]) -> None:
    fig, axis = plt.subplots(figsize=(9, 6.5))
    for class_name in ("F5", "F6"):
        rows = [row for row in timing_rows if row["class_name"] == class_name]
        x = [row["command_10pct_tau_s"] for row in rows]
        y = [row["command_ramp_10_90_s"] for row in rows]
        axis.scatter(x, y, s=75, color=COLORS[class_name], label=class_name)
        for row in rows:
            axis.annotate(row["case_id"], (row["command_10pct_tau_s"], row["command_ramp_10_90_s"]), xytext=(5, 4), textcoords="offset points", fontsize=9)
    axis.set_xlabel("Observed CMT command 10% crossing after tS (s)")
    axis.set_ylabel("Observed CMT command 10%-90% ramp duration (s)")
    axis.set_title("F5 and F6 timing evidence available in the 12-signal input")
    axis.legend(frameon=False)
    axis.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "observed_timing_F5_F6.png", dpi=180)
    plt.close(fig)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    labels, signals, t_s = read_inputs()
    cases = load_cases(labels, signals, t_s)
    features, feature_columns = case_features(cases, signals)
    signal_dynamic_ranges = {}
    for signal_index, signal in enumerate(signals):
        observed = np.concatenate([
            case["values"][(case["tau"] >= 0.0) & (case["tau"] <= 1990.0), signal_index]
            for case in cases.values()
        ])
        signal_dynamic_ranges[signal["csv_variable"]] = float(observed.max() - observed.min())
    effect_detail, effect_summary = effect_size_tables(features, signals, signal_dynamic_ranges)
    distance_summary, nearest_rows, pairwise_loo_rows, classifier_diagnostic = distance_tables(features, feature_columns)
    plot_response_curves(cases, signals, 1990.0, "response_curves_F3_F6.png")
    plot_response_curves(cases, signals, 300.0, "response_curves_early_0_300s_F3_F6.png")
    plot_effect_heatmap(effect_summary, signals)
    plot_distance_heatmap(distance_summary)
    pca_summary = plot_pca(features, feature_columns)
    timing_rows = observed_timing_features(cases, signals)
    plot_f5_f6_timing(timing_rows)

    features.to_csv(OUTPUT_DIR / "case_trajectory_features.csv", index=False, encoding="utf-8-sig")
    write_rows(OUTPUT_DIR / "effect_sizes_full.csv", effect_detail)
    write_rows(OUTPUT_DIR / "effect_sizes_by_signal.csv", effect_summary)
    write_rows(OUTPUT_DIR / "pairwise_distance_summary.csv", distance_summary)
    write_rows(OUTPUT_DIR / "nearest_cross_class_cases.csv", nearest_rows)
    write_rows(OUTPUT_DIR / "pairwise_loo_accuracy.csv", pairwise_loo_rows)
    write_rows(OUTPUT_DIR / "observed_timing_features.csv", timing_rows)

    top_features: list[dict] = []
    for pair in [f"{a}-{b}" for a, b in itertools.combinations(FOCUS_CLASSES, 2)]:
        rows = [row for row in effect_detail if row["class_pair"] == pair]
        for rank, row in enumerate(sorted(rows, key=lambda item: item["evidence_score"], reverse=True)[:15], start=1):
            top_features.append({"class_pair": pair, "rank": rank, **row})
    write_rows(OUTPUT_DIR / "top_discriminating_features.csv", top_features)

    f5_timing = [row for row in timing_rows if row["class_name"] == "F5"]
    f6_timing = [row for row in timing_rows if row["class_name"] == "F6"]
    ramp_threshold = (
        max(row["command_ramp_10_90_s"] for row in f5_timing)
        + min(row["command_ramp_10_90_s"] for row in f6_timing)
    ) / 2.0
    timing_correct = sum(row["command_ramp_10_90_s"] <= ramp_threshold for row in f5_timing) + sum(
        row["command_ramp_10_90_s"] > ramp_threshold for row in f6_timing
    )
    report = {
        "status": "COMPLETE",
        "analysis_unit": "parent_case",
        "focus_classes": FOCUS_CLASSES,
        "case_count": len(cases),
        "case_count_by_class": labels.groupby("class_name").size().to_dict(),
        "signals": [item["csv_variable"] for item in signals],
        "time_bins": [name for _, _, name in TIME_BINS],
        "feature_descriptors": DESCRIPTORS,
        "baseline": "per-case median during [-60 s, 0 s) relative to tS",
        "effect_size": "absolute Hedges g; capped at 10 in exported table and 3 in heatmap",
        "practical_contrast": "class-mean feature difference relative to the signal's pooled post-event observed range",
        "distance": "Euclidean distance after robust feature scaling; normalized by sqrt(active feature count)",
        "nearest_centroid_diagnostic": classifier_diagnostic,
        "pairwise_nearest_centroid_diagnostic": pairwise_loo_rows,
        "f5_f6_observed_timing_rule": {
            "feature": "CMT_faulted_command 10%-90% ramp duration",
            "threshold_s": ramp_threshold,
            "correct_case_count": timing_correct,
            "total_case_count": len(f5_timing) + len(f6_timing),
            "f5_ramp_range_s": [min(row["command_ramp_10_90_s"] for row in f5_timing), max(row["command_ramp_10_90_s"] for row in f5_timing)],
            "f6_ramp_range_s": [min(row["command_ramp_10_90_s"] for row in f6_timing), max(row["command_ramp_10_90_s"] for row in f6_timing)],
        },
        "pca": pca_summary,
        "limitations": [
            "Only 4-6 independent parent cases per class; effect sizes are descriptive and uncertain.",
            "Severity grids differ by fault class, so part of the distance can reflect severity coverage.",
            "The 12-signal diagnostic set excludes simulator truth and the ideal command by design.",
        ],
    }
    (OUTPUT_DIR / "identifiability_summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "COMPLETE",
        "case_count": len(cases),
        "leave_one_case_out_balanced_accuracy": {
            key: value["leave_one_case_out_nearest_centroid_balanced_accuracy"]
            for key, value in classifier_diagnostic.items()
        },
        "output_dir": str(OUTPUT_DIR),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
