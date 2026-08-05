from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Callable

import pandas as pd
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent
BREAK_TIME = 400.0
SIZES = {
    "2inch": {
        "csv": ROOT / "compare_2inch_5400.csv",
        "paper_xlim": 5000,
        "paper_event_col": "2inch",
    },
    "4inch": {
        "csv": ROOT / "compare_4inch_3800.csv",
        "paper_xlim": 3600,
        "paper_event_col": "4inch",
    },
    "6inch": {
        "csv": ROOT / "compare_6inch_3000.csv",
        "paper_xlim": 3000,
        "paper_event_col": "6inch",
    },
}
PAPER_EVENTS = ROOT / "paper_event_targets_table4_2.csv"
OUT_DIR = ROOT / "paper_compare_outputs"
OUT_DIR.mkdir(exist_ok=True)

PAPER_PRESSURE_IMAGE = Path(r"C:\Users\Lenovo\AppData\Local\Temp\codex-clipboard-ef382f50-9154-4427-9a14-a639ee9fa69d.png")
PAPER_BREAK_IMAGE = Path(r"C:\Users\Lenovo\AppData\Local\Temp\codex-clipboard-3d2fb1a3-1ef7-4ea9-8d88-326a7d78a77f.png")
PAPER_INJECTION_IMAGE = Path(r"C:\Users\Lenovo\AppData\Local\Temp\codex-clipboard-ff539027-cf5b-41f2-baa6-6c7123bef4c6.png")

COLOR_BG = (248, 249, 252)
COLOR_AX = (60, 66, 82)
COLOR_GRID = (219, 223, 232)
COLOR_TEXT = (28, 31, 38)
COLORS = {
    "2inch": (45, 45, 45),
    "4inch": (210, 60, 60),
    "6inch": (60, 95, 220),
    "CMT": (35, 35, 35),
    "ACC": (210, 60, 60),
    "IRWST": (40, 90, 210),
}


