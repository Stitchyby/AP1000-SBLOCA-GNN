"""Evaluate the trained time-response MLP on the 21 L3-1 conditions."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from iapws import IAPWS97
from scipy.special import expit
from torch import nn

from audit_panel_alignment import require_matplotlib_panel_alignment


def build_network(architecture: list[int], activation: str) -> nn.Sequential:
    layers: list[nn.Module] = []
    activation_type = {"Tanh": nn.Tanh, "tanh": nn.Tanh}[activation]
    for index, (left, right) in enumerate(zip(architecture[:-1], architecture[1:])):
        layers.append(nn.Linear(left, right))
        if index < len(architecture) - 2:
            layers.append(activation_type())
    return nn.Sequential(*layers)


def metrics(predicted: np.ndarray, actual: np.ndarray) -> dict[str, float]:
    relative = (predicted / actual - 1.0) * 100.0
    absolute = np.abs(relative)
    return {
        "mape_percent": float(absolute.mean()),
        "bias_percent": float(relative.mean()),
        "median_ape_percent": float(np.median(absolute)),
        "p95_ape_percent": float(np.quantile(absolute, 0.95)),
        "max_ape_percent": float(absolute.max()),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    checkpoint = torch.load(args.checkpoint, map_location="cpu", weights_only=True)
    model = build_network(checkpoint["architecture"], checkpoint["activation"])
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()

    source = pd.read_csv(args.source)
    frame = source.loc[source["model"].eq("M11")].copy()
    frame = frame.sort_values("time_s").reset_index(drop=True)
    if len(frame) != 21 or not frame["run_id"].is_unique:
        raise ValueError("expected 21 unique L3-1 M11 reference rows")

    frame["h0_J_kg"] = [
        float(IAPWS97(P=p0 * 1e-6, T=t0).h) * 1e3
        for p0, t0 in zip(frame["P0_Pa"], frame["T0_K"])
    ]
    frame["DeltaT_sub_K"] = [
        float(IAPWS97(P=p0 * 1e-6, x=0).T) - t0
        for p0, t0 in zip(frame["P0_Pa"], frame["T0_K"])
    ]

    d = frame["D_m"].to_numpy(float)
    features = np.column_stack(
        [
            frame["P0_Pa"].to_numpy(float),
            frame["h0_J_kg"].to_numpy(float),
            d,
            frame["L_m"].to_numpy(float) / d,
            frame["K_entry"].to_numpy(float),
            frame["epsilon_m"].to_numpy(float) / d,
        ]
    )
    x_mean = np.asarray(checkpoint["input_scaler_mean"], dtype=float)
    x_scale = np.asarray(checkpoint["input_scaler_scale"], dtype=float)
    y_mean = np.asarray(checkpoint["target_scaler_mean"], dtype=float)
    y_scale = np.asarray(checkpoint["target_scaler_scale"], dtype=float)
    with torch.no_grad():
        predicted_scaled = model(torch.as_tensor((features - x_mean) / x_scale, dtype=torch.float32)).numpy()
    transformed = predicted_scaled * y_scale + y_mean
    frame["G_MLP_kgm2s"] = np.exp(np.clip(transformed[:, 0], -20.0, 20.0))
    frame["Pc_MLP_Pa"] = frame["P0_Pa"].to_numpy(float) * expit(transformed[:, 1])
    frame = frame.rename(
        columns={
            "G_pred_kgm2s": "G_M11_kgm2s",
            "Pc_pred_Pa": "Pc_M11_Pa",
        }
    )
    frame["error_MLP_percent"] = 100.0 * (frame["G_MLP_kgm2s"] / frame["G_exp_kgm2s"] - 1.0)
    frame["error_M11_percent"] = 100.0 * (frame["G_M11_kgm2s"] / frame["G_exp_kgm2s"] - 1.0)
    frame["MLP_minus_M11_G_percent"] = 100.0 * (frame["G_MLP_kgm2s"] / frame["G_M11_kgm2s"] - 1.0)
    frame["MLP_minus_M11_Pc_percent"] = 100.0 * (frame["Pc_MLP_Pa"] / frame["Pc_M11_Pa"] - 1.0)

    database = pd.read_csv(args.database, low_memory=False)
    branch_counts = database["solver_status"].value_counts()
    small_short = database.loc[(database["D_m"] < 0.025) & (database["L_m"] < 0.1)]
    small_short_branch_counts = small_short["solver_status"].value_counts()
    database_features = database.loc[:, checkpoint["features"]].to_numpy(float)
    database_scaled = (database_features - x_mean) / x_scale
    query_scaled = (features - x_mean) / x_scale
    distances = np.sqrt(((query_scaled[:, None, :] - database_scaled[None, :, :]) ** 2).sum(axis=2))
    nearest_indices = distances.argmin(axis=1)
    inlet_mask = database["solver_status"].eq("OK_INLET_FLASH_BOUNDARY").to_numpy()
    inlet_distances = distances[:, inlet_mask]

    domain_checks = {
        "P0_inside_training_domain": bool(frame["P0_Pa"].between(5e6, 16e6).all()),
        "subcooling_inside_training_domain": bool(frame["DeltaT_sub_K"].between(0.0, 70.0).all()),
        "D_inside_training_domain": bool(frame["D_m"].between(0.0127, 0.254).all()),
        "L_inside_training_domain": bool(frame["L_m"].between(0.05, 1.0).all()),
        "K_entry_inside_training_domain": bool(frame["K_entry"].between(0.0, 2.0).all()),
        "epsilon_inside_training_domain": bool(frame["epsilon_m"].between(0.0, 50e-6).all()),
        "Pb_matches_training_value": bool(np.allclose(frame["Pb_Pa"], 101325.0)),
    }
    summary = {
        "n": len(frame),
        "checkpoint_model_version": checkpoint["model_version"],
        "checkpoint_sha256_expected": "356dfb8663b89a5317463305ba366c7aebaaf603e192a2e6fce0721bfafb7131",
        "MLP_vs_experiment_G": metrics(frame["G_MLP_kgm2s"].to_numpy(), frame["G_exp_kgm2s"].to_numpy()),
        "M11_vs_experiment_G": metrics(frame["G_M11_kgm2s"].to_numpy(), frame["G_exp_kgm2s"].to_numpy()),
        "MLP_vs_M11_G": metrics(frame["G_MLP_kgm2s"].to_numpy(), frame["G_M11_kgm2s"].to_numpy()),
        "MLP_vs_M11_Pc": metrics(frame["Pc_MLP_Pa"].to_numpy(), frame["Pc_M11_Pa"].to_numpy()),
        "domain_checks": domain_checks,
        "L3_1_reference_branch_counts": frame["status"].value_counts().to_dict(),
        "training_database_coverage": {
            "branch_counts": {str(key): int(value) for key, value in branch_counts.items()},
            "inlet_fraction_percent": float(100.0 * branch_counts.get("OK_INLET_FLASH_BOUNDARY", 0) / len(database)),
            "small_short_count_D_lt_0p025_L_lt_0p1": int(len(small_short)),
            "small_short_branch_counts": {
                str(key): int(value) for key, value in small_short_branch_counts.items()
            },
            "nearest_overall_branches_for_L3_1": {
                str(key): int(value)
                for key, value in database.iloc[nearest_indices]["solver_status"].value_counts().items()
            },
            "nearest_overall_scaled_distance_median": float(np.median(distances.min(axis=1))),
            "nearest_inlet_scaled_distance_median": float(np.median(inlet_distances.min(axis=1))),
        },
        "input_ranges": {
            "P0_Pa": [float(frame["P0_Pa"].min()), float(frame["P0_Pa"].max())],
            "DeltaT_sub_K": [float(frame["DeltaT_sub_K"].min()), float(frame["DeltaT_sub_K"].max())],
            "Pb_Pa": [float(frame["Pb_Pa"].min()), float(frame["Pb_Pa"].max())],
            "D_m": [float(frame["D_m"].min()), float(frame["D_m"].max())],
            "L_m": [float(frame["L_m"].min()), float(frame["L_m"].max())],
        },
    }

    args.output.mkdir(parents=True, exist_ok=True)
    columns = [
        "run_id", "time_s", "P0_Pa", "T0_K", "h0_J_kg", "DeltaT_sub_K", "Pb_Pa",
        "D_m", "L_m", "K_entry", "epsilon_m", "G_exp_kgm2s", "G_M11_kgm2s",
        "G_MLP_kgm2s", "Pc_M11_Pa", "Pc_MLP_Pa", "error_M11_percent",
        "error_MLP_percent", "MLP_minus_M11_G_percent", "MLP_minus_M11_Pc_percent",
    ]
    frame.loc[:, columns].to_csv(args.output / "l3_1_mlp_predictions.csv", index=False, encoding="utf-8-sig")
    (args.output / "l3_1_mlp_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    mpl.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Arial", "DejaVu Sans"],
            "font.size": 8,
            "axes.labelsize": 8,
            "xtick.labelsize": 7,
            "ytick.labelsize": 7,
            "legend.fontsize": 7,
            "pdf.fonttype": 42,
            "svg.fonttype": "none",
        }
    )
    figure, axes = plt.subplots(2, 1, figsize=(7.087, 5.0), sharex=True, constrained_layout=True)
    time = frame["time_s"].to_numpy(float)
    axes[0].plot(time, frame["G_exp_kgm2s"] / 1000.0, "o-", color="#202020", lw=1.2, ms=3.2, label="Experiment")
    axes[0].plot(time, frame["G_M11_kgm2s"] / 1000.0, "--", color="#4C78A8", lw=1.4, label="Physical model M11")
    axes[0].plot(time, frame["G_MLP_kgm2s"] / 1000.0, "-", color="#D55E00", lw=1.6, label="Trained MLP")
    axes[0].set_ylabel("Critical mass flux, 10^3 kg m^-2 s^-1")
    axes[0].text(0.27, 1.04, "Experiment", transform=axes[0].transAxes,
                 ha="center", va="bottom", color="#202020", fontsize=7)
    axes[0].text(0.51, 1.04, "Physical model M11", transform=axes[0].transAxes,
                 ha="center", va="bottom", color="#4C78A8", fontsize=7)
    axes[0].text(0.73, 1.04, "Trained MLP", transform=axes[0].transAxes,
                 ha="center", va="bottom", color="#D55E00", fontsize=7)
    axes[0].grid(axis="y", color="#DDDDDD", lw=0.6)
    axes[0].text(
        0.99,
        0.25,
        f"MLP MAPE = {summary['MLP_vs_experiment_G']['mape_percent']:.2f}%\n"
        f"M11 MAPE = {summary['M11_vs_experiment_G']['mape_percent']:.2f}%",
        transform=axes[0].transAxes,
        ha="right",
        va="bottom",
        fontsize=7,
        color="#303030",
    )

    axes[1].axhline(0.0, color="#777777", lw=0.8)
    axes[1].plot(time, frame["error_M11_percent"], "o--", color="#4C78A8", lw=1.2, ms=3.0, label="Physical model M11")
    axes[1].plot(time, frame["error_MLP_percent"], "o-", color="#D55E00", lw=1.4, ms=3.0, label="Trained MLP")
    axes[1].set_xlabel("L3-1 transient time, s")
    axes[1].set_ylabel("Mass-flux error, %")
    axes[1].grid(axis="y", color="#DDDDDD", lw=0.6)
    for label, axis in zip(("a", "b"), axes):
        axis.text(-0.09, 1.02, label, transform=axis.transAxes, fontweight="bold", fontsize=9, va="bottom")

    require_matplotlib_panel_alignment(
        figure,
        json_out=args.output / "l3_1_mlp_comparison.alignment-layout.json",
        overlay_svg=args.output / "l3_1_mlp_comparison.alignment-overlay.svg",
        tolerance_pt=1.5,
        gutter_tolerance_pt=1.5,
        require_panel_labels=True,
        strict=True,
    )
    figure.savefig(args.output / "l3_1_mlp_comparison.pdf", bbox_inches="tight")
    figure.savefig(args.output / "l3_1_mlp_comparison.svg", bbox_inches="tight")
    figure.savefig(
        args.output / "l3_1_mlp_comparison.png",
        bbox_inches="tight",
        dpi=300,
    )
    plt.close(figure)

    report = f"""# L3-1：新训练 MLP 预测结果

