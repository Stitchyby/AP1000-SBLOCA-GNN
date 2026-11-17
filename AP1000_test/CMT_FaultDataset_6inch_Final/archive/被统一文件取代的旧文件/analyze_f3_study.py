"""Analyze the five current-Final F3 runs without launching new simulations."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import struct

import numpy as np


ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results_mat"
OLD_RESULTS = ROOT.parent / "CMT_FaultDataset_6inch" / "results_mat"
CASES = [("F3_B000", 1.0), ("F3_150", 1.5), ("F3_200", 2.0),
         ("F3_300", 3.0), ("F3_500", 5.0)]


def read_mat4(path: Path):
    precision = {
        0: np.dtype("<f8"), 1: np.dtype("<f4"), 2: np.dtype("<i4"),
        3: np.dtype("<i2"), 4: np.dtype("<u2"), 5: np.dtype("u1"),
    }
    matrices = {}
    with path.open("rb") as stream:
        while header := stream.read(20):
            mopt, rows, cols, imag, name_len = struct.unpack("<5i", header)
            name = stream.read(name_len).rstrip(b"\0").decode("latin1")
            dtype = precision[(mopt // 10) % 10]
            count = rows * cols
            values = np.fromfile(stream, dtype=dtype, count=count)
            matrices[name] = values.reshape((rows, cols), order="F")
            if imag:
                stream.seek(count * dtype.itemsize, 1)
    return matrices


def decode_names(chars):
    return ["".join(chr(v) for v in chars[:, i]).rstrip(" \0")
            for i in range(chars.shape[1])]


class Result:
    def __init__(self, path: Path):
        self.mat = read_mat4(path)
        self.names = decode_names(self.mat["name"])
        self.info = self.mat["dataInfo"].astype(int)

    def series(self, variable: str):
        index = self.names.index(variable)
        dataset = self.info[0, index]
        signed_row = self.info[1, index]
        if dataset == 0:
            return self.mat["data_2"][abs(signed_row) - 1, :]
        sign = 1 if signed_row >= 0 else -1
        return sign * self.mat[f"data_{dataset}"][abs(signed_row) - 1, :]


def summarize(path: Path, case_id: str, k_f3: float):
    result = Result(path)
    time = result.series("Time")
    flow = result.series("PHS.CMT_OUT_Equivalent.m_flow")
    fraction = result.series("PHS.CMT.liquidVolumeFraction")
    pressure = result.series("PHS.pressurizer.drum2Phase.p")
    acc_flow = result.series("PHS.ACC_Valve.m_flow")
    v014 = result.series("PHS.CMT_OUT_Equivalent.V014_opening_effective")
    v015 = result.series("PHS.CMT_OUT_Equivalent.V015_opening_effective")
    command = result.series("PHS.CS.CMT_INJ_opening_cmd.y")
    t_s = float(result.series("PHS.CS.t_S_actual")[-1])
    t_ads1 = float(result.series("PHS.CS.t_ADS1_actual")[-1])
    t_ads4 = float(result.series("PHS.CS.t_ADS4_actual")[-1])
    resistance_name = "PHS.CMT_OUT_Equivalent.R_downstream_effective"
    resistance = (float(result.series(resistance_name)[-1])
                  if resistance_name in result.names else float("nan"))
    return {
        "case_id": case_id,
        "kF3": k_f3,
        "downstream_resistance": resistance,
        "peak_CMT_flow_kg_s": float(np.max(flow)),
        "cumulative_CMT_injection_kg": float(np.trapezoid(np.maximum(flow, 0), time)),
        "CMT_fraction_2400": float(fraction[-1]),
        "t_S_s": t_s,
        "t_CMT_start_s": t_s + 2.0,
        "t_ADS1_s": t_ads1,
        "t_ADS4_s": t_ads4,
        "PZR_min_MPa": float(np.min(pressure) / 1e6),
        "PZR_final_MPa": float(pressure[-1] / 1e6),
        "cumulative_ACC_injection_kg": float(
            np.trapezoid(np.maximum(acc_flow, 0), time)),
        "peak_ACC_flow_kg_s": float(np.max(acc_flow)),
        "max_AOV_deviation": float(max(
            np.max(np.abs(v014 - command)),
            np.max(np.abs(v015 - command)),
            np.max(np.abs(v014 - v015)))),
        "result": result,
    }


def main():
    summaries = [summarize(RESULTS / f"{case}.mat", case, k)
                 for case, k in CASES]
    baseline = summaries[0]
    for row in summaries:
        row["peak_flow_change_pct"] = 100 * (
            row["peak_CMT_flow_kg_s"] / baseline["peak_CMT_flow_kg_s"] - 1)
        row["cumulative_injection_change_pct"] = 100 * (
            row["cumulative_CMT_injection_kg"] /
            baseline["cumulative_CMT_injection_kg"] - 1)
        row["ADS1_shift_s"] = (
            row["t_ADS1_s"] - baseline["t_ADS1_s"]
            if np.isfinite(row["t_ADS1_s"]) else float("inf"))

    fields = [key for key in summaries[0] if key != "result"]
    with (ROOT / "f3_quantitative_results.csv").open(
            "w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows({key: row[key] for key in fields} for row in summaries)

    comparison = []
    for case_id in ("F1_070", "F1_050"):
        old = summarize(OLD_RESULTS / f"{case_id}.mat", case_id, float("nan"))
        old.pop("result")
        comparison.append(old)
    with (ROOT / "f1_reference_results.csv").open(
            "w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(comparison[0]))
        writer.writeheader()
        writer.writerows(comparison)

    plot_times = np.arange(400.0, 2400.1, 5.0)
    series_data = []
    for row in summaries:
        result = row["result"]
        time = result.series("Time")
        ads1 = row["t_ADS1_s"] if np.isfinite(row["t_ADS1_s"]) else None
        series_data.append({
            "case": row["case_id"],
            "k": row["kF3"],
            "ads1": ads1,
            "time": plot_times.tolist(),
            "cmtFlow": np.interp(plot_times, time, result.series(
                "PHS.CMT_OUT_Equivalent.m_flow")).round(5).tolist(),
            "cmtFraction": np.interp(plot_times, time, result.series(
                "PHS.CMT.liquidVolumeFraction")).round(7).tolist(),
            "pzrMPa": (np.interp(plot_times, time, result.series(
                "PHS.pressurizer.drum2Phase.p")) / 1e6).round(6).tolist(),
            "accFlow": np.interp(plot_times, time, result.series(
                "PHS.ACC_Valve.m_flow")).round(5).tolist(),
        })
    with (ROOT / "f3_visualization_data.json").open("w", encoding="utf-8") as stream:
        json.dump(series_data, stream, ensure_ascii=False, separators=(",", ":"))

    for row in summaries:
        row.pop("result")
    print(json.dumps(summaries, ensure_ascii=False, indent=2, allow_nan=True))


if __name__ == "__main__":
    main()
