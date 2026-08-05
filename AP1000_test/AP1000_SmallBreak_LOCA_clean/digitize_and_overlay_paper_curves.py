from __future__ import annotations

import csv
import math
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent
OUT = ROOT / "paper_compare_outputs"
OUT.mkdir(exist_ok=True)

BREAK_TIME = 400.0
SIZES = ["2inch", "4inch", "6inch"]
MODEL_FILES = {
    "2inch": ROOT / "compare_2inch_5400.csv",
    "4inch": ROOT / "compare_4inch_4100.csv",
    "6inch": ROOT / "compare_6inch_2500.csv",
}

PAPER_PRESSURE = Path(r"C:\Users\Lenovo\AppData\Local\Temp\codex-clipboard-ef382f50-9154-4427-9a14-a639ee9fa69d.png")
PAPER_BREAK = Path(r"C:\Users\Lenovo\AppData\Local\Temp\codex-clipboard-3d2fb1a3-1ef7-4ea9-8d88-326a7d78a77f.png")
PAPER_INJECTION = Path(r"C:\Users\Lenovo\AppData\Local\Temp\codex-clipboard-ff539027-cf5b-41f2-baa6-6c7123bef4c6.png")

COLORS = {
    "2inch": (35, 35, 35),
    "4inch": (220, 40, 40),
    "6inch": (55, 80, 230),
    "CMT": (35, 35, 35),
    "ACC": (220, 40, 40),
    "IRWST": (55, 80, 230),
    "model": (20, 115, 120),
    "paper": (210, 70, 70),
}


