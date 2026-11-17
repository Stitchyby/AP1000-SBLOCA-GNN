import fs from 'node:fs/promises';
import { FileBlob, SpreadsheetFile } from '@oai/artifact-tool';

const root = 'D:/TRANSFORM_Codex/TRANSFORM';
const resultDir = `${root}/AP1000_test/HF_validation/Sozzi_Sutherland_nozzle_validation/results`;
const previewDir = `${root}/AP1000_test/HF_validation/Sozzi_Sutherland_nozzle_validation/_preview`;
const workbookPath = `${root}/outputs/01a0811e-f217-7532-bb39-dc5f8d330ed3/Marviken_HF1971_中英双语结果表.xlsx`;
await fs.mkdir(previewDir, { recursive: true });

const payload = JSON.parse(await fs.readFile(`${resultDir}/workbook_payload.json`, 'utf8'));
if (payload.points.length !== 24) throw new Error('Sozzi data must have 24 points');
if (payload.points.some((row, index) => row.point_id !== `SOZ-${String(index + 1).padStart(2, '0')}`)) {
  throw new Error('Sozzi point order is not SOZ-01 through SOZ-24');
}
if (payload.points.filter(row => row.nozzle_status === 'OK').length !== 24) {
  throw new Error('Expected 24 successful HF1971 nozzle solutions');
}
if (payload.summary[0]?.state_group !== 'ALL_STATES' || payload.summary[0]?.n_source !== 24) {
  throw new Error('Sozzi overall summary is missing or invalid');
}

const workbook = await SpreadsheetFile.importXlsx(await FileBlob.load(workbookPath));
const originalSheets = [
  '按Test状态汇总',
  '逐点预测总表',
  'Park按几何状态汇总',
  'Park逐点喷嘴预测',
];
for (const name of originalSheets) {
  if (!workbook.worksheets.getItem(name)) throw new Error(`Missing original sheet ${name}`);
}

const pointLabels = {
  point_id: 'Sozzi 数据点编号',
  nozzle_no: '喷嘴编号',
  D_mm: '长管内径 D (mm)',
  L_mm: '长管长度 L (mm)',
  L_over_D: '长径比 L/D',
  P0_kPa: '停滞压力 P₀ (kPa)',
  h0_kJ_kg: '停滞焓 h₀ (kJ/kg)',
  x0_reported: '原表推导停滞品质 X₀',
  G_exp_kg_m2_s: '实测临界质量通量 (kg/m²/s)',
  Pt_exp_kPa: '实测临界压力 Pₜ (kPa)',
  Xt_exp: '实测临界品质 Xₜ',
  source_image: '原始截图',
  input_location: '报告输入位置',
  x0_source_definition: 'X₀ 原表定义',
  D_m: '长管内径 D (m)',
  L_m: '长管长度 L (m)',
  P0_Pa: '停滞压力 P₀ (Pa)',
  h0_J_kg: '停滞焓 h₀ (J/kg)',
  h_quality_check: '焓反推平衡品质核查',
  state_group: '入口状态组',
  HF_input_mode: 'HF 喷嘴输入方式',
  input_assumption_note: '输入处理说明',
  nozzle_status: '喷嘴求解状态',
  nozzle_failure: '未求出原因',
  HF_branch: 'HF 公式分支',
  G_pred_nozzle_kg_m2_s: 'HF 喷嘴预测通量 (kg/m²/s)',
  G_error_pct: '质量通量有符号误差 (%)',
  G_abs_error_pct: '质量通量绝对误差 (%)',
  nozzle_eta_c: '临界压力比 Pₜ/P₀',
  Pt_pred_MPa: 'HF 预测临界压力 Pₜ (MPa)',
  Pt_error_pct: '临界压力有符号误差 (%)',
  nozzle_x_eq_t: 'HF 喷嘴平衡品质 xₑ,ₜ',
  Xt_error: '临界品质误差',
  nozzle_N: '非平衡参数 N',
  nozzle_N_formula_branch: 'N 公式分段',
  nozzle_residual: '临界压力比残差',
  nozzle_iterations: '求根迭代次数',
  nozzle_warnings: '喷嘴计算警告',
  model_scope_note: '模型适用性提示',
};

