from __future__ import annotations

import csv
import math
from pathlib import Path

try:
    import pandas as pd
    from openpyxl.chart import LineChart, Reference
except Exception:  # pragma: no cover - optional reporting dependency
    pd = None
    LineChart = None
    Reference = None


ROOT = Path(__file__).resolve().parent
BREAK_TIME = 400.0
P_TRIP = 12.421e6
P_S = 11.721e6

PAPER_EVENTS = ROOT / "paper_event_targets_table4_2.csv"
MODEL_2IN = ROOT / "asymmetric_physical_5400.csv"
OUT_EVENTS = ROOT / "paper_alignment_events_2inch.csv"
OUT_SUMMARY = ROOT / "paper_alignment_summary.md"
OUT_XLSX = ROOT / "paper_alignment_2inch.xlsx"


def read_rows(path: Path) -> list[dict[str, float]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows: list[dict[str, float]] = []
        for raw in reader:
            row: dict[str, float] = {}
            for key, value in raw.items():
                if key is None:
                    continue
                try:
                    row[key] = float(value)
                except (TypeError, ValueError):
                    row[key] = math.nan
            rows.append(row)
        return rows


def first_time(rows: list[dict[str, float]], predicate) -> float | None:
    for row in rows:
        if row.get("time", -math.inf) < BREAK_TIME:
            continue
        try:
            if predicate(row):
                return row["time"] - BREAK_TIME
        except Exception:
            continue
    return None


def load_paper_2inch() -> dict[str, float]:
    targets: dict[str, float] = {}
    with PAPER_EVENTS.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            targets[row["event"]] = float(row["2inch"])
    return targets


def detect_model_events(rows: list[dict[str, float]]) -> dict[str, float | None]:
    return {
        "break_start": 0.0,
        "reactor_trip": first_time(rows, lambda r: r["p_pzr"] <= P_TRIP),
        "S_signal": first_time(rows, lambda r: r["p_pzr"] <= P_S),
        "CMT_injection": first_time(rows, lambda r: r.get("m_CMT", 0.0) < -0.1),
        "RCP_coastdown": None,
        "ACC_injection": first_time(rows, lambda r: r.get("m_ACC", 0.0) > 0.1),
        "ADS1_open": first_time(rows, lambda r: r.get("ADS123_flow", 0.0) > 1e-4),
        "ADS2_open": first_time(rows, lambda r: r.get("ADS123_flow", 0.0) > (1.0 / 3.0 + 1e-3)),
        "ADS3_open": first_time(rows, lambda r: r.get("ADS123_flow", 0.0) > (2.0 / 3.0 + 1e-3)),
        "ADS4_open": first_time(rows, lambda r: r.get("ADS4_opening", 0.0) > 1e-4),
        "IRWST_injection": first_time(rows, lambda r: r.get("m_IRWST", 0.0) > 0.01),
    }


def enrich_derived_events(events: dict[str, float | None]) -> None:
    if events.get("S_signal") is not None:
        # Current control model hard-codes RCP_delay_after_S=7.3 s.
        events["RCP_coastdown"] = events["S_signal"] + 7.3


def write_event_comparison(paper: dict[str, float], model: dict[str, float | None]) -> None:
    event_order = list(paper.keys())
    with OUT_EVENTS.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["event", "paper_2inch_s", "model_2inch_s", "delta_s", "abs_delta_s"])
        for event in event_order:
            m = model.get(event)
            p = paper[event]
            delta = "" if m is None else m - p
            writer.writerow([event, p, "" if m is None else m, delta, "" if m is None else abs(delta)])


