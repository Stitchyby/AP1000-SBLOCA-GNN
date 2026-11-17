import struct
import sys
from pathlib import Path

import numpy as np


DTYPES = {
    0: np.dtype("<f8"),
    1: np.dtype("<f4"),
    2: np.dtype("<i4"),
    3: np.dtype("<i2"),
    4: np.dtype("<u2"),
    5: np.dtype("u1"),
}


def directory(path):
    entries = {}
    with open(path, "rb") as f:
        while True:
            raw = f.read(20)
            if not raw:
                break
            mopt, rows, cols, imag, name_len = struct.unpack("<5i", raw)
            name = f.read(name_len).rstrip(b"\0").decode("ascii")
            precision = (mopt // 10) % 10
            dtype = DTYPES[precision]
            offset = f.tell()
            count = rows * cols * (2 if imag else 1)
            entries[name] = (rows, cols, dtype, offset)
            f.seek(count * dtype.itemsize, 1)
            # Dymola may append a non-MAT result/footer block after data_2.
            # All trajectory metadata and values required here are complete.
            if name == "data_2":
                break
    return entries


def matrix(path, entry):
    rows, cols, dtype, offset = entry
    return np.memmap(path, mode="r", dtype=dtype, offset=offset,
                     shape=(rows, cols), order="F")


class DymolaResult:
    def __init__(self, path):
        self.path = str(path)
        self.entries = directory(self.path)
        raw_names = matrix(self.path, self.entries["name"])
        self.names = [bytes(raw_names[:, i]).decode("latin1").rstrip(" \0")
                      for i in range(raw_names.shape[1])]
        self.info = matrix(self.path, self.entries["dataInfo"])
        self.datasets = {i: matrix(self.path, self.entries[f"data_{i}"])
                         for i in (1, 2) if f"data_{i}" in self.entries}
        self.lookup = {name: i for i, name in enumerate(self.names)}

    def series(self, name):
        i = self.lookup[name]
        dataset = int(self.info[0, i])
        signed_index = int(self.info[1, i])
        if dataset == 0 and name == "Time":
            return np.asarray(self.datasets[2][0, :], dtype=float)
        sign = -1.0 if signed_index < 0 else 1.0
        k = abs(signed_index) - 1
        data = self.datasets[dataset]
        # Dymola normally stores variables by row; support the transposed form.
        values = data[k, :] if k < data.shape[0] else data[:, k]
        return sign * np.asarray(values, dtype=float)

    @property
    def time(self):
        return self.series("Time")

    def value(self, name, t):
        return float(np.interp(t, self.time, self.series(name)))


def first_two_phase(result, name, start=400.0):
    t = result.time
    phase = result.series(name)
    mask = (t >= start) & (phase > 1.5)
    indices = np.flatnonzero(mask)
    return float(t[indices[0]]) if indices.size else float("nan")


def integrate_break(result, name, t0=400.0, t1=460.0):
    grid = np.arange(t0, t1 + 0.0001, 0.1)
    values = np.interp(grid, result.time, result.series(name))
    return float(np.trapezoid(values, grid))


def snapshot(result, t):
    dp = result.value("PHS.hotLeg.mediums[1].p", t) - result.value(
        "PHS.hotLeg1.mediums[1].p", t)
    dh = result.value("PHS.hotLeg.mediums[1].h", t) - result.value(
        "PHS.hotLeg1.mediums[1].h", t)
    dtemp = result.value("PHS.hotLeg.mediums[1].T", t) - result.value(
        "PHS.hotLeg1.mediums[1].T", t)
    dm = result.value("PHS.hotLeg.port_a.m_flow", t) - result.value(
        "PHS.hotLeg1.port_a.m_flow", t)
    right = sum(result.value(
        f"PHS.steamGenerator.U_tube.tube.mediums[{i}].phase", t) > 1.5
        for i in range(1, 21))
    left = sum(result.value(
        f"PHS.steamGenerator1.U_tube.tube.mediums[{i}].phase", t) > 1.5
        for i in range(1, 21))
    return dp, dh, dtemp, dm, right, left


def main():
    base = DymolaResult(Path(sys.argv[1]))
    sym = DymolaResult(Path(sys.argv[2]))
    print("matrices_base", {k: v[:3] for k, v in base.entries.items()})
    print("matrices_sym", {k: v[:3] for k, v in sym.entries.items()})
    print("time_shapes", base.time.shape, sym.time.shape)
    print("accepted_end", base.time[-1], sym.time[-1])
    print("break_mapping", base.info[:, base.lookup["PHS.breakmodel.m_break"]],
          sym.info[:, sym.lookup["m_break_total"]])

    mass0 = integrate_break(base, "PHS.breakmodel.m_break")
    mass1 = integrate_break(sym, "m_break_total")
    mass_right = integrate_break(sym, "m_break_right")
    mass_left = integrate_break(sym, "m_break_left")
    print("break_mass_400_460", mass0, mass1,
          "relative_difference", (mass1 - mass0) / mass0)
    print("symmetric_break_mass_right_left", mass_right, mass_left)

    hot_names = [
        "PHS.hotLeg.mediums[1].phase", "PHS.hotLeg.mediums[2].phase",
        "PHS.hotLeg1.mediums[1].phase", "PHS.hotLeg1.mediums[2].phase",
    ]
    print("hotleg_first_phase2_base",
          [first_two_phase(base, n) for n in hot_names])
    print("hotleg_first_phase2_sym",
          [first_two_phase(sym, n) for n in hot_names])
    for t in (450.0, 458.0, 460.0, 465.0, 470.0, 475.0, 478.0, 480.0):
        print("snapshot_base", t, snapshot(base, t))
        print("snapshot_sym", t, snapshot(sym, t))


if __name__ == "__main__":
    main()
