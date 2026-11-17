import fs from 'node:fs/promises';
import path from 'node:path';
import crypto from 'node:crypto';
import assert from 'node:assert/strict';
import { Workbook } from '@oai/artifact-tool';

const sourceDir = 'D:/TRANSFORM_Codex/HF/L3-1手动标注数据';
const outputDir = path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/, '$1'));
const A_BREAK_M2 = 205.9e-6;
const D_EQ_M = Math.sqrt(4 * A_BREAK_M2 / Math.PI);
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');

async function readSeries(fileName, quantity, unit) {
  const sourcePath = path.join(sourceDir, fileName);
  const original = await fs.readFile(sourcePath);
  const text = original.toString('utf8').replace(/^\uFEFF/, '');
  const workbook = await Workbook.fromCSV(text, { sheetName: 'Source' });
  const sheet = workbook.worksheets.getItemAt(0);
  const lines = text.trimEnd().split(/\r?\n/).filter(Boolean);
  const values = sheet.getRange(`A1:B${lines.length}`).values;
  assert.equal(values.length, lines.length, `${fileName}: row count mismatch`);
  const rows = values.map((row, index) => {
    assert.equal(row.length, 2, `${fileName}: expected two columns at row ${index + 1}`);
    const t = Number(row[0]);
    const v = Number(row[1]);
    assert(Number.isFinite(t) && Number.isFinite(v), `${fileName}: non-numeric row ${index + 1}`);
    return { t, v, originalRow: index + 1 };
  }).sort((a, b) => a.t - b.t || a.originalRow - b.originalRow);
  for (let i = 1; i < rows.length; i += 1) {
    assert(rows[i].t > rows[i - 1].t, `${fileName}: duplicate timestamp ${rows[i].t}`);
  }
  return {
    fileName, quantity, unit, rows,
    minTime_s: rows[0].t, maxTime_s: rows.at(-1).t,
    sha256: hash(original), byteLength: original.length,
  };
}

function interpolate(rows, t) {
  if (t < rows[0].t || t > rows.at(-1).t) return null;
  if (t === rows[0].t) return { value: rows[0].v, lower: rows[0], upper: rows[0], fraction: 0 };
  if (t === rows.at(-1).t) return { value: rows.at(-1).v, lower: rows.at(-1), upper: rows.at(-1), fraction: 0 };
  let lo = 0;
  let hi = rows.length - 1;
  while (hi - lo > 1) {
    const mid = Math.floor((lo + hi) / 2);
    if (rows[mid].t <= t) lo = mid; else hi = mid;
  }
  const lower = rows[lo];
  const upper = rows[hi];
  const fraction = (t - lower.t) / (upper.t - lower.t);
  return { value: lower.v + fraction * (upper.v - lower.v), lower, upper, fraction };
}

function selectSource(primary, fallback, t) {
  if (t >= primary.minTime_s && t <= primary.maxTime_s) return primary;
  if (t >= fallback.minTime_s && t <= fallback.maxTime_s) return fallback;
  return null;
}

function sampleSeries(primary, fallback, t) {
  const source = selectSource(primary, fallback, t);
  if (!source) return null;
  const result = interpolate(source.rows, t);
  return { ...result, source };
}