def load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = []
    if bold:
        candidates += [
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\msyhbd.ttc",
        ]
    candidates += [
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\msyh.ttc",
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


FONT_24 = load_font(24, bold=True)
FONT_18 = load_font(18, bold=True)
FONT_16 = load_font(16)
FONT_14 = load_font(14)


def read_rows(path: Path) -> list[dict[str, float]]:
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


def rel_series(rows: list[dict[str, float]], key: str, stop_rel: float | None = None) -> list[tuple[float, float]]:
    pts = []
    for row in rows:
        t_rel = row["time"] - BREAK_TIME
        if t_rel < 0:
            continue
        if stop_rel is not None and t_rel > stop_rel:
            continue
        pts.append((t_rel, row[key]))
    return pts


def first_rel(rows: list[dict[str, float]], pred: Callable[[dict[str, float]], bool]) -> float | None:
    for row in rows:
        if row["time"] < BREAK_TIME:
            continue
        if pred(row):
            return row["time"] - BREAK_TIME
    return None


def detect_events(rows: list[dict[str, float]]) -> dict[str, float | None]:
    return {
        "reactor_trip": first_rel(rows, lambda r: r["p_pzr"] <= 12.421e6),
        "S_signal": first_rel(rows, lambda r: r["p_pzr"] <= 11.721e6),
        "CMT_injection": first_rel(rows, lambda r: r["m_CMT"] < -0.1),
        "ACC_injection": first_rel(rows, lambda r: r["m_ACC"] > 0.1),
        "ADS1_open": first_rel(rows, lambda r: r["ADS123_opening"] > 1e-4),
        "ADS2_open": first_rel(rows, lambda r: r["ADS123_opening"] > 1 / 3 + 1e-3),
        "ADS3_open": first_rel(rows, lambda r: r["ADS123_opening"] > 2 / 3 + 1e-3),
        "ADS4_open": first_rel(rows, lambda r: r["ADS4_opening"] > 1e-4),
        "IRWST_injection": first_rel(rows, lambda r: r["m_IRWST"] > 0.01),
    }


def load_paper_events() -> pd.DataFrame:
    return pd.read_csv(PAPER_EVENTS)


def line_plot(
    path: Path,
    title: str,
    subtitle: str,
    x_label: str,
    y_label: str,
    series: list[tuple[str, list[tuple[float, float]], tuple[int, int, int]]],
    x_max: float,
    y_min: float,
    y_max: float,
    x_ticks: int,
    y_ticks: int,
) -> None:
    w, h = 1100, 720
    left, right, top, bottom = 95, 60, 95, 85
    plot_w = w - left - right
    plot_h = h - top - bottom
    img = Image.new("RGB", (w, h), COLOR_BG)
    draw = ImageDraw.Draw(img)

    draw.text((40, 28), title, fill=COLOR_TEXT, font=FONT_24)
    draw.text((40, 58), subtitle, fill=(95, 101, 117), font=FONT_14)

    def x_px(x: float) -> float:
        return left + (x / x_max) * plot_w

    def y_px(y: float) -> float:
        return top + (y_max - y) / (y_max - y_min) * plot_h

    for i in range(x_ticks + 1):
        x = x_max * i / x_ticks
        px = x_px(x)
        draw.line((px, top, px, top + plot_h), fill=COLOR_GRID, width=1)
        draw.text((px - 12, top + plot_h + 8), f"{int(x)}", fill=COLOR_AX, font=FONT_14)
    for i in range(y_ticks + 1):
        y = y_min + (y_max - y_min) * i / y_ticks
        py = y_px(y)
        draw.line((left, py, left + plot_w, py), fill=COLOR_GRID, width=1)
        label = f"{y:.1f}" if y_max <= 30 else f"{int(y)}"
        draw.text((18, py - 8), label, fill=COLOR_AX, font=FONT_14)

    draw.line((left, top, left, top + plot_h), fill=COLOR_AX, width=2)
    draw.line((left, top + plot_h, left + plot_w, top + plot_h), fill=COLOR_AX, width=2)
    draw.text((w // 2 - 70, h - 38), x_label, fill=COLOR_TEXT, font=FONT_16)
    draw.text((18, top - 26), y_label, fill=COLOR_TEXT, font=FONT_16)

    legend_x = w - 215
    legend_y = 34
    draw.rounded_rectangle((legend_x, legend_y, w - 28, legend_y + 26 * len(series) + 18),
                           radius=14, fill=(255, 255, 255), outline=(214, 218, 228))
    for i, (name, pts, color) in enumerate(series):
        y0 = legend_y + 12 + i * 26
        draw.line((legend_x + 14, y0 + 9, legend_x + 50, y0 + 9), fill=color, width=4)
        draw.text((legend_x + 60, y0), name, fill=COLOR_TEXT, font=FONT_14)
        mapped = []
        for x, y in pts:
            if math.isnan(y):
                continue
            mapped.append((x_px(x), y_px(max(y_min, min(y_max, y)))))
        if len(mapped) >= 2:
            draw.line(mapped, fill=color, width=3)

    img.save(path)


def crop_paper_injection_panels() -> dict[str, Path]:
    out = {}
    if not PAPER_INJECTION_IMAGE.exists():
        return out
    img = Image.open(PAPER_INJECTION_IMAGE)
    w, h = img.size
    panels = {
        "2inch": (0, 0, w // 2, h // 2),
        "4inch": (w // 2, 0, w, h // 2),
        "6inch": (0, h // 2, w // 2, h),
    }
    for name, box in panels.items():
        out_path = OUT_DIR / f"paper_injection_{name}.png"
        img.crop(box).save(out_path)
        out[name] = out_path
    return out


def event_table_markdown() -> pd.DataFrame:
    paper = load_paper_events().set_index("event")
    rows = []
    for size, cfg in SIZES.items():
        model_events = detect_events(read_rows(cfg["csv"]))
        for event in paper.index:
            p = float(paper.loc[event, cfg["paper_event_col"]])
            m = model_events.get(event)
            rows.append({
                "size": size,
                "event": event,
                "paper_s": p,
                "model_s": m,
                "delta_s": None if m is None else m - p,
            })
    return pd.DataFrame(rows)


def build_plots() -> dict[str, Path]:
    plot_paths: dict[str, Path] = {}
    rows_by_size = {size: read_rows(cfg["csv"]) for size, cfg in SIZES.items()}

    pressure_series = []
    for size in ["2inch", "4inch", "6inch"]:
        pts = [(t, p / 1e6) for t, p in rel_series(rows_by_size[size], "p_pzr", stop_rel=1600)]
        pressure_series.append((size, pts, COLORS[size]))
    p_path = OUT_DIR / "model_pressure_246.png"
    line_plot(
        p_path,
        "Model Pressure Comparison",
        "Primary-system pressure from current 1+3 asymmetric AP1000 SBLOCA model",
        "Relative time after break (s)",
        "Pressure (MPa)",
        pressure_series,
        x_max=1600,
        y_min=0,
        y_max=16,
        x_ticks=8,
        y_ticks=8,
    )
    plot_paths["pressure"] = p_path

    break_series = []
    for size in ["2inch", "4inch", "6inch"]:
        pts = []
        for row in rows_by_size[size]:
            t_rel = row["time"] - BREAK_TIME
            if 0 <= t_rel <= 1600:
                pts.append((t_rel, row["m_break_flash"] + row["m_break_twoPhase"]))
        break_series.append((size, pts, COLORS[size]))
    b_path = OUT_DIR / "model_breakflow_246.png"
    line_plot(
        b_path,
        "Model Break Flow Comparison",
        "Total break discharge = flashing branch + late-stage two-phase branch",
        "Relative time after break (s)",
        "Break flow (kg/s)",
        break_series,
        x_max=1600,
        y_min=0,
        y_max=2500,
        x_ticks=8,
        y_ticks=5,
    )
    plot_paths["break"] = b_path

    for size in ["2inch", "4inch", "6inch"]:
        rows = rows_by_size[size]
        x_max = SIZES[size]["paper_xlim"]
        cmt = []
        acc = []
        irwst = []
        for row in rows:
            t_rel = row["time"] - BREAK_TIME
            if 0 <= t_rel <= x_max:
                cmt.append((t_rel, max(0.0, -row["m_CMT"])))
                acc.append((t_rel, max(0.0, row["m_ACC"])))
                irwst.append((t_rel, max(0.0, row["m_IRWST"])))
        max_y = max([y for _, y in cmt + acc + irwst] + [1.0])
        i_path = OUT_DIR / f"model_injection_{size}.png"
        line_plot(
            i_path,
            f"Model Injection Comparison {size}",
            "CMT uses positive outflow magnitude; ACC and IRWST use injection flow",
            "Relative time after break (s)",
            "Flow (kg/s)",
            [
                ("CMT", cmt, COLORS["CMT"]),
                ("ACC", acc, COLORS["ACC"]),
                ("IRWST", irwst, COLORS["IRWST"]),
            ],
            x_max=x_max,
            y_min=0,
            y_max=max_y * 1.08,
            x_ticks=8,
            y_ticks=6,
        )
        plot_paths[f"injection_{size}"] = i_path
    return plot_paths


def build_report(plot_paths: dict[str, Path], event_df: pd.DataFrame, injection_panels: dict[str, Path]) -> Path:
    report = ROOT / "paper_compare_outputs" / "paper_compare_report.md"
    lines = [
        "# AP1000 SBLOCA 2/4/6 inch Comparison",
        "",
        "This report compares the current Modelica/TRANSFORM 1+3 asymmetric cold-leg model with the paper results.",
        "",
        "## 1. Event-time comparison",
        "",
        "| Size | Event | Paper (s) | Model (s) | Delta (s) |",
        "|---|---|---:|---:|---:|",
    ]
    for size in ["2inch", "4inch", "6inch"]:
        part = event_df[event_df["size"] == size]
        for _, row in part.iterrows():
            model_s = "n/a" if pd.isna(row["model_s"]) else f"{row['model_s']:.3f}"
            delta_s = "n/a" if pd.isna(row["delta_s"]) else f"{row['delta_s']:+.3f}"
            lines.append(
                f"| {size} | {row['event']} | {row['paper_s']:.3f} | {model_s} | {delta_s} |"
            )
    lines += [
        "",
        "## 2. RCS pressure comparison",
        "",
        "Paper figure:",
        f"![paper pressure]({PAPER_PRESSURE_IMAGE})",
        "",
        "Current model:",
        f"![model pressure]({plot_paths['pressure']})",
        "",
        "## 3. Break-flow comparison",
        "",
        "Paper figure:",
        f"![paper break]({PAPER_BREAK_IMAGE})",
        "",
        "Current model:",
        f"![model break]({plot_paths['break']})",
        "",
        "## 4. CMT / ACC / IRWST flow comparison",
        "",
        "The paper curve is a screenshot, so this section is qualitative unless the paper is digitized.",
        "",
        "### 2 inch",
        f"![paper inject 2inch]({injection_panels.get('2inch', PAPER_INJECTION_IMAGE)})",
        f"![model inject 2inch]({plot_paths['injection_2inch']})",
        "",
        "### 4 inch",
        f"![paper inject 4inch]({injection_panels.get('4inch', PAPER_INJECTION_IMAGE)})",
        f"![model inject 4inch]({plot_paths['injection_4inch']})",
        "",
        "### 6 inch",
        f"![paper inject 6inch]({injection_panels.get('6inch', PAPER_INJECTION_IMAGE)})",
        f"![model inject 6inch]({plot_paths['injection_6inch']})",
        "",
        "## 5. Current judgement",
        "",
        "- `2 inch`: event sequence is close to the paper; long-term pressure remains somewhat higher than the paper curve.",
        "- `4 inch`: early timing is close, and the pressure trend now matches the paper order better, but the model still depressurizes a bit slowly in the middle window.",
        "- `6 inch`: the revised break model improves late depressurization substantially, but ADS/IRWST still do not trigger on the paper schedule, so the safety-injection sequence is still mismatched.",
    ]
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report


def main() -> None:
    injection_panels = crop_paper_injection_panels()
    plots = build_plots()
    event_df = event_table_markdown()
    event_df.to_csv(OUT_DIR / "event_compare_246.csv", index=False, encoding="utf-8-sig")
    report = build_report(plots, event_df, injection_panels)
    print(f"wrote {report}")


if __name__ == "__main__":
    main()
