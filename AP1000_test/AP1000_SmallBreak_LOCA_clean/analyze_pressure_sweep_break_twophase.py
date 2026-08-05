from __future__ import annotations

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "paper_compare_outputs"
BREAK_TIME = 400.0
SIZES = ["2inch", "4inch", "6inch"]
KS = [0.20, 0.35, 0.50]
CHECK_TIMES = [400, 800, 1200, 1600]


def load_paper_pressure() -> dict[str, list[tuple[float, float]]]:
    data = {s: [] for s in SIZES}
    with (OUT / "paper_pressure_digitized_246.csv").open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row["series"] in data:
                data[row["series"]].append((float(row["time_s"]), float(row["pressure_MPa"])))
    return data


def nearest(pts: list[tuple[float, float]], t: float) -> float:
    return min(pts, key=lambda p: abs(p[0] - t))[1]


def read_rows(path: Path) -> list[dict[str, float]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = []
        for raw in csv.DictReader(f):
            rows.append({k: float(v) for k, v in raw.items()})
        return rows


def row_at(rows: list[dict[str, float]], rel_t: float) -> dict[str, float]:
    target = BREAK_TIME + rel_t
    return min(rows, key=lambda r: abs(r["time"] - target))


def main() -> None:
    paper = load_paper_pressure()
    rows_out = []
    md = [
        "# 破口两相支路系数压力扫描",
        "",
        "扫描参数：`k_break_twophase_Av = 0.20, 0.35, 0.50`，仿真到绝对 2000 s，比较破口后 400/800/1200/1600 s 压力。",
        "",
        "| 工况 | k | 平均绝对压力偏差 (MPa) | 400s偏差 | 800s偏差 | 1200s偏差 | 1600s偏差 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for size in SIZES:
        best = None
        for k in KS:
            tag = int(100 * k)
            path = ROOT / f"pressure_sweep_{size}_k{tag}_1600.csv"
            if not path.exists():
                md.append(f"| {size} | {k:.2f} | 未完成 |  |  |  |  |")
                continue
            rows = read_rows(path)
            deltas = []
            for t in CHECK_TIMES:
                r = row_at(rows, t)
                model_p = r["p_pzr"] / 1e6
                paper_p = nearest(paper[size], t)
                delta = model_p - paper_p
                deltas.append(delta)
                rows_out.append({
                    "size": size,
                    "k_break_twophase_Av": k,
                    "time_after_break_s": t,
                    "paper_MPa": paper_p,
                    "model_MPa": model_p,
                    "delta_MPa": delta,
                    "break_flow_kg_s": r["m_break_flash"] + r["m_break_twoPhase"],
                    "ACC_kg_s": r["m_ACC"],
                })
            mae = sum(abs(x) for x in deltas) / len(deltas)
            if best is None or mae < best[0]:
                best = (mae, k)
            md.append(
                f"| {size} | {k:.2f} | {mae:.3f} | "
                + " | ".join(f"{d:.3f}" for d in deltas)
                + " |"
            )
        md.append(f"| {size} 最优 | {best[1]:.2f} | {best[0]:.3f} |  |  |  |  |")

    with (OUT / "pressure_sweep_break_twophase_1600.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows_out[0].keys()))
        writer.writeheader()
        writer.writerows(rows_out)
    (OUT / "pressure_sweep_break_twophase_1600.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(OUT / "pressure_sweep_break_twophase_1600.md")


if __name__ == "__main__":
    main()