function csvCell(value) {
  if (value === null || value === undefined || Number.isNaN(value)) return '';
  const text = String(value);
  return /[,"\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

function writeCsv(fileName, header, rows) {
  const lines = [header, ...rows].map(row => row.map(csvCell).join(','));
  return fs.writeFile(path.join(outputDir, fileName), `${lines.join('\r\n')}\r\n`, 'utf8');
}

const sources = {
  flowNew: await readSeries('fig170流量前1000s.csv', 'mass_flow', 'kg/s'),
  flowOld: await readSeries('fig170.csv', 'mass_flow', 'kg/s'),
  pbNew: await readSeries('fig113前1000s.csv', 'backpressure', 'kPa'),
  pbOld: await readSeries('fig113.csv', 'backpressure', 'kPa'),
  pressure: await readSeries('fig50.csv', 'upstream_pressure', 'MPa'),
  temperature: await readSeries('fig61.csv', 'upstream_temperature', 'K'),
  density: await readSeries('fig22.csv', 'upstream_density', 'Mg/m3'),
};

const completeRows = [];
const extendedRows = [];
const completeProvenance = [];

function rowFor(t, requireComplete) {
  const flow = sampleSeries(sources.flowNew, sources.flowOld, t);
  const pb = sampleSeries(sources.pbNew, sources.pbOld, t);
  const p = interpolate(sources.pressure.rows, t);
  const temp = interpolate(sources.temperature.rows, t);
  const rho = interpolate(sources.density.rows, t);
  if (requireComplete && [flow, pb, p, temp, rho].some(value => value === null)) return null;
  const mdot = flow?.value ?? null;
  return {
    time_s: t,
    P_upstream_Pa: p ? p.value * 1e6 : null,
    T_upstream_K: temp?.value ?? null,
    Pb_Pa: pb ? pb.value * 1e3 : null,
    rho_upstream_kg_m3: rho ? rho.value * 1e3 : null,
    m_dot_kg_s: mdot,
    G_exp_kg_m2_s: mdot === null ? null : mdot / A_BREAK_M2,
    A_break_m2: A_BREAK_M2,
    D_eq_m: D_EQ_M,
    has_pressure: p !== null,
    has_temperature: temp !== null,
    has_density: rho !== null,
    has_flow: flow !== null,
    has_backpressure: pb !== null,
    flow_source: flow?.source.fileName ?? '',
    backpressure_source: pb?.source.fileName ?? '',
    flow_method: flow ? (t <= 300 ? 'density_area_velocity' : 'suppression_level_derivative') : '',
    record_scope: requireComplete ? 'complete_6_195s' : 'extended_flow_backpressure',
  };
}

for (let t = 6; t <= 195; t += 1) {
  const row = rowFor(t, true);
  assert(row, `complete grid unexpectedly missing data at ${t} s`);
  completeRows.push(row);
  completeProvenance.push({
    time_s: t,
    P_bracket_t0_s: row.has_pressure ? interpolate(sources.pressure.rows, t).lower.t : null,
    P_bracket_t1_s: row.has_pressure ? interpolate(sources.pressure.rows, t).upper.t : null,
    T_bracket_t0_s: row.has_temperature ? interpolate(sources.temperature.rows, t).lower.t : null,
    T_bracket_t1_s: row.has_temperature ? interpolate(sources.temperature.rows, t).upper.t : null,
    rho_bracket_t0_s: row.has_density ? interpolate(sources.density.rows, t).lower.t : null,
    rho_bracket_t1_s: row.has_density ? interpolate(sources.density.rows, t).upper.t : null,
    flow_source: row.flow_source,
    flow_bracket_t0_s: interpolate(selectSource(sources.flowNew, sources.flowOld, t).rows, t).lower.t,
    flow_bracket_t1_s: interpolate(selectSource(sources.flowNew, sources.flowOld, t).rows, t).upper.t,
    backpressure_source: row.backpressure_source,
    Pb_bracket_t0_s: interpolate(selectSource(sources.pbNew, sources.pbOld, t).rows, t).lower.t,
    Pb_bracket_t1_s: interpolate(selectSource(sources.pbNew, sources.pbOld, t).rows, t).upper.t,
  });
}

for (let t = 6; t <= 4360; t += 1) extendedRows.push(rowFor(t, false));

const dataHeader = Object.keys(completeRows[0]);
await writeCsv('L3_1_complete_6_195s_1s.csv', dataHeader, completeRows.map(row => dataHeader.map(key => row[key])));
await writeCsv('L3_1_flow_backpressure_6_4360s_1s.csv', dataHeader, extendedRows.map(row => dataHeader.map(key => row[key])));
await writeCsv('L3_1_complete_interpolation_audit.csv', Object.keys(completeProvenance[0]), completeProvenance.map(row => Object.values(row)));

const rawHeader = ['source_file', 'quantity', 'source_unit', 'source_row_original', 'time_s', 'value'];
const rawRows = [];
for (const source of Object.values(sources)) {
  for (const row of source.rows) rawRows.push([source.fileName, source.quantity, source.unit, row.originalRow, row.t, row.v]);
}
await writeCsv('L3_1_raw_points_sorted.csv', rawHeader, rawRows);

const metadata = {
  operation: 'LOFT L3-1 manually digitized curves, stable time sort, bounded piecewise-linear interpolation, 1 s sampling',
  generatedAtUtc: new Date().toISOString(),
  sourceDirectory: sourceDir,
  completeDataset: { start_s: 6, end_s: 195, step_s: 1, rows: completeRows.length },
  extendedDataset: { start_s: 6, end_s: 4360, step_s: 1, rows: extendedRows.length, missingValuesAllowed: true },
  mergeRule: 'Early-time files supersede the corresponding full-curve files wherever their time domains overlap; no extrapolation.',
  interpolation: 'Linear between adjacent sorted digitized points. At exact knots the digitized value is retained.',
  constants: {
    breakArea_m2: A_BREAK_M2,
    equivalentDiameter_m: D_EQ_M,
    massFluxDefinition: 'G_exp_kg_m2_s = m_dot_kg_s / breakArea_m2',
  },
  units: {
    P_upstream_Pa: 'Pa (fig50 MPa converted by 1e6)',
    T_upstream_K: 'K',
    Pb_Pa: 'Pa (fig113 kPa converted by 1e3)',
    rho_upstream_kg_m3: 'kg/m3 (fig22 Mg/m3 converted by 1e3)',
    m_dot_kg_s: 'kg/s',
  },
  unresolved: ['effective L', 'K'],
  caveats: [
    'Interpolated rows are reconstructed values, not independent experimental observations.',
    'Figure 170 flow methodology changes at 300 s; flow_method records this boundary.',
    'Backpressure is the measured suppression-tank pressure; throat pressure is not inferred.',
    'Pressure, temperature and density are retained only where their digitized curves cover the requested time.',
  ],
  sources: Object.values(sources).map(source => ({
    fileName: source.fileName, quantity: source.quantity, unit: source.unit,
    pointCount: source.rows.length, minTime_s: source.minTime_s, maxTime_s: source.maxTime_s,
    sha256: source.sha256, byteLength: source.byteLength,
  })),
};
await fs.writeFile(path.join(outputDir, 'L3_1_dataset_metadata.json'), JSON.stringify(metadata, null, 2), 'utf8');

const readme = `# LOFT L3-1 uniform interpolation database

本目录由手动标注的 LOFT L3-1 曲线生成。原始标注文件保持不变。

- 主检验表：\`L3_1_complete_6_195s_1s.csv\`，6--195 s，步长 1 s，共 190 行；压力、温度、密度、流量、背压均有值。
- 延长表：\`L3_1_flow_backpressure_6_4360s_1s.csv\`，6--4360 s，步长 1 s；只保证流量和背压在各自曲线覆盖处有值，其余列按覆盖范围留空。
- 原始点：\`L3_1_raw_points_sorted.csv\`，保留每个标注点及其来源文件和原始行号。
- 插值审计：\`L3_1_complete_interpolation_audit.csv\`，记录主表每一秒使用的来源曲线及插值区间端点。
- 元数据：\`L3_1_dataset_metadata.json\`，记录单位、合并规则、源文件哈希和限制。

处理规则：每条曲线先按时间稳定排序；早期标注文件在与完整曲线重叠的时间范围内优先；相邻标注点之间采用分段线性插值；不在曲线范围外外推。破口面积采用 205.9e-6 m2，\`G_exp = m_dot / A_break\`。有效 L 和 K 未确定，因此没有填入或反演。
`;
await fs.writeFile(path.join(outputDir, 'README.md'), readme, 'utf8');

console.log(JSON.stringify({ outputDir, completeRows: completeRows.length, extendedRows: extendedRows.length, equivalentDiameter_m: D_EQ_M }, null, 2));
