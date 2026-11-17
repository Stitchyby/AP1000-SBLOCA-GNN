import fs from 'node:fs/promises';
import { FileBlob, SpreadsheetFile } from '@oai/artifact-tool';

const root = 'D:/TRANSFORM_Codex/TRANSFORM';
const resultDir = `${root}/AP1000_test/HF_validation/Park_nozzle_validation/results`;
const scratch = `${root}/AP1000_test/HF_validation/Park_nozzle_validation/_scratch`;
const sourcePath = `${root}/outputs/01a0811e-f217-7532-bb39-dc5f8d330ed3/Marviken_HF1971_中英双语结果表.xlsx`;
const outputPath = `${scratch}/combined_updated.xlsx`;
await fs.mkdir(scratch, {recursive: true});
const payload = JSON.parse(await fs.readFile(`${resultDir}/workbook_payload.json`, 'utf8'));
const workbook = await SpreadsheetFile.importXlsx(await FileBlob.load(sourcePath));

for (const existing of ['按Test状态汇总', '逐点预测总表']) {
  if (!workbook.worksheets.getItem(existing)) throw new Error(`missing original sheet ${existing}`);
}
if (payload.points.length !== 135) throw new Error('Park data must have 135 runs');
if (payload.points.some((p, i) => p.run_no !== i + 1)) throw new Error('Park run order is not 1--135');
if (payload.points.filter(p => p.nozzle_status === 'OK').length !== 135) {
  throw new Error('Expected 135 successful nozzle solutions after flash-boundary refinement');
}
if (payload.summary.reduce((a, r) => a + r.n_source, 0) !== 135) {
  throw new Error('Park summary count mismatch');
}

const pointLabels = {
  run_no: 'Park 实验 Run 编号',
  D_mm: '短管内径 D (mm)',
  L_mm: '短管长度 L (mm)',
  L_over_D: '长径比 L/D',
  P0_MPa: '报告停滞压力 P₀ (MPa)',
  T0_C: '报告停滞温度 T₀ (°C)',
  G_exp_kg_m2_s: '实测临界质量通量 (kg/m²/s)',
  source_image: '原始截图',
  input_location: '报告输入位置',
  transcription_note: '原表录入复核提示',
  D_m: '短管内径 D (m)',
  L_m: '短管长度 L (m)',
  P0_Pa: '报告停滞压力 P₀ (Pa)',
  T0_K: '报告停滞温度 T₀ (K)',
  T_sat_C: '该压力饱和温度 (°C)',
  subcooling_K: '过冷度 Tₛₐₜ−T₀ (K)',
  rho0_kg_m3: '入口液体密度 (kg/m³)',
  h0_J_kg: '入口液体焓 (J/kg)',
  state_group: '入口状态组',
  HF_input_mode: 'HF 喷嘴输入方式',
  input_adjustment_note: '输入取值说明',
  nozzle_status: '喷嘴求解状态',
  nozzle_failure: '未求出原因',
  G_pred_nozzle_kg_m2_s: 'HF 喷嘴预测通量 (kg/m²/s)',
  nozzle_error_pct: '喷嘴相对误差 (%)',
  nozzle_abs_error_pct: '喷嘴绝对误差 (%)',
  nozzle_eta_c: '临界压力比 Pₜ/P₀',
  nozzle_Pt_MPa: '临界压力 Pₜ (MPa)',
  nozzle_x_eq_t: 'Pₜ 下平衡品质 xₑ,ₜ',
  nozzle_N: '非平衡参数 N',
  nozzle_N_formula_branch: 'N 公式分段',
  nozzle_warnings: '喷嘴计算警告',
  model_scope_note: '模型适用性提示',
};

const summaryLabels = {
  D_mm: '短管内径 D (mm)',
  L_mm: '短管长度 L (mm)',
  L_over_D: '长径比 L/D',
  state_group: '入口状态组',
  n_source: '原始点数',
  n_nozzle_ok: '喷嘴求解成功点数',
  n_unpredicted: '未求出点数',
  P0_min_MPa: '停滞压力最小值 (MPa)',
  P0_max_MPa: '停滞压力最大值 (MPa)',
  subcooling_min_K: '过冷度最小值 (K)',
  subcooling_max_K: '过冷度最大值 (K)',
  nozzle_mean_error_pct: '喷嘴平均有符号误差 (%)',
  nozzle_median_error_pct: '喷嘴误差中位数 (%)',
  nozzle_mape_pct: '喷嘴 MAPE (%)',
};

const formats = {
  run_no: '0', G_exp_kg_m2_s: '#,##0',
  n_source: '0', n_nozzle_ok: '0', n_unpredicted: '0',
  D_mm: '0.00', L_mm: '0', L_over_D: '0.0000',
  D_m: '0.00000', L_m: '0.000',
  P0_MPa: '0.000', P0_Pa: '#,##0',
  T0_C: '0.0', T0_K: '0.00', T_sat_C: '0.000',
  subcooling_K: '0.000', rho0_kg_m3: '0.000',
  h0_J_kg: '#,##0.00',
  G_pred_nozzle_kg_m2_s: '#,##0.00',
  nozzle_error_pct: '0.00', nozzle_abs_error_pct: '0.00',
  nozzle_eta_c: '0.0000', nozzle_Pt_MPa: '0.0000',
  nozzle_x_eq_t: '0.000000000', nozzle_N: '0.000000000',
  P0_min_MPa: '0.000', P0_max_MPa: '0.000',
  subcooling_min_K: '0.000', subcooling_max_K: '0.000',
  nozzle_mean_error_pct: '0.00', nozzle_median_error_pct: '0.00',
  nozzle_mape_pct: '0.00',
};

