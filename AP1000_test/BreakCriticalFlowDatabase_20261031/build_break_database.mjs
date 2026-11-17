import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const workDir = path.resolve("D:/TRANSFORM_Codex/TRANSFORM/AP1000_test/BreakCriticalFlowDatabase_20261031");
const inputPath = path.join(workDir, "break_database_intermediate.json");
const outputPath = path.join(workDir, "AP1000_SBLOCA_break_critical_flow_database_after400s.xlsx");
const payload = JSON.parse(await fs.readFile(inputPath, "utf8"));

const workbook = Workbook.create();
const summary = workbook.worksheets.add("汇总");
const data = workbook.worksheets.add("数据");
const fields = workbook.worksheets.add("字段说明");
const font = "Arial";
const darkBlue = "#1F4E78";
const mediumBlue = "#5B9BD5";
const lightBlue = "#D9EAF7";
const lightGray = "#F2F2F2";
const border = "#B8C2CC";

summary.showGridLines = false;
data.showGridLines = false;
fields.showGridLines = false;
summary.tabColor = darkBlue;
data.tabColor = mediumBlue;
fields.tabColor = "#A5A5A5";

summary.getRange("A2:J2").merge();
summary.getRange("A2").values = [["AP1000 SBLOCA 破口临界流数据库（事故后数据）"]];
summary.getRange("A2").format = {
  font: { name: font, size: 15, bold: true, color: "#1F1F1F" },
  verticalAlignment: "center",
};
summary.getRange("A3:J3").format.borders = { bottom: { style: "thin", color: darkBlue } };
summary.getRange("A5:N5").values = [[
  "工况", "记录数", "首条时间 (s)", "末条时间 (s)", "单相记录", "两相记录", "未知相态",
  "上游压力最小 (MPa)", "上游压力最大 (MPa)", "上游焓最小 (kJ/kg)", "上游焓最大 (kJ/kg)",
  "临界流量最小 (kg/s)", "临界流量最大 (kg/s)", "临界压力范围 (MPa)"
]];
const summaryRows = payload.summaries.map((s) => [
  s.case, s.record_count, s.start_time_s, s.end_time_s, s.single_phase_count,
  s.two_phase_count, s.unknown_phase_count, s.p_up_min_MPa, s.p_up_max_MPa,
  s.h_up_min_kJ_kg, s.h_up_max_kJ_kg, s.critical_flow_min_kg_s,
  s.critical_flow_max_kg_s,
  `${s.critical_pressure_min_MPa.toFixed(4)}–${s.critical_pressure_max_MPa.toFixed(4)}`,
]);
summary.getRange("A6").write(summaryRows);
summary.getRange("A5:N5").format = {
  fill: darkBlue,
  font: { name: font, size: 10, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "center",
  verticalAlignment: "center",
  wrapText: true,
  borders: { preset: "all", style: "thin", color: "#FFFFFF" },
};
summary.getRange(`A6:N${5 + summaryRows.length}`).format = {
  font: { name: font, size: 10, color: "#222222" },
  verticalAlignment: "center",
  borders: { preset: "inside", style: "thin", color: border },
};
summary.getRange(`B6:M${5 + summaryRows.length}`).format.numberFormat = "0.000";
summary.getRange(`B6:B${5 + summaryRows.length}`).format.numberFormat = "#,##0";
summary.getRange(`E6:G${5 + summaryRows.length}`).format.numberFormat = "#,##0";

summary.getRange("A11:B11").values = [["方法与范围", "说明"]];
summary.getRange("A11:B11").format = {
  fill: darkBlue,
  font: { name: font, size: 10, bold: true, color: "#FFFFFF" },
};
summary.getRange("A12:B17").values = [
  ["时间筛选", "仅保留 simulation_time_s > 400 s 的结果记录。"],
  ["上游状态", "使用破口组件原始端口状态 p_up_raw 与 h_up_raw。"],
  ["相态判定", "按 IAPWS-IF97 的 P-h 状态判定；Region 4 记为两相，其余有效状态记为单相。"],
  ["临界质量通量", "G_ideal，单位 kg/(m²·s)，为 HF-RBF 预测的理想临界质量通量。"],
  ["临界质量流量", "m_break = openingActual × Cd × area × G_ideal，单位 kg/s。"],
  ["源码基线", payload.metadata.source_git_tag],
];
summary.getRange("A12:B17").format = {
  font: { name: font, size: 10, color: "#222222" },
  verticalAlignment: "top",
  wrapText: true,
  borders: { preset: "inside", style: "thin", color: border },
};
summary.getRange("A5:N8").format.rowHeight = 30;
summary.getRange("A11:B17").format.rowHeight = 30;
summary.getRange("A:A").format.columnWidth = 20;
summary.getRange("B:B").format.columnWidth = 48;
summary.getRange("C:N").format.columnWidth = 16;

const headers = Object.keys(payload.records[0]);
const dataRows = payload.records.map((record) => headers.map((header) => record[header] ?? null));
data.getRange("A1").write([headers, ...dataRows]);
const lastRow = dataRows.length + 1;
const lastColLetters = "AD";
data.getRange(`A1:${lastColLetters}1`).format = {
  fill: darkBlue,
  font: { name: font, size: 9, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "center",
  verticalAlignment: "center",
  wrapText: true,
  borders: { preset: "all", style: "thin", color: "#FFFFFF" },
};
data.getRange(`A2:${lastColLetters}${lastRow}`).format = {
  font: { name: font, size: 9, color: "#222222" },
  verticalAlignment: "center",
};
data.freezePanes.freezeRows(1);
data.freezePanes.freezeColumns(5);
const table = data.tables.add(`A1:${lastColLetters}${lastRow}`, true, "BreakCriticalFlowData");
table.style = "TableStyleMedium2";
table.showFilterButton = true;
data.getRange(`F2:G${lastRow}`).format.numberFormat = "0.000000";
data.getRange(`H2:K${lastRow}`).format.numberFormat = "0.000000";
data.getRange(`L2:O${lastRow}`).format.numberFormat = "0.000";
data.getRange(`R2:T${lastRow}`).format.numberFormat = "0.000000";
data.getRange(`U2:V${lastRow}`).format.numberFormat = "0.000";
data.getRange(`X2:AB${lastRow}`).format.numberFormat = "0.000000";
data.getRange(`AC2:AD${lastRow}`).format.numberFormat = "0.000000";
data.getRange("A:A").format.columnWidth = 16;
data.getRange("B:C").format.columnWidth = 11;
data.getRange("D:D").format.columnWidth = 58;
data.getRange("E:E").format.columnWidth = 16;
data.getRange("F:K").format.columnWidth = 18;
data.getRange("L:O").format.columnWidth = 22;
data.getRange("P:Q").format.columnWidth = 18;
data.getRange("R:T").format.columnWidth = 18;
data.getRange("U:AD").format.columnWidth = 22;

const fieldDescriptions = [
  ["record_id", "记录编号", "—", "生成字段", "工况内唯一记录编号。"],
  ["case", "工况", "—", "运行工况", "2-inch、4-inch 或 6-inch。"],
  ["break_size_in", "破口标称尺寸", "inch", "运行工况", "英寸制标称直径。"],
  ["source_result_file", "结果文件", "—", "Dymola .mat", "该记录的来源结果文件。"],
  ["source_sample_index", "原始样本索引", "—", "Dymola .mat", "结果轨迹中的零基索引。"],
  ["simulation_time_s", "仿真绝对时间", "s", "Time", "仅保留大于400 s的记录。"],
  ["time_after_break_s", "破口后时间", "s", "Time - 400", "相对于破口开始时间。"],
  ["break_diameter_m", "破口直径", "m", "PHS.breakmodel1.diameter", "破口组件直径。"],
  ["break_area_m2", "破口面积", "m²", "PHS.breakmodel1.area", "由破口组件记录的流通面积。"],
  ["discharge_coefficient_Cd", "流量系数", "—", "PHS.breakmodel1.Cd", "破口排放系数。"],
  ["opening_fraction", "开启比例", "—", "PHS.breakmodel1.openingActual", "破口实际开启比例。"],
  ["upstream_pressure_raw_Pa", "原始上游压力", "Pa", "PHS.breakmodel1.p_up_raw", "端口原始上游压力。"],
  ["upstream_pressure_raw_MPa", "原始上游压力", "MPa", "换算字段", "Pa除以1e6。"],
  ["upstream_enthalpy_raw_J_kg", "原始上游比焓", "J/kg", "PHS.breakmodel1.h_up_raw", "端口原始上游比焓。"],
  ["upstream_enthalpy_raw_kJ_kg", "原始上游比焓", "kJ/kg", "换算字段", "J/kg除以1e3。"],
  ["upstream_phase_category", "上游相态大类", "—", "IAPWS-IF97", "单相、两相或未知。"],
  ["upstream_phase_detail", "上游详细相态", "—", "IAPWS-IF97", "单相液体、两相混合物、单相蒸汽等。"],
  ["upstream_IF97_region", "IF97区域", "—", "IAPWS-IF97", "Region 4 表示两相饱和区。"],
  ["upstream_quality", "上游干度", "—", "IAPWS-IF97", "两相区为0到1；单相通常为0或1。"],
  ["upstream_temperature_K", "上游温度", "K", "IAPWS-IF97", "由原始上游P-h反算。"],
  ["model_input_pressure_Pa", "RBF使用压力", "Pa", "PHS.breakmodel1.p_up", "输入限幅后的压力。"],
  ["model_input_enthalpy_J_kg", "RBF使用比焓", "J/kg", "PHS.breakmodel1.h_up", "输入限幅后的比焓。"],
  ["input_clamped_flag", "输入限幅标志", "0/1", "PHS.breakmodel1.inputClamped", "1表示触及HF-RBF数据库边界。"],
  ["critical_pressure_Pa", "临界压力", "Pa", "PHS.breakmodel1.Pc", "HF-RBF预测的理论临界压力。"],
  ["critical_pressure_MPa", "临界压力", "MPa", "换算字段", "Pa除以1e6。"],
  ["critical_mass_flux_kg_m2_s", "理想临界质量通量", "kg/(m²·s)", "PHS.breakmodel1.G_ideal", "不包含Cd的HF-RBF预测值。"],
  ["critical_mass_flow_kg_s", "破口临界质量流量", "kg/s", "PHS.breakmodel1.m_break", "openingActual×Cd×area×G_ideal。"],
  ["critical_throat_quality", "临界喉部干度", "—", "PHS.breakmodel1.xc", "HF-RBF预测的临界截面干度。"],
  ["choked_flag", "临界流标志", "0/1", "PHS.breakmodel1.chokedFlag", "1表示预测为临界流。"],
  ["RBF_confidence", "RBF置信度", "—", "PHS.breakmodel1.confidence", "HF-RBF输出的置信度诊断量。"],
];
fields.getRange("A2:E2").merge();
fields.getRange("A2").values = [["字段定义与数据来源"]];
fields.getRange("A2").format = { font: { name: font, size: 15, bold: true, color: "#1F1F1F" } };
fields.getRange("A3:E3").format.borders = { bottom: { style: "thin", color: darkBlue } };
fields.getRange("A5:E5").values = [["字段名", "中文含义", "单位", "来源变量/方法", "说明"]];
fields.getRange("A6").write(fieldDescriptions);
fields.getRange("A5:E5").format = {
  fill: darkBlue,
  font: { name: font, size: 10, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "center",
  verticalAlignment: "center",
};
fields.getRange(`A6:E${5 + fieldDescriptions.length}`).format = {
  font: { name: font, size: 10, color: "#222222" },
  verticalAlignment: "top",
  wrapText: true,
  borders: { preset: "inside", style: "thin", color: border },
};
fields.getRange(`A6:E${5 + fieldDescriptions.length}`).conditionalFormats.add("expression", {
  formula: "=MOD(ROW(),2)=0",
  format: { fill: lightGray },
});
fields.getRange("A:A").format.columnWidth = 32;
fields.getRange("B:B").format.columnWidth = 22;
fields.getRange("C:C").format.columnWidth = 16;
fields.getRange("D:D").format.columnWidth = 38;
fields.getRange("E:E").format.columnWidth = 52;
fields.freezePanes.freezeRows(5);

workbook.recalculate();

const summaryInspect = await workbook.inspect({
  kind: "table",
  sheetId: "汇总",
  range: "A1:N17",
  include: "values,formulas",
  tableMaxRows: 20,
  tableMaxCols: 14,
  maxChars: 8000,
});
console.log(summaryInspect.ndjson);
const dataInspect = await workbook.inspect({
  kind: "table",
  sheetId: "数据",
  range: "A1:AD8",
  include: "values,formulas",
  tableMaxRows: 8,
  tableMaxCols: 30,
  maxChars: 12000,
});
console.log(dataInspect.ndjson);
const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",
  options: { useRegex: true, maxResults: 100 },
  summary: "final formula error scan",
});
console.log(errors.ndjson);

for (const [sheetName, range, fileName] of [
  ["汇总", "A1:N17", "preview_summary.png"],
  ["数据", "A1:J20", "preview_data.png"],
  ["字段说明", "A1:E35", "preview_fields.png"],
]) {
  const preview = await workbook.render({ sheetName, range, scale: 1.25, format: "png" });
  await fs.writeFile(path.join(workDir, fileName), new Uint8Array(await preview.arrayBuffer()));
}

const xlsx = await SpreadsheetFile.exportXlsx(workbook);
await xlsx.save(outputPath);
console.log(JSON.stringify({ outputPath, recordCount: dataRows.length, sheetCount: 3 }));
