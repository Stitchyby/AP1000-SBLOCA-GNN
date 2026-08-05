"""读取AP1000系统仿真结果，核对HF-RBF破口焓和质量流量。"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
from scipy.io import loadmat


PROJECT_ROOT = Path(__file__).resolve().parents[4]


def 变量名称(mat_data: dict) -> list[str]:
    matrix = mat_data["name"]
    return ["".join(matrix[:, index]).rstrip() for index in range(matrix.shape[1])]


def 读取变量(mat_data: dict, names: list[str], name: str) -> np.ndarray:
    index = names.index(name)
    info = mat_data["dataInfo"]
    data_set = int(info[0, index])
    row = int(info[1, index])
    # Dymola用数据集0、行1表示公共时间向量，实际存放在data_2第一行。
    if data_set == 0:
        return mat_data["data_2"][0, :]
    sign = 1.0 if row > 0 else -1.0
    return sign * mat_data[f"data_{data_set}"][abs(row) - 1, :]


def main() -> None:
    parser = argparse.ArgumentParser(description="分析AP1000 HF-RBF破口结果")
    parser.add_argument(
        "result",
        nargs="?",
        type=Path,
        default=PROJECT_ROOT / "AP1000_test" / "PumpCorrect_SBLOCA_2inch_600.mat",
    )
    args = parser.parse_args()

    data = loadmat(args.result, chars_as_strings=False)
    names = 变量名称(data)
    time = 读取变量(data, names, "Time")

    variables = {
        "p_up": 读取变量(data, names, "PHS.breakmodel.p_up_raw"),
        "h_port_outflow": 读取变量(data, names, "PHS.breakmodel.port_b.h_outflow"),
        "h_up_raw": 读取变量(data, names, "PHS.breakmodel.h_up_raw"),
        "h_junction": 读取变量(data, names, "PHS.coldBreak_Junction.medium.h"),
        "opening": 读取变量(data, names, "PHS.breakmodel.openingActual"),
        "Pc": 读取变量(data, names, "PHS.breakmodel.Pc"),
        "xc": 读取变量(data, names, "PHS.breakmodel.xc"),
        "G": 读取变量(data, names, "PHS.breakmodel.G_ideal"),
        "confidence": 读取变量(data, names, "PHS.breakmodel.confidence"),
        "choked": 读取变量(data, names, "PHS.breakmodel.chokedFlag"),
        "m_break": 读取变量(data, names, "PHS.breakmodel.m_break"),
        "input_clamped": 读取变量(data, names, "PHS.breakmodel.inputClamped"),
    }

    print(f"结果文件：{args.result}")
    print(f"实际结果时间范围：{time[0]:.6f} 至 {time[-1]:.6f} s")
    print(
        "h_up_raw与破口节点medium.h最大绝对差：",
        float(np.max(np.abs(variables["h_up_raw"] - variables["h_junction"]))),
        "J/kg",
    )
    print(
        "port_b.h_outflow变化范围：",
        float(np.min(variables["h_port_outflow"])),
        "至",
        float(np.max(variables["h_port_outflow"])),
        "J/kg",
    )

    print("\n关键时刻：")
    header = "时间  开度  压力/MPa  上游焓/MJkg  Pc/MPa  xc  G/kgm2s  流量/kgs  可信度  阻塞  限幅"
    print(header)
    requested_times = (399.9, 400.0, 400.2, 400.5, 401.0, 410.0, 420.0, 430.0, 440.0, 450.0, 460.0, 470.0)
    for requested_time in requested_times:
        if requested_time > time[-1]:
            continue
        index = int(np.argmin(np.abs(time - requested_time)))
        print(
            f"{time[index]:6.2f} "
            f"{variables['opening'][index]:5.3f} "
            f"{variables['p_up'][index]/1e6:9.4f} "
            f"{variables['h_up_raw'][index]/1e6:12.6f} "
            f"{variables['Pc'][index]/1e6:7.4f} "
            f"{variables['xc'][index]:7.5f} "
            f"{variables['G'][index]:9.1f} "
            f"{variables['m_break'][index]:9.3f} "
            f"{variables['confidence'][index]:7.4f} "
            f"{variables['choked'][index]:4.0f} "
            f"{variables['input_clamped'][index]:4.0f}"
        )

    active = variables["opening"] > 0.999
    if np.any(active):
        print("\n破口完全打开阶段：")
        print("最大流量：", float(np.max(variables["m_break"][active])), "kg/s")
        print("最小流量：", float(np.min(variables["m_break"][active])), "kg/s")
        print("平均流量：", float(np.mean(variables["m_break"][active])), "kg/s")
        print("最小可信度：", float(np.min(variables["confidence"][active])))
        print("发生输入限幅的结果点数：", int(np.count_nonzero(variables["input_clamped"][active] > 0.5)))

    reference_path = (
        PROJECT_ROOT
        / "AP1000_test"
        / "HF_validation"
        / "AP1000_2inch_data"
        / "AP1000_2inch_RELAP5流量_整理.csv"
    )
    if reference_path.exists():
        reference = np.loadtxt(reference_path, delimiter=",", skiprows=1)
        print("\n与论文RELAP5早期流量的时间对齐比较（论文0秒对应系统400秒）：")
        print("事故后时间/s  系统时间/s  HF-RBF/kg/s  RELAP5/kg/s  相对偏差")
        for accident_time in (1.0, 10.0, 20.0, 30.0, 42.296, 50.0, 60.0):
            system_time = 400.0 + accident_time
            if system_time > time[-1]:
                continue
            model_flow = float(np.interp(system_time, time, variables["m_break"]))
            paper_flow = float(np.interp(accident_time, reference[:, 0], reference[:, 1]))
            relative = (model_flow - paper_flow) / paper_flow
            print(
                f"{accident_time:11.3f} {system_time:11.3f} "
                f"{model_flow:12.3f} {paper_flow:12.3f} {relative:9.2%}"
            )

    print("\n主要控制信号首次动作时间：")
    for signal_name in (
        "PHS.CS.tripSignal",
        "PHS.CS.S_signal",
        "PHS.CS.ADS1_signal",
        "PHS.CS.ADS4_signal",
        "PHS.actuatorBus.RCP_N_command",
        "PHS.actuatorBus.CMT_INJ_opening",
    ):
        if signal_name not in names:
            continue
        signal = 读取变量(data, names, signal_name)
        if signal_name.endswith("RCP_N_command"):
            changed = np.flatnonzero(signal < signal[0] - 1.0e-6)
        else:
            changed = np.flatnonzero(signal > 1.0e-6)
        first_time = "未动作" if len(changed) == 0 else f"{time[changed[0]]:.6f} s"
        print(signal_name, first_time)


if __name__ == "__main__":
    main()