def font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    paths = []
    if bold:
        paths += [r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\msyhbd.ttc"]
    paths += [r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\msyh.ttc"]
    for p in paths:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()


F24 = font(24, True)
F18 = font(18, True)
F14 = font(14)
F12 = font(12)


def is_color(pixel: tuple[int, int, int], target: str) -> bool:
    r, g, b = pixel[:3]
    if target == "black":
        return r < 90 and g < 90 and b < 90 and max(r, g, b) - min(r, g, b) < 55
    if target == "red":
        return r > 150 and g < 115 and b < 130 and r > g + 55 and r > b + 45
    if target == "blue":
        return b > 145 and r < 120 and g < 145 and b > r + 55
    return False


def xy_to_data(x: float, y: float, box: tuple[int, int, int, int], xr: tuple[float, float], yr: tuple[float, float]) -> tuple[float, float]:
    x0, y0, x1, y1 = box
    xd = xr[0] + (x - x0) / (x1 - x0) * (xr[1] - xr[0])
    yd = yr[1] - (y - y0) / (y1 - y0) * (yr[1] - yr[0])
    return xd, yd


def digitize_curve(
    img_path: Path,
    box: tuple[int, int, int, int],
    xr: tuple[float, float],
    yr: tuple[float, float],
    color_name: str,
    mode: str = "median",
    min_pixels: int = 1,
    ignore: callable | None = None,
) -> list[tuple[float, float]]:
    img = Image.open(img_path).convert("RGB")
    x0, y0, x1, y1 = box
    pts: list[tuple[float, float]] = []
    prev_y: float | None = None
    for x in range(x0, x1 + 1):
        ys = []
        for y in range(y0, y1 + 1):
            if ignore and ignore(x, y):
                continue
            if is_color(img.getpixel((x, y)), color_name):
                ys.append(y)
        if len(ys) < min_pixels:
            continue
        if mode == "max_y_value":
            y_pick = min(ys)
        elif mode == "continuity" and prev_y is not None:
            y_pick = min(ys, key=lambda yy: abs(yy - prev_y))
        else:
            y_pick = sorted(ys)[len(ys) // 2]
        prev_y = float(y_pick)
        pts.append(xy_to_data(x, y_pick, box, xr, yr))
    return smooth_sparse(pts)


def smooth_sparse(pts: list[tuple[float, float]], window: int = 3) -> list[tuple[float, float]]:
    if len(pts) < window * 2 + 1:
        return pts
    out = []
    for i, (x, y) in enumerate(pts):
        lo = max(0, i - window)
        hi = min(len(pts), i + window + 1)
        vals = sorted(v for _, v in pts[lo:hi])
        out.append((x, vals[len(vals) // 2]))
    return out


def write_points(path: Path, rows: dict[str, list[tuple[float, float]]], y_name: str) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["series", "time_s", y_name])
        for name, pts in rows.items():
            for x, y in pts:
                w.writerow([name, f"{x:.6g}", f"{y:.6g}"])


def model_series(size: str, key: str, stop_rel: float) -> list[tuple[float, float]]:
    df = pd.read_csv(MODEL_FILES[size])
    t_rel = df["time"] - BREAK_TIME
    mask = (t_rel >= 0) & (t_rel <= stop_rel)
    if key == "pressure":
        y = df["p_pzr"] / 1e6
    elif key == "break":
        y = df["m_break_flash"] + df["m_break_twoPhase"]
    elif key == "CMT":
        y = (-df["m_CMT"]).clip(lower=0)
    elif key == "ACC":
        y = df["m_ACC"].clip(lower=0)
    elif key == "IRWST":
        y = df["m_IRWST"].clip(lower=0)
    else:
        raise ValueError(key)
    return list(zip(t_rel[mask].astype(float), y[mask].astype(float)))


def draw_overlay(
    out_path: Path,
    title: str,
    x_max: float,
    y_max: float,
    y_label: str,
    paper: dict[str, list[tuple[float, float]]],
    model: dict[str, list[tuple[float, float]]],
) -> None:
    w, h = 1200, 740
    left, right, top, bottom = 88, 44, 86, 78
    pw, ph = w - left - right, h - top - bottom
    img = Image.new("RGB", (w, h), (250, 251, 253))
    d = ImageDraw.Draw(img)
    d.text((34, 24), title, font=F24, fill=(28, 32, 40))
    d.text((34, 55), "实线 = 当前 Modelica 模型，虚线 = 论文截图数字化曲线", font=F14, fill=(92, 98, 112))

    def xp(x: float) -> float:
        return left + x / x_max * pw

    def yp(y: float) -> float:
        return top + (y_max - max(0, min(y_max, y))) / y_max * ph

    for i in range(9):
        x = x_max * i / 8
        d.line((xp(x), top, xp(x), top + ph), fill=(224, 228, 236))
        d.text((xp(x) - 14, top + ph + 10), str(int(x)), font=F12, fill=(70, 76, 90))
    for i in range(7):
        y = y_max * i / 6
        d.line((left, yp(y), left + pw, yp(y)), fill=(224, 228, 236))
        label = f"{y:.1f}" if y_max <= 30 else str(int(y))
        d.text((24, yp(y) - 7), label, font=F12, fill=(70, 76, 90))
    d.line((left, top, left, top + ph), fill=(55, 62, 78), width=2)
    d.line((left, top + ph, left + pw, top + ph), fill=(55, 62, 78), width=2)
    d.text((w // 2 - 74, h - 34), "破口后时间 (s)", font=F14, fill=(28, 32, 40))
    d.text((18, top - 28), y_label, font=F14, fill=(28, 32, 40))

    legend_x = w - 285
    legend_y = 24
    for i, size in enumerate(SIZES):
        c = COLORS[size]
        y0 = legend_y + i * 22
        d.line((legend_x, y0 + 8, legend_x + 30, y0 + 8), fill=c, width=4)
        d.line((legend_x + 92, y0 + 8, legend_x + 122, y0 + 8), fill=c, width=2)
        for sx in range(legend_x + 92, legend_x + 122, 8):
            d.line((sx, y0 + 8, sx + 4, y0 + 8), fill=(250, 251, 253), width=3)
        d.text((legend_x + 36, y0), f"{size} 模型", font=F12, fill=(28, 32, 40))
        d.text((legend_x + 128, y0), f"{size} 论文", font=F12, fill=(28, 32, 40))

    for size in SIZES:
        color = COLORS[size]
        mpts = [(xp(x), yp(y)) for x, y in model.get(size, []) if 0 <= x <= x_max]
        if len(mpts) > 1:
            d.line(mpts, fill=color, width=3)
        ppts = [(xp(x), yp(y)) for x, y in paper.get(size, []) if 0 <= x <= x_max]
        if len(ppts) > 1:
            for a, b in zip(ppts[:-1], ppts[1:]):
                if int(a[0] / 6) % 2 == 0:
                    d.line((a, b), fill=color, width=2)
    img.save(out_path)


def draw_injection_overlay(size: str, paper: dict[str, list[tuple[float, float]]], out_path: Path) -> None:
    x_max = {"2inch": 5000, "4inch": 3600, "6inch": 3000}[size]
    model = {k: model_series(size, k, x_max) for k in ["CMT", "ACC", "IRWST"]}
    y_max = max([y for pts in model.values() for _, y in pts] + [200])
    for pts in paper.values():
        for _, y in pts:
            y_max = max(y_max, y)
    y_max = max(200, y_max * 1.1)

    w, h = 1200, 720
    left, right, top, bottom = 88, 44, 82, 76
    pw, ph = w - left - right, h - top - bottom
    img = Image.new("RGB", (w, h), (250, 251, 253))
    d = ImageDraw.Draw(img)
    d.text((34, 22), f"{size} CMT / ACC / IRWST 注入流量对比", font=F24, fill=(28, 32, 40))
    d.text((34, 53), "实线 = 当前模型，虚线 = 论文截图数字化曲线", font=F14, fill=(92, 98, 112))

    def xp(x: float) -> float:
        return left + x / x_max * pw

    def yp(y: float) -> float:
        return top + (y_max - max(0, min(y_max, y))) / y_max * ph

    for i in range(9):
        x = x_max * i / 8
        d.line((xp(x), top, xp(x), top + ph), fill=(224, 228, 236))
        d.text((xp(x) - 14, top + ph + 10), str(int(x)), font=F12, fill=(70, 76, 90))
    for i in range(7):
        y = y_max * i / 6
        d.line((left, yp(y), left + pw, yp(y)), fill=(224, 228, 236))
        d.text((24, yp(y) - 7), str(int(y)), font=F12, fill=(70, 76, 90))
    d.line((left, top, left, top + ph), fill=(55, 62, 78), width=2)
    d.line((left, top + ph, left + pw, top + ph), fill=(55, 62, 78), width=2)
    d.text((w // 2 - 74, h - 34), "破口后时间 (s)", font=F14, fill=(28, 32, 40))
    d.text((18, top - 28), "流量 (kg/s)", font=F14, fill=(28, 32, 40))

    line_colors = {"CMT": COLORS["CMT"], "ACC": COLORS["ACC"], "IRWST": COLORS["IRWST"]}
    for i, name in enumerate(["CMT", "ACC", "IRWST"]):
        y0 = 22 + i * 24
        c = line_colors[name]
        d.line((890, y0 + 8, 920, y0 + 8), fill=c, width=4)
        d.text((928, y0), f"{name} 模型", font=F12, fill=(28, 32, 40))
        d.line((1030, y0 + 8, 1060, y0 + 8), fill=c, width=2)
        for sx in range(1030, 1060, 8):
            d.line((sx, y0 + 8, sx + 4, y0 + 8), fill=(250, 251, 253), width=3)
        d.text((1068, y0), f"{name} 论文", font=F12, fill=(28, 32, 40))

    for name in ["CMT", "ACC", "IRWST"]:
        c = line_colors[name]
        mpts = [(xp(x), yp(y)) for x, y in model[name] if 0 <= x <= x_max]
        if len(mpts) > 1:
            d.line(mpts, fill=c, width=3)
        ppts = [(xp(x), yp(y)) for x, y in paper.get(name, []) if 0 <= x <= x_max]
        if len(ppts) > 1:
            for a, b in zip(ppts[:-1], ppts[1:]):
                if int(a[0] / 6) % 2 == 0:
                    d.line((a, b), fill=c, width=2)
    img.save(out_path)


def digitize_pressure_break() -> None:
    pressure_box = (99, 45, 627, 381)
    break_box = (92, 47, 586, 351)
    paper_pressure = {
        "2inch": digitize_curve(PAPER_PRESSURE, pressure_box, (0, 1600), (0, 20), "black", mode="continuity", ignore=lambda x, y: x > 430 and y < 125),
        "4inch": digitize_curve(PAPER_PRESSURE, pressure_box, (0, 1600), (0, 20), "red", mode="continuity", ignore=lambda x, y: x > 430 and y < 125),
        "6inch": digitize_curve(PAPER_PRESSURE, pressure_box, (0, 1600), (0, 20), "blue", mode="continuity", ignore=lambda x, y: x > 430 and y < 125),
    }
    paper_break = {
        "2inch": digitize_curve(PAPER_BREAK, break_box, (0, 1600), (0, 6000), "black", mode="max_y_value", ignore=lambda x, y: x > 405 and y < 105),
        "4inch": digitize_curve(PAPER_BREAK, break_box, (0, 1600), (0, 6000), "red", mode="max_y_value", ignore=lambda x, y: x > 405 and y < 105),
        "6inch": digitize_curve(PAPER_BREAK, break_box, (0, 1600), (0, 6000), "blue", mode="max_y_value", ignore=lambda x, y: x > 405 and y < 105),
    }
    write_points(OUT / "paper_pressure_digitized_246.csv", paper_pressure, "pressure_MPa")
    write_points(OUT / "paper_breakflow_digitized_246.csv", paper_break, "break_flow_kg_s")
    draw_overlay(
        OUT / "overlay_pressure_246.png",
        "RCS 压力：模型与论文数字化曲线对比",
        1600,
        20,
        "压力 (MPa)",
        paper_pressure,
        {s: model_series(s, "pressure", 1600) for s in SIZES},
    )
    draw_overlay(
        OUT / "overlay_breakflow_246.png",
        "破口流量：模型与论文数字化曲线对比",
        1600,
        6000,
        "破口流量 (kg/s)",
        paper_break,
        {s: model_series(s, "break", 1600) for s in SIZES},
    )


def digitize_injection() -> None:
    # Manually calibrated plot boxes for the three visible panels in Fig. 4.4.
    panels = {
        "2inch": {"box": (45, 32, 274, 310), "xr": (0, 5000), "yr": (0, 200), "crop": (0, 0, 342, 344)},
        "4inch": {"box": (390, 32, 619, 310), "xr": (0, 3600), "yr": (0, 200), "crop": (342, 0, 684, 344)},
        "6inch": {"box": (45, 376, 274, 654), "xr": (0, 3000), "yr": (0, 300), "crop": (0, 344, 342, 688)},
    }
    all_csv_rows = []
    img = Image.open(PAPER_INJECTION).convert("RGB")
    for size, cfg in panels.items():
        crop_path = OUT / f"paper_injection_panel_{size}.png"
        img.crop(cfg["crop"]).save(crop_path)
        box = cfg["box"]
        xr = cfg["xr"]
        yr = cfg["yr"]
        paper = {
            "CMT": digitize_curve(PAPER_INJECTION, box, xr, yr, "black", mode="max_y_value", min_pixels=1),
            "ACC": digitize_curve(PAPER_INJECTION, box, xr, yr, "red", mode="max_y_value", min_pixels=1),
            "IRWST": digitize_curve(PAPER_INJECTION, box, xr, yr, "blue", mode="max_y_value", min_pixels=1),
        }
        for name, pts in paper.items():
            for x, y in pts:
                all_csv_rows.append([size, name, f"{x:.6g}", f"{y:.6g}"])
        draw_injection_overlay(size, paper, OUT / f"overlay_injection_{size}.png")
    with (OUT / "paper_injection_digitized_246.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["size", "series", "time_s", "flow_kg_s"])
        w.writerows(all_csv_rows)


def update_report() -> None:
    path = OUT / "paper_digitized_overlay_report.md"
    lines = [
        "# 论文曲线数字化叠图报告",
        "",
        "论文曲线来自截图数字化，因此数值存在像素读取误差；压力曲线可信度相对较高，破口流量和注入流量只适合做趋势对比。",
        "",
        "## RCS 压力",
        f"![pressure overlay]({OUT / 'overlay_pressure_246.png'})",
        "",
        "论文数字化数据：[paper_pressure_digitized_246.csv](paper_pressure_digitized_246.csv)",
        "",
        "## 破口流量",
        f"![break overlay]({OUT / 'overlay_breakflow_246.png'})",
        "",
        "论文数字化数据：[paper_breakflow_digitized_246.csv](paper_breakflow_digitized_246.csv)",
        "",
        "## CMT / ACC / IRWST 注入流量",
        "",
        f"![2 inch injection overlay]({OUT / 'overlay_injection_2inch.png'})",
        "",
        f"![4 inch injection overlay]({OUT / 'overlay_injection_4inch.png'})",
        "",
        f"![6 inch injection overlay]({OUT / 'overlay_injection_6inch.png'})",
        "",
        "论文数字化数据：[paper_injection_digitized_246.csv](paper_injection_digitized_246.csv)",
        "",
        "## 说明",
        "",
        "- 压力曲线较平滑且曲线分离，数字化结果相对可靠。",
        "- 破口流量曲线尖峰多、颜色重叠，数字化误差较大。",
        "- 注入流量子图较小，曲线重叠明显，因此只建议用于趋势判断。",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    digitize_pressure_break()
    digitize_injection()
    update_report()
    print(OUT / "paper_digitized_overlay_report.md")


if __name__ == "__main__":
    main()
