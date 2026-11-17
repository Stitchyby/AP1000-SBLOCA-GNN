import fs from "node:fs/promises";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const outputDir = "D:/TRANSFORM_Codex/TRANSFORM/AP1000_test/HF_validation/Henry1970_hydraulic_marviken_k_tuned_2026-10-13";
const records = JSON.parse(await fs.readFile(`${outputDir}/table1_dataset_characteristics_cn.json`, "utf8"));
const outputPath = `${outputDir}/table1_dataset_characteristics_cn.xlsx`;

const workbook = Workbook.create();
const sheet = workbook.worksheets.add("表1 数据集特征");
sheet.showGridLines = false;
sheet.tabColor = "#5B6B7A";

const headers = ["数据集", "数据类型", "点数", "P₀ / MPa", "ΔTₛᵤᵦ / K", "D / mm", "L / D", "验证用途"];
const keys = ["数据集", "数据类型", "点数", "P0 / MPa", "ΔTsub / K", "D / mm", "L / D", "验证用途"];
const rows = records.map((record) => keys.map((key) => record[key]));

sheet.getRange("A2:H2").merge();
sheet.getRange("A2").values = [["表 1  选取的数据集特征"]];
sheet.getRange("A4:H4").values = [headers];
sheet.getRange("A5:H7").values = rows;
sheet.getRange("A9:H9").merge();
sheet.getRange("A9").values = [["注：Sozzi–Sutherland 共62点，其中56点为筛选后的二次文献数字化数据，6点为原冻结验证点。"]];
sheet.getRange("A10:H10").merge();
sheet.getRange("A10").values = [["数据来源：当前接受的 Henry (1970) + 显式水力损失 Marviken K 调整数据库。"]];

sheet.getRange("A2:H10").format.font = { name: "Microsoft YaHei", size: 10, color: "#111111" };
sheet.getRange("A2:H2").format.font = { name: "Microsoft YaHei", size: 13, bold: false, color: "#111111" };
sheet.getRange("A2:H2").format.horizontalAlignment = "center";
sheet.getRange("A4:H4").format = {
  font: { name: "Microsoft YaHei", size: 10, bold: false, color: "#111111" },
  horizontalAlignment: "center",
  verticalAlignment: "center",
  wrapText: true,
  borders: {
    top: { style: "medium", color: "#333333" },
    bottom: { style: "thin", color: "#555555" },
    insideVertical: { style: "thin", color: "#B0B0B0" },
  },
};
sheet.getRange("A5:H7").format = {
  horizontalAlignment: "center",
  verticalAlignment: "center",
  wrapText: true,
  borders: {
    insideHorizontal: { style: "thin", color: "#C7C7C7" },
    insideVertical: { style: "thin", color: "#C7C7C7" },
    bottom: { style: "medium", color: "#333333" },
  },
};
sheet.getRange("C5:C7").format.numberFormat = "0";
sheet.getRange("A9:H10").format.font = { name: "Microsoft YaHei", size: 9, italic: false, color: "#444444" };
sheet.getRange("A9:H10").format.horizontalAlignment = "left";
sheet.getRange("A9:H10").format.wrapText = false;

sheet.getRange("A:A").format.columnWidth = 19;
sheet.getRange("B:B").format.columnWidth = 23;
sheet.getRange("C:C").format.columnWidth = 9;
sheet.getRange("D:D").format.columnWidth = 18;
sheet.getRange("E:E").format.columnWidth = 20;
sheet.getRange("F:F").format.columnWidth = 16;
sheet.getRange("G:G").format.columnWidth = 20;
sheet.getRange("H:H").format.columnWidth = 27;
sheet.getRange("A4:H4").format.rowHeight = 28;
sheet.getRange("A5:H7").format.rowHeight = 42;

workbook.recalculate();
const inspect = await workbook.inspect({
  kind: "table",
  sheetId: "表1 数据集特征",
  range: "A2:H10",
  include: "values,formulas",
  tableMaxRows: 12,
  tableMaxCols: 10,
  maxChars: 6000,
});
console.log(inspect.ndjson);
const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",
  options: { useRegex: true, maxResults: 100 },
  summary: "final formula error scan",
});
console.log(errors.ndjson);
const preview = await workbook.render({ sheetName: "表1 数据集特征", range: "A1:H11", scale: 1.7, format: "png" });
await fs.writeFile(`${outputDir}/table1_dataset_characteristics_cn_workbook_preview.png`, new Uint8Array(await preview.arrayBuffer()));
const xlsx = await SpreadsheetFile.exportXlsx(workbook);
await xlsx.save(outputPath);
console.log(`wrote ${outputPath}`);
