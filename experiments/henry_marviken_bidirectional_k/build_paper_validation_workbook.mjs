import fs from "node:fs/promises";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const outputDir = "D:/TRANSFORM_Codex/TRANSFORM/AP1000_test/HF_validation/Henry1970_hydraulic_marviken_k_tuned_2026-10-13";
const dataPath = `${outputDir}/paper_validation_metrics_no_l3.json`;
const outputPath = `${outputDir}/paper_validation_metrics_no_l3.xlsx`;
const data = JSON.parse(await fs.readFile(dataPath, "utf8"));

const workbook = Workbook.create();
const summary = workbook.worksheets.add("Paper table");
const pointwise = workbook.worksheets.add("Pointwise data");
summary.showGridLines = false;
pointwise.showGridLines = false;
summary.tabColor = "#2F5597";

const headers = [
  "Model",
  "Dataset",
  "n",
  "MAPE (%)",
  "Bias (%)",
  "RMSE (%)",
  "Median |error| (%)",
  "P90 |error| (%)",
  "Within ±10% (%)",
  "Within ±20% (%)",
];
const keys = [
  "Model",
  "Dataset",
  "n",
  "MAPE_pct",
  "Bias_pct",
  "RMSE_pct",
  "Median_AE_pct",
  "P90_AE_pct",
  "Within_10pct_pct",
  "Within_20pct_pct",
];
const rows = data.summary.map((record) => keys.map((key) => record[key]));

summary.getRange("A2:J2").merge();
summary.getRange("A2").values = [["Critical-flow prediction accuracy by dataset (LOFT L3-1 excluded)"]];
summary.getRange("A4:J4").values = [headers];
summary.getRange("A5:J12").values = rows;
summary.getRange("A14:J14").merge();
summary.getRange("A14").values = [["Error = 100(Gpred/Gexp - 1). Full-database metrics are point-weighted."]];
summary.getRange("A15:J15").merge();
summary.getRange("A15").values = [["Henry + hydraulic loss uses the accepted Marviken K-tuned database; Park and Sozzi settings are unchanged."]];
summary.getRange("A16:J16").merge();
summary.getRange("A16").values = [["Marviken K values were tuned against these same residuals; Marviken and full-database results describe calibration performance, not independent validation."]];

summary.getRange("A2:J16").format.font = { name: "Arial", size: 10, color: "#222222" };
summary.getRange("A2:J2").format.font = { name: "Arial", size: 14, bold: true, color: "#1F1F1F" };
summary.getRange("A2:J2").format.rowHeight = 25;
summary.getRange("A4:J4").format = {
  fill: "#2F5597",
  font: { name: "Arial", size: 10, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "center",
  verticalAlignment: "center",
  wrapText: true,
  borders: { preset: "outside", style: "thin", color: "#7A7A7A" },
};
summary.getRange("A5:J12").format.borders = {
  insideHorizontal: { style: "thin", color: "#D0D0D0" },
  bottom: { style: "thin", color: "#7A7A7A" },
};
summary.getRange("A5:J8").format.fill = "#F6F8FB";
summary.getRange("A9:J12").format.fill = "#EAF0F8";
summary.getRange("A5:B12").format.horizontalAlignment = "left";
summary.getRange("C5:J12").format.horizontalAlignment = "right";
summary.getRange("C5:C12").format.numberFormat = "0";
summary.getRange("D5:J12").format.numberFormat = "0.00";
summary.getRange("A14:J16").format.font = { name: "Arial", size: 9, italic: true, color: "#555555" };
summary.getRange("A14:J16").format.wrapText = false;
summary.getRange("A2:J16").format.verticalAlignment = "center";
summary.getRange("A:A").format.columnWidth = 35;
summary.getRange("B:B").format.columnWidth = 16;
summary.getRange("C:C").format.columnWidth = 8;
summary.getRange("D:F").format.columnWidth = 13;
summary.getRange("G:H").format.columnWidth = 19;
summary.getRange("I:J").format.columnWidth = 18;
summary.getRange("A4:J4").format.rowHeight = 32;
summary.getRange("A5:J12").format.rowHeight = 21;

const pointHeaders = data.pointwise_columns;
const pointRows = data.pointwise.map((record) => pointHeaders.map((key) => record[key] ?? null));
const lastColIndex = pointHeaders.length - 1;
const columnName = (index) => {
  let name = "";
  let value = index + 1;
  while (value > 0) {
    const remainder = (value - 1) % 26;
    name = String.fromCharCode(65 + remainder) + name;
    value = Math.floor((value - 1) / 26);
  }
  return name;
};
const lastCol = columnName(lastColIndex);
pointwise.getRange(`A1:${lastCol}1`).values = [pointHeaders];
pointwise.getRange(`A2:${lastCol}${pointRows.length + 1}`).values = pointRows;
pointwise.getRange(`A1:${lastCol}1`).format = {
  fill: "#44546A",
  font: { name: "Arial", size: 9, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "center",
  verticalAlignment: "center",
  wrapText: true,
};
pointwise.getRange(`A2:${lastCol}${pointRows.length + 1}`).format.font = { name: "Arial", size: 8.5, color: "#222222" };
pointwise.getRange(`A1:${lastCol}${pointRows.length + 1}`).format.verticalAlignment = "center";
pointwise.getRange(`A1:${lastCol}${pointRows.length + 1}`).format.autofitColumns();
pointwise.getRange(`A1:${lastCol}${pointRows.length + 1}`).format.columnWidth = 14;
pointwise.getRange("A:A").format.columnWidth = 20;
pointwise.getRange("B:B").format.columnWidth = 24;
pointwise.getRange("C:C").format.columnWidth = 22;
pointwise.freezePanes.freezeRows(1);

workbook.recalculate();
const inspect = await workbook.inspect({
  kind: "table",
  sheetId: "Paper table",
  range: "A2:J16",
  include: "values,formulas",
  tableMaxRows: 20,
  tableMaxCols: 12,
  maxChars: 8000,
});
console.log(inspect.ndjson);
const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",
  options: { useRegex: true, maxResults: 100 },
  summary: "final formula error scan",
});
console.log(errors.ndjson);
const preview = await workbook.render({ sheetName: "Paper table", range: "A1:J17", scale: 1.5, format: "png" });
await fs.writeFile(`${outputDir}/paper_validation_metrics_no_l3_workbook_preview.png`, new Uint8Array(await preview.arrayBuffer()));
const xlsx = await SpreadsheetFile.exportXlsx(workbook);
await xlsx.save(outputPath);
console.log(`wrote ${outputPath}`);
