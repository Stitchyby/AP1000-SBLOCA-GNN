import struct
import sys
from pathlib import Path

import numpy as np


def _read_matrix(f):
    header = f.read(20)
    if len(header) < 20:
        return None, None
    typ, rows, cols, imag, name_len = struct.unpack("<5i", header)
    name = f.read(name_len).rstrip(b"\x00").decode("ascii", "replace")
    if typ == 51:
        data = np.frombuffer(f.read(rows * cols), dtype=np.uint8)
    elif typ == 20:
        data = np.frombuffer(f.read(rows * cols * 4), dtype="<i4")
    elif typ == 10:
        data = np.frombuffer(f.read(rows * cols * 4), dtype="<f4")
    else:
        data = np.frombuffer(f.read(rows * cols * 8), dtype="<f8")
    if imag:
        f.seek(data.nbytes, 1)
    return name, data.reshape((rows, cols), order="F").copy()


def read_dymola_mat(path):
    matrices = {}
    with Path(path).open("rb") as f:
        while True:
            name, data = _read_matrix(f)
            if name is None:
                break
            matrices[name] = data

    raw_names = matrices["name"]
    names = [
        "".join(chr(c) for c in raw_names[:, i] if c != 0).rstrip()
        for i in range(raw_names.shape[1])
    ]
    data_info = matrices["dataInfo"]
    data_1 = matrices.get("data_1")
    data_2 = matrices["data_2"]

    by_name = {name: i for i, name in enumerate(names)}

    def series(var):
        idx = by_name[var]
        dataset, col = data_info[0, idx], data_info[1, idx]
        sign = 1 if col >= 0 else -1
        row = abs(col) - 1
        if dataset == 0:
            return data_2[0, :]
        if dataset == 1:
            value = sign * data_1[row, 0]
            return np.full(data_2.shape[1], value)
        if dataset == 2:
            return sign * data_2[row, :]
        raise ValueError(f"Unsupported dataset {dataset} for {var}")

    return names, series("Time"), series


PAIRS = [
    ("T_core_in", "PHS.CS.T_Core_Inlet_bus.y", "PHS.CS.T_Core_Inlet_bus.y"),
    ("T_core_out", "PHS.CS.T_Core_Outlet_bus.y", "PHS.CS.T_Core_Outlet_bus.y"),
    ("Tavg", "PHS.CS.Tavg_meas.y", "PHS.CS.Tavg_meas.y"),
    ("SGpump_cmd", "PHS.CS.SGpump_cmd.y", "PHS.CS.SGpump_cmd.y"),
    ("Q_total", "PHS.coreSubchannel.kinetics.Q_total", "PHS.coreSubchannel.kinetics.Q_total"),
    ("CR_reactivity", "PHS.CR_reactivity.y", "PHS.CR_reactivity.y"),
    ("PRHR_Q", "PHS.PRHR.Q_removed", "PHS.PRHR.Q_removed"),
    ("PRHR_open", "PHS.actuatorBus.PRHR_opening", "PHS.actuatorBus.PRHR_opening"),
    ("hotLeg_h1", "PHS.hotLeg.mediums[1].h", "PHS.hotLeg.mediums[1].h"),
    ("hotLeg_h2", "PHS.hotLeg.mediums[2].h", "PHS.hotLeg.mediums[2].h"),
    ("core_out_h", "PHS.core_outletPlenum.medium.h", "PHS.core_outletPlenum.medium.h"),
    ("SG_in_h", "PHS.SG_InletPlenum.medium.h", "PHS.steamGenerator.SG_InletPlenum.medium.h"),
    ("SG_out_h", "PHS.SG_OutletPlenum.medium.h", "PHS.steamGenerator.SG_OutletPlenum.medium.h"),
    ("tube_h1", "PHS.steamGenerator.tube.mediums[1].h", "PHS.steamGenerator.U_tube.tube.mediums[1].h"),
    ("tube_h20", "PHS.steamGenerator.tube.mediums[20].h", "PHS.steamGenerator.U_tube.tube.mediums[20].h"),
    ("shell_h1", "PHS.steamGenerator.shell.mediums[1].h", "PHS.steamGenerator.U_tube.shell.mediums[1].h"),
    ("shell_h20", "PHS.steamGenerator.shell.mediums[20].h", "PHS.steamGenerator.U_tube.shell.mediums[20].h"),
]


def main():
    pre_path = sys.argv[1]
    own_path = sys.argv[2]
    pre_names, t_pre, pre_series = read_dymola_mat(pre_path)
    own_names, t_own, own_series = read_dymola_mat(own_path)

    t_end = min(float(t_pre[-1]), float(t_own[-1]), 21.5)
    grid = np.linspace(0, t_end, 216)
    print(f"pre_end={t_pre[-1]:.6g} own_end={t_own[-1]:.6g} compare_end={t_end:.6g}")
    print("name,max_abs_diff,t_at_max,pre_at_max,own_at_max,first_gt_1pct_or_abs")

    for label, pre_var, own_var in PAIRS:
        if pre_var not in pre_names or own_var not in own_names:
            print(f"{label},MISSING,{pre_var},{own_var}")
            continue
        pre_y = np.interp(grid, t_pre, pre_series(pre_var))
        own_y = np.interp(grid, t_own, own_series(own_var))
        diff = own_y - pre_y
        scale = max(1.0, float(np.nanmax(np.abs(pre_y))))
        threshold = max(1e-6 * scale, 1e-3)
        idx = int(np.nanargmax(np.abs(diff)))
        first = ""
        bad = np.where(np.abs(diff) > threshold)[0]
        if bad.size:
            first = f"{grid[int(bad[0])]:.6g}"
        print(
            f"{label},{abs(diff[idx]):.9g},{grid[idx]:.6g},"
            f"{pre_y[idx]:.9g},{own_y[idx]:.9g},{first}"
        )

    sample_times = [0, 1, 5, 10, 15, 20, min(21.5, t_end)]
    print("\nSamples")
    for label, pre_var, own_var in PAIRS:
        if pre_var not in pre_names or own_var not in own_names:
            continue
        pre_vals = np.interp(sample_times, t_pre, pre_series(pre_var))
        own_vals = np.interp(sample_times, t_own, own_series(own_var))
        print(label)
        for t, p, o in zip(sample_times, pre_vals, own_vals):
            print(f"  t={t:6.3f} pre={p:.9g} own={o:.9g} diff={o-p:.9g}")


if __name__ == "__main__":
    main()