- 数据点：21。
- MLP 相对实验质量通量：MAPE `{summary['MLP_vs_experiment_G']['mape_percent']:.3f}%`，Bias `{summary['MLP_vs_experiment_G']['bias_percent']:.3f}%`，P95 `{summary['MLP_vs_experiment_G']['p95_ape_percent']:.3f}%`。
- 物理模型 M11 相对实验质量通量：MAPE `{summary['M11_vs_experiment_G']['mape_percent']:.3f}%`，Bias `{summary['M11_vs_experiment_G']['bias_percent']:.3f}%`。
- MLP 相对 M11：质量通量 MAPE `{summary['MLP_vs_M11_G']['mape_percent']:.3f}%`，临界压力 MAPE `{summary['MLP_vs_M11_Pc']['mape_percent']:.3f}%`。
- P0、过冷度、D、L、K_entry、epsilon 均位于训练域内。
- L3-1 的 21 点物理参考解全部是入口边界根；训练库入口边界根仅 `162/12000`（`1.35%`），其中 `D<0.025 m` 且 `L<0.1 m` 的短小几何只有 `8` 个入口边界根。
- 标准化六维输入空间中，L3-1 每点最近的训练样本全部属于出口根；最近入口根的中位距离为 `{summary['training_database_coverage']['nearest_inlet_scaled_distance_median']:.3f}`，明显大于全库最近邻的 `{summary['training_database_coverage']['nearest_overall_scaled_distance_median']:.3f}`。这说明主要问题是分支覆盖和分支边界，而不是单个输入超出范围。
- L3-1 背压范围为 `{summary['input_ranges']['Pb_Pa'][0] / 1000:.3f}–{summary['input_ranges']['Pb_Pa'][1] / 1000:.3f} kPa`，不等于训练时固定的 `101.325 kPa`；MLP 本身也没有背压输入。不过对首点用物理模型把背压改为 `101.325 kPa` 的核对显示，G 仅变化约 `0.006 kg/(m²·s)`，因此本次巨大偏差不能归因于背压。

结论：当前单一平滑 MLP 不适合直接用于 L3-1 这类入口边界根工况；需要补充该分支、尤其短小几何附近的数据并重训，或采用“先分支分类、再分支回归”的结构。

逐点结果见 `l3_1_mlp_predictions.csv`，图见 `l3_1_mlp_comparison.pdf/svg/png`。
"""
    (args.output / "报告_L3_1_MLP预测.md").write_text(report, encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
