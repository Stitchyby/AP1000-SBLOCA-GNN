"""Read the Dymola MATLAB-v4 result and report IRWST event times."""

from pathlib import Path
import struct
import sys

import numpy as np


DEFAULT_RESULT = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\AP1000_test"
    r"\verify_6inch_irwst_pressure_ads4_permissive_run"
    r"\B000_6inch_IRWST_pressure_driven.mat"
)


def read_mat4(path: Path):
    precision = {
        0: np.dtype("<f8"),
        1: np.dtype("<f4"),
        2: np.dtype("<i4"),
        3: np.dtype("<i2"),
        4: np.dtype("<u2"),
        5: np.dtype("u1"),
    }
    matrices = {}
    with path.open("rb") as stream:
        while header := stream.read(20):
            mopt, rows, cols, imag, name_len = struct.unpack("<5i", header)
            name = stream.read(name_len).rstrip(b"\0").decode("latin1")
            dtype = precision[(mopt // 10) % 10]
            count = rows * cols
            real = np.fromfile(stream, dtype=dtype, count=count).reshape(
                (rows, cols), order="F"
            )
            if imag:
                stream.seek(count * dtype.itemsize, 1)
            matrices[name] = real
    return matrices


def decode_names(chars):
    return [
        "".join(chr(value) for value in chars[:, index]).rstrip(" \0")
        for index in range(chars.shape[1])
    ]


def main():
    result = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_RESULT
    mat = read_mat4(result)
    names = decode_names(mat["name"])
    info = mat["dataInfo"].astype(int)

    def series(variable):
        index = names.index(variable)
        dataset = info[0, index]
        signed_row = info[1, index]
        if dataset == 0:
            return mat["data_2"][abs(signed_row) - 1, :]
        sign = 1 if signed_row >= 0 else -1
        data = mat[f"data_{dataset}"]
        return sign * data[abs(signed_row) - 1, :]

    time = series("Time")
    command = series("PHS.CS.IRWST_opening_cmd.y")
    opening = series("IRWST_actual_opening")
    p_irwst = series("PHS.IRWST_Valve.port_a.p")
    p_dvi = series("PHS.IRWST_Valve.port_b.p")
    flow = series("PHS.IRWST_Valve.port_a.m_flow")
    t_ads4 = series("PHS.CS.t_ADS4_actual")
    dheight = float(series("PHS.data.dheight_IRWST")[-1])

    def first_time(mask):
        indices = np.flatnonzero(mask)
        return float(time[indices[0]]) if indices.size else float("nan")

    print(f"ADS4_s={float(t_ads4[-1]):.6f}")
    print(f"pressure_cross_s={first_time(p_irwst >= p_dvi):.6f}")
    print(f"IRWST_command_s={first_time(command > 1e-6):.6f}")
    print(f"IRWST_opening_1pct_s={first_time(opening >= 0.01):.6f}")
    print(f"IRWST_flow_0p01_s={first_time(flow >= 0.01):.6f}")
    print(f"IRWST_flow_1_s={first_time(flow >= 1.0):.6f}")
    print(f"peak_flow_kg_s={float(np.max(flow)):.6f}")
    print(f"p_IRWST_at_ADS4_Pa={float(np.interp(t_ads4[-1], time, p_irwst)):.3f}")
    print(f"p_DVI_at_ADS4_Pa={float(np.interp(t_ads4[-1], time, p_dvi)):.3f}")
    paper_time = 2381.87
    p_irwst_paper = float(np.interp(paper_time, time, p_irwst))
    p_dvi_paper = float(np.interp(paper_time, time, p_dvi))
    level = 2092.0 / 200.0
    candidate_height = (
        (p_dvi_paper - 101325.0) / (p_irwst_paper - 101325.0)
        * (dheight + level)
        - level
    )
    print(f"p_IRWST_at_paper_time_Pa={p_irwst_paper:.3f}")
    print(f"p_DVI_at_paper_time_Pa={p_dvi_paper:.3f}")
    print(f"estimated_dheight_for_paper_time_m={candidate_height:.3f}")


if __name__ == "__main__":
    main()
