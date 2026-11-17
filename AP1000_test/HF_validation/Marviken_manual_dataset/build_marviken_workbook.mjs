import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const datasetDir = String.raw`D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\HF_validation\Marviken_uniform_dataset`;
const outputDir = String.raw`D:\TRANSFORM_Codex\TRANSFORM\outputs\01a0811e-f217-7532-bb39-dc5f8d330ed3`;
const previewDir = path.join(datasetDir, "qa_workbook_renders");
const payload = JSON.parse(
  await fs.readFile(path.join(datasetDir, "workbook_payload.json"), "utf8"),
);

const workbook = Workbook.create();
const fontFamily = "Arial";
const navy = "#17365D";
const blue = "#DCE6F1";
const lightBlue = "#EEF4FA";
const orange = "#FCE4D6";
const lightGray = "#E7E6E6";
const darkText = "#1F2937";

function columnLetter(index) {
  let value = index + 1;
  let result = "";
  while (value > 0) {
    const remainder = (value - 1) % 26;
    result = String.fromCharCode(65 + remainder) + result;
    value = Math.floor((value - 1) / 26);
  }
  return result;
}

function toMatrix(rows, columns) {
  return [columns, ...rows.map((row) => columns.map((column) => row[column] ?? null))];
}

function styleDataSheet(sheet, columns, rowCount, tableName) {
  const lastColumn = columnLetter(columns.length - 1);
  const used = sheet.getRange(`A1:${lastColumn}${rowCount + 1}`);
  used.format.font = { name: fontFamily, size: 9, color: darkText };
  used.format.verticalAlignment = "center";
  sheet.getRange(`A1:${lastColumn}1`).format = {
    fill: navy,
    font: { name: fontFamily, size: 9, bold: true, color: "#FFFFFF" },
    horizontalAlignment: "center",
    verticalAlignment: "center",
    wrapText: true,
    borders: { preset: "inside", style: "thin", color: "#FFFFFF" },
  };
  sheet.getRange(`A1:${lastColumn}1`).format.rowHeight = 34;
  sheet.freezePanes.freezeRows(1);
  sheet.freezePanes.freezeColumns(3);
  sheet.showGridLines = false;
  const table = sheet.tables.add(`A1:${lastColumn}${rowCount + 1}`, true, tableName);
  table.style = "TableStyleMedium2";

  columns.forEach((column, index) => {
    const letter = columnLetter(index);
    const range = sheet.getRange(`${letter}2:${letter}${rowCount + 1}`);
    const header = column.toLowerCase();
    if (header.includes("source") || header.includes("region") || header.includes("regime") || header.includes("caution") || header.includes("status") || header.includes("tier") || header.includes("file") || header.includes("reason") || header === "test_id") {
      range.format.horizontalAlignment = "left";
      sheet.getRange(`${letter}1:${letter}${rowCount + 1}`).format.columnWidth =
        header === "exclusion_reason" ? 48 : (header === "time_grid_source" ? 29 : (header.includes("basis") ? 31 : 22));
    } else if (header.includes("original") || header.includes("interpolated") || header.includes("match") || header.includes("merged") || header.includes("disagreement")) {
      range.format.horizontalAlignment = "center";
      sheet.getRange(`${letter}1:${letter}${rowCount + 1}`).format.columnWidth = 17;
    } else {
      range.format.horizontalAlignment = "right";
      sheet.getRange(`${letter}1:${letter}${rowCount + 1}`).format.columnWidth = 15;
    }
    if (header === "time_s" || header.includes("time_s") || header.includes("gap_s")) {
      range.format.numberFormat = "0.000000";
    } else if (header === "p0_pa" || header === "h0_j_kg") {
      range.format.numberFormat = "0";
    } else if (header.includes("mpa") || header.includes("_m") || header.includes("xu")) {
      range.format.numberFormat = "0.000000";
    } else if (header.includes("_pct")) {
      range.format.numberFormat = "0.000";
    } else if (header.includes("kg") || header.includes("area")) {
      range.format.numberFormat = "0.000";
    }
  });

  for (const gapColumn of ["rho_interp_gap_s", "flow_interp_gap_s"]) {
    const index = columns.indexOf(gapColumn);
    if (index >= 0) {
      const letter = columnLetter(index);
      sheet.getRange(`${letter}2:${letter}${rowCount + 1}`).conditionalFormats.add("cellIs", {
        operator: "greaterThan",
        formula: 5,
        format: { fill: orange, font: { bold: true, color: "#9C0006" } },
      });
    }
  }
}

