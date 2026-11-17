"""Shared CSV and M1-solver helpers."""

from __future__ import annotations

import csv
from pathlib import Path
import sys
from typing import Iterable


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROJECT_PARENT = PROJECT_ROOT.parent
if str(PROJECT_PARENT) not in sys.path:
    sys.path.insert(0, str(PROJECT_PARENT))

from HF_M0_M1.m1_hydraulic import HF1971M1Solver  # noqa: E402


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, fields: list[str], rows: Iterable[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def number(row: dict[str, str], field: str) -> float | None:
    value = row.get(field, "").strip()
    return None if not value else float(value)


def truthy(value: str | None) -> bool:
    return str(value).strip().upper() in {"TRUE", "1", "YES", "Y"}


def m1_input_kwargs(row: dict[str, str]) -> dict[str, float]:
    """Reproduce each dataset's existing liquid input convention."""
    mode = row.get("input_mode", "").upper()
    T0 = number(row, "T0_K")
    h0 = number(row, "h0_Jkg")
    if "T0" in mode and T0 is not None:
        return {"T0": T0}
    if h0 is not None:
        return {"h0": h0}
    if T0 is not None:
        return {"T0": T0}
    return {}


def solve_m1_row(
    solver: HF1971M1Solver, row: dict[str, str], zeta_h: float
):
    P0 = number(row, "P0_Pa")
    if P0 is None:
        raise ValueError("P0_Pa is missing")
    eta_hint = number(row, "eta_M0")
    return solver.solve(
        P0,
        zeta_h=zeta_h,
        x0=0.0,
        eta_hint=eta_hint,
        **m1_input_kwargs(row),
    )
