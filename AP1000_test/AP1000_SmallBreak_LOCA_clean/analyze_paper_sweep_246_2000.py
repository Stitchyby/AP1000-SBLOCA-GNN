from __future__ import annotations

import csv
import math
from pathlib import Path

try:
    import pandas as pd
except Exception:  # pragma: no cover
    pd = None


ROOT = Path(__file__).resolve().parent
BREAK_TIME = 400.0
P_TRIP = 12.421e6
P_S = 11.721e6
SIZES = ["2inch", "4inch", "6inch"]
OUT_EVENTS = ROOT / "paper_sweep_246_2000_event_compare.csv"
OUT_METRICS = ROOT / "paper_sweep_246_2000_metrics.csv"
OUT_SUMMARY = ROOT / "paper_sweep_246_2000_summary.md"
OUT_XLSX = ROOT / "paper_sweep_246_2000_summary.xlsx"


def read_csv(path: Path) -> list[dict[str, float]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = []
        for raw in csv.DictReader(f):
            row = {}
            for key, value in raw.items():
                try:
                    row[key] = float(value)
                except (TypeError, ValueError):
                    row[key] = math.nan
            rows.append(row)
        return rows


def paper_targets() -> dict[str, dict[str, float]]:
    by_size = {size: {} for size in SIZES}
    with (ROOT / "paper_event_targets_table4_2.csv").open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            event = row["event"]
            for size in SIZES:
                by_size[size][event] = float(row[size])
    return by_size


def first_time(rows: list[dict[str, float]], predicate) -> float | None:
    for row in rows:
        if row.get("time", -math.inf) < BREAK_TIME:
            continue
        try:
            if predicate(row):
                return row["time"] - BREAK_TIME
        except Exception:
            pass
    return None


def detect_events(rows: list[dict[str, float]]) -> dict[str, float | None]:
    events: dict[str, float | None] = {
        "break_start": 0.0,
        "reactor_trip": first_time(rows, lambda r: r["p_pzr"] <= P_TRIP),
        "S_signal": first_time(rows, lambda r: r["p_pzr"] <= P_S),
        "CMT_injection": first_time(rows, lambda r: r.get("m_CMT", 0.0) < -0.1),
        "RCP_coastdown": None,
        "ACC_injection": first_time(rows, lambda r: r.get("m_ACC", 0.0) > 0.1),
        "ADS1_open": first_time(rows, lambda r: r.get("ADS123_opening", 0.0) > 1e-4),
        "ADS2_open": first_time(rows, lambda r: r.get("ADS123_opening", 0.0) > (1.0 / 3.0 + 1e-3)),
        "ADS3_open": first_time(rows, lambda r: r.get("ADS123_opening", 0.0) > (2.0 / 3.0 + 1e-3)),
        "ADS4_open": first_time(rows, lambda r: r.get("ADS4_opening", 0.0) > 1e-4),
        "IRWST_injection": first_time(rows, lambda r: r.get("m_IRWST", 0.0) > 0.01),
    }
    if events["S_signal"] is not None:
        events["RCP_coastdown"] = events["S_signal"] + 7.3
    return events


def value_at_relative(rows: list[dict[str, float]], t_rel: float, key: str) -> float:
    target_abs = BREAK_TIME + t_rel
    return min(rows, key=lambda r: abs(r["time"] - target_abs))[key]


def main() -> None:
    paper = paper_targets()
    event_rows = []
    metric_rows = []
    all_models: dict[str, dict[str, float | None]] = {}

    for size in SIZES:
        path = ROOT / f"paper_sweep_{size}_2000.csv"
        if not path.exists():
            continue
        rows = read_csv(path)
        model = detect_events(rows)
        all_models[size] = model
        for event, target in paper[size].items():
            got = model.get(event)
            event_rows.append({
                "size": size,
                "event": event,
                "paper_s": target,
                "model_s": "" if got is None else got,
                "delta_s": "" if got is None else got - target,
            })
        post_break = [r for r in rows if r["time"] >= BREAK_TIME]
        metric_rows.append({
            "size": size,
            "p_rel_200_MPa": value_at_relative(rows, 200, "p_pzr") / 1e6,
            "p_rel_400_MPa": value_at_relative(rows, 400, "p_pzr") / 1e6,
            "p_rel_800_MPa": value_at_relative(rows, 800, "p_pzr") / 1e6,
            "p_rel_1200_MPa": value_at_relative(rows, 1200, "p_pzr") / 1e6,
            "p_rel_1600_MPa": value_at_relative(rows, 1600, "p_pzr") / 1e6,
            "peak_abs_break_flow_kg_s": max(abs(r.get("m_break", 0.0)) for r in post_break),
            "peak_ACC_kg_s": max(r.get("m_ACC", 0.0) for r in post_break),
            "peak_CMT_out_kg_s": max(-r.get("m_CMT", 0.0) for r in post_break),
            "peak_ADS123_kg_s": max(r.get("m_ADS123", 0.0) for r in post_break),
            "peak_ADS4_kg_s": max(r.get("m_ADS4", 0.0) for r in post_break),
            "peak_IRWST_kg_s": max(r.get("m_IRWST", 0.0) for r in post_break),
        })

    with OUT_EVENTS.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["size", "event", "paper_s", "model_s", "delta_s"])
        writer.writeheader()
        writer.writerows(event_rows)
    with OUT_METRICS.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(metric_rows[0].keys()))
        writer.writeheader()
        writer.writerows(metric_rows)

    lines = [
        "# 2/4/6 inch Paper Sweep Summary",
        "",
        "Representative 2/4/6 inch break sizes were simulated to absolute 2000 s, covering 1600 s after the 400 s break.",
        "",
        "## Event timing status",
        "",
        "| Size | Trip delta | S delta | CMT delta | ACC delta | ADS1 delta | ADS2 delta | ADS3 delta |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for size in SIZES:
        if size not in all_models:
            continue
        cells = []
        for event in ["reactor_trip", "S_signal", "CMT_injection", "ACC_injection", "ADS1_open", "ADS2_open", "ADS3_open"]:
            got = all_models[size].get(event)
            if got is None:
                cells.append("n/a")
            else:
                cells.append(f"{got - paper[size][event]:+.1f}")
        lines.append(f"| {size} | " + " | ".join(cells) + " |")

    lines += [
        "",
        "## Pressure checkpoints after break",
        "",
        "| Size | 200 s | 400 s | 800 s | 1200 s | 1600 s | peak break kg/s |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in metric_rows:
        lines.append(
            f"| {row['size']} | {row['p_rel_200_MPa']:.3f} | {row['p_rel_400_MPa']:.3f} | "
            f"{row['p_rel_800_MPa']:.3f} | {row['p_rel_1200_MPa']:.3f} | "
            f"{row['p_rel_1600_MPa']:.3f} | {row['peak_abs_break_flow_kg_s']:.1f} |"
        )

    lines += [
        "",
        "## First diagnosis",
        "",
        "- This summary is now on the same relative-time basis as the paper figures.",
        "- If 2/4/6 inch pressures remain systematically above the paper curves, the model is depressurizing too slowly in the post-break window.",
        "- The strongest physical suspects are the break critical-flow representation, the shared CMT/ACC line suppression, and the lumped ADS/IRWST equivalent paths.",
    ]
    OUT_SUMMARY.write_text("\n".join(lines) + "\n", encoding="utf-8")

    if pd is not None:
        with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
            pd.DataFrame(event_rows).to_excel(writer, sheet_name="events", index=False)
            pd.DataFrame(metric_rows).to_excel(writer, sheet_name="metrics", index=False)
            for size in SIZES:
                path = ROOT / f"paper_sweep_{size}_2000.csv"
                if path.exists():
                    pd.read_csv(path).to_excel(writer, sheet_name=size, index=False)

    print(f"wrote {OUT_EVENTS.name}")
    print(f"wrote {OUT_METRICS.name}")
    print(f"wrote {OUT_SUMMARY.name}")
    if OUT_XLSX.exists():
        print(f"wrote {OUT_XLSX.name}")


if __name__ == "__main__":
    main()
