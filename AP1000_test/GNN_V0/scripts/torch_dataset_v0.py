"""PyTorch wrapper for the leakage-safe V0 window loader."""

from __future__ import annotations

import torch
from torch.utils.data import Dataset
import numpy as np

from candidate_graph_loader import WINDOW_ROOT, V0CandidateGraphDataset
from normalization_utils import apply_node_zscore


class V0TorchWindowDataset(Dataset):
    def __init__(
        self,
        scaler_id: str = "fixed_split",
        role: str = "train",
        preload_cases: bool = True,
    ) -> None:
        self.source = V0CandidateGraphDataset(
            scaler_id=scaler_id,
            role=role,
            include_candidates=False,
        )
        self._preloaded: dict[str, np.ndarray] = {}
        if preload_cases:
            case_ids = sorted({row["parent_case_id"] for row in self.source.rows})
            for case_id in case_ids:
                with np.load(WINDOW_ROOT / "cases" / f"{case_id}.npz", allow_pickle=False) as archive:
                    self._preloaded[case_id] = apply_node_zscore(
                        archive["x_raw"], self.source.scaler
                    )

    def __len__(self) -> int:
        return len(self.source)

    def __getitem__(self, index: int) -> dict:
        row = self.source.rows[index]
        if self._preloaded:
            x_full = self._preloaded[row["parent_case_id"]][int(row["array_row"])]
        else:
            x_full = self.source[index]["x_full"]
        return {
            "x": torch.from_numpy(x_full),
            "y": torch.tensor(int(row["label_id"]), dtype=torch.long),
            "window_id": row["window_id"],
            "parent_case_id": row["parent_case_id"],
            "class_name": row["class_name"],
        }


def collate_v0(samples: list[dict]) -> dict:
    return {
        "x": torch.stack([sample["x"] for sample in samples], dim=0),
        "y": torch.stack([sample["y"] for sample in samples], dim=0),
        "window_ids": [sample["window_id"] for sample in samples],
        "parent_case_ids": [sample["parent_case_id"] for sample in samples],
        "class_names": [sample["class_name"] for sample in samples],
    }
