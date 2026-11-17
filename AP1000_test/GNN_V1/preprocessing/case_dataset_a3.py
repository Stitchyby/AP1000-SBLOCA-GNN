"""Causal 30/120/300 s parent-case sequences on the frozen A0-A2 folds."""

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

from normalization_utils import load_scaler  # noqa: E402


DATASET_ROOT = V1_ROOT.parent / "CMT_FaultDataset_6inch_Final"
WINDOW_INDEX = V0_ROOT / "data" / "windows" / "window_index.csv"
NORMALIZATION_ROOT = V0_ROOT / "data" / "normalization"
SCALES_SECONDS = (30, 120, 300)
SAMPLES_BY_SCALE = {30: 61, 120: 241, 300: 601}
SAMPLE_INTERVAL_SECONDS = 0.5
ANCHOR_STRIDE_SAMPLES = 20
TIME_NORMALIZATION_SECONDS = 2000.0


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class A3CausalMultiscaleCaseDataset(Dataset):
    ROLE_KEYS = {
        "train": "train_case_ids", "val": "validation_case_ids", "test": "test_case_ids",
    }

    def __init__(self, scaler_id: str = "fixed_split", role: str = "train", preload_cases: bool = False) -> None:
        if role not in {*self.ROLE_KEYS, "all"}:
            raise ValueError("role must be train, val, test, or all")
        self.scaler = load_scaler(NORMALIZATION_ROOT / f"{scaler_id}_scaler.json")
        allowed = (
            set(self.scaler["train_case_ids"]) | set(self.scaler["validation_case_ids"]) | set(self.scaler["test_case_ids"])
            if role == "all" else set(self.scaler[self.ROLE_KEYS[role]])
        )
        grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
        for row in read_csv(WINDOW_INDEX):
            if row["parent_case_id"] in allowed:
                grouped[row["parent_case_id"]].append(row)
        self.case_ids = sorted(grouped)
        if set(self.case_ids) != allowed:
            raise ValueError("A3 case membership does not match the frozen split")
        self.rows_by_case = {
            case_id: sorted(rows, key=lambda row: int(row["case_window_index"]))
            for case_id, rows in grouped.items()
        }
        self.variables = list(self.scaler["variables"])
        if len(self.variables) != 12:
            raise ValueError("A3 expects the same 12 observed variables as A0-A2")
        self._raw_cache: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        if preload_cases:
            for case_id in self.case_ids:
                self._raw_cache[case_id] = self.load_case_raw(case_id)

    def load_case_raw(self, case_id: str) -> tuple[np.ndarray, np.ndarray]:
        path = DATASET_ROOT / "data_csv" / f"{case_id}.csv"
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            header = next(csv.reader(stream))
        missing = [name for name in ["time", *self.variables] if name not in header]
        if missing:
            raise ValueError(f"{case_id}: raw CSV missing A3 inputs {missing}")
        usecols = [header.index("time"), *[header.index(name) for name in self.variables]]
        numeric = np.loadtxt(
            path, delimiter=",", skiprows=1, usecols=usecols,
            dtype=np.float32, encoding="utf-8-sig",
        )
        times = numeric[:, 0]
        signals = numeric[:, 1:].T
        if signals.shape[0] != 12 or not np.allclose(np.diff(times), SAMPLE_INTERVAL_SECONDS, atol=1e-6):
            raise ValueError(f"{case_id}: unexpected raw sample grid")
        return times, signals

    def __len__(self) -> int:
        return len(self.case_ids)

    def __getitem__(self, index: int) -> dict:
        case_id = self.case_ids[index]
        rows = self.rows_by_case[case_id]
        labels = {int(row["label_id"]) for row in rows}
        if len(labels) != 1:
            raise ValueError(f"{case_id}: inconsistent parent-case labels")
        times, signals = self._raw_cache.get(case_id, (None, None))
        if times is None or signals is None:
            times, signals = self.load_case_raw(case_id)
        event_time_exact_s = float(rows[0]["event_time_exact_s"])
        first_end = int(np.searchsorted(times, event_time_exact_s + 30.0, side="right") - 1)
        last_end = int(rows[-1]["source_end_index"])
        anchor_end_indices = np.arange(first_end, last_end + 1, ANCHOR_STRIDE_SAMPLES, dtype=np.int64)
        if (len(anchor_end_indices) != 197 or anchor_end_indices[-1] > last_end
                or anchor_end_indices[-1] + ANCHOR_STRIDE_SAMPLES <= last_end):
            raise ValueError(f"{case_id}: A3 expected 197 causal anchors")
        tau_end_s = times[anchor_end_indices] - event_time_exact_s
        mean = np.asarray(self.scaler["mean"], dtype=np.float32)[None, :, None]
        scale = np.asarray(self.scaler["scale"], dtype=np.float32)[None, :, None]
        x_by_scale: dict[int, torch.Tensor] = {}
        start_indices_by_scale: dict[int, torch.Tensor] = {}
        for seconds in SCALES_SECONDS:
            sample_count = SAMPLES_BY_SCALE[seconds]
            offsets = np.arange(-(sample_count - 1), 1, dtype=np.int64)
            indices = anchor_end_indices[:, None] + offsets[None, :]
            if indices.min() < 0 or not np.array_equal(indices[:, -1], anchor_end_indices):
                raise ValueError(f"{case_id}: non-causal or unavailable {seconds}s history")
            raw = signals[:, indices].transpose(1, 0, 2)
            x_by_scale[seconds] = torch.from_numpy(np.asarray((raw - mean) / scale, dtype=np.float32))
            start_indices_by_scale[seconds] = torch.from_numpy(indices[:, 0].copy())
        return {
            "x_by_scale": x_by_scale,
            "tau_end_s": torch.from_numpy(np.asarray(tau_end_s, dtype=np.float32)),
            "tau_normalized": torch.from_numpy(np.asarray(tau_end_s / TIME_NORMALIZATION_SECONDS, dtype=np.float32)),
            "mask": torch.ones(len(anchor_end_indices), dtype=torch.bool),
            "y": torch.tensor(next(iter(labels)), dtype=torch.long),
            "parent_case_id": case_id,
            "class_name": rows[0]["class_name"],
            "window_ids": [f"{case_id}_A3_W{i:04d}" for i in range(len(anchor_end_indices))],
            "anchor_end_indices": torch.from_numpy(anchor_end_indices.copy()),
            "start_indices_by_scale": start_indices_by_scale,
            "event_time_exact_s": event_time_exact_s,
        }