const summaryLabels = {
  state_group: '入口状态组',
  D_mm: '长管内径 D (mm)',
  L_mm: '长管长度 L (mm)',
  L_over_D: '长径比 L/D',
  n_source: '原始点数',
  n_nozzle_ok: '喷嘴求解成功点数',
  n_unpredicted: '未求出点数',
  P0_min_MPa: '停滞压力最小值 (MPa)',
  P0_max_MPa: '停滞压力最大值 (MPa)',
  x0_min: '原表 X₀ 最小值',
  x0_max: '原表 X₀ 最大值',
  G_mean_error_pct: '质量通量平均有符号误差 (%)',
  G_median_error_pct: '质量通量误差中位数 (%)',
  G_MAPE_pct: '质量通量 MAPE (%)',
  Pt_mean_error_pct: '临界压力平均有符号误差 (%)',
  Pt_MAPE_pct: '临界压力 MAPE (%)',
  Xt_mean_error: '临界品质平均误差',
  Xt_MAE: '临界品质 MAE',
};

const formats = {
  nozzle_no: '0', n_source: '0', n_nozzle_ok: '0', n_unpredicted: '0',
  nozzle_iterations: '0', D_mm: '0.0', L_mm: '0.0', L_over_D: '0.0000',
  D_m: '0.0000', L_m: '0.0000', P0_kPa: '#,##0.000',
  h0_kJ_kg: '#,##0.000', x0_reported: '0.00000',
  G_exp_kg_m2_s: '#,##0.00', Pt_exp_kPa: '#,##0.000', Xt_exp: '0.00000',
  P0_Pa: '#,##0', h0_J_kg: '#,##0', h_quality_check: '0.000000',
  G_pred_nozzle_kg_m2_s: '#,##0.00', G_error_pct: '0.00',
  G_abs_error_pct: '0.00', nozzle_eta_c: '0.000000', Pt_pred_MPa: '0.000000',
  Pt_error_pct: '0.00', nozzle_x_eq_t: '0.000000', Xt_error: '0.000000',
  nozzle_N: '0.000000', nozzle_residual: '0.000E+00',
  P0_min_MPa: '0.000000', P0_max_MPa: '0.000000', x0_min: '0.00000',
  x0_max: '0.00000', G_mean_error_pct: '0.00', G_median_error_pct: '0.00',
  G_MAPE_pct: '0.00', Pt_mean_error_pct: '0.00', Pt_MAPE_pct: '0.00',
  Xt_mean_error: '0.000000', Xt_MAE: '0.000000',
};

const widths = {
  point_id: 18, state_group: 38, source_image: 28, input_location: 25,
  x0_source_definition: 36, HF_input_mode: 30, input_assumption_note: 66,
  nozzle_status: 22, nozzle_failure: 60, HF_branch: 24,
  nozzle_N_formula_branch: 24, nozzle_residual: 19, nozzle_warnings: 46,
  model_scope_note: 62,
};

