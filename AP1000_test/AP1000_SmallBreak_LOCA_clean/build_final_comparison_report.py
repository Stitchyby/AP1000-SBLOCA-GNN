from __future__ import annotations

import csv
from pathlib import Path
from typing import Callable

import pandas as pd


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "paper_compare_outputs"
BREAK_TIME = 400.0
SIZES = ["2inch", "4inch", "6inch"]
MODEL_FILES = {
    "2inch": ROOT / "compare_2inch_5400.csv",
    "4inch": ROOT / "compare_4inch_4100.csv",
    "6inch": ROOT / "compare_6inch_2500.csv",
}
PAPER_EVENTS = ROOT / "paper_event_targets_table4_2.csv"
CHECK_TIMES = [200, 400, 800, 1200, 1600]


def read_digitized(path: Path, value_col: str) -> dict[str, list[tuple[float, float]]]:
    out = {s: [] for s in SIZES}
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            series = row["series"]
            if series in out:
                out[series].append((float(row["time_s"]), float(row[value_col])))
    return out


def nearest(pts: list[tuple[float, float]], t: float) -> float | None:
    if not pts:
        return None
    return min(pts, key=lambda p: abs(p[0] - t))[1]


def model_value(size: str, key: str, t_rel: float) -> float:
    df = pd.read_csv(MODEL_FILES[size])
    row = df.iloc[(df["time"] - (BREAK_TIME + t_rel)).abs().argsort().iloc[0]]
    if key == "pressure":
        return float(row["p_pzr"]) / 1e6
    if key == "break":
        return float(row["m_break_flash"] + row["m_break_twoPhase"])
    raise ValueError(key)


def checkpoint_table(path: Path, paper: dict[str, list[tuple[float, float]]], key: str, unit: str) -> pd.DataFrame:
    rows = []
    for size in SIZES:
        for t in CHECK_TIMES:
            p = nearest(paper[size], t)
            m = model_value(size, key, t)
            rows.append({
                "size": size,
                "time_after_break_s": t,
                f"paper_{unit}": p,
                f"model_{unit}": m,
                f"delta_{unit}": None if p is None else m - p,
            })
    df = pd.DataFrame(rows)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return df


def first_rel(rows: pd.DataFrame, pred: Callable[[pd.Series], bool]) -> float | None:
    for _, row in rows.iterrows():
        if float(row["time"]) < BREAK_TIME:
            continue
        if pred(row):
            return float(row["time"]) - BREAK_TIME
    return None


def detect_model_events(size: str) -> dict[str, float | None]:
    rows = pd.read_csv(MODEL_FILES[size])
    s_signal = first_rel(rows, lambda r: float(r["p_pzr"]) <= 11.721e6)
    return {
        "break_start": 0.0,
        "reactor_trip": first_rel(rows, lambda r: float(r["p_pzr"]) <= 12.421e6),
        "S_signal": s_signal,
        "CMT_injection": first_rel(rows, lambda r: float(r["m_CMT"]) < -0.1),
        "RCP_coastdown": None if s_signal is None else s_signal + 7.3,
        "ACC_injection": first_rel(rows, lambda r: float(r["m_ACC"]) > 0.1),
        "ADS1_open": first_rel(rows, lambda r: float(r["ADS123_opening"]) > 0.01),
        "ADS2_open": first_rel(rows, lambda r: float(r["ADS123_opening"]) > 0.34),
        "ADS3_open": first_rel(rows, lambda r: float(r["ADS123_opening"]) > 0.67),
        "ADS4_open": first_rel(rows, lambda r: float(r["ADS4_opening"]) > 0.01),
        "IRWST_injection": first_rel(rows, lambda r: float(r["m_IRWST"]) > 0.01),
    }


