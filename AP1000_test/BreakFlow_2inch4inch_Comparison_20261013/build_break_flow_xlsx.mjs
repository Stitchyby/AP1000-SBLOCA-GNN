import fs from "node:fs/promises";
import path from "node:path";
import { FileBlob, SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const outputDir = path.resolve(
  "D:/TRANSFORM_Codex/TRANSFORM/AP1000_test/BreakFlow_2inch4inch_Comparison_20261013",
);
const inputCsv = path.join(outputDir, "break_flow_comparison_data_0_200s.csv");
const outputXlsx = path.join(outputDir, "break_flow_comparison_data_0_200s.xlsx");
const previewPng = path.join(outputDir, "break_flow_comparison_excel_preview.png");
const fontFamily = "Arial";

function parseCsvLine(line) {
  const fields = [];
  let value = "";
  let quoted = false;
  for (let i = 0; i < line.length; i += 1) {
    const char = line[i];
    if (char === '"') {
      if (quoted && line[i + 1] === '"') {
        value += '"';
        i += 1;
      } else {
        quoted = !quoted;
      }
    } else if (char === "," && !quoted) {
      fields.push(value);
      value = "";
    } else {
      value += char;
    }
  }
  fields.push(value);
  return fields;
}

function parseLongData(csvText) {
  const lines = csvText.replace(/^\uFEFF/, "").trim().split(/\r?\n/);
  const rows = lines.slice(1).map(parseCsvLine);
  const groups = {
    "2-inch|论文": [],
    "2-inch|Modelica模型": [],
    "4-inch|论文": [],
    "4-inch|Modelica模型": [],
  };
  for (const row of rows) {
    const [caseName, source, timeText, flowText] = row;
    const key = `${caseName}|${source}`;
    if (!(key in groups)) continue;
    const time = Number(timeText);
    const flow = Number(flowText);
    if (Number.isFinite(time) && Number.isFinite(flow)) {
      groups[key].push([time, flow]);
    }
  }
  for (const points of Object.values(groups)) {
    points.sort((a, b) => a[0] - b[0]);
  }
  return groups;
}

function columnLetter(index) {
  let n = index + 1;
  let result = "";
  while (n > 0) {
    const rem = (n - 1) % 26;
    result = String.fromCharCode(65 + rem) + result;
    n = Math.floor((n - 1) / 26);
  }
  return result;
}

await fs.mkdir(outputDir, { recursive: true });
const csvText = await fs.readFile(inputCsv, "utf8");
const groups = parseLongData(csvText);

const workbook = Workbook.create();
const sheet = workbook.worksheets.add("破口流量对比");
sheet.showGridLines = false;
sheet.tabColor = "#1F4E78";

sheet.getRange("A2:H2").merge();
sheet.getRange("A2").values = [["2-inch与4-inch破口质量流量对比"]];
sheet.getRange("A2:H2").format = {
  font: { name: fontFamily, size: 15, bold: true, color: "#1F2937" },
  verticalAlignment: "center",
};
sheet.getRange("A2:H2").format.rowHeight = 26;

sheet.getRange("A3:H3").merge();
sheet.getRange("A3").values = [[
  "黄色区域为可编辑数据；修改时间或流量后，右侧图表会自动更新。时间均为破口后时间。",
]];
sheet.getRange("A3:H3").format = {
  font: { name: fontFamily, size: 10, italic: true, color: "#4B5563" },
};
sheet.getRange("A4:H4").format.borders = {
  bottom: { style: "thin", color: "#9CA3AF" },
};

const blocks = [
  {
    key: "2-inch|论文",
    timeCol: 0,
    flowCol: 1,
    timeHeader: "2-inch论文时间 (s)",
    flowHeader: "2-inch论文流量 (kg/s)",
    seriesName: "2-inch 论文",
    color: "#1F77B4",
    lineStyle: "dashed",
  },
  {
    key: "2-inch|Modelica模型",
    timeCol: 2,
    flowCol: 3,
    timeHeader: "2-inch模型时间 (s)",
    flowHeader: "2-inch模型流量 (kg/s)",
    seriesName: "2-inch 模型",
    color: "#1F77B4",
    lineStyle: "solid",
  },
  {
    key: "4-inch|论文",
    timeCol: 4,
    flowCol: 5,
    timeHeader: "4-inch论文时间 (s)",
    flowHeader: "4-inch论文流量 (kg/s)",
    seriesName: "4-inch 论文",
    color: "#D95F02",
    lineStyle: "dashed",
  },
  {
    key: "4-inch|Modelica模型",
    timeCol: 6,
    flowCol: 7,
    timeHeader: "4-inch模型时间 (s)",
    flowHeader: "4-inch模型流量 (kg/s)",
    seriesName: "4-inch 模型",
    color: "#D95F02",
    lineStyle: "solid",
  },
];

sheet.getRange("A5:H5").values = [
  blocks.flatMap((block) => [block.timeHeader, block.flowHeader]),
];
sheet.getRange("A5:H5").format = {
  fill: "#1F4E78",
  font: { name: fontFamily, size: 10, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "center",
  verticalAlignment: "center",
  wrapText: true,
  borders: {
    insideVertical: { style: "thin", color: "#FFFFFF" },
    bottom: { style: "medium", color: "#163A5C" },
  },
};
sheet.getRange("A5:H5").format.rowHeight = 34;

let maxDataRow = 6;
for (const block of blocks) {
  const points = groups[block.key];
  const firstRow = 6;
  const lastRow = firstRow + points.length - 1;
  maxDataRow = Math.max(maxDataRow, lastRow);
  const start = `${columnLetter(block.timeCol)}${firstRow}`;
  const end = `${columnLetter(block.flowCol)}${lastRow}`;
  sheet.getRange(`${start}:${end}`).values = points;
}

const dataRange = sheet.getRange(`A6:H${maxDataRow}`);
dataRange.format = {
  font: { name: fontFamily, size: 10, color: "#111827" },
  verticalAlignment: "center",
  fill: "#FFF8D6",
  borders: {
    bottom: { style: "hair", color: "#E5E7EB" },
  },
};
dataRange.format.numberFormat = "0.000";

for (const column of [0, 2, 4, 6]) {
  sheet.getRange(`${columnLetter(column)}6:${columnLetter(column)}${maxDataRow}`).format.fill =
    "#FFFDF0";
}

sheet.getRange(`A5:B${maxDataRow}`).format.borders = {
  right: { style: "medium", color: "#93C5FD" },
};
sheet.getRange(`C5:D${maxDataRow}`).format.borders = {
  right: { style: "medium", color: "#93C5FD" },
};
sheet.getRange(`E5:F${maxDataRow}`).format.borders = {
  right: { style: "medium", color: "#FDBA74" },
};

sheet.getRange("A:H").format.columnWidth = 18;
sheet.getRange("B:B").format.columnWidth = 21;
sheet.getRange("D:D").format.columnWidth = 21;
sheet.getRange("F:F").format.columnWidth = 21;
sheet.getRange("H:H").format.columnWidth = 21;
sheet.freezePanes.freezeRows(5);

const chart = sheet.charts.add("scatter", {
  title: "2-inch与4-inch破口质量流量对比",
  titleTextStyle: { typeface: fontFamily, fontSize: 16, bold: true },
  hasLegend: true,
  legend: { position: "top", textStyle: { typeface: fontFamily, fontSize: 10 } },
  from: { row: 1, col: 9 },
  extent: { widthPx: 910, heightPx: 540 },
});

for (const block of blocks) {
  const points = groups[block.key];
  const firstRow = 6;
  const lastRow = firstRow + points.length - 1;
  const timeColumn = columnLetter(block.timeCol);
  const flowColumn = columnLetter(block.flowCol);
  const series = chart.series.add(block.seriesName);
  series.categoryFormula = `='破口流量对比'!$${timeColumn}$${firstRow}:$${timeColumn}$${lastRow}`;
  series.formula = `='破口流量对比'!$${flowColumn}$${firstRow}:$${flowColumn}$${lastRow}`;
  series.line = { fill: block.color, style: block.lineStyle, width: 2.2 };
}

chart.xAxis = {
  minimumScale: 0,
  maximumScale: 200,
  majorUnit: 25,
  numberFormatCode: "0",
  numberFormatSourceLinked: false,
  textStyle: { typeface: fontFamily, fontSize: 10 },
};
chart.yAxis = {
  minimumScale: 0,
  maximumScale: 1200,
  majorUnit: 200,
  numberFormatCode: "0",
  numberFormatSourceLinked: false,
  textStyle: { typeface: fontFamily, fontSize: 10 },
};
chart.xAxis.title.text = "破口后时间 (s)";
chart.yAxis.title.text = "破口质量流量 (kg/s)";

sheet.getRange("J29:R31").merge();
sheet.getRange("J29").values = [[
  "数据来源：论文数字化点与已验证的2-inch/4-inch Dymola基线结果。模型时间已减去400 s，保留破口后0–200 s。",
]];
sheet.getRange("J29:R31").format = {
  font: { name: fontFamily, size: 9, italic: true, color: "#4B5563" },
  wrapText: true,
  verticalAlignment: "top",
};

workbook.recalculate();

const inspection = await workbook.inspect({
  kind: "table,drawing",
  sheetId: "破口流量对比",
  range: "A2:R12",
  include: "values,formulas,id,name,type,series",
  tableMaxRows: 12,
  tableMaxCols: 18,
  maxChars: 12000,
});
console.log(inspection.ndjson);

const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",
  options: { useRegex: true, maxResults: 100 },
  summary: "final formula error scan",
});
console.log(errors.ndjson);

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputXlsx);

const saved = await FileBlob.load(outputXlsx);
const reopened = await SpreadsheetFile.importXlsx(saved);
const reopenedCheck = await reopened.inspect({
  kind: "sheet,drawing",
  sheetId: "破口流量对比",
  include: "id,name,type,series",
  maxChars: 10000,
});
console.log(reopenedCheck.ndjson);

const preview = await reopened.render({
  sheetName: "破口流量对比",
  range: "A1:Z31",
  scale: 1.25,
  format: "png",
});
await fs.writeFile(previewPng, new Uint8Array(await preview.arrayBuffer()));

console.log(JSON.stringify({ outputXlsx, previewPng, maxDataRow }));
