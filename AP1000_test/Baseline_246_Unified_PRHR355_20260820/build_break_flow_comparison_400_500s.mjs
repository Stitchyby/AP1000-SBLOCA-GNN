import fs from "node:fs/promises";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const root = "D:/TRANSFORM_Codex/TRANSFORM/AP1000_test/Baseline_246_Unified_PRHR355_20260820";
const csvPath = `${root}/break_flow_comparison_400_500s_0_100s.csv`;
const outputPath = `${root}/break_flow_comparison_400_500s_0_100s.xlsx`;
const previewPath = `${root}/.artifact_work/comparison_preview.png`;

function parseCsv(text) {
  const lines = text.replace(/^\uFEFF/, "").trim().split(/\r?\n/);
  const headers = lines[0].split(",");
  return lines.slice(1).map((line) => {
    const values = line.split(",");
    const row = {};
    headers.forEach((header, i) => {
      const value = values[i] ?? "";
      if (["break_size_in", "upstream_IF97_region", "source_sample_index"].includes(header)) {
        row[header] = value === "" ? null : Number(value);
      } else if (["time_after_break_s", "simulation_time_s", "upstream_pressure_raw_Pa", "upstream_pressure_raw_MPa", "upstream_enthalpy_raw_J_kg", "upstream_enthalpy_raw_kJ_kg", "upstream_quality", "upstream_temperature_K", "mass_flow_kg_s"].includes(header)) {
        row[header] = value === "" ? null : Number(value);
      } else {
        row[header] = value === "" ? null : value;
      }
    });
    return row;
  });
}

function interpolate(rows, time) {
  if (!rows.length || time < rows[0].time_after_break_s || time > rows[rows.length - 1].time_after_break_s) return null;
  let hi = rows.findIndex((row) => row.time_after_break_s >= time);
  if (hi === 0) return rows[0].mass_flow_kg_s;
  if (hi < 0) return rows[rows.length - 1].mass_flow_kg_s;
  const a = rows[hi - 1];
  const b = rows[hi];
  if (b.time_after_break_s === a.time_after_break_s) return b.mass_flow_kg_s;
  const w = (time - a.time_after_break_s) / (b.time_after_break_s - a.time_after_break_s);
  return a.mass_flow_kg_s + w * (b.mass_flow_kg_s - a.mass_flow_kg_s);
}

const csv = await fs.readFile(csvPath, "utf8");
const rows = parseCsv(csv);
const series = {};
for (const caseName of ["2-inch", "4-inch"]) {
  for (const source of ["论文", "MLP"]) {
    series[`${caseName}/${source}`] = rows
      .filter((row) => row.case === caseName && row.source === source)
      .sort((a, b) => a.time_after_break_s - b.time_after_break_s);
  }
}

const workbook = Workbook.create();
const summary = workbook.worksheets.add("Comparison");
const data = workbook.worksheets.add("Data");
summary.showGridLines = false;
data.showGridLines = false;
summary.tabColor = "#1F4E78";
data.tabColor = "#A5A5A5";

summary.getRange("A1").values = [["AP1000 破口流量对比（破口后 0–100 s）"]];
summary.getRange("A2").values = [["MLP：原始仿真 Time=400–500 s；论文：CSV 中 source=论文 且破口后时间≤100 s。MLP 上游状态由原始压力/焓用 IAPWS-IF97 判定。"]];
summary.getRange("A4:D4").values = [["工况", "来源", "点数", "时间范围 (s)"]];
const summaryRows = [];
for (const caseName of ["2-inch", "4-inch"]) {
  for (const source of ["论文", "MLP"]) {
    const s = series[`${caseName}/${source}`];
    summaryRows.push([caseName, source, s.length, s.length ? `${s[0].time_after_break_s.toFixed(3)}–${s[s.length - 1].time_after_break_s.toFixed(3)}` : ""]);
  }
}
summary.getRange(`A5:D${4 + summaryRows.length}`).values = summaryRows;
summary.getRange("A10").values = [["参数核对"]];
summary.getRange("A11:B14").values = [
  ["2-inch K_entry", 0.1],
  ["2-inch L (m)", 0.05],
  ["4-inch K_entry", 0.1],
  ["4-inch L (m)", 0.05],
];

