"""Export the selected lambda=0.01 model as a pure-Modelica package."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(r"D:\TRANSFORM_Codex\HF\H1970_HYD_MLP")
CHECKPOINT = ROOT / "models" / "mlp_h1_derivative_lambda_0p01.pt"
OUTPUT = ROOT / "modelica" / "H1970_HYD_MLP_B1"
PACKAGE = "H1970_HYD_MLP_B1"


def main():
    spec = importlib.util.spec_from_file_location("h1_export", SOURCE / "export_mlp_to_modelica.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.CHECKPOINT = CHECKPOINT
    module.OUTPUT_ROOT = OUTPUT
    module.PACKAGE_NAME = PACKAGE
    checkpoint = torch.load(CHECKPOINT, map_location="cpu", weights_only=True)
    parameters = module.numpy_parameters(checkpoint)
    train = pd.read_csv(SOURCE / "data/core_v1/train.csv", low_memory=False)
    generated = module.write_package(checkpoint, parameters, train)

    component_source = Path(r"D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\H1970_HYD_MLP\AdaptiveH1Break.mo")
    component = component_source.read_text(encoding="utf-8").replace(
        "within TRANSFORM.AP1000_test.H1970_HYD_MLP;", f"within {PACKAGE};", 1
    )
    component_path = OUTPUT / "AdaptiveH1Break.mo"
    component_path.write_text(component, encoding="utf-8", newline="\n")
    (OUTPUT / "package.order").write_text("Data\npredict\nAdaptiveH1Break\nExamples\n", encoding="utf-8", newline="\n")
    generated.append(component_path)

    test = pd.read_csv(SOURCE / "data/core_v1/test.csv", low_memory=False)
    features = test.loc[:, checkpoint["features"]].to_numpy(float)
    exported = module.exported_predict(features, test["P0_Pa"].to_numpy(float), parameters)
    state = checkpoint["model_state_dict"]
    x = (features - np.asarray(checkpoint["input_scaler_mean"])) / np.asarray(checkpoint["input_scaler_scale"])
    h1 = np.tanh(x @ state["0.weight"].numpy().T + state["0.bias"].numpy())
    h2 = np.tanh(h1 @ state["2.weight"].numpy().T + state["2.bias"].numpy())
    scaled = h2 @ state["4.weight"].numpy().T + state["4.bias"].numpy()
    transformed = scaled * np.asarray(checkpoint["target_scaler_scale"]) + np.asarray(checkpoint["target_scaler_mean"])
    direct = np.column_stack((np.exp(transformed[:, 0]), test["P0_Pa"].to_numpy(float)/(1+np.exp(-transformed[:, 1]))))
    relative = np.abs(exported-direct)/direct
    manifest = {
        "package": PACKAGE, "model_version": checkpoint["model_version"],
        "checkpoint_sha256": module.sha256(CHECKPOINT),
        "test_points": len(test), "max_python_export_relative_difference": float(relative.max()),
        "generated_files": [str(path.relative_to(ROOT)).replace("\\", "/") for path in generated],
    }
    (ROOT / "modelica/export_manifest_b1.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
