"""Rebuild the Chinese paper table of dataset characteristics from the accepted database."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


WORKSPACE = Path(__file__).resolve().parents[2]
OUT = (
    WORKSPACE
    / "AP1000_test"
    / "HF_validation"
    / "Henry1970_hydraulic_marviken_k_tuned_2026-10-13"
)
SOURCE = OUT / "henry1970_marviken_k_tuned_prediction_points.csv"
CSV_OUT = OUT / "table1_dataset_characteristics_cn.csv"
JSON_OUT = OUT / "table1_dataset_characteristics_cn.json"
PNG_OUT = OUT / "table1_dataset_characteristics_cn.png"
PDF_OUT = OUT / "table1_dataset_characteristics_cn.pdf"


SOURCE_ORDER = ["PARK", "SOZZI_SUTHERLAND", "MARVIKEN"]
DISPLAY = {
    "PARK": "Park",
    "SOZZI_SUTHERLAND": "Sozzi–Sutherland",
    "MARVIKEN": "Marviken",
}
DATA_TYPE = {
    "PARK": "稳态短管",
    "SOZZI_SUTHERLAND": "稳态喷嘴/管道",
    "MARVIKEN": "瞬态大尺度喷嘴/短流道",
}
VALIDATION_USE = {
    "PARK": "小尺度、宽过冷度范围",
    "SOZZI_SUTHERLAND": "高压、宽长径比范围",
    "MARVIKEN": "大口径、低长径比",
}


def range_text(values: pd.Series, scale: float, decimals: int, *, collapse: bool = False) -> str:
    low = float(values.min()) * scale
    high = float(values.max()) * scale
    if collapse and abs(high - low) < 0.5 * 10 ** (-decimals):
        return f"{low:.{decimals}f}"
    return f"{low:.{decimals}f}～{high:.{decimals}f}"


def build_table(frame: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for source in SOURCE_ORDER:
        group = frame[frame.source.eq(source)]
        rows.append(
            {
                "数据集": DISPLAY[source],
                "数据类型": DATA_TYPE[source],
                "点数": int(len(group)),
                "P0 / MPa": range_text(group.P0_Pa, 1e-6, 3),
                "ΔTsub / K": range_text(group.subcooling_K, 1.0, 3),
                "D / mm": range_text(group.D_m, 1e3, 2, collapse=True),
                "L / D": range_text(group.L_over_D, 1.0, 3),
                "验证用途": VALIDATION_USE[source],
            }
        )
    return pd.DataFrame(rows)


def draw_table(table_data: pd.DataFrame) -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.sans-serif": ["Microsoft YaHei", "Noto Sans SC", "SimHei"],
            "axes.unicode_minus": False,
        }
    )
    labels = [
        "数据集",
        "数据类型",
        "点数",
        r"$P_0$ / MPa",
        r"$\Delta T_{sub}$ / K",
        r"$D$ / mm",
        r"$L/D$",
        "验证用途",
    ]
    cell_text = table_data.astype(str).values.tolist()
    cell_text[1][0] = "Sozzi–\nSutherland"
    cell_text[2][1] = "瞬态大尺度喷嘴/\n短流道"
    fig, ax = plt.subplots(figsize=(13.6, 4.0))
    ax.axis("off")
    table = ax.table(
        cellText=cell_text,
        colLabels=labels,
        cellLoc="center",
        colLoc="center",
        loc="upper center",
        bbox=[0.01, 0.25, 0.98, 0.63],
        colWidths=[0.14, 0.18, 0.07, 0.14, 0.16, 0.13, 0.15, 0.20],
    )
    table.auto_set_font_size(False)
    table.set_fontsize(9.6)
    table.scale(1.0, 1.85)
    for (row, _), cell in table.get_celld().items():
        cell.set_facecolor("white")
        cell.set_edgecolor("#A0A0A0")
        cell.set_linewidth(0.55)
        if row == 0:
            cell.set_text_props(weight="normal")
            cell.set_edgecolor("#606060")
            cell.set_linewidth(0.75)

    ax.set_title("表 1  选取的数据集特征", fontsize=13, pad=13)
    fig.text(
        0.02,
        0.11,
        "注：Sozzi–Sutherland 共62点，其中56点为筛选后的二次文献数字化数据，6点为原冻结验证点。",
        ha="left",
        va="center",
        fontsize=9.5,
    )
    fig.savefig(PNG_OUT, dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(PDF_OUT, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    frame = pd.read_csv(SOURCE)
    frame = frame[frame.source.isin(SOURCE_ORDER)].copy()
    expected = {"MARVIKEN": 546, "PARK": 106, "SOZZI_SUTHERLAND": 62}
    actual = frame.groupby("source").size().to_dict()
    if actual != expected or len(frame) != 714:
        raise AssertionError(f"unexpected table population: {actual}, total={len(frame)}")

    table_data = build_table(frame)
    table_data.to_csv(CSV_OUT, index=False, encoding="utf-8-sig")
    JSON_OUT.write_text(
        json.dumps(table_data.to_dict(orient="records"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    draw_table(table_data)
    print(table_data.to_string(index=False))
    print(f"wrote {CSV_OUT}")
    print(f"wrote {PNG_OUT}")
    print(f"wrote {PDF_OUT}")


if __name__ == "__main__":
    main()
