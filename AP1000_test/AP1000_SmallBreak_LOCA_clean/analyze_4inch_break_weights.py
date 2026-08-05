from __future__ import annotations

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parent
BREAK_TIME = 400.0


def read_rows(path: Path) -> list[dict[str, float]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return [{k: float(v) for k, v in row.items()} for row in csv.DictReader(f)]


def nearest(rows: list[dict[str, float]], rel_t: float) -> dict[str, float]:
    target = BREAK_TIME + rel_t
    return min(rows, key=lambda r: abs(r["time"] - target))


def main() -> None:
    candidates = [
        ROOT / "diagnose_4inch_break_weights_4100.csv",
        ROOT / "diagnose_4inch_break_weights_3800.csv",
    ]
    rows = read_rows(next(p for p in candidates if p.exists()))
    lines = [
        "# 4 inch 破口两相支路权重诊断",
        "",
        "| 破口后时间(s) | p_pzr(MPa) | subcool(K) | 过冷权重 | 压力启用 | 两相总权重 | flash流量 | 两相流量 | ACC |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for rel in [200, 400, 600, 800, 1000, 1200, 1400, 1600]:
        r = nearest(rows, rel)
        lines.append(
            f"| {rel} | {r['p_pzr']/1e6:.3f} | {r['subcool_breakInlet']:.2f} | "
            f"{r['flashSubcoolWeight']:.3f} | {r['twoPhasePressureEnable']:.3f} | "
            f"{r['twoPhaseWeight']:.3f} | {r['m_break_flash']:.1f} | "
            f"{r['m_break_twoPhase']:.1f} | {r['m_ACC']:.1f} |"
        )

    weights = [r["twoPhaseWeight"] for r in rows if r["time"] >= BREAK_TIME]
    p_en = [r["twoPhasePressureEnable"] for r in rows if r["time"] >= BREAK_TIME]
    sub = [r["flashSubcoolWeight"] for r in rows if r["time"] >= BREAK_TIME]
    lines += [
        "",
        "## 判断",
        "",
        f"- 两相总权重最大值：{max(weights):.3f}",
        f"- 压力启用最大值：{max(p_en):.3f}",
        f"- 过冷 flash 权重最小值：{min(sub):.3f}",
        "",
        "如果压力启用已经接近 1，但两相流量仍偏小，说明主要该调 `k_break_twophase_Av`。",
        "如果压力启用长期偏低，说明两相支路进入太晚，优先调 `break_twophase_p_high/low`。",
        "如果过冷权重长期接近 1，说明入口仍被判断为过冷液体，优先调 `break_subcool_high/low`。",
    ]
    out = ROOT / "paper_compare_outputs" / "diagnose_4inch_break_weights.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
