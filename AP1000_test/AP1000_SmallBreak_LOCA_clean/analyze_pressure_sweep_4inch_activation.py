from __future__ import annotations

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "paper_compare_outputs"
BREAK_TIME = 400.0
CASES = {
    "base": "原始 4.5/3.5 MPa",
    "p50_40": "5.0/4.0 MPa",
    "p55_45": "5.5/4.5 MPa",
    "p55_40": "5.5/4.0 MPa",
}
CHECK_TIMES = [400, 800, 1200, 1600]


def load_paper_pressure() -> list[tuple[float, float]]:
    pts = []
    with (OUT / "paper_pressure_digitized_246.csv").open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["series"] == "4inch":
                pts.append((float(row["time_s"]), float(row["pressure_MPa"])))
    return pts


def nearest(pts: list[tuple[float, float]], t: float) -> float:
    return min(pts, key=lambda p: abs(p[0] - t))[1]


def read_rows(path: Path) -> list[dict[str, float]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]


def row_at(rows: list[dict[str, float]], rel_t: float) -> dict[str, float]:
    target = BREAK_TIME + rel_t
    return min(rows, key=lambda r: abs(r["time"] - target))


def main() -> None:
    paper = load_paper_pressure()
    md = [
        "# 4 inch 两相支路启用区间压力扫描",
        "",
        "保持 `k_break_twophase_Av=0.20` 不变，只调整 `break_twophase_p_high / break_twophase_p_low`，用于判断压力偏高是否来自两相支路进入太晚。",
        "",
        "| 方案 | 启用区间 | 平均绝对压力偏差(MPa) | 400s | 800s | 1200s | 1600s |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    csv_rows = []
    for case, label in CASES.items():
        path = ROOT / f"pressure_sweep_4inch_{case}_activation_2000.csv"
        if not path.exists():
            md.append(f"| {case} | {label} | 未完成 |  |  |  |  |")
            continue
        rows = read_rows(path)
        deltas = []
        for t in CHECK_TIMES:
            r = row_at(rows, t)
            model_p = r["p_pzr"] / 1e6
            paper_p = nearest(paper, t)
            delta = model_p - paper_p
            deltas.append(delta)
            csv_rows.append({
                "case": case,
                "label": label,
                "time_after_break_s": t,
                "paper_MPa": paper_p,
                "model_MPa": model_p,
                "delta_MPa": delta,
                "break_flow_kg_s": r["m_break_flash"] + r["m_break_twoPhase"],
                "ACC_kg_s": r["m_ACC"],
            })
        mae = sum(abs(x) for x in deltas) / len(deltas)
        md.append(f"| {case} | {label} | {mae:.3f} | " + " | ".join(f"{d:.3f}" for d in deltas) + " |")
    if csv_rows:
        with (OUT / "pressure_sweep_4inch_activation_2000.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()))
            w.writeheader()
            w.writerows(csv_rows)
    out = OUT / "pressure_sweep_4inch_activation_2000.md"
    out.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
