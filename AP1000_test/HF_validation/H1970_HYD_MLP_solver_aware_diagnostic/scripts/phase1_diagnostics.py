"""Phase-1 value/Jacobian audit for the frozen H1 MLP.

No training, reference-model edits, or database regeneration occur here.
Reference derivatives use five centered finite-difference scales in the
training-standardized P0/h0 coordinates. Only locally single-root, physically
valid, converged derivative estimates enter the accuracy statistics.
"""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor, as_completed
import json
import math
from pathlib import Path
import sys
import time
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from torch import nn


WORK = Path(__file__).resolve().parents[1]
FIGURES = WORK / "figures"
TESTS = WORK / "tests"
H1 = Path(r"D:\TRANSFORM_Codex\HF\H1970_HYD_MLP")
HF_PARENT = H1.parent
DATA = H1 / "data" / "core_v1"
CHECKPOINT = H1 / "models" / "mlp_h1_v1.pt"
SEED = 20261018
SCALES = np.asarray([3e-2, 1e-2, 3e-3, 1e-3, 3e-4], dtype=float)
REFERENCE_CONVERGENCE_LIMIT = 0.05
FROBENIUS_FLOOR = 0.05
COMPONENT_SIGNIFICANCE_FLOOR = 0.02
MAX_WORKERS = 6


def network() -> nn.Sequential:
    return nn.Sequential(
        nn.Linear(6, 64), nn.Tanh(),
        nn.Linear(64, 64), nn.Tanh(),
        nn.Linear(64, 2),
    )


