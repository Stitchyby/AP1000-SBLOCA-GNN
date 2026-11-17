from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
from iapws import IAPWS97

REPO = Path(r"D:\TRANSFORM_Codex\TRANSFORM")
TEST_DIR = REPO / "AP1000_test"
sys.path.insert(0, str(TEST_DIR))
from analyze_symmetry_mat import DymolaResult  # noqa: E402

OUT = TEST_DIR / "Baseline_246_Unified_PRHR355_20260820"
PAPER_CSV = TEST_DIR / "BreakFlow_2inch4inch_Comparison_20261013" / "break_flow_comparison_data_0_200s.csv"
BREAK_TIME = 400.0
WINDOW_END = 100.0

CASES = {
    "2-inch": OUT / "2inch_500_B1" / "B1_2inch_500.mat",
    "4-inch": OUT / "4inch_500_B1" / "B1_4inch_500.mat",
}

FONT_PATH = Path(r"C:\Windows\Fonts\msyh.ttc")
if FONT_PATH.exists():
    font_manager.fontManager.addfont(str(FONT_PATH))
    plt.rcParams["font.family"] = "Microsoft YaHei"
else:
    plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["axes.unicode_minus"] = False


def phase_from_if97(p_pa: float, h_j_kg: float) -> tuple[str, str, int | None, float | None, float | None]:
    try:
        state = IAPWS97(P=p_pa / 1e6, h=h_j_kg / 1e3)
        region = int(state.region)
        quality = float(state.x) if state.x is not None else None
        temperature = float(state.T)
        if region == 4:
            return "两相", "两相混合物", region, quality, temperature
        if "Liquid" in state.phase:
            return "单相", "单相液体", region, quality, temperature
        if "Vapour" in state.phase or "Gas" in state.phase:
            return "单相", "单相蒸汽", region, quality, temperature
        return "单相", f"单相（{state.phase}）", region, quality, temperature
    except Exception:
        return "未知", "IF97状态求解失败", None, None, None


def read_paper() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    with PAPER_CSV.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("source") != "论文":
                continue
            try:
                time = float(row["time_after_break_s"])
                flow = float(row["mass_flow_kg_s"])
            except (TypeError, ValueError):
                continue
            if not (0 <= time <= WINDOW_END):
                continue
            case = row["case"]
            rows.append({
                "source": "论文",
                "case": case,
                "break_size_in": int(case.split("-")[0]),
                "time_after_break_s": time,
                "simulation_time_s": None,
                "upstream_pressure_raw_Pa": None,
                "upstream_pressure_raw_MPa": None,
                "upstream_enthalpy_raw_J_kg": None,
                "upstream_enthalpy_raw_kJ_kg": None,
                "upstream_phase_category": None,
                "upstream_phase_detail": None,
                "upstream_IF97_region": None,
                "upstream_quality": None,
                "upstream_temperature_K": None,
                "mass_flow_kg_s": flow,
                "source_result_file": str(PAPER_CSV),
                "source_sample_index": None,
                "model_variable": None,
            })
    return rows


def read_model(case: str, path: Path) -> list[dict[str, object]]:
    result = DymolaResult(path)
    time = np.asarray(result.time, dtype=float)
    keep = (time >= BREAK_TIME) & (time <= BREAK_TIME + WINDOW_END)
    rows: list[dict[str, object]] = []
    p = np.asarray(result.series("PHS.breakmodel.p_up_raw"), dtype=float)
    h = np.asarray(result.series("PHS.breakmodel.h_up_raw"), dtype=float)
    flow = np.asarray(result.series("PHS.breakmodel.m_break"), dtype=float)
    for idx in np.flatnonzero(keep):
        phase, detail, region, quality, temp = phase_from_if97(float(p[idx]), float(h[idx]))
        rows.append({
            "source": "MLP",
            "case": case,
            "break_size_in": int(case.split("-")[0]),
            "time_after_break_s": float(time[idx] - BREAK_TIME),
            "simulation_time_s": float(time[idx]),
            "upstream_pressure_raw_Pa": float(p[idx]),
            "upstream_pressure_raw_MPa": float(p[idx] / 1e6),
            "upstream_enthalpy_raw_J_kg": float(h[idx]),
            "upstream_enthalpy_raw_kJ_kg": float(h[idx] / 1e3),
            "upstream_phase_category": phase,
            "upstream_phase_detail": detail,
            "upstream_IF97_region": region,
            "upstream_quality": quality,
            "upstream_temperature_K": temp,
            "mass_flow_kg_s": float(flow[idx]),
            "source_result_file": str(path),
            "source_sample_index": int(idx),
            "model_variable": "PHS.breakmodel.m_break",
        })
    return rows


def save_csv(rows: list[dict[str, object]]) -> Path:
    path = OUT / "break_flow_comparison_400_500s_0_100s.csv"
    fields = list(rows[0])
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return path


def plot(rows: list[dict[str, object]]) -> Path:
    colors = {"2-inch": "#1f77b4", "4-inch": "#d95f02"}
    markers = {"2-inch": "o", "4-inch": "s"}
    fig, ax = plt.subplots(figsize=(9.2, 5.8), constrained_layout=True)
    for case in ("2-inch", "4-inch"):
        model = [r for r in rows if r["case"] == case and r["source"] == "MLP"]
        paper = [r for r in rows if r["case"] == case and r["source"] == "论文"]
        ax.plot([r["time_after_break_s"] for r in model], [r["mass_flow_kg_s"] for r in model], color=colors[case], linewidth=2.2, label=f"{case} MLP")
        ax.plot([r["time_after_break_s"] for r in paper], [r["mass_flow_kg_s"] for r in paper], color=colors[case], linestyle="--", linewidth=1.4, marker=markers[case], markersize=4.8, markerfacecolor="white", markeredgewidth=1.1, label=f"{case} 论文")
    ax.set_title("破口后 0–100 s 质量流量对比")
    ax.set_xlabel("破口后时间 (s)")
    ax.set_ylabel("破口质量流量 (kg/s)")
    ax.set_xlim(0, WINDOW_END)
    ax.set_ylim(bottom=0)
    ax.grid(True, color="#d9d9d9", linewidth=0.8, alpha=0.8)
    ax.legend(frameon=True, framealpha=0.95)
    path = OUT / "break_flow_comparison_400_500s_0_100s.png"
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return path


def main() -> None:
    rows = read_paper()
    for case, path in CASES.items():
        rows.extend(read_model(case, path))
    rows.sort(key=lambda r: (r["case"], 0 if r["source"] == "论文" else 1, r["time_after_break_s"]))
    csv_path = save_csv(rows)
    plot_path = plot(rows)
    summary = {
        "rows": len(rows),
        "groups": {f"{case}/{source}": sum(r["case"] == case and r["source"] == source for r in rows) for case in CASES for source in ("论文", "MLP")},
        "csv": str(csv_path),
        "plot": str(plot_path),
    }
    (OUT / "break_flow_comparison_400_500s_0_100s_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
