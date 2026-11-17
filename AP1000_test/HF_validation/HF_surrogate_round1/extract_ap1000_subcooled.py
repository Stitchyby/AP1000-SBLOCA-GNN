"""Extract upstream liquid states from the three frozen Dymola AP1000 runs.

Reads Dymola MAT v4 files without changing the simulations. The extraction
is application-domain evidence, never a source of critical-flow labels.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import struct

import numpy as np


DEFAULT_BASELINE = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\Baseline_246_Unified_PRHR355_20260820"
)
CASES = (
    ("2inch", "2inch_5400", "Baseline_2inch_5400.mat", 0.0508),
    ("4inch", "4inch_4200", "Baseline_4inch_4200.mat", 0.1016),
    ("6inch", "6inch_2400", "Baseline_6inch_2400.mat", 0.1524),
)
DT_MIN_K = 0.2
BREAK_TIME_S = 400.0


class DymolaMat4:
    def __init__(self, path: Path):
        self.path = path
        arrays = {}
        with path.open("rb") as handle:
            while header := handle.read(20):
                if len(header) != 20:
                    raise ValueError(f"truncated MAT header: {path}")
                kind, rows, columns, imaginary, name_length = struct.unpack("<5i", header)
                name = handle.read(name_length).rstrip(b"\0").decode("ascii", "replace")
                precision = (kind // 10) % 10
                dtype = {0: "<f8", 1: "<f4", 2: "<i4", 3: "<i2", 4: "<u2", 5: "u1"}[precision]
                offset = handle.tell()
                arrays[name] = (rows, columns, dtype, offset)
                handle.seek(rows * columns * np.dtype(dtype).itemsize * (1 + imaginary), 1)

        def array(name):
            rows, columns, dtype, offset = arrays[name]
            return np.memmap(path, mode="r", dtype=dtype, offset=offset, shape=(columns, rows))

        self.names = [bytes(row).rstrip(b" \0").decode("latin1") for row in array("name")]
        self.info = array("dataInfo")
        self.data = array("data_2")

    def series(self, name: str) -> np.ndarray:
        index = self.names.index(name)
        dataset, position = (int(value) for value in self.info[index, :2])
        if dataset not in (0, 2):
            raise ValueError(f"{name} does not refer to a time series")
        return np.asarray(self.data[:, abs(position) - 1]) * np.sign(position)


def extract_case(path: Path, case_name: str, diameter_m: float) -> list[dict[str, object]]:
    source = DymolaMat4(path)
    time = source.series("Time")
    pressure = source.series("PHS.breakmodel1.p_up_raw")
    enthalpy = source.series("PHS.breakmodel1.h_up_raw")
    temperature = source.series("PHS.coldBreak_Junction.medium.T")
    saturation = source.series("PHS.coldBreak_Junction.medium.sat.Tsat")
    opening = source.series("PHS.breakmodel1.openingActual")
    clamped = source.series("PHS.breakmodel1.inputClamped")
    subcooling = saturation - temperature
    valid = (
        (time > BREAK_TIME_S)
        & (opening > 0.5)
        & (subcooling > DT_MIN_K)
        & (clamped < 0.5)
        & np.isfinite(pressure)
        & np.isfinite(enthalpy)
        & np.isfinite(subcooling)
    )
    return [
        {
            "case": case_name,
            "D_m": diameter_m,
            "time_s": float(time[i]),
            "P0_Pa": float(pressure[i]),
            "h0_J_kg": float(enthalpy[i]),
            "T0_K": float(temperature[i]),
            "Tsat_K": float(saturation[i]),
            "subcooling_K": float(subcooling[i]),
        }
        for i in np.flatnonzero(valid)
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "data" / "ap1000_subcooled_trajectory.csv")
    args = parser.parse_args()
    rows = []
    for case_name, directory, filename, diameter in CASES:
        rows.extend(extract_case(args.baseline / directory / filename, case_name, diameter))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for case_name, *_ in CASES:
        case = [row for row in rows if row["case"] == case_name]
        print(case_name, "rows", len(case), "P_MPa", min(row["P0_Pa"] for row in case) / 1e6,
              max(row["P0_Pa"] for row in case) / 1e6, "h_kJkg",
              min(row["h0_J_kg"] for row in case) / 1e3,
              max(row["h0_J_kg"] for row in case) / 1e3)
    print("wrote", args.output)


if __name__ == "__main__":
    main()
