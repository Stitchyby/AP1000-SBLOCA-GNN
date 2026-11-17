"""Parent-case sequence dataset for A2 using the frozen V0 windows and scalers."""

from __future__ import annotations

import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import Dataset


V1_ROOT = Path(__file__).resolve().parents[1]
V0_ROOT = V1_ROOT.parent / "GNN_V0"
V0_SCRIPT_ROOT = V0_ROOT / "scripts"
if str(V0_SCRIPT_ROOT) not in sys.path:
    sys.path.insert(0, str(V0_SCRIPT_ROOT))

from normalization_utils import apply_node_zscore, load_scaler  # noqa: E402


WINDOW_ROOT = V0_ROOT / "data" / "windows"
NORMALIZATION_ROOT = V0_ROOT / "data" / "normalization"
TIME_NORMALIZATION_SECONDS = 2000.0


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class A2CaseSequenceDataset(Dataset):
    ROLE_KEYS = {
        "train": "train_case_ids",
        "val": "validation_case_ids",
        "test": "test_case_ids",
    }

    def __init__(self, scaler_id: str = "fixed_split", role: str = "train", preload_cases: bool = True) -> None:
        if role not in {*self.ROLE_KEYS, "all"}:
            raise ValueError("role must be train, val, test, or all")
        self.scaler = load_scaler(NORMALIZATION_ROOT / f"{scaler_id}_scaler.json")
        if self.scaler["scaler_id"] != scaler_id:
            raise ValueError("Scaler ID does not match its filename")
        allowed_cases = (
            set(self.scaler["train_case_ids"])
            | set(self.scaler["validation_case_ids"])
            | set(self.scaler["test_case_ids"])
            if role == "all"
            else set(self.scaler[self.ROLE_KEYS[role]])
        )
        grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
        for row in read_csv(WINDOW_ROOT / "window_index.csv"):
            if row["parent_case_id"] in allowed_cases:
                grouped[row["parent_case_id"]].append(row)
        self.case_ids = sorted(grouped)
        self.rows_by_case: dict[str, list[dict[str, str]]] = {}
        for case_id in self.case_ids:
            rows = sorted(grouped[case_id], key=lambda row: int(row["case_window_index"]))
            labels = {int(row["label_id"]) for row in rows}
            classes = {row["class_name"] for row in rows}
            if len(labels) != 1 or len(classes) != 1:
                raise ValueError(f"{case_id}: inconsistent labels within parent case")
            if [int(row["case_window_index"]) for row in rows] != list(range(len(rows))):
                raise ValueError(f"{case_id}: window sequence is not contiguous and ordered")
            self.rows_by_case[case_id] = rows
        if set(self.case_ids) != allowed_cases:
            missing = sorted(allowed_cases - set(self.case_ids))
            raise ValueError(f"Missing parent cases in window index: {missing}")

        self._preloaded: dict[str, np.ndarray] = {}
        if preload_cases:
            for case_id in self.case_ids:
                with np.load(WINDOW_ROOT / "cases" / f"{case_id}.npz", allow_pickle=False) as archive:
                    self._preloaded[case_id] = apply_node_zscore(archive["x_raw"], self.scaler)

    def __len__(self) -> int:
        return len(self.case_ids)

    def __getitem__(self, index: int) -> dict:
        case_id = self.case_ids[index]
        rows = self.rows_by_case[case_id]
        array_rows = np.asarray([int(row["array_row"]) for row in rows], dtype=np.int64)
        if case_id in self._preloaded:
            x = self._preloaded[case_id][array_rows]
        else:
            with np.load(WINDOW_ROOT / "cases" / f"{case_id}.npz", allow_pickle=False) as archive:
                x = apply_node_zscore(archive["x_raw"], self.scaler)[array_rows]
        tau_start_s = np.asarray(
            [float(row["source_start_s"]) - float(row["event_time_exact_s"]) for row in rows],
            dtype=np.float32,
        )
        tau_end_s = np.asarray(
            [float(row["source_end_s"]) - float(row["event_time_exact_s"]) for row in rows],
            dtype=np.float32,
        )
        if not np.all(np.diff(tau_end_s) > 0):
            raise ValueError(f"{case_id}: relative end times are not strictly increasing")
        return {
            "x": torch.from_numpy(np.asarray(x, dtype=np.float32)),
            "tau_start_s": torch.from_numpy(tau_start_s),
            "tau_end_s": torch.from_numpy(tau_end_s),
            "tau_normalized": torch.from_numpy(tau_end_s / TIME_NORMALIZATION_SECONDS),
            "mask": torch.ones(len(rows), dtype=torch.bool),
            "y": torch.tensor(int(rows[0]["label_id"]), dtype=torch.long),
            "parent_case_id": case_id,
            "class_name": rows[0]["class_name"],
            "window_ids": [row["window_id"] for row in rows],
        }


def collate_a2_cases(samples: list[dict]) -> dict:
    max_length = max(sample["x"].shape[0] for sample in samples)
    batch_size = len(samples)
    x = torch.zeros(batch_size, max_length, 12, 121, dtype=torch.float32)
    tau_start_s = torch.zeros(batch_size, max_length, dtype=torch.float32)
    tau_end_s = torch.zeros(batch_size, max_length, dtype=torch.float32)
    tau_normalized = torch.zeros(batch_size, max_length, dtype=torch.float32)
    mask = torch.zeros(batch_size, max_length, dtype=torch.bool)
    for i, sample in enumerate(samples):
        length = sample["x"].shape[0]
        x[i, :length] = sample["x"]
        tau_start_s[i, :length] = sample["tau_start_s"]
        tau_end_s[i, :length] = sample["tau_end_s"]
        tau_normalized[i, :length] = sample["tau_normalized"]
        mask[i, :length] = True
    return {
        "x": x,
        "tau_start_s": tau_start_s,
        "tau_end_s": tau_end_s,
        "tau_normalized": tau_normalized,
        "mask": mask,
        "y": torch.stack([sample["y"] for sample in samples]),
        "parent_case_ids": [sample["parent_case_id"] for sample in samples],
        "class_names": [sample["class_name"] for sample in samples],
        "window_ids": [sample["window_ids"] for sample in samples],
        "sequence_lengths": [sample["x"].shape[0] for sample in samples],
    }
