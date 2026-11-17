"""Independent A/B comparison of baseline and derivative-aware H1 MLPs."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from torch import nn


ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(r"D:\TRANSFORM_Codex\HF\H1970_HYD_MLP")
DIAGNOSTIC = ROOT.parent / "H1970_HYD_MLP_solver_aware_diagnostic"
sys.path.insert(0, str(SOURCE))
from surrogate_common import inputs  # noqa: E402
from train_mlp import network  # noqa: E402

BASELINE = SOURCE / "models" / "mlp_h1_v1.pt"
DERIVATIVE_MODELS = {
    "B1_lambda_0p01": ROOT / "models" / "mlp_h1_derivative_lambda_0p01.pt",
    "B2_lambda_0p1": ROOT / "models" / "mlp_h1_derivative_lambda_0p1.pt",
    "B3_lambda_1p0": ROOT / "models" / "mlp_h1_derivative_lambda_1p0.pt",
}
HOLDOUTS = ("test", "geometry_holdout", "roughness_holdout", "trajectory_holdout", "near_saturation_holdout")


class Surrogate:
    def __init__(self, checkpoint_path):
        self.checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
        self.model = network().double()
        self.model.load_state_dict(self.checkpoint["model_state_dict"])
        self.model.eval()
        self.x_mean = np.asarray(self.checkpoint["input_scaler_mean"], float)
        self.x_scale = np.asarray(self.checkpoint["input_scaler_scale"], float)
        self.y_mean = np.asarray(self.checkpoint["target_scaler_mean"], float)
        self.y_scale = np.asarray(self.checkpoint["target_scaler_scale"], float)

    def values(self, frame):
        x = (inputs(frame) - self.x_mean) / self.x_scale
        with torch.no_grad():
            scaled = self.model(torch.as_tensor(x, dtype=torch.float64)).numpy()
        transformed = scaled * self.y_scale + self.y_mean
        ratio = 1.0 / (1.0 + np.exp(-transformed[:, 1]))
        p0 = frame["P0_Pa"].to_numpy(float)
        return np.column_stack((np.exp(transformed[:, 0]), p0 * ratio))

    def values_and_jacobian(self, frame):
        x_np = (inputs(frame) - self.x_mean) / self.x_scale
        x = torch.as_tensor(x_np, dtype=torch.float64).clone().requires_grad_(True)
        mean = torch.as_tensor(self.y_mean, dtype=torch.float64)
        scale = torch.as_tensor(self.y_scale, dtype=torch.float64)
        transformed = self.model(x) * scale + mean
        qg = transformed[:, 0]
        ratio = torch.sigmoid(transformed[:, 1])
        grad_qg = torch.autograd.grad(qg.sum(), x, retain_graph=True)[0][:, :2]
        grad_ratio = torch.autograd.grad(ratio.sum(), x)[0][:, :2]
        normalized_jacobian = torch.cat((grad_qg, grad_ratio), dim=1).detach().numpy()
        gc = torch.exp(qg).detach().numpy()
        ratio_np = ratio.detach().numpy()
        p0 = frame["P0_Pa"].to_numpy(float)
        pc = p0 * ratio_np
        physical = np.column_stack((
            gc * normalized_jacobian[:, 0] / self.x_scale[0],
            gc * normalized_jacobian[:, 1] / self.x_scale[1],
            ratio_np + p0 * normalized_jacobian[:, 2] / self.x_scale[0],
            p0 * normalized_jacobian[:, 3] / self.x_scale[1],
        ))
        return np.column_stack((gc, pc)), physical, normalized_jacobian


def error_statistics(error):
    return {
        "MAPE_percent": 100 * float(np.mean(error)),
        "P90_percent": 100 * float(np.quantile(error, 0.90)),
        "P95_percent": 100 * float(np.quantile(error, 0.95)),
        "max_percent": 100 * float(np.max(error)),
    }


def true_mask(series):
    """Parse CSV booleans without treating the string 'False' or NaN as true."""
    return series.fillna(False).astype(str).str.lower().eq("true")


def function_comparison(models):
    rows = []
    predictions = []
    data_dir = SOURCE / "data" / "core_v1"
    for dataset in HOLDOUTS:
        frame = pd.read_csv(data_dir / f"{dataset}.csv", low_memory=False)
        actual = frame[["Gc_H1970_HYD", "Pc_H1970_HYD"]].to_numpy(float)
        for model_name, model in models.items():
            predicted = model.values(frame)
            relative = np.abs(predicted - actual) / actual
            for index, output in enumerate(("Gc", "Pc")):
                rows.append({
                    "dataset": dataset, "model": model_name, "output": output,
                    "count": len(frame), **error_statistics(relative[:, index]),
                })
            predictions.append(pd.DataFrame({
                "dataset": dataset, "model": model_name,
                "sample_id": frame["sample_id"].astype(str),
                "Gc_ref": actual[:, 0], "Gc_pred": predicted[:, 0],
                "Gc_abs_rel_error": relative[:, 0],
                "Pc_ref": actual[:, 1], "Pc_pred": predicted[:, 1],
                "Pc_abs_rel_error": relative[:, 1],
            }))
    pd.DataFrame(rows).to_csv(ROOT / "01_function_value_comparison.csv", index=False)
    pd.concat(predictions, ignore_index=True).to_csv(ROOT / "data" / "function_predictions.csv", index=False)
    return pd.DataFrame(rows)


def add_model_columns(frame, model, suffix):
    values, physical, normalized = model.values_and_jacobian(frame)
    result = frame.copy()
    for name, vector in zip(("Gc", "Pc"), values.T):
        result[f"{name}_{suffix}"] = vector
    for name, vector in zip(("J11", "J12", "J21", "J22"), physical.T):
        result[f"{name}_{suffix}"] = vector
    for name, vector in zip(("Jn11", "Jn12", "Jn21", "Jn22"), normalized.T):
        result[f"{name}_{suffix}"] = vector
    return result


def derivative_errors(frame, suffix):
    ref = frame[[f"Jn{r}{c}_ref" for r in (1, 2) for c in (1, 2)]].to_numpy(float)
    pred = frame[[f"Jn{r}{c}_{suffix}" for r in (1, 2) for c in (1, 2)]].to_numpy(float)
    absolute = np.abs(pred - ref)
    frame[f"J_scaled_frobenius_{suffix}"] = (
        np.linalg.norm(pred - ref, axis=1) / np.maximum(np.linalg.norm(ref, axis=1), 0.05)
    )
    for index, name in enumerate(("Jn11", "Jn12", "Jn21", "Jn22")):
        frame[f"{name}_abs_error_{suffix}"] = absolute[:, index]
    return frame


def derivative_comparison(models):
    source = pd.read_csv(DIAGNOSTIC / "02_mlp_derivative_metrics.csv", low_memory=False)
    base_columns = [
        "sample_id", "data_source", "P0_Pa", "h0_J_kg", "D_m", "L_m",
        "K_entry", "epsilon_m", "DeltaT_sub_K", "L_over_D", "epsilon_over_D",
        "gradient_valid", "in_training_domain", "Gc_ref", "Pc_ref",
        "J11_ref", "J12_ref", "J21_ref", "J22_ref",
        "Jn11_ref", "Jn12_ref", "Jn21_ref", "Jn22_ref",
    ]
    frame = source[base_columns].copy()
    for name, model in models.items():
        frame = add_model_columns(frame, model, name)
    valid = frame[true_mask(frame["gradient_valid"])].copy()
    for name in models:
        valid = derivative_errors(valid, name)
        valid[f"Gc_abs_rel_error_{name}"] = np.abs(valid[f"Gc_{name}"] - valid["Gc_ref"]) / valid["Gc_ref"]
        valid[f"Pc_abs_rel_error_{name}"] = np.abs(valid[f"Pc_{name}"] - valid["Pc_ref"]) / valid["Pc_ref"]
    valid.to_csv(ROOT / "02_derivative_comparison.csv", index=False)

    rows = []
    groups = {
        "ALL_VALID": np.ones(len(valid), dtype=bool),
        "IN_TRAINING_DOMAIN": true_mask(valid["in_training_domain"]).to_numpy(),
        "OUT_OF_DOMAIN": ~true_mask(valid["in_training_domain"]).to_numpy(),
        "AP1000_TEST_TRAJECTORY": valid["data_source"].eq("AP1000_TEST_TRAJECTORY").to_numpy(),
        "GEOMETRY_ROUGHNESS_BOUNDARY": valid["data_source"].eq("GEOMETRY_ROUGHNESS_BOUNDARY").to_numpy(),
        "ORDINARY_INTERIOR": valid["data_source"].eq("ORDINARY_INTERIOR").to_numpy(),
        "MEDIUM_DEEP_SUBCOOLED": valid["data_source"].eq("MEDIUM_DEEP_SUBCOOLED").to_numpy(),
    }
    for region, mask in groups.items():
        part = valid.loc[mask]
        if part.empty:
            continue
        for name in models:
            values = part[f"J_scaled_frobenius_{name}"]
            rows.append({
                "region": region, "model": name, "count": len(part),
                "J_P50": values.quantile(.5), "J_P90": values.quantile(.9),
                "J_P95": values.quantile(.95), "J_max": values.max(),
                "Gc_MAPE_percent": 100 * part[f"Gc_abs_rel_error_{name}"].mean(),
                "Pc_MAPE_percent": 100 * part[f"Pc_abs_rel_error_{name}"].mean(),
                **{f"{component}_abs_P90": part[f"{component}_abs_error_{name}"].quantile(.9)
                   for component in ("Jn11", "Jn12", "Jn21", "Jn22")},
            })
    summary = pd.DataFrame(rows)
    summary.to_csv(ROOT / "03_derivative_summary.csv", index=False)
    return valid, summary


def ap1000_comparison(models):
    source = pd.read_csv(DIAGNOSTIC / "04_AP1000_trajectory_diagnostics.csv", low_memory=False)
    keep = [
        "sample_id", "time_s", "P0_Pa", "h0_J_kg", "phase", "opening",
        "D_m", "L_m", "K_entry", "epsilon_m", "L_over_D", "epsilon_over_D", "in_training_domain",
        "gradient_valid", "Gc_ref", "Pc_ref", "J11_ref", "J12_ref",
        "J21_ref", "J22_ref", "Jn11_ref", "Jn12_ref", "Jn21_ref", "Jn22_ref",
        "dP0_dt", "dh0_dt", "directional_derivative_valid", "dGc_dt_ref", "dPc_dt_ref",
    ]
    frame = source[keep].copy()
    for name, model in models.items():
        frame = add_model_columns(frame, model, name)
    valid = frame[true_mask(frame["gradient_valid"])].copy()
    for name in models:
        valid = derivative_errors(valid, name)
        valid[f"Gc_abs_rel_error_{name}"] = np.abs(valid[f"Gc_{name}"] - valid["Gc_ref"]) / valid["Gc_ref"]
        valid[f"Pc_abs_rel_error_{name}"] = np.abs(valid[f"Pc_{name}"] - valid["Pc_ref"]) / valid["Pc_ref"]
        valid[f"dGc_dt_{name}"] = valid[f"J11_{name}"] * valid["dP0_dt"] + valid[f"J12_{name}"] * valid["dh0_dt"]
        valid[f"dPc_dt_{name}"] = valid[f"J21_{name}"] * valid["dP0_dt"] + valid[f"J22_{name}"] * valid["dh0_dt"]
        valid[f"dGc_dt_scaled_error_{name}"] = np.abs(valid[f"dGc_dt_{name}"] - valid["dGc_dt_ref"]) / np.maximum(np.abs(valid["dGc_dt_ref"]), 10.0)
        valid[f"dPc_dt_scaled_error_{name}"] = np.abs(valid[f"dPc_dt_{name}"] - valid["dPc_dt_ref"]) / np.maximum(np.abs(valid["dPc_dt_ref"]), 100.0)
    valid.to_csv(ROOT / "04_ap1000_comparison.csv", index=False)
    return valid


def figures(function_summary, derivative_rows, derivative_summary, trajectory):
    figures_dir = ROOT / "figures"
    figures_dir.mkdir(exist_ok=True)
    test = function_summary[function_summary["dataset"].eq("test")]
    palette = ["#1f77b4", "#2ca02c", "#ff7f0e", "#d62728"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5))
    for ax, output in zip(axes, ("Gc", "Pc")):
        part = test[test["output"].eq(output)]
        ax.bar(part["model"], part["MAPE_percent"], color=palette[:len(part)])
        ax.tick_params(axis="x", rotation=20)
        ax.set(title=f"{output} independent-test MAPE", ylabel="MAPE (%)")
        ax.grid(axis="y", alpha=.25)
    fig.tight_layout(); fig.savefig(figures_dir / "02_function_value_ab.png", dpi=180); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    for (name, _), color in zip(derivative_summary.groupby("model", sort=False), palette):
        values = np.sort(derivative_rows[f"J_scaled_frobenius_{name}"].to_numpy())
        axes[0].plot(values, np.linspace(0, 1, len(values)), label=name, color=color)
    axes[0].set(xlabel="scaled Jacobian Frobenius error", ylabel="CDF", xlim=(0, .25))
    region = derivative_summary[derivative_summary["region"].eq("IN_TRAINING_DOMAIN")]
    x = np.arange(len(region)); axes[1].bar(x, 100 * region["J_P90"], color=palette[:len(region)])
    axes[1].set_xticks(x, region["model"]); axes[1].set(ylabel="P90 error (%)", title="In-domain Jacobian P90")
    for ax in axes: ax.grid(alpha=.25)
    axes[0].legend(); fig.tight_layout(); fig.savefig(figures_dir / "03_derivative_ab.png", dpi=180); plt.close(fig)

    fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    directional = trajectory[true_mask(trajectory["directional_derivative_valid"])]
    model_names = [column.removeprefix("J_scaled_frobenius_") for column in trajectory.columns if column.startswith("J_scaled_frobenius_")]
    for name, color in zip(model_names, palette):
        axes[0].plot(trajectory["time_s"], 100 * trajectory[f"J_scaled_frobenius_{name}"], label=name, color=color)
        axes[1].plot(directional["time_s"], 100 * directional[f"dPc_dt_scaled_error_{name}"], label=name, color=color)
    axes[0].set(ylabel="Jacobian error (%)", title="AP1000 6-inch trajectory")
    axes[1].set(xlabel="time (s)", ylabel="dPc/dt scaled error (%)")
    for ax in axes: ax.grid(alpha=.25); ax.legend()
    fig.tight_layout(); fig.savefig(figures_dir / "04_ap1000_derivative_ab.png", dpi=180); plt.close(fig)


def main():
    models = {"A_baseline": Surrogate(BASELINE)}
    models.update({name: Surrogate(path) for name, path in DERIVATIVE_MODELS.items()})
    function_summary = function_comparison(models)
    derivative_rows, derivative_summary = derivative_comparison(models)
    trajectory = ap1000_comparison(models)
    figures(function_summary, derivative_rows, derivative_summary, trajectory)
    directional = trajectory[true_mask(trajectory["directional_derivative_valid"])]
    summary = {
        "function_test": function_summary[function_summary["dataset"].eq("test")].to_dict("records"),
        "derivative_all_valid": derivative_summary[derivative_summary["region"].eq("ALL_VALID")].to_dict("records"),
        "derivative_in_domain": derivative_summary[derivative_summary["region"].eq("IN_TRAINING_DOMAIN")].to_dict("records"),
        "ap1000": {
            name: {
                "jacobian_P90": float(trajectory[f"J_scaled_frobenius_{name}"].quantile(.9)),
                "jacobian_max": float(trajectory[f"J_scaled_frobenius_{name}"].max()),
                "dGc_dt_error_P90": float(directional[f"dGc_dt_scaled_error_{name}"].quantile(.9)),
                "dPc_dt_error_P90": float(directional[f"dPc_dt_scaled_error_{name}"].quantile(.9)),
            } for name in models
        },
    }
    (ROOT / "comparison_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
