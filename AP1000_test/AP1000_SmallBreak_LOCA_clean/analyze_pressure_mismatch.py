from __future__ import annotations

import csv
from pathlib import Path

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
CHECK_TIMES = [200, 400, 800, 1200, 1600]


def load_paper_pressure() -> dict[str, list[tuple[float, float]]]:
    data = {s: [] for s in SIZES}
    with (OUT / "paper_pressure_digitized_246.csv").open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            series = row["series"]
            if series in data:
                data[series].append((float(row["time_s"]), float(row["pressure_MPa"])))
    return data


def nearest(pts: list[tuple[float, float]], t: float) -> float:
    return min(pts, key=lambda p: abs(p[0] - t))[1]


def first_rel(df: pd.DataFrame, pred) -> float | None:
    for _, row in df.iterrows():
        if float(row["time"]) < BREAK_TIME:
            continue
        if pred(row):
            return float(row["time"]) - BREAK_TIME
    return None


def checkpoint_rows() -> pd.DataFrame:
    paper = load_paper_pressure()
    rows = []
    for size in SIZES:
        df = pd.read_csv(MODEL_FILES[size])
        for t in CHECK_TIMES:
            row = df.iloc[(df["time"] - (BREAK_TIME + t)).abs().argsort().iloc[0]]
            paper_p = nearest(paper[size], t)
            model_p = float(row["p_pzr"]) / 1e6
            rows.append({
                "size": size,
                "time_after_break_s": t,
                "paper_MPa": paper_p,
                "model_MPa": model_p,
                "delta_MPa": model_p - paper_p,
                "model_break_kg_s": float(row["m_break_flash"] + row["m_break_twoPhase"]),
                "model_ACC_kg_s": float(row["m_ACC"]),
                "model_ADS123_opening": float(row["ADS123_opening"]),
                "model_ADS4_opening": float(row["ADS4_opening"]),
            })
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "pressure_mismatch_diagnosis.csv", index=False, encoding="utf-8-sig")
    return out


def event_summary(size: str) -> dict[str, float | None]:
    df = pd.read_csv(MODEL_FILES[size])
    return {
        "ACC": first_rel(df, lambda r: float(r["m_ACC"]) > 0.1),
        "ADS1": first_rel(df, lambda r: float(r["ADS123_opening"]) > 0.01),
        "ADS4": first_rel(df, lambda r: float(r["ADS4_opening"]) > 0.01),
        "IRWST": first_rel(df, lambda r: float(r["m_IRWST"]) > 0.01),
    }


def fmt(v: float | None, digits: int = 3) -> str:
    if v is None or pd.isna(v):
        return "n/a"
    return f"{v:.{digits}f}"


def main() -> None:
    ck = checkpoint_rows()
    lines = [
        "# RCS 压力偏差诊断",
        "",
        "这份诊断使用最新模型结果：2 inch = `compare_2inch_5400.csv`，4 inch = `compare_4inch_4100.csv`，6 inch = `compare_6inch_2500.csv`。",
        "",
        "## 压力检查点",
        "",
        "| 工况 | 破口后时间 (s) | 论文 (MPa) | 模型 (MPa) | 偏差 (MPa) | 破口流量 (kg/s) | ACC (kg/s) | ADS123开度 | ADS4开度 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for _, row in ck.iterrows():
        lines.append(
            f"| {row['size']} | {int(row['time_after_break_s'])} | {fmt(row['paper_MPa'])} | {fmt(row['model_MPa'])} | "
            f"{fmt(row['delta_MPa'])} | {fmt(row['model_break_kg_s'], 1)} | {fmt(row['model_ACC_kg_s'], 1)} | "
            f"{fmt(row['model_ADS123_opening'], 2)} | {fmt(row['model_ADS4_opening'], 2)} |"
        )

    lines += [
        "",
        "## 主要判断",
        "",
        "1. 现在的事件时间已经对齐，但 0-1600 s 的压力仍普遍偏高，尤其是 2 inch 和 4 inch。说明当前误差已经从“控制系统触发时间”转移到“热工水力泄放/补水平衡”。",
        "2. 2 inch 和 4 inch 在中后期偏高，最可能原因是破口泄放能力偏弱，或者低压两相/临界流分支只对 6 inch 调强后，小破口和中等破口仍偏保守。",
        "3. 4 inch 和 6 inch 在 ADS/IRWST 事件时间对齐后，早期到 1600 s 压力仍不够低，说明 ADS 不是 1600 s 前压力偏差的根因；应优先看破口支路和 ACC/DVI 补水对压力的支撑。",
        "4. ACC 在低压阶段有间歇性流量尖峰，会把压力托住；如果直接削弱 ACC，可能破坏已经对齐的 ACC 启动时间和注入趋势。因此不建议先大幅削弱 ACC。",
        "",
        "## 建议的改进顺序",
        "",
        "1. 现在就应该开始改压力曲线，但不要先改 ADS 逻辑。ADS/IRWST 已经基本对齐，继续调 ADS 只会把事件时间重新弄乱。",
        "2. 第一优先级：做破口两相支路的尺寸相关调参。建议把 `k_break_twophase_Av` 从单一常数改成随破口尺寸变化的有效系数，让 2/4 inch 的中后期泄放增强，同时保留 6 inch 已经改善的趋势。",
        "3. 第二优先级：检查 ACC 注入后压力托高的问题。可以先只分析，不立刻削弱 ACC；如果破口增强后仍托压，再调 ACC 阀门名义流量或 DVI 共用支路阻力。",
        "4. 第三优先级：再看 CMT/PRHR/SG 残余换热。它们会影响长期降压，但目前 1600 s 前的主要偏差更像泄放不足和补水托压共同造成。",
        "",
        "## 推荐下一轮小步试验",
        "",
        "先不要一次性重跑所有长窗口。建议做 2/4/6 inch 的 1600 s 参数扫描，只扫破口两相支路系数，例如 `k_break_twophase_Av = 0.20, 0.30, 0.40`，观察压力检查点和破口流量。这样能在较短时间内判断压力偏高是否主要由破口泄放不足导致。",
    ]

    lines += ["", "## 当前事件节点参考", ""]
    for size in SIZES:
        events = event_summary(size)
        lines.append(
            f"- {size}: ACC={fmt(events['ACC'], 1)} s, ADS1={fmt(events['ADS1'], 1)} s, "
            f"ADS4={fmt(events['ADS4'], 1)} s, IRWST={fmt(events['IRWST'], 1)} s"
        )

    (OUT / "pressure_mismatch_diagnosis.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(OUT / "pressure_mismatch_diagnosis.md")


if __name__ == "__main__":
    main()