def event_table() -> pd.DataFrame:
    paper = pd.read_csv(PAPER_EVENTS)
    events = list(paper["event"])
    rows = []
    for size in SIZES:
        model = detect_model_events(size)
        col = size
        for event in events:
            paper_s = float(paper.loc[paper["event"] == event, col].iloc[0])
            model_s = model.get(event)
            rows.append({
                "size": size,
                "event": event,
                "paper_s": paper_s,
                "model_s": model_s,
                "delta_s": None if model_s is None else model_s - paper_s,
            })
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "event_compare_246_completed.csv", index=False, encoding="utf-8-sig")
    return df


def fmt(value: float | None, digits: int = 3) -> str:
    if value is None or pd.isna(value):
        return "n/a"
    return f"{value:.{digits}f}"


def main() -> None:
    pressure = read_digitized(OUT / "paper_pressure_digitized_246.csv", "pressure_MPa")
    breakflow = read_digitized(OUT / "paper_breakflow_digitized_246.csv", "break_flow_kg_s")
    pressure_df = checkpoint_table(OUT / "pressure_checkpoint_compare_246.csv", pressure, "pressure", "MPa")
    break_df = checkpoint_table(OUT / "breakflow_checkpoint_compare_246.csv", breakflow, "break", "kg_s")
    events = event_table()

    lines = [
        "# AP1000 SBLOCA 2/4/6 inch 最终对比报告",
        "",
        "本报告汇总当前 Modelica 模型与论文截图数字化结果的事件时间、压力检查点、破口流量检查点和叠图。",
        "",
        "## 事件时间",
        "",
        "| 工况 | 事件 | 论文 (s) | 模型 (s) | 偏差 (s) |",
        "|---|---|---:|---:|---:|",
    ]
    for _, row in events.iterrows():
        lines.append(
            f"| {row['size']} | {row['event']} | {fmt(row['paper_s'])} | {fmt(row['model_s'])} | {fmt(row['delta_s'])} |"
        )

    lines += [
        "",
        "## RCS 压力检查点",
        "",
        "| 工况 | 破口后时间 (s) | 论文 (MPa) | 模型 (MPa) | 偏差 (MPa) |",
        "|---|---:|---:|---:|---:|",
    ]
    for _, row in pressure_df.iterrows():
        lines.append(
            f"| {row['size']} | {int(row['time_after_break_s'])} | {fmt(row['paper_MPa'])} | {fmt(row['model_MPa'])} | {fmt(row['delta_MPa'])} |"
        )

    lines += [
        "",
        "![RCS 压力叠图](overlay_pressure_246.png)",
        "",
        "## 破口流量检查点",
        "",
        "| 工况 | 破口后时间 (s) | 论文 (kg/s) | 模型 (kg/s) | 偏差 (kg/s) |",
        "|---|---:|---:|---:|---:|",
    ]
    for _, row in break_df.iterrows():
        lines.append(
            f"| {row['size']} | {int(row['time_after_break_s'])} | {fmt(row['paper_kg_s'], 1)} | {fmt(row['model_kg_s'], 1)} | {fmt(row['delta_kg_s'], 1)} |"
        )

    lines += [
        "",
        "![破口流量叠图](overlay_breakflow_246.png)",
        "",
        "## CMT / ACC / IRWST 注入流量叠图",
        "",
        "注入流量来自较小的论文子图，适合趋势判断，不建议按每个尖峰做严格数值校准。",
        "",
        "![2 inch 注入流量叠图](overlay_injection_2inch.png)",
        "",
        "![4 inch 注入流量叠图](overlay_injection_4inch.png)",
        "",
        "![6 inch 注入流量叠图](overlay_injection_6inch.png)",
        "",
        "## 数据文件",
        "",
        "- 事件时间对比：`event_compare_246_completed.csv`",
        "- 压力检查点：`pressure_checkpoint_compare_246.csv`",
        "- 破口流量检查点：`breakflow_checkpoint_compare_246.csv`",
        "- 论文压力数字化：`paper_pressure_digitized_246.csv`",
        "- 论文破口流量数字化：`paper_breakflow_digitized_246.csv`",
        "- 论文注入流量数字化：`paper_injection_digitized_246.csv`",
    ]
    (OUT / "final_comparison_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(OUT / "final_comparison_report.md")


if __name__ == "__main__":
    main()
