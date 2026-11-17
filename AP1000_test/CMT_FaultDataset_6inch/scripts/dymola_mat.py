import struct
from pathlib import Path

import numpy as np


def _read_matrix(stream):
    header = stream.read(20)
    if len(header) < 20:
        return None, None
    typ, rows, cols, imag, name_len = struct.unpack("<5i", header)
    name = stream.read(name_len).rstrip(b"\x00").decode("ascii", "replace")
    if typ == 51:
        data = np.frombuffer(stream.read(rows * cols), dtype=np.uint8)
    elif typ == 20:
        data = np.frombuffer(stream.read(rows * cols * 4), dtype="<i4")
    elif typ == 10:
        data = np.frombuffer(stream.read(rows * cols * 4), dtype="<f4")
    else:
        data = np.frombuffer(stream.read(rows * cols * 8), dtype="<f8")
    if imag:
        stream.seek(data.nbytes, 1)
    return name, data.reshape((rows, cols), order="F").copy()


def read_dymola_mat(path):
    matrices = {}
    with Path(path).open("rb") as stream:
        while True:
            name, data = _read_matrix(stream)
            if name is None:
                break
            matrices[name] = data
    raw_names = matrices["name"]
    names = [
        "".join(chr(c) for c in raw_names[:, i] if c).rstrip()
        for i in range(raw_names.shape[1])
    ]
    info = matrices["dataInfo"]
    data_1 = matrices.get("data_1")
    data_2 = matrices["data_2"]
    by_name = {name: i for i, name in enumerate(names)}

    def series(variable):
        idx = by_name[variable]
        dataset, col = info[0, idx], info[1, idx]
        sign = 1 if col >= 0 else -1
        row = abs(col) - 1
        if dataset == 0:
            return data_2[0, :]
        if dataset == 1:
            return np.full(data_2.shape[1], sign * data_1[row, 0])
        if dataset == 2:
            return sign * data_2[row, :]
        raise ValueError(f"Unsupported dataset {dataset} for {variable}")

    return names, series("Time"), series