const summary = workbook.worksheets.add("Summary");
summary.showGridLines = false;
summary.tabColor = navy;
summary.getRange("A2:K2").format.borders = {
  bottom: { style: "medium", color: navy },
};
summary.getRange("A2").values = [["Marviken 等距重采样 - HF 验证数据库"]];
summary.getRange("A2").format.font = { name: fontFamily, size: 16, bold: true, color: navy };
summary.getRange("A4").values = [["处理摘要"]];
summary.getRange("A4").format.font = { name: fontFamily, size: 12, bold: true, color: navy };

const summaryHeaders = [
  "Test",
  "采样间隔 (s)",
  "网格起点 (s)",
  "网格终点 (s)",
  "保留样本数",
  "D (m)",
  "L (m)",
  "L/D",
  "最大压力插值跨度 (s)",
  "最大密度插值跨度 (s)",
  "最大流量插值跨度 (s)",
];
const summaryRows = payload.audits.map((audit) => [
  audit.test_id,
  audit.sampling_interval_s,
  audit.uniform_grid_start_s,
  audit.uniform_grid_end_s,
  audit.published_dataset_rows,
  audit.D_m,
  audit.L_m,
  audit.L_over_D,
  audit.max_pressure_interp_gap_s,
  audit.max_rho_interp_gap_s,
  audit.max_flow_interp_gap_s,
]);
const summaryLastRow = 6 + summaryRows.length;
summary.getRange(`A6:K${summaryLastRow}`).values = [summaryHeaders, ...summaryRows];
summary.getRange("A6:K6").format = {
  fill: navy,
  font: { name: fontFamily, size: 10, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "center",
  verticalAlignment: "center",
  wrapText: true,
};
summary.getRange(`A7:K${summaryLastRow}`).format.font = { name: fontFamily, size: 10, color: darkText };
summary.getRange(`B7:K${summaryLastRow}`).format.numberFormat = "0.000000";
summary.getRange(`E7:E${summaryLastRow}`).format.numberFormat = "0";
summary.getRange(`A6:K${summaryLastRow}`).format.borders = { preset: "inside", style: "thin", color: "#D9E2F3" };
summary.getRange(`B7:K${summaryLastRow}`).conditionalFormats.add("colorScale", {
  colors: ["#EAF2F8", "#FFFFFF", "#FCE4D6"],
  thresholds: ["min", { type: "percentile", value: 50 }, "max"],
});

const noteTitleRow = summaryLastRow + 3;
const notesStartRow = noteTitleRow + 2;
summary.getRange(`A${noteTitleRow}`).values = [["关键处理规则与待确认项"]];
summary.getRange(`A${noteTitleRow}`).format.font = { name: fontFamily, size: 12, bold: true, color: navy };
const summaryNotes = [
  ["时间对齐", "压力、密度和流量均先作分段线性插值，再在整数秒网格上统一取值。"],
  ["采样间隔", "Test 6、7、12、19、23、24、25 使用 1 s；Test 13、14、26 使用 2 s，使不同试验的样本数处于相近量级。"],
  ["时间范围", "先在三条曲线的共同覆盖区间建立等距网格，不外推；随后剔除不确定区间，缺口两侧不得重新跨段插值。"],
  ["热力状态", "用 IAPWS-IF97 根据 P0 + rho0 重构 T0、h0 与 xu。"],
  ["喷嘴几何", "Test 12：300/895 mm；6/7：300/290 mm；13/14：200/590 mm；19：300/1116 mm；23/24：500/166 mm；25/26：300/511 mm。"],
  ["质量通量", "G_exp = m_flow / (πD²/4)。"],
  ["官方相态", "全部 10 个 Test 均采用报告 Table 8.1 的 t_T、t_s；t_532 为近喷嘴壁面温度计时刻，仅作参考，不是分段边界。"],
  ["通用品质", "按报告 p.59（PDF p.75）定义：xu=(1/ρ0-v_f)/(v_g-v_f)，不是焓归一化品质。"],
  ["曲线来源", "报告附录 B=喷嘴入口压力、C=喷嘴入口密度、D=喷嘴质量流量；新增 Test 12/24 的附录 E“综合”CSV 用于定量交叉核对，未据此改写密度。"],
  ["附录 E 核对", "横轴为由 P0、rho0 的比容计算的通用品质 xu，纵轴为 G=m/A；E 图无时间轴，同一 G 可对应多个 xu。±1000 kg/(m²s) 窗口仅作候选范围，不是置信区间。"],
  ["正式库剔除", "Test 12 的 54–60 s 共 7 行、Test 24 的 30–40 s 共 11 行，已从合并库和各 Test 表删除；18 行另存 Excluded_Rows 供复核。其余 REVIEW 点暂保留。"],
  ["验证分级", "PRIMARY=无当前规则警示；REVIEW=相态/曲线歧义等需复核；剩余 HOLD 点仍不宜直接用于主验证。分级不是测量误差定量。"],
  ["流量方法", "报告说明附录 D 在 t_s 之前主要用皮托静压方法，之后用容器质量盘存方法。"],
  ["品质差异", "官方分段依据温度计；P-ρ 反算 xu 的负值并不自动证明分段错误。各试验差异量见 Phase_QA。"],
  ["来源限制", "Test 1 因缺两相密度且饱和段仪表故障已移出成品；Test 12 饱和流量有振荡标记，部分反推 xu 超出 Table 8.3 所列最大值；Test 13 无饱和段数据。"],
  ["Test 24 重标注", "30–40 s 的压力、密度重标注仍保留在剔除记录与诊断图中，但不进入正式验证表；该段逐秒值对读图和时间对齐敏感。"],
  ["原始数据清理", "同一时间的重复值先取均值，记录顺序颠倒只做时间排序；详细情况见 QA_Audit。"],
];
for (let index = 0; index < summaryNotes.length; index += 1) {
  const row = notesStartRow + index;
  summary.getRange(`A${row}`).values = [[summaryNotes[index][0]]];
  summary.mergeCells(`B${row}:K${row}`);
  summary.getRange(`B${row}`).values = [[summaryNotes[index][1]]];
}
const notesLastRow = notesStartRow + summaryNotes.length - 1;
summary.getRange(`A${notesStartRow}:A${notesLastRow}`).format = {
  fill: blue,
  font: { name: fontFamily, size: 10, bold: true, color: navy },
};
summary.getRange(`B${notesStartRow}:K${notesLastRow}`).format = {
  fill: lightBlue,
  font: { name: fontFamily, size: 10, color: darkText },
  wrapText: true,
  verticalAlignment: "top",
};
summary.getRange(`A${notesStartRow}:K${notesLastRow}`).format.borders = { preset: "inside", style: "thin", color: "#D9E2F3" };
summary.getRange(`A${notesStartRow}:A${notesLastRow}`).format.columnWidth = 21;
summary.getRange(`A${notesStartRow}:K${notesLastRow}`).format.rowHeight = 27;
summary.getRange(`A6:A${summaryLastRow}`).format.columnWidth = 15;
summary.getRange(`B6:D${summaryLastRow}`).format.columnWidth = 16;
summary.getRange(`E6:H${summaryLastRow}`).format.columnWidth = 12;
summary.getRange(`I6:K${summaryLastRow}`).format.columnWidth = 22;

const combined = workbook.worksheets.add("HF_Combined");
combined.getRange("A1").write(toMatrix(payload.all_rows, payload.hf_columns));
styleDataSheet(combined, payload.hf_columns, payload.all_rows.length, "HFCombinedTable");

const primary = workbook.worksheets.add("Primary_Validation");
primary.getRange("A1").write(toMatrix(payload.primary_rows, payload.hf_columns));
styleDataSheet(primary, payload.hf_columns, payload.primary_rows.length, "PrimaryValidationTable");

const appendixE = workbook.worksheets.add("Appendix_E_QA");
appendixE.getRange("A1").write(toMatrix(payload.appendix_e_rows, payload.appendix_e_columns));
styleDataSheet(appendixE, payload.appendix_e_columns, payload.appendix_e_rows.length, "AppendixEQATable");

const excluded = workbook.worksheets.add("Excluded_Rows");
excluded.getRange("A1").write(toMatrix(payload.excluded_rows, payload.excluded_columns));
styleDataSheet(excluded, payload.excluded_columns, payload.excluded_rows.length, "ExcludedRowsTable");

for (const testId of Object.keys(payload.test_rows)) {
  const sheet = workbook.worksheets.add(`${testId}_Aligned`);
  const rows = payload.test_rows[testId];
  sheet.getRange("A1").write(toMatrix(rows, payload.aligned_columns));
  styleDataSheet(sheet, payload.aligned_columns, rows.length, `${testId}AlignedTable`);
}

const descriptions = {
  test_id: ["-", "试验编号。", "文件名与试验元数据"],
  master_point_id: ["-", "等距时间轴中的顺序编号。", "处理生成"],
  time_s: ["s", "等距重采样时间。", "共同区间内的整数秒网格"],
  sample_interval_s: ["s", "该试验采用的固定采样间隔。", "见 Summary，各 Test 分别固定为 1 s 或 2 s"],
  time_grid_source: ["-", "时间网格生成规则。", "统一整数秒网格"],
  P0_kPa: ["kPa", "喷嘴入口停滞压力。", "压力曲线线性插值"],
  P0_Pa: ["Pa", "P0 的 SI 表示。", "P0_kPa × 1000"],
  P0_MPa: ["MPa", "P0 的 MPa 表示。", "P0_kPa ÷ 1000"],
  rho0_kg_m3: ["kg/m3", "喷嘴入口停滞密度。", "密度曲线线性插值"],
  T0_K: ["K", "由 P0 与 rho0 重构的停滞温度。", "IAPWS-IF97"],
  h0_J_kg: ["J/kg", "由 P0 与 rho0 重构的停滞焓。", "IAPWS-IF97"],
  h0_kJ_kg: ["kJ/kg", "h0 的 kJ/kg 表示。", "h0_J_kg ÷ 1000"],
  m_flow_exp_kg_s: ["kg/s", "实验临界质量流量。", "流量曲线线性插值"],
  G_exp_kg_m2_s: ["kg/(m2 s)", "实验临界质量通量。", "m_flow_exp / nozzle_area"],
  D_m: ["m", "喷嘴直径。", "报告 Table 8.3 / PDF p.90"],
  L_m: ["m", "喷嘴长度。", "报告 Table 8.3 / PDF p.90"],
  L_over_D: ["-", "喷嘴长径比。", "L_m / D_m"],
  nozzle_area_m2: ["m2", "圆形喷嘴面积。", "πD²/4"],
  t_T_s: ["s", "首次出现饱和流体的官方时刻；过冷/过渡边界。", "报告 Table 8.1 / PDF p.88"],
  t_s_s: ["s", "全部相关温度计指示饱和的官方时刻；过渡/饱和边界。", "报告 Table 8.1 / PDF p.88"],
  t_532_s: ["s", "近喷嘴壁面温度计 004M532 的饱和时刻，不作为分段边界。", "报告 Table 8.1 / PDF p.88"],
  xu: ["-", "按上游比容计算的通用停滞品质；过冷时为负。", "(1/rho0-vf)/(vg-vf)，报告 PDF p.75"],
  rho_sat_liq_kg_m3: ["kg/m3", "同压饱和液体密度。", "IAPWS-IF97，在每行 P0 处求值"],
  rho_minus_sat_liq_kg_m3: ["kg/m3", "数字化上游密度减同压饱和液体密度；正值对应负 xu。", "rho0-rho_f(P0)"],
  rho_minus_sat_liq_pct: ["%", "上游密度相对同压饱和液体的百分偏差；数值已乘 100。", "100×(rho0-rho_f)/rho_f"],
  T_sat_minus_T0_K: ["K", "同压饱和温度减重构温度。", "T_sat(P0)-T0"],
  h_sat_liq_minus_h0_kJ_kg: ["kJ/kg", "同压饱和液体焓减重构上游焓。", "h_f(P0)-h0"],
  thermo_region: ["-", "P-rho 重构得到的热力区域。", "IAPWS-IF97"],
  regime: ["-", "用于分层分析的试验阶段。", "全部 Test 使用 Table 8.1 的 t_T 和 t_s"],
  regime_basis: ["-", "相态标签的判定依据。", "处理生成"],
  phase_thermo_disagreement: ["Boolean", "温度计官方过冷/饱和分段与 P-ρ 反推品质符号不同；不等于数据错误。", "逐行检查；过渡段不参与此判别"],
  validation_caution: ["-", "需人工复核的数据行原因；空白表示未触发当前规则。", "官方相态与品质对照；Table 8.3 可用范围"],
  E_curve_file: ["-", "附录 E 的 G-xu 手动数字化文件；只在 Test 12/24 有。", "test12综合.csv / test24综合.csv"],
  E_G_window_kg_m2_s: ["kg/(m2 s)", "从 E 图找候选品质时允许的质量通量差。", "固定 ±1000；仅用于交叉检查"],
  E_candidate_count: ["点", "质量通量窗口内 E 曲线数字化点的数量。", "E CSV 点数"],
  E_xu_min: ["-", "质量通量窗口内 E 图候选 xu 最小值；不是置信下限。", "附录 E 数字化"],
  E_xu_max: ["-", "质量通量窗口内 E 图候选 xu 最大值；不是置信上限。", "附录 E 数字化"],
  E_xu_outside_envelope: ["-", "本行由 P-rho 算出的 xu 超出 E 候选范围的距离；范围内为 0。", "max(E_min-xu, xu-E_max, 0)"],
  E_crosscheck_status: ["-", "局部相符、多值歧义、不一致、无候选或未提供 E 曲线。", "以质量通量为索引的候选范围核对"],
  validation_tier: ["-", "PRIMARY 可作为首选验证；REVIEW 需复核；HOLD 暂不宜直接进入主验证。", "规则见 Summary 与 processing_audit.json"],
  pressure_original: ["Boolean", "压力是否直接使用原始数字化点；本版固定为 False。", "处理标记"],
  pressure_interpolated: ["Boolean", "压力是否按统一时间网格插值；本版固定为 True。", "处理标记"],
  density_interpolated: ["Boolean", "密度是否按统一时间网格插值；本版固定为 True。", "处理标记"],
  flow_interpolated: ["Boolean", "流量是否按统一时间网格插值；本版固定为 True。", "处理标记"],
  pressure_source: ["-", "压力点来源；Test 24 的 30–40 s 标识局部重标注。", "分段线性插值"],
  density_source: ["-", "密度点来源；Test 24 的 30–40 s 标识局部重标注。", "分段线性插值"],
  flow_source: ["-", "流量点来源。", "分段线性插值"],
  pressure_exact_time_match: ["Boolean", "等距时间是否与压力原始时间完全一致。", "插值审计"],
  density_exact_time_match: ["Boolean", "等距时间是否与密度原始时间完全一致。", "插值审计"],
  flow_exact_time_match: ["Boolean", "等距时间是否与流量原始时间完全一致。", "插值审计"],
  pressure_left_time_s: ["s", "压力插值左端原始时间。", "插值审计"],
  pressure_right_time_s: ["s", "压力插值右端原始时间。", "插值审计"],
  density_left_time_s: ["s", "密度插值左端原始时间。", "插值审计"],
  density_right_time_s: ["s", "密度插值右端原始时间。", "插值审计"],
  flow_left_time_s: ["s", "流量插值左端原始时间。", "插值审计"],
  flow_right_time_s: ["s", "流量插值右端原始时间。", "插值审计"],
  pressure_interp_gap_s: ["s", "压力插值左右端时间跨度。", "right-left"],
  rho_interp_gap_s: ["s", "密度插值左右端时间跨度。", "right-left"],
  flow_interp_gap_s: ["s", "流量插值左右端时间跨度。", "right-left"],
};

const dictionary = workbook.worksheets.add("Data_Dictionary");
dictionary.showGridLines = false;
dictionary.getRange("A2").values = [["字段说明"]];
dictionary.getRange("A2").format.font = { name: fontFamily, size: 15, bold: true, color: navy };
const dictionaryRows = payload.hf_columns.map((column) => [column, ...(descriptions[column] ?? ["-", "", ""])]);
dictionary.getRange("A4:D4").values = [["Column", "Unit", "Meaning", "Source / Transformation"]];
dictionary.getRange(`A5:D${dictionaryRows.length + 4}`).values = dictionaryRows;
dictionary.getRange("A4:D4").format = {
  fill: navy,
  font: { name: fontFamily, size: 10, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "center",
};
dictionary.getRange(`A5:D${dictionaryRows.length + 4}`).format = {
  font: { name: fontFamily, size: 10, color: darkText },
  verticalAlignment: "top",
  wrapText: true,
};
dictionary.getRange(`A4:D${dictionaryRows.length + 4}`).format.borders = {
  preset: "inside",
  style: "thin",
  color: "#D9E2F3",
};
dictionary.getRange(`A5:A${dictionaryRows.length + 4}`).format.fill = blue;
const dictionaryLastRow = dictionaryRows.length + 4;
dictionary.getRange(`A4:A${dictionaryLastRow}`).format.columnWidth = 31;
dictionary.getRange(`B4:B${dictionaryLastRow}`).format.columnWidth = 15;
dictionary.getRange(`C4:C${dictionaryLastRow}`).format.columnWidth = 48;
dictionary.getRange(`D4:D${dictionaryLastRow}`).format.columnWidth = 40;
dictionary.freezePanes.freezeRows(4);

const sourceMap = workbook.worksheets.add("PDF_Source_Map");
sourceMap.showGridLines = false;
sourceMap.getRange("A2").values = [["报告来源与官方相态时刻"]];
sourceMap.getRange("A2").format.font = { name: fontFamily, size: 15, bold: true, color: navy };
const sourceHeaders = [
  "Test", "压力 B (PDF页)", "密度 C (PDF页)", "流量 D (PDF页)",
  "核对 E (PDF页)", "t_T (s)", "t_s (s)", "t_532 (s)",
  "D (m)", "L (m)", "报告 Table 8.1", "报告 Table 8.3", "附录 E 摘图",
];
const sourceRows = payload.audits.map((audit) => [
  audit.test_id,
  audit.source_report_appendix_pdf_pages.B_pressure,
  audit.source_report_appendix_pdf_pages.C_density,
  audit.source_report_appendix_pdf_pages.D_mass_flow,
  audit.source_report_appendix_pdf_pages.E_quality_pressure_mass_flux_crosscheck,
  audit.official_times_s.t_T,
  audit.official_times_s.t_s,
  audit.official_times_s.t_532,
  audit.D_m,
  audit.L_m,
  audit.source_report_table_8_1_pdf_page,
  audit.source_report_table_8_3_pdf_page,
  path.basename(audit.source_composite_image),
]);
const sourceLastRow = 4 + sourceRows.length;
sourceMap.getRange(`A4:M${sourceLastRow}`).values = [sourceHeaders, ...sourceRows];
sourceMap.getRange(`A4:M4`).format = {
  fill: navy,
  font: { name: fontFamily, size: 10, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "center",
  wrapText: true,
};
sourceMap.getRange(`A5:M${sourceLastRow}`).format.font = { name: fontFamily, size: 10, color: darkText };
sourceMap.getRange(`A4:M${sourceLastRow}`).format.borders = { preset: "inside", style: "thin", color: "#D9E2F3" };
sourceMap.getRange(`A4:M${sourceLastRow}`).format.columnWidth = 18;
sourceMap.getRange(`F5:J${sourceLastRow}`).format.numberFormat = "0.000";
sourceMap.freezePanes.freezeRows(4);
sourceMap.getRange(`A${sourceLastRow + 3}`).values = [["PDF 文件"]];
sourceMap.getRange(`B${sourceLastRow + 3}`).values = [[payload.audits[0].source_report]];
sourceMap.getRange(`A${sourceLastRow + 4}`).values = [["出处说明"]];
sourceMap.getRange(`B${sourceLastRow + 4}`).values = [["PDF 页码为阅读器实际页码；报告印刷页码通常比其小 16 页。"]];

const phaseQa = workbook.worksheets.add("Phase_QA");
phaseQa.showGridLines = false;
phaseQa.getRange("A2").values = [["官方饱和段与 P-ρ 品质的差异（剔除前审计）"]];
phaseQa.getRange("A2").format.font = { name: fontFamily, size: 15, bold: true, color: navy };
const phaseHeaders = [
  "Test", "饱和段行数", "负品质行数", "占比 (%)", "最大 |xu|",
  "负品质中位 |xu|", "最大密度差 (kg/m3)", "最大密度差 (%)",
  "最大温度差 (K)", "最大焓差 (kJ/kg)", "最差时刻 (s)",
];
const phaseRows = payload.audits.map((audit) => {
  const p = audit.phase_discrepancy;
  return [audit.test_id, p.official_saturated_rows, p.negative_x_rows,
    p.negative_x_share_pct, p.negative_x_abs_max, p.negative_x_abs_median,
    p.rho_above_sat_liq_max_kg_m3, p.rho_above_sat_liq_max_pct,
    p.T_below_sat_max_K, p.h_below_sat_liq_max_kJ_kg,
    p.worst_negative_x_time_s];
});
const phaseLastRow = 4 + phaseRows.length;
phaseQa.getRange(`A4:K${phaseLastRow}`).values = [phaseHeaders, ...phaseRows];
phaseQa.getRange("A4:K4").format = {
  fill: navy,
  font: { name: fontFamily, size: 10, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "center",
  wrapText: true,
};
phaseQa.getRange("A4:K4").format.rowHeight = 34;
phaseQa.getRange(`A5:K${phaseLastRow}`).format.font = { name: fontFamily, size: 10, color: darkText };
phaseQa.getRange(`A4:K${phaseLastRow}`).format.borders = { preset: "inside", style: "thin", color: "#D9E2F3" };
phaseQa.getRange(`A4:K${phaseLastRow}`).format.columnWidth = 19;
phaseQa.getRange(`E5:F${phaseLastRow}`).format.numberFormat = "0.0000000";
phaseQa.getRange(`D5:D${phaseLastRow}`).format.numberFormat = "0.0";
phaseQa.getRange(`G5:K${phaseLastRow}`).format.numberFormat = "0.000";
phaseQa.getRange(`B5:C${phaseLastRow}`).format.numberFormat = "0";
phaseQa.freezePanes.freezeRows(4);
phaseQa.getRange(`A${phaseLastRow + 3}`).values = [["定义"]];
phaseQa.mergeCells(`B${phaseLastRow + 3}:K${phaseLastRow + 3}`);
phaseQa.getRange(`B${phaseLastRow + 3}`).values = [["仅统计 t ≥ t_s 且 xu < 0 的行；各列最大值可能出现在不同时间。官方分段基于温度计，xu 基于 P-ρ。"]];
phaseQa.getRange(`A${phaseLastRow + 4}`).values = [["附录 E"]];
phaseQa.mergeCells(`B${phaseLastRow + 4}:K${phaseLastRow + 4}`);
phaseQa.getRange(`B${phaseLastRow + 4}`).values = [["Test 12/24 新增综合 CSV 已做 G-xu 定量候选范围核对；图无时间轴且可能漏标离散点，未据此修改 B/C/D 数据。"]];
phaseQa.getRange(`A${phaseLastRow + 5}`).values = [["Test 24"]];
phaseQa.mergeCells(`B${phaseLastRow + 5}:K${phaseLastRow + 5}`);
phaseQa.getRange(`B${phaseLastRow + 5}`).values = [["30–40 s 压力与密度已重标注，但这 11 行已从正式数据库剔除；此页仍保留剔除前审计，不能直接视为成品行数统计。"]];
phaseQa.getRange(`A${phaseLastRow + 3}:K${phaseLastRow + 5}`).format.rowHeight = 29;
phaseQa.getRange(`A${phaseLastRow + 3}:A${phaseLastRow + 5}`).format = {
  fill: blue, font: { name: fontFamily, size: 10, bold: true, color: navy },
};
phaseQa.getRange(`B${phaseLastRow + 3}:K${phaseLastRow + 5}`).format = {
  fill: lightBlue, font: { name: fontFamily, size: 10, color: darkText }, wrapText: true,
};

const auditSheet = workbook.worksheets.add("QA_Audit");
auditSheet.showGridLines = false;
auditSheet.getRange("A2").values = [["原始文件与清理审计"]];
auditSheet.getRange("A2").format.font = { name: fontFamily, size: 15, bold: true, color: navy };
const auditHeaders = [
  "Test",
  "Variable",
  "Raw points",
  "Clean points",
  "Out-of-order steps",
  "Duplicate groups",
  "Merged points",
  "Time min (s)",
  "Time max (s)",
  "Unit",
  "Source file",
  "Revised segment",
  "Base points replaced",
];
const auditRows = [];
for (const audit of payload.audits) {
  for (const [variable, detail] of Object.entries(audit.variables)) {
    auditRows.push([
      audit.test_id,
      variable,
      detail.raw_points,
      detail.clean_points,
      detail.out_of_order_steps,
      detail.duplicate_time_groups,
      detail.duplicate_points_merged,
      detail.time_min_s,
      detail.time_max_s,
      detail.unit,
      path.basename(detail.source_file),
      detail.revised_source_file ? path.basename(detail.revised_source_file) : "",
      detail.base_clean_points_replaced ?? null,
    ]);
  }
}
const auditLastRow = 4 + auditRows.length;
auditSheet.getRange(`A4:M${auditLastRow}`).values = [auditHeaders, ...auditRows];
auditSheet.getRange("A4:M4").format = {
  fill: navy,
  font: { name: fontFamily, size: 10, bold: true, color: "#FFFFFF" },
  horizontalAlignment: "center",
  wrapText: true,
};
auditSheet.getRange(`A5:K${auditLastRow}`).format.font = { name: fontFamily, size: 10, color: darkText };
auditSheet.getRange(`H5:I${auditLastRow}`).format.numberFormat = "0.000000";
auditSheet.getRange(`A4:M${auditLastRow}`).format.borders = { preset: "inside", style: "thin", color: "#D9E2F3" };
auditSheet.getRange(`A4:B${auditLastRow}`).format.columnWidth = 16;
auditSheet.getRange(`C4:G${auditLastRow}`).format.columnWidth = 17;
auditSheet.getRange(`H4:J${auditLastRow}`).format.columnWidth = 16;
auditSheet.getRange(`K4:K${auditLastRow}`).format.columnWidth = 28;
auditSheet.getRange(`L4:L${auditLastRow}`).format.columnWidth = 31;
auditSheet.getRange(`M4:M${auditLastRow}`).format.columnWidth = 20;
auditSheet.getRange(`E5:G${auditLastRow}`).conditionalFormats.add("cellIs", {
  operator: "greaterThan",
  formula: 0,
  format: { fill: orange, font: { bold: true, color: "#9C0006" } },
});
auditSheet.freezePanes.freezeRows(4);

workbook.recalculate();
await fs.mkdir(outputDir, { recursive: true });
await fs.mkdir(previewDir, { recursive: true });

const previews = [
  ["Summary", `A1:K${notesLastRow + 1}`],
  ["HF_Combined", "A1:L24"],
  ["Primary_Validation", "A1:L24"],
  ["Appendix_E_QA", "A1:Q24"],
  ["Excluded_Rows", "A1:P19"],
  ...Object.keys(payload.test_rows).map((testId) => [`${testId}_Aligned`, "A1:L24"]),
  ["Data_Dictionary", `A1:D${dictionaryLastRow}`],
  ["PDF_Source_Map", `A1:M${sourceLastRow + 5}`],
  ["Phase_QA", `A1:K${phaseLastRow + 6}`],
  ["QA_Audit", `A1:M${auditLastRow + 2}`],
];
for (const [sheetName, range] of previews) {
  const preview = await workbook.render({
    sheetName,
    range,
    autoCrop: "all",
    scale: 1,
    format: "png",
  });
  await fs.writeFile(
    path.join(previewDir, `${sheetName}.png`),
    new Uint8Array(await preview.arrayBuffer()),
  );
}

const inspection = await workbook.inspect({
  kind: "workbook,sheet,table",
  maxChars: 10000,
  tableMaxRows: 4,
  tableMaxCols: 8,
  tableMaxCellChars: 80,
});
await fs.writeFile(path.join(previewDir, "workbook_inspection.txt"), inspection.ndjson, "utf8");
const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",
  options: { useRegex: true, maxResults: 300 },
  summary: "final formula error scan",
});
await fs.writeFile(path.join(previewDir, "formula_error_scan.txt"), errors.ndjson, "utf8");

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(path.join(outputDir, "Marviken_HF_validation_dataset.xlsx"));
