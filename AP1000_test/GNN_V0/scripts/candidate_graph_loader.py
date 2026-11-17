"""On-demand V0 loader: one normalized window is sliced through all six graphs."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import numpy as np

from normalization_utils import apply_node_zscore, load_scaler


GNN_ROOT = Path(__file__).resolve().parents[1]
WINDOW_ROOT = GNN_ROOT / "data" / "windows"
GRAPH_TENSOR_ROOT = GNN_ROOT / "data" / "graph_tensors"
NORMALIZATION_ROOT = GNN_ROOT / "data" / "normalization"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


class V0CandidateGraphDataset:
    """Framework-neutral dataset suitable for later wrapping by PyTorch Dataset."""

    ROLE_KEYS = {
        "train": "train_case_ids",
        "val": "validation_case_ids",
        "test": "test_case_ids",
    }

    def __init__(
        self,
        scaler_id: str = "fixed_split",
        role: str = "train",
        include_candidates: bool = True,
    ) -> None:
        if role not in {*self.ROLE_KEYS, "all"}:
            raise ValueError("role must be train, val, test, or all")
        self.scaler = load_scaler(NORMALIZATION_ROOT / f"{scaler_id}_scaler.json")
        self.include_candidates = include_candidates
        if self.scaler["scaler_id"] != scaler_id:
            raise ValueError("Scaler ID does not match its filename")
        allowed_cases = (
            set(self.scaler["train_case_ids"])
            | set(self.scaler["validation_case_ids"])
            | set(self.scaler["test_case_ids"])
            if role == "all"
            else set(self.scaler[self.ROLE_KEYS[role]])
        )
        self.rows = [
            row for row in read_csv(WINDOW_ROOT / "window_index.csv")
            if row["parent_case_id"] in allowed_cases
        ]
        self.registry = json.loads(
            (GRAPH_TENSOR_ROOT / "graph_tensor_registry.json").read_text(encoding="utf-8")
        )
        self.graph_specs = []
        for graph in self.registry["graphs"]:
            with np.load(GRAPH_TENSOR_ROOT / graph["spec_file"], allow_pickle=False) as archive:
                self.graph_specs.append({name: archive[name].copy() for name in archive.files})
        self._cached_case_id: str | None = None
        self._cached_x_raw: np.ndarray | None = None

    def __len__(self) -> int:
        return len(self.rows)

    def _case_array(self, case_id: str) -> np.ndarray:
        if case_id != self._cached_case_id:
            with np.load(WINDOW_ROOT / "cases" / f"{case_id}.npz", allow_pickle=False) as archive:
                self._cached_x_raw = archive["x_raw"].copy()
            self._cached_case_id = case_id
        assert self._cached_x_raw is not None
        return self._cached_x_raw

    def __getitem__(self, index: int) -> dict:
        row = self.rows[index]
        raw = self._case_array(row["parent_case_id"])[int(row["array_row"])]
        full_scaled = apply_node_zscore(raw[None, :, :], self.scaler)[0]
        candidates = []
        if self.include_candidates:
            for spec in self.graph_specs:
                candidates.append(
                    {
                        "candidate_fault": str(spec["candidate_fault"]),
                        "candidate_index": int(spec["candidate_index"]),
                        "x_dynamic": full_scaled[spec["global_dynamic_indices"]].copy(),
                        "global_dynamic_indices": spec["global_dynamic_indices"],
                        "edge_index": spec["edge_index"],
                        "edge_type_ids": spec["edge_type_ids"],
                        "is_root_edge": spec["is_root_edge"],
                        "root_local_index": int(spec["root_local_index"]),
                    }
                )
        return {
            "window_id": row["window_id"],
            "parent_case_id": row["parent_case_id"],
            "class_name": row["class_name"],
            "label_id": int(row["label_id"]),
            "scaler_id": self.scaler["scaler_id"],
            "x_full": full_scaled.copy(),
            "candidates": candidates,
        }

    def load_batch(self, indices: list[int]) -> dict:
        samples = [self[index] for index in indices]
        return {
            "window_ids": [sample["window_id"] for sample in samples],
            "parent_case_ids": [sample["parent_case_id"] for sample in samples],
            "labels": np.asarray([sample["label_id"] for sample in samples], dtype=np.int64),
            "x_full": np.stack([sample["x_full"] for sample in samples], axis=0),
            "candidate_batches": {
                candidate: np.stack(
                    [
                        next(item for item in sample["candidates"] if item["candidate_fault"] == candidate)["x_dynamic"]
                        for sample in samples
                    ],
                    axis=0,
                )
                for candidate in self.registry["candidate_order"]
            } if self.include_candidates else {},
        }