def collate_a3_cases(samples: list[dict]) -> dict:
    max_length = max(sample["mask"].shape[0] for sample in samples)
    batch_size = len(samples)
    x_by_scale = {
        seconds: torch.zeros(batch_size, max_length, 12, SAMPLES_BY_SCALE[seconds], dtype=torch.float32)
        for seconds in SCALES_SECONDS
    }
    tau_end_s = torch.zeros(batch_size, max_length, dtype=torch.float32)
    tau_normalized = torch.zeros(batch_size, max_length, dtype=torch.float32)
    mask = torch.zeros(batch_size, max_length, dtype=torch.bool)
    anchor_end_indices = torch.full((batch_size, max_length), -1, dtype=torch.long)
    start_indices_by_scale = {
        seconds: torch.full((batch_size, max_length), -1, dtype=torch.long)
        for seconds in SCALES_SECONDS
    }
    for i, sample in enumerate(samples):
        length = sample["mask"].shape[0]
        for seconds in SCALES_SECONDS:
            x_by_scale[seconds][i, :length] = sample["x_by_scale"][seconds]
            start_indices_by_scale[seconds][i, :length] = sample["start_indices_by_scale"][seconds]
        tau_end_s[i, :length] = sample["tau_end_s"]
        tau_normalized[i, :length] = sample["tau_normalized"]
        mask[i, :length] = True
        anchor_end_indices[i, :length] = sample["anchor_end_indices"]
    return {
        "x_30s": x_by_scale[30], "x_120s": x_by_scale[120], "x_300s": x_by_scale[300],
        "tau_end_s": tau_end_s, "tau_normalized": tau_normalized, "mask": mask,
        "y": torch.stack([sample["y"] for sample in samples]),
        "parent_case_ids": [sample["parent_case_id"] for sample in samples],
        "class_names": [sample["class_name"] for sample in samples],
        "window_ids": [sample["window_ids"] for sample in samples],
        "sequence_lengths": [sample["mask"].shape[0] for sample in samples],
        "anchor_end_indices": anchor_end_indices,
        "start_indices_by_scale": start_indices_by_scale,
    }
