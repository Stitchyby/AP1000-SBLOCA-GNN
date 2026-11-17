from __future__ import annotations

import os
import re
import zipfile
from pathlib import Path


workbook_path = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\AP1000_test"
    r"\BreakFlow_2inch4inch_Comparison_20261013"
    r"\break_flow_comparison_data_0_200s.xlsx"
)

with zipfile.ZipFile(workbook_path) as archive:
    chart_files = [
        name
        for name in archive.namelist()
        if name.endswith(".xml") and "chart" in name.lower()
    ]
    chart_xml = archive.read(chart_files[0]).decode("utf-8")
    print("size", os.path.getsize(workbook_path))
    print("zip_test", archive.testzip())
    print("chart_files", chart_files)
    print("series", len(re.findall(r"<c:ser>", chart_xml)))
    print(
        "x_refs",
        re.findall(r"<c:xVal>.*?<c:f>(.*?)</c:f>", chart_xml, re.S),
    )
    print(
        "y_refs",
        re.findall(r"<c:yVal>.*?<c:f>(.*?)</c:f>", chart_xml, re.S),
    )
    print("axis_max", re.findall(r'<c:max val="([^"]+)"', chart_xml))
    print("axis_min", re.findall(r'<c:min val="([^"]+)"', chart_xml))
    print("axis_major", re.findall(r'<c:majorUnit val="([^"]+)"', chart_xml))