function addOrRefreshSheet(sheetName, rows, labels, tableName, frozenCols) {
  const keys = Object.keys(labels);
  if (rows.some(row => Object.keys(row).join('|') !== keys.join('|'))) {
    throw new Error(`${sheetName}: unexpected column order`);
  }
  const grid = [
    keys.map(key => labels[key]),
    keys,
    ...rows.map(row => keys.map(key => row[key] === '' ? null : row[key])),
  ];
  let sheet;
  try {
    sheet = workbook.worksheets.getItem(sheetName);
  } catch {
    sheet = null;
  }
  if (sheet) {
    const used = sheet.getUsedRange();
    const existing = used.values;
    if (existing.length !== grid.length || existing[0].length !== keys.length ||
        sheet.tables.items.length !== 1) {
      throw new Error(`${sheetName}: existing layout differs; review before refresh`);
    }
    sheet.getRangeByIndexes(0, 0, grid.length, keys.length).values = grid;
    for (let col = 0; col < keys.length; col++) {
      const key = keys[col];
      sheet.getRangeByIndexes(0, col, grid.length, 1).format.columnWidth = widths[key] ?? 19;
      if (formats[key]) {
        sheet.getRangeByIndexes(2, col, grid.length - 2, 1).setNumberFormat(formats[key]);
      }
    }
    return sheet;
  }

  sheet = workbook.worksheets.add(sheetName);
  sheet.showGridLines = false;
  sheet.getRangeByIndexes(0, 0, grid.length, keys.length).values = grid;
  const populated = sheet.getRangeByIndexes(0, 0, grid.length, keys.length);
  populated.format.font = { name: 'Microsoft YaHei', size: 10, color: '#172A43' };
  populated.format.verticalAlignment = 'center';
  const cn = sheet.getRangeByIndexes(0, 0, 1, keys.length);
  cn.format.fill = '#183B63';
  cn.format.font = { name: 'Microsoft YaHei', size: 10, bold: true, color: '#FFFFFF' };
  cn.format.horizontalAlignment = 'center';
  cn.format.verticalAlignment = 'center';
  cn.format.wrapText = true;
  cn.format.rowHeight = 50;
  const en = sheet.getRangeByIndexes(1, 0, 1, keys.length);
  en.format.fill = '#DCE8F5';
  en.format.font = { name: 'Arial', size: 9, bold: true, color: '#183B63' };
  en.format.horizontalAlignment = 'center';
  en.format.verticalAlignment = 'center';
  en.format.wrapText = true;
  en.format.rowHeight = 55;
  for (let col = 0; col < keys.length; col++) {
    const key = keys[col];
    sheet.getRangeByIndexes(0, col, grid.length, 1).format.columnWidth = widths[key] ?? 19;
    if (formats[key]) {
      sheet.getRangeByIndexes(2, col, grid.length - 2, 1).setNumberFormat(formats[key]);
    }
  }
  const table = sheet.tables.add(
    sheet.getRangeByIndexes(1, 0, grid.length - 1, keys.length), true, tableName,
  );
  table.style = 'TableStyleMedium2';
  table.showFilterButton = true;
  sheet.freezePanes.freezeRows(2);
  sheet.freezePanes.freezeColumns(frozenCols);
  return sheet;
}

addOrRefreshSheet('Sozzi按状态汇总', payload.summary, summaryLabels, 'SozziStateSummary', 1);
addOrRefreshSheet('Sozzi逐点喷嘴预测', payload.points, pointLabels, 'SozziNozzlePointPredictions', 1);

workbook.recalculate();
for (const [sheetName, fileName, range] of [
  ['Sozzi按状态汇总', 'sozzi_summary.png', 'A1:R5'],
  ['Sozzi逐点喷嘴预测', 'sozzi_points.png', 'A1:L8'],
]) {
  console.log((await workbook.inspect({
    kind: 'table',
    range: `${sheetName}!${range}`,
    include: 'values,formulas',
    tableMaxRows: 8,
    tableMaxCols: 18,
    maxChars: 8000,
  })).ndjson);
  const preview = await workbook.render({ sheetName, range, scale: 1, format: 'png' });
  await fs.writeFile(`${previewDir}/${fileName}`, new Uint8Array(await preview.arrayBuffer()));
}

const errors = await workbook.inspect({
  kind: 'match',
  searchTerm: '#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',
  options: { useRegex: true, maxResults: 300 },
  summary: 'final formula error scan',
  maxChars: 3000,
});
console.log(errors.ndjson);

const finalSheets = (await workbook.inspect({ kind: 'sheet', include: 'id,name', maxChars: 5000 })).ndjson;
console.log(finalSheets);
const xlsx = await SpreadsheetFile.exportXlsx(workbook);
await xlsx.save(workbookPath);
console.log(`saved ${workbookPath}`);