const widths = {
  run_no: 19, D_mm: 19, L_mm: 19, L_over_D: 19,
  source_image: 20, input_location: 25, transcription_note: 54,
  state_group: 42, HF_input_mode: 36, input_adjustment_note: 58,
  nozzle_status: 28, nozzle_failure: 66,
  nozzle_N_formula_branch: 26, nozzle_warnings: 50,
  model_scope_note: 48,
};

function addBilingualSheet(sheetName, rows, labels, tableName, frozenCols) {
  const keys = Object.keys(labels);
  if (rows.some(row => Object.keys(row).join('|') !== keys.join('|'))) {
    throw new Error(`${sheetName}: unexpected point column order`);
  }
  const grid = [keys.map(key => labels[key]), keys,
    ...rows.map(row => keys.map(key => row[key] === '' ? null : row[key]))];
  let sheet;
  try {
    sheet = workbook.worksheets.getItem(sheetName);
  } catch {
    sheet = null;
  }
  if (sheet) {
    const existing = sheet.getUsedRange().values;
    if (existing.length !== grid.length || existing[0].length !== keys.length ||
        sheet.tables.items.length !== 1) {
      throw new Error(`${sheetName}: existing layout is different; review before refreshing`);
    }
    sheet.getRangeByIndexes(0, 0, grid.length, keys.length).values = grid;
    for (const key of ['nozzle_x_eq_t', 'nozzle_N']) {
      const column = keys.indexOf(key);
      if (column >= 0) {
        sheet.getRangeByIndexes(2, column, grid.length - 2, 1).setNumberFormat(formats[key]);
      }
    }
    console.log(JSON.stringify({sheet: sheetName, rows: rows.length,
      columns: keys.length, refreshed: true}));
    return sheet;
  }
  sheet = workbook.worksheets.add(sheetName);
  sheet.showGridLines = false;
  sheet.getRangeByIndexes(0, 0, grid.length, keys.length).values = grid;
  const populated = sheet.getRangeByIndexes(0, 0, grid.length, keys.length);
  populated.format.font = {name: 'Microsoft YaHei', size: 10, color: '#172A43'};
  populated.format.verticalAlignment = 'center';
  const cn = sheet.getRangeByIndexes(0, 0, 1, keys.length);
  cn.format.fill = '#183B63';
  cn.format.font = {name: 'Microsoft YaHei', size: 10, bold: true, color: '#FFFFFF'};
  cn.format.horizontalAlignment = 'center';
  cn.format.verticalAlignment = 'center';
  cn.format.wrapText = true;
  cn.format.rowHeight = 50;
  const en = sheet.getRangeByIndexes(1, 0, 1, keys.length);
  en.format.fill = '#DCE8F5';
  en.format.font = {name: 'Arial', size: 9, bold: true, color: '#183B63'};
  en.format.horizontalAlignment = 'center';
  en.format.verticalAlignment = 'center';
  en.format.wrapText = true;
  en.format.rowHeight = 55;
  for (let j = 0; j < keys.length; j++) {
    const key = keys[j];
    sheet.getRangeByIndexes(0, j, grid.length, 1).format.columnWidth = widths[key] ?? 19;
    if (formats[key]) sheet.getRangeByIndexes(2, j, grid.length - 2, 1).setNumberFormat(formats[key]);
  }
  const table = sheet.tables.add(
    sheet.getRangeByIndexes(1, 0, grid.length - 1, keys.length), true, tableName
  );
  table.style = 'TableStyleMedium2';
  table.showFilterButton = true;
  sheet.freezePanes.freezeRows(2);
  sheet.freezePanes.freezeColumns(frozenCols);
  console.log(JSON.stringify({sheet: sheetName, rows: rows.length, columns: keys.length}));
  return sheet;
}

addBilingualSheet('Park按几何状态汇总', payload.summary, summaryLabels, 'ParkGeometryStateSummary', 3);
addBilingualSheet('Park逐点喷嘴预测', payload.points, pointLabels, 'ParkNozzlePointPredictions', 1);

workbook.recalculate();
for (const [name, imageName] of [
  ['Park按几何状态汇总','after_park_summary.png'],
  ['Park逐点喷嘴预测','after_park_points.png'],
]) {
  console.log((await workbook.inspect({kind:'table',range:`${name}!A1:J5`,
    include:'values,formulas',tableMaxRows:5,tableMaxCols:10,maxChars:3000})).ndjson);
  const image = await workbook.render({sheetName:name,range:'A1:J6',scale:1,format:'png'});
  await fs.writeFile(`${scratch}/${imageName}`,new Uint8Array(await image.arrayBuffer()));
}
console.log((await workbook.inspect({kind:'match',
  searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',
  options:{useRegex:true,maxResults:10},maxChars:1000})).ndjson);
const xlsx=await SpreadsheetFile.exportXlsx(workbook);
await xlsx.save(outputPath);
console.log(`saved ${outputPath}`);