const chartRows = [["破口后时间 (s)", "2-inch MLP", "2-inch 论文", "4-inch MLP", "4-inch 论文"]];
for (let i = 0; i <= 200; i += 1) {
  const t = i * 0.5;
  chartRows.push([
    t,
    interpolate(series["2-inch/MLP"], t),
    interpolate(series["2-inch/论文"], t),
    interpolate(series["4-inch/MLP"], t),
    interpolate(series["4-inch/论文"], t),
  ]);
}
summary.getRange(`A16:E${15 + chartRows.length}`).values = chartRows;
const chart = summary.charts.add("line", summary.getRange(`A16:E${15 + chartRows.length}`));
chart.title = "2-inch / 4-inch 破口质量流量对比";
chart.titleTextStyle.typeface = "Arial";
chart.titleTextStyle.fontSize = 14;
chart.legend = { position: "top", textStyle: { typeface: "Arial", fontSize: 10 } };
chart.xAxis = { axisType: "textAxis", textStyle: { typeface: "Arial", fontSize: 10 } };
chart.yAxis = { numberFormatCode: "0", numberFormatSourceLinked: false, textStyle: { typeface: "Arial", fontSize: 10 } };
chart.xAxis.title.text = "破口后时间 (s)";
chart.yAxis.title.text = "破口质量流量 (kg/s)";
chart.setPosition("G4", "P22");
const lineStyles = [
  { fill: "#1f77b4", style: "solid", width: 2 },
  { fill: "#1f77b4", style: "dashed", width: 2 },
  { fill: "#d95f02", style: "solid", width: 2 },
  { fill: "#d95f02", style: "dashed", width: 2 },
];
chart.series.items.forEach((item, i) => { item.line = lineStyles[i]; });

const headers = Object.keys(rows[0]);
data.getRange(`A1:${String.fromCharCode(64 + headers.length)}${rows.length + 1}`).values = [headers, ...rows.map((row) => headers.map((header) => row[header] ?? null))];
const table = data.tables.add(`A1:${String.fromCharCode(64 + headers.length)}${rows.length + 1}`, true, "BreakFlowComparisonData");
table.style = "TableStyleMedium2";
data.freezePanes.freezeRows(1);

summary.getRange("A1:P22").format.font = { name: "Arial", size: 10, color: "#222222" };
summary.getRange("A1").format.font = { name: "Arial", size: 16, bold: true, color: "#1F4E78" };
summary.getRange("A2").format.font = { name: "Arial", size: 9, italic: true, color: "#666666" };
summary.getRange("A4:D4").format = { fill: "#1F4E78", font: { name: "Arial", size: 10, bold: true, color: "#FFFFFF" }, horizontalAlignment: "center", verticalAlignment: "center" };
summary.getRange("A10").format.font = { name: "Arial", size: 11, bold: true, color: "#1F4E78" };
summary.getRange("A16:E16").format = { fill: "#D9EAF7", font: { name: "Arial", size: 9, bold: true, color: "#222222" }, horizontalAlignment: "center" };
summary.getRange("A16:E216").format.numberFormat = [["0.0", "0.0", "0.0", "0.0", "0.0"]];
summary.getRange("A1:P22").format.verticalAlignment = "center";
summary.getRange("A1").format.rowHeight = 28;
summary.getRange("A2").format.rowHeight = 30;
summary.getRange("A:A").format.columnWidth = 20;
summary.getRange("B:B").format.columnWidth = 15;
summary.getRange("C:C").format.columnWidth = 10;
summary.getRange("D:D").format.columnWidth = 22;
summary.getRange("E:E").format.columnWidth = 12;
data.getRange(`A1:${String.fromCharCode(64 + headers.length)}${rows.length + 1}`).format.font = { name: "Arial", size: 9 };
data.getRange("A1:R1").format.font = { name: "Arial", size: 9, bold: true, color: "#FFFFFF" };
data.getRange("A1:R1").format.fill = "#5B6573";
data.getRange(`D2:D${rows.length + 1}`).format.numberFormat = "0.000";
data.getRange(`F2:F${rows.length + 1}`).format.numberFormat = "0.000";
data.getRange(`H2:H${rows.length + 1}`).format.numberFormat = "0.000";
data.getRange(`J2:J${rows.length + 1}`).format.numberFormat = "0.000";
data.getRange(`L2:L${rows.length + 1}`).format.numberFormat = "0.000";
data.getRange(`N2:N${rows.length + 1}`).format.numberFormat = "0.000";
data.getRange(`O2:O${rows.length + 1}`).format.numberFormat = "0.000";
data.getRange(`P2:P${rows.length + 1}`).format.numberFormat = "0.000";
data.getRange("A:R").format.columnWidth = 16;
data.getRange("Q:Q").format.columnWidth = 42;
data.getRange("R:R").format.columnWidth = 28;

workbook.recalculate();
const inspect = await workbook.inspect({ kind: "table", sheetId: "Comparison", range: "A1:E20", include: "values,formulas", tableMaxRows: 20, tableMaxCols: 6 });
await fs.writeFile(`${root}/.artifact_work/comparison_inspect.ndjson`, inspect.ndjson ?? "", "utf8");
const preview = await workbook.render({ sheetName: "Comparison", range: "A1:P22", scale: 1, format: "png" });
await fs.writeFile(previewPath, new Uint8Array(await preview.arrayBuffer()));
const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);
console.log(JSON.stringify({ outputPath, rows: rows.length, chartRows: chartRows.length, inspect: inspect.ndjson }, null, 2));