class FrozenMLP:
    def __init__(self) -> None:
        checkpoint = torch.load(CHECKPOINT, map_location="cpu", weights_only=True)
        self.checkpoint = checkpoint
        self.model = network().double()
        self.model.load_state_dict(checkpoint["model_state_dict"])
        self.model.eval()
        self.x_mean = np.asarray(checkpoint["input_scaler_mean"], dtype=float)
        self.x_scale = np.asarray(checkpoint["input_scaler_scale"], dtype=float)
        self.y_mean = np.asarray(checkpoint["target_scaler_mean"], dtype=float)
        self.y_scale = np.asarray(checkpoint["target_scaler_scale"], dtype=float)

    def calculate(self, row: dict[str, Any], gradient: bool = True) -> dict[str, Any]:
        engineering = torch.tensor([
            float(row["P0_Pa"]), float(row["h0_J_kg"]), float(row["D_m"]),
            float(row["L_m"]), float(row["K_entry"]), float(row["epsilon_m"]),
        ], dtype=torch.float64, requires_grad=gradient)
        x_mean = torch.as_tensor(self.x_mean, dtype=torch.float64)
        x_scale = torch.as_tensor(self.x_scale, dtype=torch.float64)
        y_mean = torch.as_tensor(self.y_mean, dtype=torch.float64)
        y_scale = torch.as_tensor(self.y_scale, dtype=torch.float64)

        def forward(values: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
            p0, h0, diameter, length, k_entry, epsilon = values
            features = torch.stack((p0, h0, diameter, length / diameter,
                                    k_entry, epsilon / diameter))
            scaled_output = self.model((features - x_mean) / x_scale)
            transformed = scaled_output * y_scale + y_mean
            qg = transformed[0]
            qp = torch.sigmoid(transformed[1])
            physical = torch.stack((torch.exp(qg), p0 * qp))
            normalized = torch.stack((qg, qp))
            return physical, normalized

        physical, normalized = forward(engineering)
        result: dict[str, Any] = {
            "Gc_MLP": float(physical[0].detach()),
            "Pc_MLP": float(physical[1].detach()),
            "qG_MLP": float(normalized[0].detach()),
            "qP_MLP": float(normalized[1].detach()),
        }
        if gradient:
            jacobian = torch.autograd.functional.jacobian(
                lambda values: forward(values)[0], engineering, create_graph=False,
            ).detach().cpu().numpy()
            j11, j12 = float(jacobian[0, 0]), float(jacobian[0, 1])
            j21, j22 = float(jacobian[1, 0]), float(jacobian[1, 1])
            normalized_j = physical_to_normalized_jacobian(
                float(row["P0_Pa"]), result["Gc_MLP"], result["Pc_MLP"],
                j11, j12, j21, j22, self.x_scale[0], self.x_scale[1],
            )
            result.update({
                "J11_MLP": j11, "J12_MLP": j12,
                "J21_MLP": j21, "J22_MLP": j22,
                **{f"Jn{r + 1}{c + 1}_MLP": float(normalized_j[r, c])
                   for r in range(2) for c in range(2)},
            })
        return result

    def finite_difference_audit(self, rows: pd.DataFrame) -> pd.DataFrame:
        output = []
        step_z = 1e-4
        for _, source in rows.iterrows():
            row = source.to_dict()
            auto = self.calculate(row, gradient=True)
            record: dict[str, Any] = {"sample_id": row["sample_id"]}
            for column, sigma, short in (
                ("P0_Pa", self.x_scale[0], "P"),
                ("h0_J_kg", self.x_scale[1], "h"),
            ):
                step = step_z * sigma
                plus, minus = dict(row), dict(row)
                plus[column] = float(row[column]) + step
                minus[column] = float(row[column]) - step
                yp = self.calculate(plus, gradient=False)
                ym = self.calculate(minus, gradient=False)
                for output_name, j_name in (
                    ("Gc_MLP", "J1"), ("Pc_MLP", "J2"),
                ):
                    fd = (yp[output_name] - ym[output_name]) / (2.0 * step)
                    key = f"{j_name}{1 if short == 'P' else 2}_MLP"
                    ad = auto[key]
                    scale = max(abs(fd), abs(ad), 1e-12)
                    record[f"{key}_autograd"] = ad
                    record[f"{key}_fd"] = fd
                    record[f"{key}_relative_difference"] = abs(ad - fd) / scale
            output.append(record)
        return pd.DataFrame(output)


def physical_to_normalized_jacobian(
    p0: float, gc: float, pc: float,
    j11: float, j12: float, j21: float, j22: float,
    sigma_p: float, sigma_h: float,
) -> np.ndarray:
    return np.asarray([
        [sigma_p * j11 / gc, sigma_h * j12 / gc],
        [sigma_p * (j21 - pc / p0) / p0, sigma_h * j22 / p0],
    ], dtype=float)


def select_diagnostic_set() -> pd.DataFrame:
    test = pd.read_csv(DATA / "test.csv", low_memory=False)
    manifest = pd.read_csv(DATA / "split_manifest.csv", low_memory=False)
    flags = ["holdout_geometry", "holdout_roughness", "holdout_trajectory", "holdout_near_saturation"]
    manifest = manifest[["sample_id", *flags]]
    for column in flags:
        manifest[column] = manifest[column].astype(str).str.lower().eq("true")
    frame = test.merge(manifest, on="sample_id", how="left", validate="one_to_one")
    rng = np.random.default_rng(SEED + 91)
    selected: list[pd.DataFrame] = []
    used: set[str] = set()

    def take(name: str, mask: pd.Series, count: int = 100) -> None:
        candidates = frame[mask & ~frame["sample_id"].astype(str).isin(used)].copy()
        if len(candidates) < count:
            raise RuntimeError(f"not enough unique rows for {name}: {len(candidates)}")
        indices = rng.choice(candidates.index.to_numpy(), size=count, replace=False)
        part = candidates.loc[indices].copy()
        part["data_source"] = name
        selected.append(part)
        used.update(part["sample_id"].astype(str))

    take("AP1000_TEST_TRAJECTORY", frame["holdout_trajectory"])
    take("NEAR_SATURATION", frame["holdout_near_saturation"])
    take("GEOMETRY_ROUGHNESS_BOUNDARY", frame["holdout_geometry"] | frame["holdout_roughness"])
    take("MEDIUM_DEEP_SUBCOOLED", frame["DeltaT_sub_K"] >= 10.0)
    ordinary = (~frame[flags].any(axis=1)) & frame["DeltaT_sub_K"].between(0.5, 40.0)
    take("ORDINARY_INTERIOR", ordinary)
    result = pd.concat(selected, ignore_index=True)
    if len(result) != 500 or result["sample_id"].nunique() != 500:
        raise RuntimeError("diagnostic selection is not 500 unique samples")
    return result.sort_values(["data_source", "sample_id"]).reset_index(drop=True)


def _reference_worker(row: dict[str, Any], sigma_p: float, sigma_h: float) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if str(HF_PARENT) not in sys.path:
        sys.path.insert(0, str(HF_PARENT))
    if str(H1) not in sys.path:
        sys.path.insert(0, str(H1))
    from reference.reference_h1970_hyd import solve_reference_point

    kwargs = {
        "D_m": float(row["D_m"]), "L_m": float(row["L_m"]),
        "K_entry": float(row["K_entry"]), "epsilon_m": float(row["epsilon_m"]),
        "check_root_floor_invariance": False,
    }
    output: dict[str, Any] = {
        "sample_id": str(row["sample_id"]), "data_source": str(row["data_source"]),
        "gradient_valid": False, "gradient_failure_reason": "",
    }
    audit: list[dict[str, Any]] = []
    try:
        base = solve_reference_point(P0_Pa=float(row["P0_Pa"]), h0_J_kg=float(row["h0_J_kg"]), **kwargs)
    except Exception as exc:
        output["gradient_failure_reason"] = f"BASE_SOLVE:{type(exc).__name__}:{exc}"
        return output, audit
    output.update({
        "Gc_ref": float(base["Gc_H1970_HYD"]), "Pc_ref": float(base["Pc_H1970_HYD"]),
        "root_branch": str(base["state_region"]), "root_count": int(base["root_count"]),
        "pressure_residual_Pa": float(base["pressure_residual"]),
        "critical_residual_relative": float(base["critical_residual_relative"]),
        "state_valid": bool(base["state_valid"]),
    })
    if not bool(base["physical_valid"]) or int(base["root_count"]) != 1:
        output["gradient_failure_reason"] = "BASE_NOT_UNIQUE_PHYSICAL_ROOT"
        return output, audit

    derivatives: dict[float, dict[str, float]] = {}
    branches: dict[float, set[str]] = {}
    for normalized_step in SCALES:
        derivatives[float(normalized_step)] = {}
        branches[float(normalized_step)] = set()
        for variable, sigma, label in (("P0_Pa", sigma_p, "P"), ("h0_J_kg", sigma_h, "h")):
            step = float(normalized_step * sigma)
            plus_p, minus_p = float(row["P0_Pa"]), float(row["P0_Pa"])
            plus_h, minus_h = float(row["h0_J_kg"]), float(row["h0_J_kg"])
            if variable == "P0_Pa":
                plus_p += step
                minus_p -= step
            else:
                plus_h += step
                minus_h -= step
            record: dict[str, Any] = {
                "sample_id": str(row["sample_id"]), "data_source": str(row["data_source"]),
                "variable": variable, "normalized_step": float(normalized_step),
                "physical_step": step, "status": "FAILED",
            }
            try:
                plus = solve_reference_point(P0_Pa=plus_p, h0_J_kg=plus_h, **kwargs)
                minus = solve_reference_point(P0_Pa=minus_p, h0_J_kg=minus_h, **kwargs)
                valid = (
                    bool(plus["physical_valid"]) and bool(minus["physical_valid"])
                    and int(plus["root_count"]) == 1 and int(minus["root_count"]) == 1
                )
                if not valid:
                    raise RuntimeError("perturbation is not a unique physical root")
                d_gc = (float(plus["Gc_H1970_HYD"]) - float(minus["Gc_H1970_HYD"])) / (2.0 * step)
                d_pc = (float(plus["Pc_H1970_HYD"]) - float(minus["Pc_H1970_HYD"])) / (2.0 * step)
                derivatives[float(normalized_step)][f"dGc_d{label}"] = d_gc
                derivatives[float(normalized_step)][f"dPc_d{label}"] = d_pc
                branches[float(normalized_step)].update((str(plus["state_region"]), str(minus["state_region"])))
                record.update({
                    "status": "OK", "dGc": d_gc, "dPc": d_pc,
                    "root_count_plus": int(plus["root_count"]),
                    "root_count_minus": int(minus["root_count"]),
                    "max_pressure_residual_Pa": max(abs(float(plus["pressure_residual"])), abs(float(minus["pressure_residual"]))),
                    "max_critical_residual_relative": max(float(plus["critical_residual_relative"]), float(minus["critical_residual_relative"])),
                    "branch_plus": str(plus["state_region"]), "branch_minus": str(minus["state_region"]),
                })
            except Exception as exc:
                record["failure_reason"] = f"{type(exc).__name__}:{exc}"
            audit.append(record)

    complete: list[tuple[float, np.ndarray, dict[str, float]]] = []
    required = {"dGc_dP", "dPc_dP", "dGc_dh", "dPc_dh"}
    for scale in sorted(derivatives):
        values = derivatives[scale]
        if required.issubset(values):
            physical = np.asarray([
                [values["dGc_dP"], values["dGc_dh"]],
                [values["dPc_dP"], values["dPc_dh"]],
            ])
            normalized = physical_to_normalized_jacobian(
                float(row["P0_Pa"]), float(base["Gc_H1970_HYD"]), float(base["Pc_H1970_HYD"]),
                values["dGc_dP"], values["dGc_dh"], values["dPc_dP"], values["dPc_dh"],
                sigma_p, sigma_h,
            )
            complete.append((scale, normalized, values))
    if len(complete) < 3:
        output["gradient_failure_reason"] = f"FEWER_THAN_3_COMPLETE_SCALES:{len(complete)}"
        output["valid_step_count"] = len(complete)
        return output, audit
    fine = complete[:3]
    normalized_stack = np.stack([item[1] for item in fine])
    normalized_reference = np.median(normalized_stack, axis=0)
    physical_keys = ("dGc_dP", "dGc_dh", "dPc_dP", "dPc_dh")
    physical_reference = {key: float(np.median([item[2][key] for item in fine])) for key in physical_keys}
    spread = max(float(np.linalg.norm(item[1] - normalized_reference)) for item in fine)
    convergence = spread / max(float(np.linalg.norm(normalized_reference)), FROBENIUS_FLOOR)
    branch_set = set().union(*(branches[item[0]] for item in fine))
    output.update({
        "valid_step_count": len(complete), "gradient_step": float(fine[0][0]),
        "gradient_convergence_relative": convergence,
        "perturbation_branches": ";".join(sorted(branch_set)),
        "J11_ref": physical_reference["dGc_dP"],
        "J12_ref": physical_reference["dGc_dh"],
        "J21_ref": physical_reference["dPc_dP"],
        "J22_ref": physical_reference["dPc_dh"],
        **{f"Jn{r + 1}{c + 1}_ref": float(normalized_reference[r, c])
           for r in range(2) for c in range(2)},
    })
    if convergence > REFERENCE_CONVERGENCE_LIMIT:
        output["gradient_failure_reason"] = f"STEP_NONCONVERGENCE:{convergence:.6g}"
    elif len(branch_set) != 1:
        output["gradient_failure_reason"] = "PERTURBATION_BRANCH_CHANGE"
    else:
        output["gradient_valid"] = True
    return output, audit


def run_reference(rows: pd.DataFrame, sigma_p: float, sigma_h: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    results: list[dict[str, Any]] = []
    audits: list[dict[str, Any]] = []
    started = time.perf_counter()
    payloads = [row.to_dict() for _, row in rows.iterrows()]
    with ProcessPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(_reference_worker, row, sigma_p, sigma_h): row["sample_id"] for row in payloads}
        for index, future in enumerate(as_completed(futures), start=1):
            result, audit = future.result()
            results.append(result)
            audits.extend(audit)
            if index % 25 == 0 or index == len(futures):
                valid = sum(bool(item.get("gradient_valid")) for item in results)
                print(f"reference={index}/{len(futures)} gradient_valid={valid} elapsed_s={time.perf_counter()-started:.1f}", flush=True)
    return pd.DataFrame(results), pd.DataFrame(audits)


def training_domain(row: pd.Series, minimum: np.ndarray, maximum: np.ndarray) -> bool:
    features = np.asarray([
        row["P0_Pa"], row["h0_J_kg"], row["D_m"], row["L_m"] / row["D_m"],
        row["K_entry"], row["epsilon_m"] / row["D_m"],
    ], dtype=float)
    return bool(np.all(features >= minimum) and np.all(features <= maximum))


def add_errors(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    result["Gc_value_abs_rel_error"] = (result["Gc_MLP"] - result["Gc_ref"]).abs() / result["Gc_ref"]
    result["Pc_value_abs_rel_error"] = (result["Pc_MLP"] - result["Pc_ref"]).abs() / result["Pc_ref"]
    normalized_columns = [f"Jn{r}{c}" for r in (1, 2) for c in (1, 2)]
    for name in normalized_columns:
        result[f"{name}_absolute_error"] = (result[f"{name}_MLP"] - result[f"{name}_ref"]).abs()
        significant = result[f"{name}_ref"].abs() >= COMPONENT_SIGNIFICANCE_FLOOR
        result[f"{name}_significant"] = significant
        result[f"{name}_sign_mismatch"] = significant & (
            np.sign(result[f"{name}_MLP"]) != np.sign(result[f"{name}_ref"])
        )
    ref = result[[f"{name}_ref" for name in normalized_columns]].to_numpy(float)
    mlp = result[[f"{name}_MLP" for name in normalized_columns]].to_numpy(float)
    result["normalized_jacobian_absolute_frobenius_error"] = np.linalg.norm(mlp - ref, axis=1)
    result["normalized_jacobian_reference_frobenius"] = np.linalg.norm(ref, axis=1)
    result["normalized_jacobian_scaled_frobenius_error"] = (
        result["normalized_jacobian_absolute_frobenius_error"]
        / np.maximum(result["normalized_jacobian_reference_frobenius"], FROBENIUS_FLOOR)
    )
    return result


def q(values: pd.Series, probability: float) -> float:
    return float(values.dropna().quantile(probability)) if values.notna().any() else math.nan


def summarize_regions(valid: pd.DataFrame) -> pd.DataFrame:
    rows = []
    group_specs: list[tuple[str, pd.Series]] = [(name, valid["data_source"].eq(name)) for name in sorted(valid["data_source"].unique())]
    group_specs += [
        ("P0_5_8MPa", valid["P0_Pa"].between(5e6, 8e6, inclusive="left")),
        ("P0_8_12MPa", valid["P0_Pa"].between(8e6, 12e6, inclusive="left")),
        ("P0_12_16p05MPa", valid["P0_Pa"].between(12e6, 16.05e6, inclusive="both")),
        ("SUBCOOL_0_2K", valid["DeltaT_sub_K"].between(0, 2, inclusive="both")),
        ("SUBCOOL_2_10K", valid["DeltaT_sub_K"].between(2, 10, inclusive="right")),
        ("SUBCOOL_10_40K", valid["DeltaT_sub_K"].between(10, 40, inclusive="right")),
        ("SUBCOOL_40_70K", valid["DeltaT_sub_K"].between(40, 70, inclusive="right")),
    ]
    for name, mask in group_specs:
        part = valid[mask]
        if part.empty:
            continue
        rows.append({
            "region": name, "count": len(part),
            "Gc_MAPE_percent": 100 * part["Gc_value_abs_rel_error"].mean(),
            "Pc_MAPE_percent": 100 * part["Pc_value_abs_rel_error"].mean(),
            "J_scaled_frobenius_P50": q(part["normalized_jacobian_scaled_frobenius_error"], 0.50),
            "J_scaled_frobenius_P90": q(part["normalized_jacobian_scaled_frobenius_error"], 0.90),
            "J_scaled_frobenius_P95": q(part["normalized_jacobian_scaled_frobenius_error"], 0.95),
            "J_scaled_frobenius_max": float(part["normalized_jacobian_scaled_frobenius_error"].max()),
            **{f"{name2}_absolute_error_P90": q(part[f"{name2}_absolute_error"], 0.90)
               for name2 in ("Jn11", "Jn12", "Jn21", "Jn22")},
        })
    return pd.DataFrame(rows)


def make_figures(all_rows: pd.DataFrame, valid: pd.DataFrame, audit: pd.DataFrame) -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(11, 5))
    for ax, output in zip(axes, ("Gc", "Pc")):
        ax.scatter(valid[f"{output}_ref"], valid[f"{output}_MLP"], s=9, alpha=0.55)
        low = min(valid[f"{output}_ref"].min(), valid[f"{output}_MLP"].min())
        high = max(valid[f"{output}_ref"].max(), valid[f"{output}_MLP"].max())
        ax.plot([low, high], [low, high], "k--", lw=1)
        ax.set(xlabel=f"{output} H1", ylabel=f"{output} MLP", title=f"{output}: frozen MLP vs H1")
        ax.grid(alpha=0.25)
    fig.tight_layout(); fig.savefig(FIGURES / "01_value_parity.png", dpi=180); plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(11, 9))
    for ax, name in zip(axes.flat, ("Jn11", "Jn12", "Jn21", "Jn22")):
        ax.scatter(valid[f"{name}_ref"], valid[f"{name}_MLP"], s=9, alpha=0.55)
        low = min(valid[f"{name}_ref"].min(), valid[f"{name}_MLP"].min())
        high = max(valid[f"{name}_ref"].max(), valid[f"{name}_MLP"].max())
        ax.plot([low, high], [low, high], "k--", lw=1)
        ax.set(xlabel="H1", ylabel="MLP", title=name); ax.grid(alpha=0.25)
    fig.tight_layout(); fig.savefig(FIGURES / "02_normalized_derivative_parity.png", dpi=180); plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(11, 8))
    for ax, name in zip(axes.flat, ("Jn11", "Jn12", "Jn21", "Jn22")):
        ax.hist(valid[f"{name}_absolute_error"], bins=35, alpha=0.8)
        ax.set(xlabel="absolute error", ylabel="count", title=name); ax.grid(alpha=0.2)
    fig.tight_layout(); fig.savefig(FIGURES / "03_derivative_error_distributions.png", dpi=180); plt.close(fig)

    variables = (("P0_Pa", 1e-6, "P0 (MPa)"), ("DeltaT_sub_K", 1, "subcooling (K)"),
                 ("L_over_D", 1, "L/D"), ("epsilon_over_D", 1, "epsilon/D"))
    fig, axes = plt.subplots(2, 2, figsize=(12, 8))
    for ax, (column, scale, label) in zip(axes.flat, variables):
        ax.scatter(valid[column] * scale, valid["normalized_jacobian_scaled_frobenius_error"], s=10, alpha=0.55)
        ax.set(xlabel=label, ylabel="scaled Frobenius error"); ax.grid(alpha=0.25)
    fig.tight_layout(); fig.savefig(FIGURES / "04_derivative_error_vs_inputs.png", dpi=180); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 5))
    value_error = np.maximum(valid["Gc_value_abs_rel_error"], valid["Pc_value_abs_rel_error"])
    ax.scatter(100 * value_error, valid["normalized_jacobian_scaled_frobenius_error"], s=11, alpha=0.6)
    ax.set(xlabel="max value relative error (%)", ylabel="scaled Jacobian Frobenius error",
           title="Value accuracy vs derivative accuracy"); ax.grid(alpha=0.25)
    fig.tight_layout(); fig.savefig(FIGURES / "05_value_error_vs_derivative_error.png", dpi=180); plt.close(fig)

    successful = audit[audit["status"].eq("OK")].copy()
    if not successful.empty:
        sample_ids = valid.nlargest(8, "normalized_jacobian_scaled_frobenius_error")["sample_id"]
        subset = successful[successful["sample_id"].isin(sample_ids)]
        fig, axes = plt.subplots(1, 2, figsize=(12, 5))
        for sample_id, group in subset.groupby("sample_id"):
            p = group[group["variable"].eq("P0_Pa")].sort_values("normalized_step")
            h = group[group["variable"].eq("h0_J_kg")].sort_values("normalized_step")
            axes[0].plot(p["normalized_step"], p["dGc"], marker="o", ms=3, label=str(sample_id))
            axes[1].plot(h["normalized_step"], h["dPc"], marker="o", ms=3, label=str(sample_id))
        for ax in axes:
            ax.set_xscale("log"); ax.invert_xaxis(); ax.grid(alpha=0.25)
        axes[0].set(xlabel="normalized P step", ylabel="dGc/dP")
        axes[1].set(xlabel="normalized h step", ylabel="dPc/dh")
        axes[1].legend(fontsize=6, ncol=2)
        fig.tight_layout(); fig.savefig(FIGURES / "06_reference_step_convergence.png", dpi=180); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    invalid = all_rows[~all_rows["gradient_valid"].fillna(False)]
    invalid["data_source"].value_counts().plot(kind="bar", ax=axes[0], title="Invalid gradients by source")
    all_rows["in_training_domain"].value_counts().plot(kind="bar", ax=axes[1], title="Training-domain status")
    for ax in axes: ax.grid(axis="y", alpha=0.25)
    fig.tight_layout(); fig.savefig(FIGURES / "07_invalid_and_ood_distribution.png", dpi=180); plt.close(fig)


