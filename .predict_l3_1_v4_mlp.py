from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch import nn


MLP = Path(r"D:\TRANSFORM_Codex\HF\p_tau_decide\MLP")
sys.path.insert(0, str(MLP / "training"))
from surrogate_common import inputs, inverse_targets


EXPERIMENTS = Path(r"D:\TRANSFORM_Codex\HF\paper_need\data\critical_flow_experimental_database.csv")
CHECKPOINT = MLP / "training" / "baseline_v4_knn12_inlet_12000" / "models" / "baseline_a.pt"
OUTPUT_DIR = MLP / "training" / "baseline_v4_knn12_inlet_12000" / "models"


def main():
    data = pd.read_csv(EXPERIMENTS, low_memory=False)
    frame = data[data.source.eq("LOFT_L3_1_FORMAL21")].copy().reset_index(drop=True)
    if len(frame) != 21 or not frame.run_id.astype(str).str.match(r"^L3-1_t\d+s$").all():
        raise ValueError(f"expected 21 formal L3-1 rows, got {len(frame)}")
    frame = frame.rename(columns={"h0_Jkg": "h0_J_kg"})

    checkpoint = torch.load(CHECKPOINT, map_location="cpu", weights_only=False)
    model = nn.Sequential(
        nn.Linear(6, 64), nn.Tanh(),
        nn.Linear(64, 64), nn.Tanh(),
        nn.Linear(64, 2),
    )
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()

    raw_x = inputs(frame)
    x_scaled = (raw_x - np.asarray(checkpoint["input_scaler_mean"])) / np.asarray(
        checkpoint["input_scaler_scale"]
    )
    with torch.no_grad():
        y_scaled = model(torch.as_tensor(x_scaled, dtype=torch.float32)).numpy()
    y_transformed = y_scaled * np.asarray(checkpoint["target_scaler_scale"]) + np.asarray(
        checkpoint["target_scaler_mean"]
    )
    predicted = inverse_targets(y_transformed, frame.P0_Pa.to_numpy(float))

    experimental = frame.G_exp_kgm2s.to_numpy(float)
    gc_error = predicted[:, 0] - experimental
    gc_ape = np.abs(gc_error) / experimental * 100.0
    result = pd.DataFrame({
        "run_id": frame.run_id,
        "P0_Pa": frame.P0_Pa,
        "T0_K": frame.T0_K,
        "h0_J_kg": frame.h0_J_kg,
        "subcooling_K": frame.subcooling_K,
        "D_m": frame.D_m,
        "L_m": frame.L_m,
        "K_entry": frame.K_entry,
        "epsilon_m": frame.epsilon_m,
        "Gc_exp_kg_m2_s": experimental,
        "Gc_pred_kg_m2_s": predicted[:, 0],
        "Gc_error_pred_minus_exp_kg_m2_s": gc_error,
        "Gc_absolute_percentage_error": gc_ape,
        "Pc_pred_Pa": predicted[:, 1],
        "Pc_exp_Pa": frame.Pc_exp_Pa,
    })
    output = OUTPUT_DIR / "l3_1_predictions_v4.csv"
    result.to_csv(output, index=False, encoding="utf-8-sig")
    summary = {
        "model_version": checkpoint["model_version"],
        "checkpoint": str(CHECKPOINT),
        "experimental_source": str(EXPERIMENTS),
        "points": len(result),
        "input_features": checkpoint["features"],
        "outputs": checkpoint["outputs"],
        "Gc_metrics": {
            "MAPE_percent": float(gc_ape.mean()),
            "median_absolute_percentage_error_percent": float(np.median(gc_ape)),
            "P95_absolute_percentage_error_percent": float(np.quantile(gc_ape, 0.95)),
            "max_absolute_percentage_error_percent": float(gc_ape.max()),
            "mean_bias_kg_m2_s": float(gc_error.mean()),
        },
        "Pc_experimental_values_available": bool(frame.Pc_exp_Pa.notna().any()),
        "prediction_csv": str(output),
    }
    summary_path = OUTPUT_DIR / "l3_1_prediction_summary_v4.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(result[["run_id", "Gc_exp_kg_m2_s", "Gc_pred_kg_m2_s", "Gc_absolute_percentage_error", "Pc_pred_Pa"]].to_string(index=False))


if __name__ == "__main__":
    main()