def write_summary(rows: list[dict[str, float]], paper: dict[str, float], model: dict[str, float | None]) -> None:
    p1600 = min(rows, key=lambda r: abs(r["time"] - 1600.0))["p_pzr"] / 1e6
    p2400 = min(rows, key=lambda r: abs(r["time"] - 2400.0))["p_pzr"] / 1e6
    p5400 = rows[-1]["p_pzr"] / 1e6
    peak_break = max(abs(r.get("m_break", 0.0)) for r in rows if r["time"] >= BREAK_TIME)
    peak_acc = max(r.get("m_ACC", 0.0) for r in rows if r["time"] >= BREAK_TIME)
    peak_irwst = max(r.get("m_IRWST", 0.0) for r in rows if r["time"] >= BREAK_TIME)

    lines = [
        "# Paper Alignment Snapshot",
        "",
        "Baseline result: `asymmetric_physical_5400.csv`.",
        "",
        "## 2-inch event timing",
        "",
        "| Event | Paper (s) | Model (s) | Delta (s) |",
        "|---|---:|---:|---:|",
    ]
    for event, target in paper.items():
        value = model.get(event)
        if value is None:
            lines.append(f"| {event} | {target:.3f} | n/a | n/a |")
        else:
            lines.append(f"| {event} | {target:.3f} | {value:.3f} | {value - target:+.3f} |")

    lines += [
        "",
        "## Curve-level checks from current model",
        "",
        f"- Pressurizer pressure at 1600 s absolute time: {p1600:.3f} MPa.",
        f"- Pressurizer pressure at 2400 s absolute time: {p2400:.3f} MPa.",
        f"- Pressurizer pressure at 5400 s absolute time: {p5400:.3f} MPa.",
        f"- Peak absolute break flow after break: {peak_break:.3f} kg/s.",
        f"- Peak ACC injection after break: {peak_acc:.3f} kg/s.",
        f"- Peak IRWST injection after break: {peak_irwst:.3f} kg/s.",
        "",
        "## Interpretation",
        "",
        "- Table 4.2 can be compared exactly because event times are numeric.",
        "- Figures 4.2-4.4 are bitmap curves in the provided screenshots; rigorous curve matching still needs digitized paper data.",
        "- The current ADS4 is one hydraulic equivalent valve for ADS4 A/B total flow area. This is acceptable for pressure/event comparison, but a diagram label or two half-area parallel valves would be clearer for reporting.",
    ]
    OUT_SUMMARY.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_xlsx() -> None:
    if pd is None:
        return
    df_model = pd.read_csv(MODEL_2IN)
    df_events = pd.read_csv(OUT_EVENTS)
    with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
        df_events.to_excel(writer, sheet_name="event_compare_2inch", index=False)
        df_model[[
            "time",
            "p_pzr",
            "m_break",
            "m_CMT",
            "m_ACC",
            "m_ADS123",
            "m_ADS4",
            "m_IRWST",
            "CMT_mass_frac",
        ]].to_excel(writer, sheet_name="model_timeseries_2inch", index=False)
        wb = writer.book
        ws = wb["model_timeseries_2inch"]
        ws["K1"] = "p_pzr_MPa"
        for row in range(2, ws.max_row + 1):
            ws[f"K{row}"] = f"=B{row}/1000000"
        if LineChart is not None and Reference is not None:
            chart = LineChart()
            chart.title = "2-inch Model Pressure"
            chart.y_axis.title = "Pressure (MPa)"
            chart.x_axis.title = "Time (s)"
            data = Reference(ws, min_col=11, min_row=1, max_row=min(ws.max_row, 1602))
            cats = Reference(ws, min_col=1, min_row=2, max_row=min(ws.max_row, 1602))
            chart.add_data(data, titles_from_data=True)
            chart.set_categories(cats)
            chart.height = 10
            chart.width = 18
            ws.add_chart(chart, "M2")

            flow_chart = LineChart()
            flow_chart.title = "2-inch Model Safety/Break Flows"
            flow_chart.y_axis.title = "Mass flow (kg/s)"
            flow_chart.x_axis.title = "Time (s)"
            data = Reference(ws, min_col=3, max_col=8, min_row=1, max_row=ws.max_row)
            cats = Reference(ws, min_col=1, min_row=2, max_row=ws.max_row)
            flow_chart.add_data(data, titles_from_data=True)
            flow_chart.set_categories(cats)
            flow_chart.height = 12
            flow_chart.width = 22
            ws.add_chart(flow_chart, "M22")


def main() -> None:
    if not MODEL_2IN.exists():
        raise FileNotFoundError(MODEL_2IN)
    rows = read_rows(MODEL_2IN)
    paper = load_paper_2inch()
    model = detect_model_events(rows)
    enrich_derived_events(model)
    write_event_comparison(paper, model)
    write_summary(rows, paper, model)
    write_xlsx()
    print(f"wrote {OUT_EVENTS.name}")
    print(f"wrote {OUT_SUMMARY.name}")
    if OUT_XLSX.exists():
        print(f"wrote {OUT_XLSX.name}")


if __name__ == "__main__":
    main()