def write_reports(frame: pd.DataFrame, valid: pd.DataFrame, regions: pd.DataFrame,
                  audit: pd.DataFrame, autograd_audit: pd.DataFrame) -> None:
    predictions = pd.read_csv(H1 / "models" / "evaluation_predictions.csv")
    metrics = json.loads((H1 / "models" / "training_metrics.json").read_text(encoding="utf-8"))
    test_predictions = predictions[predictions["dataset"].eq("test")]
    lines = [
        "# 00 现有模型审计", "",
        f"- 冻结模型：`{metrics['model_version']}`",
        "- 参考模型：`H1_HENRY1970_STRICT_SMOOTH_DARCY_V1_20261018`",
        "- 工程输入：`[P0,h0,D,L,K,epsilon]`；网络特征：`[P0,h0,D,L/D,K,epsilon/D]`。",
        "- 网络：`6-64-64-2`，Tanh，4738参数。",
        "- 输出变换：`log(Gc)` 与 `logit(Pc/P0)`；输入和变换后输出仅用训练集拟合 StandardScaler。",
        "- 数据拆分：8400/1800/1800；模型只由验证集选择，测试集和专项留出集未参与模型选择。",
        "- 适用域：5–16.05 MPa、饱和液体边界及0–70 K过冷液体、D=0.0508–0.1524 m、L=0.1–0.3 m、K=0–2、epsilon=0–100 μm。上游两相不在适用域。",
        "- 参考求根：Brent；扫描所有物理根并选择最高喉部压力根；本数据库无多根点。",
        "- Modelica：纯代数Modelica函数，不是外部Python函数。",
        "", "## 冻结测试集函数值误差", "",
        "| 输出 | MAPE (%) | P90 (%) | P95 (%) | 最大 (%) |", "|---|---:|---:|---:|---:|",
    ]
    for output in ("Gc", "Pc"):
        rel = test_predictions[f"{output}_absolute_relative_error"]
        reported = metrics["evaluation"]["test"][output]
        lines.append(f"| {output} | {100*rel.mean():.6g} | {100*rel.quantile(.9):.6g} | {reported['p95_percent']:.6g} | {100*rel.max():.6g} |")
    lines += ["", "## 专项分区", "", "| 分区 | Gc MAPE (%) | Pc MAPE (%) |", "|---|---:|---:|"]
    for name, item in metrics["evaluation"].items():
        lines.append(f"| {name} | {item['Gc']['mape_percent']:.6g} | {item['Pc']['mape_percent']:.6g} |")
    (WORK / "00_existing_model_audit.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    convergence = frame["gradient_convergence_relative"].dropna()
    invalid = frame[~frame["gradient_valid"].fillna(False)]
    auto_cols = [column for column in autograd_audit if column.endswith("relative_difference")]
    max_auto = float(autograd_audit[auto_cols].to_numpy(float).max())
    ref_lines = [
        "# 01 H1参考导数可靠性检查", "",
        "完整隐函数微分未采用：冻结残差链包含IF97分段物性、内部饱和熵数值导数、Colebrook迭代和Brent选根；在不修改参考求解器的约束下，重写整条可微链的风险高于多尺度差分。",
        "", "采用标准化坐标中心差分，步长为：`0.03, 0.01, 0.003, 0.001, 0.0003`。每个方向固定另一工程状态量；至少三个最细有效尺度、单根、同一入口分支且物理残差通过，才允许进入精度统计。",
        "",
        f"- 诊断点：{len(frame)}",
        f"- 参考梯度有效：{len(valid)} ({100*len(valid)/len(frame):.2f}%)",
        f"- 无效：{len(invalid)}",
        f"- 步长收敛指标P50/P90/P95/max：{q(convergence,.5):.6g} / {q(convergence,.9):.6g} / {q(convergence,.95):.6g} / {float(convergence.max()):.6g}",
        f"- MLP autograd与其自身有限差分最大相对差：{max_auto:.6g}",
        "", "## 无效原因", "",
    ]
    for reason, count in invalid["gradient_failure_reason"].fillna("UNKNOWN").value_counts().items():
        ref_lines.append(f"- `{reason}`: {count}")
    (WORK / "01_reference_derivative_validation.md").write_text("\n".join(ref_lines) + "\n", encoding="utf-8")


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(exist_ok=True)
    TESTS.mkdir(exist_ok=True)
    mlp = FrozenMLP()
    selected = select_diagnostic_set()
    selected.to_csv(TESTS / "diagnostic_selection_500.csv", index=False)
    autograd_rows = selected.sample(25, random_state=SEED)
    autograd_audit = mlp.finite_difference_audit(autograd_rows)
    autograd_audit.to_csv(TESTS / "mlp_autograd_fd_audit.csv", index=False)

    reference, step_audit = run_reference(selected, float(mlp.x_scale[0]), float(mlp.x_scale[1]))
    step_audit.to_csv(TESTS / "reference_step_convergence.csv", index=False)
    base_columns = [
        "sample_id", "data_source", "P0_Pa", "h0_J_kg", "D_m", "L_m", "K_entry", "epsilon_m",
        "DeltaT_sub_K", "L_over_D", "epsilon_over_D", "Gc_H1970_HYD", "Pc_H1970_HYD",
    ]
    combined = selected[base_columns].merge(reference, on=["sample_id", "data_source"], how="left", validate="one_to_one")
    mlp_rows = pd.DataFrame([{"sample_id": row["sample_id"], **mlp.calculate(row.to_dict())} for _, row in selected.iterrows()])
    combined = combined.merge(mlp_rows, on="sample_id", how="left", validate="one_to_one")
    input_minimum = np.asarray([5e6, 837002.4707498745, .0508, .7477449217412193, 0, 0])
    input_maximum = np.asarray([16.05e6, 1649774.05275605, .1524, 5.16838821709027, 2, .0017849165834723])
    combined["in_training_domain"] = combined.apply(training_domain, axis=1, args=(input_minimum, input_maximum))
    combined["state_valid"] = combined["state_valid"].fillna(False)
    valid_mask = combined["gradient_valid"].fillna(False) & combined["state_valid"]
    valid = add_errors(combined[valid_mask].copy())
    invalid = combined[~valid_mask].copy()
    all_rows = pd.concat([valid, invalid], ignore_index=True, sort=False).sort_values("sample_id")
    all_rows.to_csv(WORK / "02_mlp_derivative_metrics.csv", index=False)
    regions = summarize_regions(valid)
    regions.to_csv(WORK / "03_derivative_error_by_region.csv", index=False)
    make_figures(all_rows, valid, step_audit)
    write_reports(all_rows, valid, regions, step_audit, autograd_audit)
    summary = {
        "samples": len(all_rows), "gradient_valid": len(valid),
        "value": {
            "Gc_MAPE_percent": 100 * float(valid["Gc_value_abs_rel_error"].mean()),
            "Pc_MAPE_percent": 100 * float(valid["Pc_value_abs_rel_error"].mean()),
        },
        "jacobian": {
            "scaled_frobenius_P50": q(valid["normalized_jacobian_scaled_frobenius_error"], .50),
            "scaled_frobenius_P90": q(valid["normalized_jacobian_scaled_frobenius_error"], .90),
            "scaled_frobenius_P95": q(valid["normalized_jacobian_scaled_frobenius_error"], .95),
            "scaled_frobenius_max": float(valid["normalized_jacobian_scaled_frobenius_error"].max()),
        },
    }
    (WORK / "phase1_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
