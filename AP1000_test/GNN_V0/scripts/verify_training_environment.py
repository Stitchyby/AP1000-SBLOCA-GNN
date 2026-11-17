"""Verify the V0 training environment, including a CUDA PyG backward pass."""

from __future__ import annotations

import importlib.metadata
import json
import platform
import sys
from pathlib import Path

import matplotlib
import networkx
import numpy
import pandas
import psutil
import scipy
import seaborn
import sklearn
import torch
import torch_geometric
import tqdm
import yaml
from torch.utils.tensorboard import SummaryWriter
from torch_geometric.nn import GCNConv


GNN_ROOT = Path(__file__).resolve().parents[1]
OUTPUT_ROOT = GNN_ROOT / "data" / "environment"


def main() -> None:
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available in the configured virtual environment")
    device = torch.device("cuda:0")
    x = torch.randn(6, 8, device=device, requires_grad=True)
    edge_index = torch.tensor(
        [[0, 1, 2, 3, 4, 5, 0, 2], [1, 2, 3, 4, 5, 0, 2, 4]],
        dtype=torch.long,
        device=device,
    )
    layer = GCNConv(8, 4).to(device)
    output = layer(x, edge_index)
    loss = output.square().mean()
    loss.backward()
    torch.cuda.synchronize()
    if not torch.isfinite(output).all() or x.grad is None or not torch.isfinite(x.grad).all():
        raise RuntimeError("PyG CUDA forward/backward produced invalid values")

    packages = {
        "torch": torch.__version__,
        "torch_geometric": torch_geometric.__version__,
        "numpy": numpy.__version__,
        "scipy": scipy.__version__,
        "pandas": pandas.__version__,
        "scikit_learn": sklearn.__version__,
        "matplotlib": matplotlib.__version__,
        "seaborn": seaborn.__version__,
        "networkx": networkx.__version__,
        "tqdm": tqdm.__version__,
        "tensorboard": importlib.metadata.version("tensorboard"),
        "pyyaml": yaml.__version__,
        "psutil": psutil.__version__,
    }
    report = {
        "status": "PASS",
        "python_executable": sys.executable,
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "packages": packages,
        "cuda": {
            "available": True,
            "pytorch_cuda_runtime": torch.version.cuda,
            "device_name": torch.cuda.get_device_name(0),
            "compute_capability": list(torch.cuda.get_device_capability(0)),
            "device_count": torch.cuda.device_count(),
        },
        "pyg_gcnconv_cuda_forward": "PASS",
        "pyg_gcnconv_cuda_backward": "PASS",
        "test_output_shape": list(output.shape),
        "test_loss_finite": bool(torch.isfinite(loss).item()),
        "tensorboard_import": "PASS" if SummaryWriter is not None else "FAIL",
        "model_training_started": False,
    }
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    (OUTPUT_ROOT / "training_environment_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
